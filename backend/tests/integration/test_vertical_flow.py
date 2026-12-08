"""Integration/API-tests af det centrale forløb mod en rigtig PostgreSQL-database.

Opret projekt → registrér snapshots → ML-vurdering → alarm → handling → afslut alarm.
"""

import uuid

import pytest
from sqlalchemy import text

from tests.conftest import token

PROJECT = {
    "project_number": "IT-001", "name": "Testprojekt skole", "project_type": "BUILDINGS",
    "project_manager": "Projektleder A", "start_date": "2026-01-01", "planned_end_date": "2026-12-31",
    "working_budget": "5000000", "planned_hours": "4250", "contract_value": "5600000",
}
# Masterpromptens eksempel: 55 % færdig, men 70 % af budgettet brugt, og stigende omkostningstakt
DETERIORATING = [
    ("2026-02-28", "300000", "4700000", "6", "260"),
    ("2026-03-31", "800000", "4300000", "15", "700"),
    ("2026-04-30", "1500000", "3700000", "26", "1300"),
    ("2026-05-31", "2400000", "3000000", "40", "2100"),
    ("2026-06-30", "3500000", "2200000", "55", "3050"),
]


def snapshot(period, ac, etc, pc, hours):
    return {"period_end": period, "actual_cost": ac, "estimate_to_complete": etc,
            "percent_complete": pc, "actual_hours": hours}


def create_project(client, headers, **overrides):
    r = client.post("/api/projects", json=PROJECT | overrides, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_full_vertical_flow_persists_and_enforces_rules(client, db):
    ctrl, pm, admin = token(client, "controller"), token(client, "pm"), token(client, "admin")
    p = create_project(client, ctrl)

    for row in DETERIORATING:
        r = client.post(f"/api/projects/{p['id']}/snapshots", json=snapshot(*row), headers=pm)
        assert r.status_code == 201, r.text

    # Hvert snapshot er vurderet automatisk (policy) og kan spores til snapshot + modelversion
    assessments = client.get(f"/api/risk-assessments?project_id={p['id']}", headers=pm).json()
    assert len(assessments) == len(DETERIORATING)
    snaps = client.get(f"/api/projects/{p['id']}", headers=pm).json()["snapshots"]
    assert {a["snapshot_id"] for a in assessments} == {s["id"] for s in snaps}
    assert all(a["model_version"].startswith("budget-overrun-") for a in assessments)
    latest = assessments[0]
    assert 0 <= latest["probability"] <= 1
    assert latest["baseline_flag"] is True  # rapporteret EAC 5,7 mio > 5,25 mio
    assert latest["risk_level"] == "HIGH", latest
    assert latest["factors"], "Vurderingen skal have forklarende faktorer"

    # Høj risiko → præcis én aktiv alarm (eskalering i stedet for dubletter)
    alerts = client.get(f"/api/risk-alerts?project_id={p['id']}", headers=pm).json()
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert["status"] == "OPEN" and alert["owner"] == "Projektleder A"

    # Lukning uden handling afvises af domænet
    r = client.post(f"/api/risk-alerts/{alert['id']}/close", json={"note": "Ingen grund"}, headers=pm)
    assert r.status_code == 409

    r = client.post(f"/api/risk-alerts/{alert['id']}/actions",
                    json={"description": "Gennemgå ETC og forhandl ændringsordre", "responsible": "Projektleder A",
                          "due_date": "2026-07-15"}, headers=pm)
    assert r.status_code == 201, r.text
    r = client.post(f"/api/risk-alerts/{alert['id']}/close", json={"note": "Ændringsordre godkendt"}, headers=pm)
    assert r.status_code == 200 and r.json()["status"] == "CLOSED"
    assert [h["to_status"] for h in r.json()["history"]] == ["OPEN", "IN_PROGRESS", "CLOSED"]

    # En afsluttet alarm kan ikke afsluttes igen
    r = client.post(f"/api/risk-alerts/{alert['id']}/close", json={"note": "Igen"}, headers=pm)
    assert r.status_code == 409

    # Data ligger i databasen (ikke kun i hukommelsen)
    with db.connect() as c:
        assert c.execute(text("SELECT count(*) FROM project_financials.financial_snapshots")).scalar() == 5
        assert c.execute(text("SELECT count(*) FROM risk_assessment.risk_assessments")).scalar() == 5
        assert c.execute(text("SELECT status FROM risk_actions.risk_alerts")).scalar() == "CLOSED"
        names = {r[0] for r in c.execute(text("SELECT DISTINCT event_name FROM integration.domain_event_log"))}
        assert {"ProjectCreated", "ProjectFinancialsUpdated", "RiskAssessmentCompleted", "HighRiskDetected",
                "RiskAlertCreated", "MitigationActionRegistered", "RiskAlertClosed"} <= names
        actions = {r[0] for r in c.execute(text("SELECT action FROM identity.audit_log"))}
        assert {"CreateProject", "UpdateProjectFinancials", "RegisterMitigationAction", "CloseRiskAlert"} <= actions

    # Porteføljeoverblikket læser de samme data
    ov = client.get("/api/portfolio/overview", headers=admin).json()
    assert ov["active_projects"] == 1 and ov["high_risk_projects"] == 1 and ov["active_alerts"] == 0


def test_assessment_is_idempotent_per_snapshot(client):
    h = token(client, "controller")
    p = create_project(client, h)
    s = client.post(f"/api/projects/{p['id']}/snapshots", json=snapshot(*DETERIORATING[0]), headers=h).json()
    a1 = client.post(f"/api/projects/{p['id']}/risk-assessments", json={"snapshot_id": s["id"]}, headers=h).json()
    a2 = client.post(f"/api/projects/{p['id']}/risk-assessments", json={"snapshot_id": s["id"]}, headers=h).json()
    assert a1["id"] == a2["id"]
    assert len(client.get(f"/api/risk-assessments?project_id={p['id']}", headers=h).json()) == 1


def test_domain_rules_are_returned_as_409(client):
    h = token(client, "controller")
    p = create_project(client, h)
    client.post(f"/api/projects/{p['id']}/snapshots", json=snapshot(*DETERIORATING[1]), headers=h)
    r = client.post(f"/api/projects/{p['id']}/snapshots", json=snapshot(*DETERIORATING[0]), headers=h)
    assert r.status_code == 409 and r.json()["type"] == "domain_rule_violation"
    r = client.post("/api/projects", json=PROJECT, headers=h)  # dublet-projektnummer
    assert r.status_code == 409


def test_input_validation(client):
    h = token(client, "controller")
    assert client.post("/api/projects", json=PROJECT | {"working_budget": "-1"}, headers=h).status_code == 422
    p = create_project(client, h)
    bad = snapshot("2026-02-28", "1", "1", "120", "1")
    assert client.post(f"/api/projects/{p['id']}/snapshots", json=bad, headers=h).status_code == 422
    assert client.get(f"/api/projects/{uuid.uuid4()}", headers=h).status_code == 404


def test_database_constraints_protect_history_and_alert_invariant(client, db):
    h = token(client, "pm")
    ctrl = token(client, "controller")
    p = create_project(client, ctrl)
    for row in DETERIORATING:
        client.post(f"/api/projects/{p['id']}/snapshots", json=snapshot(*row), headers=h)
    with db.connect() as c:
        with pytest.raises(Exception, match="append-only"):
            c.execute(text("UPDATE project_financials.financial_snapshots SET actual_cost = 0"))
        c.rollback()
        with pytest.raises(Exception, match="append-only"):
            c.execute(text("DELETE FROM risk_assessment.risk_assessments"))
        c.rollback()
        # Partielt unikt indeks: endnu en aktiv alarm for samme projekt og risikotype afvises
        with pytest.raises(Exception, match="uq_one_active_alert_per_project_type"):
            c.execute(text("""
                INSERT INTO risk_actions.risk_alerts (id, project_id, risk_type, assessment_id, latest_probability,
                    priority, status, owner, created_at, version)
                SELECT gen_random_uuid(), project_id, risk_type, assessment_id, 0.9, 'HIGH', 'OPEN', 'x', now(), 1
                FROM risk_actions.risk_alerts LIMIT 1"""))
        c.rollback()


def test_data_survives_application_restart(client, db):
    from fastapi.testclient import TestClient

    from app.db import reset_engine
    from app.main import app

    h = token(client, "controller")
    p = create_project(client, h)
    reset_engine()  # simulerer genstart: alle forbindelser og objekter i hukommelsen smides væk
    with TestClient(app) as fresh:
        r = fresh.get(f"/api/projects/{p['id']}", headers=token(fresh, "viewer"))
        assert r.status_code == 200 and r.json()["project_number"] == "IT-001"
