"""ProjectGuard API – composition root for den modulære monolit.

Her kobles bounded contexts sammen: modellen indlæses, domain servicen
oprettes, og politikkerne (event → command) abonneres på message bussen.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.config import get_settings
from app.db import session_scope
from app.identity.api import router as identity_router
from app.portfolio.api import router as portfolio_router
from app.project_financials.api import router as projects_router
from app.project_financials.application import NotFound, ProjectFinancialsService
from app.project_financials.domain.model import ProjectFinancialsUpdated
from app.ratelimit import limiter
from app.risk_actions.api import router as alerts_router
from app.risk_actions.application import RiskActionService
from app.risk_assessment.api import router as risk_router
from app.risk_assessment.application import RiskAssessmentService
from app.risk_assessment.domain.model import HighRiskDetected
from app.risk_assessment.domain.services import RiskPredictionService
from app.risk_assessment.infrastructure.sklearn_model import SklearnRiskModel
from app.shared.domain import DomainError
from app.shared.messagebus import MessageBus


class JsonFormatter(logging.Formatter):
    """Struktureret JSON-logning, så logs kan søges og alarmeres på (fx i Azure Monitor)."""

    def format(self, record: logging.LogRecord) -> str:
        base = {"ts": self.formatTime(record), "level": record.levelname, "logger": record.name,
                "msg": record.getMessage()}
        for k in ("request_id", "method", "path", "status", "duration_ms", "event", "event_id",
                  "project_id", "level", "probability"):
            if hasattr(record, k):
                base[k] = getattr(record, k)
        if record.exc_info:
            base["exc"] = self.formatException(record.exc_info)
        return json.dumps(base, ensure_ascii=False, default=str)


def configure_logging(level: str) -> None:
    h = logging.StreamHandler()
    h.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [h]
    root.setLevel(level)


log = logging.getLogger("projectguard.api")


def build_container(app: FastAPI) -> None:
    st = get_settings()
    model = SklearnRiskModel(st.model_path)
    bus = MessageBus()
    projects = ProjectFinancialsService(bus)
    risk = RiskAssessmentService(bus, RiskPredictionService(model))
    actions = RiskActionService(bus)
    # Politikker fra Event Storming:
    bus.subscribe(ProjectFinancialsUpdated, risk.on_financials_updated)  # → AssessProjectRisk
    bus.subscribe(HighRiskDetected, actions.on_high_risk)  # → RaiseRiskAlert
    app.state.model, app.state.bus = model, bus
    app.state.projects, app.state.risk, app.state.actions = projects, risk, actions


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(get_settings().log_level)
    build_container(app)
    if get_settings().seed_demo:
        from app.seed import seed_projects, seed_users
        seed_users()
        seed_projects(app.state)
    log.info("ProjectGuard startet", extra={"event": "startup"})
    yield


app = FastAPI(title="ProjectGuard API", version="1.0.0", lifespan=lifespan,
              description="Prototype til proaktiv projektøkonomisk risikostyring. Ikke et NIRAS-produkt.")
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
                   allow_methods=["GET", "POST", "PUT"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def request_logging(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    log.info("request", extra={"request_id": rid, "method": request.method, "path": request.url.path,
                               "status": response.status_code,
                               "duration_ms": round((time.perf_counter() - start) * 1000, 1)})
    return response


# ---- Fejlhåndtering: domænefejl → forståelige HTTP-svar, aldrig stacktraces til klienten
@app.exception_handler(DomainError)
async def domain_error(_: Request, exc: DomainError):
    return JSONResponse(status_code=409, content={"detail": str(exc), "type": "domain_rule_violation"})


@app.exception_handler(NotFound)
async def not_found(_: Request, exc: NotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(IntegrityError)
async def integrity_error(_: Request, exc: IntegrityError):
    log.warning("Databasebegrænsning afviste ændring", extra={"event": "integrity_error"})
    return JSONResponse(status_code=409, content={"detail": "Ændringen strider mod en dataregel (fx dublet)"})


@app.exception_handler(StaleDataError)
async def stale(_: Request, exc: StaleDataError):
    return JSONResponse(status_code=409, content={"detail": "Data er ændret af en anden. Prøv igen."})


@app.exception_handler(RateLimitExceeded)
async def rate_limited(_: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "For mange forespørgsler. Prøv igen senere."})


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        raise exc
    log.exception("Uventet fejl", extra={"path": request.url.path})
    return JSONResponse(status_code=500, content={"detail": "Intern fejl. Fejlen er logget."})


# ---- Health checks (liveness og readiness) til Docker, Azure og monitorering
@app.get("/health/live", tags=["Operations"])
def live():
    return {"status": "ok"}


@app.get("/health/ready", tags=["Operations"])
def ready(request: Request):
    try:
        with session_scope() as s:
            s.execute(text("SELECT 1"))
        db = "ok"
    except Exception:
        db = "unavailable"
    model = request.app.state.model.version if hasattr(request.app.state, "model") else None
    ok = db == "ok" and model is not None
    return JSONResponse(status_code=200 if ok else 503,
                        content={"status": "ready" if ok else "not_ready", "database": db, "model_version": model})


for r in (identity_router, projects_router, risk_router, alerts_router, portfolio_router):
    app.include_router(r)
