"""Demo-seed: brugere og SYNTETISKE projekter, indlæst gennem det rigtige forløb.

Snapshots registreres via ProjectFinancialsService, så hver registrering udløser
ProjectFinancialsUpdated → risikovurdering → evt. HighRiskDetected → alarm.
Dermed demonstrerer seed-data præcis det samme flow som en bruger i UI'et.

Kør:  python -m app.seed      (springes over, hvis der allerede findes projekter)
"""

from __future__ import annotations

import csv
import logging
import os
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select

from app.config import get_settings
from app.db import session_scope
from app.identity.orm import UserRow
from app.identity.security import hash_password
from app.project_financials.application import CreateProject, RecordSnapshot
from app.project_financials.domain.model import ProjectType
from app.project_financials.infrastructure.orm import ProjectRow

log = logging.getLogger("projectguard.seed")
DATA = Path(os.getenv("PG_SEED_DATA", Path(__file__).resolve().parents[2] / "data" / "synthetic"))

DEMO_USERS = [
    ("admin", "Demo Administrator", "ADMIN"),
    ("projektleder", "Demo Projektleder", "PROJECT_MANAGER"),
    ("controller", "Demo Controller", "CONTROLLER"),
    ("viewer", "Demo Læser", "VIEWER"),
]
NAMES = {
    "BUILDINGS": ["Skolerenovering", "Plejecenter", "Kontorbyggeri", "Hospitalsfløj", "Idrætshal"],
    "INFRASTRUCTURE": ["Broforstærkning", "Vejudvidelse", "Cykelsti", "Letbanestation", "Kloakfornyelse"],
    "ENVIRONMENT": ["Klimatilpasning", "Jordforurening", "Vandmiljøplan", "Natura 2000-screening"],
    "ENERGY": ["Solcellepark", "Fjernvarmeudbygning", "Vindmølleprojekt", "Varmepumpeanlæg"],
    "DEVELOPMENT_CONSULTING": ["Vandforsyning", "Kapacitetsopbygning", "Sanitetsprogram", "Uddannelsesprojekt"],
}
AREAS = ["Nord", "Syd", "Øst", "Vest", "Centrum", "Havn", "Fase 2"]


def seed_users() -> None:
    st = get_settings()
    password = os.getenv("PG_DEMO_PASSWORD")
    if not password:
        if st.environment == "production":
            raise RuntimeError("PG_DEMO_PASSWORD skal sættes, hvis der seedes i produktion")
        password = "projectguard-demo"  # kun development/test – står i .env.example
    with session_scope() as s:
        for username, full_name, role in DEMO_USERS:
            if s.scalar(select(UserRow).where(UserRow.username == username)) is None:
                s.add(UserRow(id=uuid.uuid4(), username=username, full_name=full_name,
                              password_hash=hash_password(password), role=role))


def seed_projects(app_state, max_projects: int | None = None) -> int:
    with session_scope() as s:
        if s.scalar(select(func.count()).select_from(ProjectRow)):
            log.info("Seed springes over: der findes allerede projekter")
            return 0
    with open(DATA / "projects.csv", encoding="utf-8") as fh:
        projects = [r for r in csv.DictReader(fh) if r["status"] == "ACTIVE"]
    snaps: dict[str, list[dict]] = {}
    with open(DATA / "snapshots.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            snaps.setdefault(r["project_ref"], []).append(r)
    pms = [f"Projektleder {c}" for c in "ABCDEFGH"]
    count = 0
    for i, p in enumerate(projects[:max_projects]):
        names = NAMES[p["project_type"]]
        project = app_state.projects.create_project(CreateProject(
            project_number=f"PG-{26000 + i + 1}",
            name=f"{names[i % len(names)]} {AREAS[i % len(AREAS)]}",
            project_type=ProjectType(p["project_type"]), project_manager=pms[i % len(pms)],
            start_date=date.fromisoformat(p["start_date"]), planned_end_date=date.fromisoformat(p["planned_end_date"]),
            working_budget=Decimal(p["working_budget"]), planned_hours=Decimal(p["planned_hours"]),
            contract_value=Decimal(p["contract_value"]),
        ), user="seed")
        for r in sorted(snaps.get(p["project_ref"], []), key=lambda x: x["period_end"]):
            app_state.projects.record_snapshot(project.id, RecordSnapshot(
                period_end=date.fromisoformat(r["period_end"]), actual_cost=Decimal(r["actual_cost"]),
                estimate_to_complete=Decimal(r["estimate_to_complete"]),
                percent_complete=Decimal(r["percent_complete"]), actual_hours=Decimal(r["actual_hours"]),
            ), user="seed")
        count += 1
    log.info("Seed færdig", extra={"event": "seed", "project_id": count})
    return count


if __name__ == "__main__":
    from fastapi import FastAPI

    from app.main import build_container, configure_logging

    configure_logging("INFO")
    app = FastAPI()
    build_container(app)
    seed_users()
    print(f"Seedede {seed_projects(app.state)} projekter")
