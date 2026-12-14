import os

os.environ["DATABASE_URL"] = "postgresql+psycopg://allinone:allinone@localhost:5432/allinone_test"
os.environ["AI_PROVIDER"] = "mock"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["APP_ENV"] = "test"
os.environ["COOKIE_SECURE"] = "false"
os.environ["AI_MONTHLY_BUDGET_USD"] = "25"
os.environ["AI_DAILY_REQUEST_LIMIT"] = "50"
os.environ["SMTP_HOST"] = ""
os.environ["ADMIN_EMAIL"] = "owner@example.com"
os.environ["ADMIN_PASSWORD"] = "owner-password-1"
os.environ["ADMIN_NAME"] = "Quincy Mashava"
os.environ["SEED_DEMO"] = "false"
os.environ["APP_BASE_URL"] = "http://localhost:3000"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import get_settings

get_settings.cache_clear()

from app.database import SessionLocal
from app.main import app
from app.models import Base
from app.seed import seed


@pytest.fixture(autouse=True)
def reset_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def migrated():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.execute(text("SET lock_timeout = '3s'"))
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(text(f'TRUNCATE TABLE "{table.name}" RESTART IDENTITY CASCADE'))
        session.commit()
        session.close()


@pytest.fixture()
def client(db):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin(client, db):
    get_settings.cache_clear()
    seed(db)
    response = client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "owner-password-1"})
    assert response.status_code == 200, response.text
    return {"headers": {"X-CSRF-Token": client.cookies.get("aio_csrf")}, "user": response.json()}


def invite(client, headers, email, role, password="staff-password-1", name="Teammate"):
    created = client.post("/api/v1/users/invitations", headers=headers, json={"email": email, "role": role, "name": name})
    assert created.status_code == 201, created.text
    token = created.json()["invite_url"].rstrip("/").split("/")[-1]
    other = TestClient(app)
    accepted = other.post("/api/v1/auth/accept-invite", json={"token": token, "name": name, "password": password})
    assert accepted.status_code == 200, accepted.text
    other.headers = {"X-CSRF-Token": other.cookies.get("aio_csrf")}
    return other, {"X-CSRF-Token": other.cookies.get("aio_csrf")}, accepted.json()
