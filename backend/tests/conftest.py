"""Fælles test-fixtures. Integrationstests kører mod en RIGTIG PostgreSQL-testdatabase.

Database-URL: PG_TEST_DATABASE_URL (standard: projectguard_test på localhost:5432).
Skemaet oprettes med Alembic-migrationerne – præcis som i drift.
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

TEST_DB = os.getenv("PG_TEST_DATABASE_URL",
                    "postgresql+psycopg://projectguard:projectguard@localhost:5432/projectguard_test")
os.environ["PG_DATABASE_URL"] = TEST_DB
os.environ["PG_ENVIRONMENT"] = "test"
os.environ["PG_SEED_DEMO"] = "false"
os.environ["PG_JWT_SECRET"] = "test-secret-not-used-anywhere-else-0123456789"

TABLES = ("project_financials.financial_snapshots, project_financials.projects, "
          "risk_assessment.risk_assessments, risk_actions.mitigation_actions, risk_actions.alert_status_history, "
          "risk_actions.risk_alerts, identity.audit_log, identity.users, integration.domain_event_log")
PASSWORD = "test-password-123"


def _ensure_database() -> None:
    admin_url = TEST_DB.rsplit("/", 1)[0] + "/postgres"
    name = TEST_DB.rsplit("/", 1)[1]
    eng = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        if not c.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}).scalar():
            c.execute(text(f'CREATE DATABASE "{name}"'))
    eng.dispose()


@pytest.fixture(scope="session")
def migrated_db():
    from alembic import command
    from alembic.config import Config

    _ensure_database()
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "migrations"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield TEST_DB


@pytest.fixture
def db(migrated_db):
    """Tom database før hver test (TRUNCATE udløser ikke append-only-triggerne)."""
    from app.db import reset_engine

    reset_engine()
    eng = create_engine(migrated_db)
    with eng.begin() as c:
        c.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
        c.execute(text("UPDATE risk_assessment.risk_settings SET medium_threshold=0.40, high_threshold=0.70"))
    yield eng
    eng.dispose()


@pytest.fixture
def users(db):
    from app.db import session_scope
    from app.identity.orm import UserRow
    from app.identity.security import hash_password

    h = hash_password(PASSWORD)
    with session_scope() as s:
        for username, role in [("admin", "ADMIN"), ("pm", "PROJECT_MANAGER"),
                               ("controller", "CONTROLLER"), ("viewer", "VIEWER")]:
            s.add(UserRow(id=uuid.uuid4(), username=username, full_name=username.title(),
                          password_hash=h, role=role))


@pytest.fixture
def client(users):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.ratelimit import limiter

    limiter.reset()
    with TestClient(app) as c:
        yield c


def token(client, username: str) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
