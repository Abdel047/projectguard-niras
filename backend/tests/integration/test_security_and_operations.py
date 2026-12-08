"""Sikkerheds- og driftstests: autentificering, RBAC, injection, rate limiting, health checks."""

from sqlalchemy import text

from tests.conftest import PASSWORD, token
from tests.integration.test_vertical_flow import PROJECT


def test_requires_authentication(client):
    assert client.get("/api/projects").status_code == 401
    r = client.get("/api/projects", headers={"Authorization": "Bearer not-a-valid-token"})
    assert r.status_code == 401


def test_wrong_password_and_unknown_user_give_same_answer(client):
    a = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    b = client.post("/api/auth/login", json={"username": "ghost", "password": "wrong"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_role_based_access_control(client):
    viewer, pm, admin = token(client, "viewer"), token(client, "pm"), token(client, "admin")
    assert client.get("/api/projects", headers=viewer).status_code == 200
    assert client.post("/api/projects", json=PROJECT, headers=viewer).status_code == 403
    assert client.post("/api/projects", json=PROJECT, headers=pm).status_code == 403
    assert client.put("/api/settings/risk-thresholds", json={"medium": 0.3, "high": 0.6},
                      headers=pm).status_code == 403
    assert client.get("/api/audit-log", headers=pm).status_code == 403
    r = client.put("/api/settings/risk-thresholds", json={"medium": 0.3, "high": 0.6}, headers=admin)
    assert r.status_code == 200
    # Domænet afviser ugyldige grænser, selv for en administrator
    r = client.put("/api/settings/risk-thresholds", json={"medium": 0.8, "high": 0.6}, headers=admin)
    assert r.status_code == 409


def test_sql_injection_in_search_is_harmless(client, db):
    h = token(client, "controller")
    client.post("/api/projects", json=PROJECT, headers=h)
    r = client.get("/api/projects", params={"search": "'; DROP TABLE project_financials.projects; --"}, headers=h)
    assert r.status_code == 200 and r.json() == []
    with db.connect() as c:
        assert c.execute(text("SELECT count(*) FROM project_financials.projects")).scalar() == 1


def test_passwords_are_hashed(db, users):
    with db.connect() as c:
        hashes = [r[0] for r in c.execute(text("SELECT password_hash FROM identity.users"))]
    assert all(h.startswith("$2") and PASSWORD not in h for h in hashes)


def test_login_is_rate_limited(client):
    codes = [client.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code
             for _ in range(12)]
    assert 429 in codes


def test_health_endpoints_and_security_headers(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    r = client.get("/health/ready")
    assert r.status_code == 200 and r.json()["database"] == "ok"
    assert r.json()["model_version"].startswith("budget-overrun-")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and "X-Request-ID" in r.headers
