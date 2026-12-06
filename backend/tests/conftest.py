"""Tests run against a separate PostgreSQL database (default: canteengo_test on the compose db).

Set TEST_DATABASE_URL to override. The database is created if missing, migrated with
Alembic, and seeded with the demo seed, so the tests also cover migrations and the seed.
"""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://canteengo:canteengo@localhost:5432/canteengo_test"
)
os.environ["DATABASE_URL"] = TEST_URL
os.environ["DEMO_PASSWORD"] = "test-demo-password"
os.environ["APP_ORIGIN"] = "http://localhost:5173"
os.environ["PICKUP_TOKEN_SECRET"] = "test-pickup-secret"
os.environ["ORDER_LEAD_MINUTES"] = "15"

DEMO_PASSWORD = os.environ["DEMO_PASSWORD"]


def _reset_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{target.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def database():
    from alembic import command
    from alembic.config import Config

    _reset_database(TEST_URL)
    here = os.path.dirname(os.path.dirname(__file__))
    cfg = Config(os.path.join(here, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(here, "alembic"))
    command.upgrade(cfg, "head")

    from app import seed_demo

    assert seed_demo.main([]) == 0
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, base_url="http://localhost") as c:
        yield c


def login(client, email: str, password: str = DEMO_PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def new_client():
    """A fresh signed-out client (its own cookie jar), for multi-user scenarios."""
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app, base_url="http://localhost")


def signed_in(email: str):
    c = new_client()
    r = login(c, email)
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return c
