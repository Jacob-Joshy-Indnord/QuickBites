"""
File description: Database plumbing for the RoomBook API, built on SQLAlchemy
2.x. The connection URL comes from the DATABASE_URL environment variable. If it
is not set, a local SQLite file is used, which matches the project's dev setup.
PostgreSQL 16 is used in staging and production, and its URL and credentials
are supplied by Key Vault, never committed to source control. Contents: `Base`,
the declarative base class that every ORM model inherits from. `engine` and
`SessionLocal`, the engine and session factory. `get_session()`, the FastAPI
dependency that yields one session per request and always closes it.
Production schema changes must go through Alembic migrations. Calling
`Base.metadata.create_all` is only for tests.
"""

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./roombook.db")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative base shared by every RoomBook ORM model."""


def get_session() -> Iterator[Session]:
    """Yield a database session for one request and close it afterwards."""
    with SessionLocal() as session:
        yield session
