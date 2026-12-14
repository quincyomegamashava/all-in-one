from datetime import timedelta

from app.models import Session as AuthSession
from app.security import utcnow


def test_login_logout_and_wrong_password(client, admin):
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "admin"
    assert me.json()["is_owner"] is True

    bad = client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "not-the-password"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"

    logged_out = client.post("/api/v1/auth/logout", headers=admin["headers"])
    assert logged_out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_unauthenticated_api_is_401(client, db):
    assert client.get("/api/v1/projects").status_code == 401
    assert client.get("/api/v1/tasks").status_code == 401
    assert client.get("/api/v1/dashboard/summary").status_code == 401
    assert client.post("/api/v1/auth/register", json={}).status_code == 404


def test_login_lockout_after_five_failures(client, admin):
    client.post("/api/v1/auth/logout", headers=admin["headers"])
    for _ in range(5):
        response = client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "wrong-password"})
        assert response.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "owner-password-1"})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"


def test_idle_session_expires(client, admin, db):
    row = db.query(AuthSession).one()
    row.last_seen_at = utcnow() - timedelta(hours=13)
    db.commit()
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_csrf_required_on_writes(client, admin):
    response = client.post("/api/v1/projects", json={"name": "No token"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf"


def test_password_reset_without_smtp_does_not_leak_a_token(client, admin):
    response = client.post("/api/v1/auth/password-reset/request", json={"email": "owner@example.com"})
    assert response.status_code == 200
    assert "token" not in response.text
    assert "command" in response.json()["message"].lower() or "not configured" in response.json()["message"].lower()
