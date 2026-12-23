import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import settings
from app.db.session import engine, get_db
from app.main import app
from app.services import learning

MUTATION_HEADERS = {"Origin": settings.allowed_origins[0], "X-Sova-Request": "1"}


@pytest.fixture(scope="session")
def migrated_schema():
    if os.environ.get("SOVA_TEST_DATABASE") != "1":
        pytest.skip(
            "Use docker compose run --build --rm tests for PostgreSQL integration tests"
        )
    schema = "test_sova_" + uuid4().hex
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    try:
        with engine.connect() as connection:
            connection.execute(text(f"SET search_path TO {schema}"))
            connection.commit()
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield schema
    finally:
        with engine.begin() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))


@pytest.fixture
def database(migrated_schema):
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.execute(text(f"SET LOCAL search_path TO {migrated_schema}"))

        def session():
            return Session(
                connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )

        def override():
            with session() as db:
                yield db

        app.dependency_overrides[get_db] = override
        try:
            yield session, connection
        finally:
            app.dependency_overrides.clear()
            transaction.rollback()


@pytest.fixture
def client_factory(database):
    def make_client(**options):
        return TestClient(
            app, base_url="http://localhost:8000", headers=MUTATION_HEADERS, **options
        )

    return make_client


@pytest.fixture
def clock(monkeypatch):
    class Clock(datetime):
        instant = datetime(2027, 2, 1, 8, tzinfo=UTC)

        @classmethod
        def now(cls, tz=None):
            return cls.instant.astimezone(tz)

    monkeypatch.setattr(learning, "datetime", Clock)
    return Clock
