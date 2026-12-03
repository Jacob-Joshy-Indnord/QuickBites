"""
File description: Shared pytest fixtures for the RoomBook API test suite.
Every test runs against a fresh in-memory SQLite database. A StaticPool keeps
one connection open, so the tables created at setup stay visible to the app
for the whole test. Functions in this file: `engine` builds that database and
creates every table from the ORM metadata. `session_factory` returns a
sessionmaker bound to it. `client` builds the FastAPI app, overrides the
`get_session` dependency to use the test database, and returns a TestClient.
`make_user` inserts a user with a given role and returns the plain API key to
send in the X-API-Key header. `admin_key` and `staff_key` are shortcuts for the
two roles. The app's own database configuration is never touched by the tests.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_api_key
from app.db import Base, get_session
from app.main import create_app
from app.models import Role, User


@pytest.fixture()
def engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture()
def client(session_factory):
    app = create_app()

    def override_get_session():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def make_user(session_factory):
    counter = {"n": 0}

    def _make_user(role: Role) -> str:
        counter["n"] += 1
        plain_key = f"test-{role.value}-key-{counter['n']}"
        with session_factory() as session:
            session.add(User(role=role, api_key_hash=hash_api_key(plain_key)))
            session.commit()
        return plain_key

    return _make_user


@pytest.fixture()
def admin_key(make_user):
    return make_user(Role.ADMIN)


@pytest.fixture()
def staff_key(make_user):
    return make_user(Role.STAFF)
