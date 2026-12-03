"""Behavioural contract every ``AddressRepository`` implementation must satisfy.

The ``repository`` fixture is parametrised over the in-memory implementation
(always) and ``PostgresAddressRepository`` (only when ``TEST_DATABASE_URL``
points at a disposable PostgreSQL database with PostGIS; otherwise skipped).
The PostgreSQL variant drops and recreates the ``identity`` schema from
``migrations/0001_create_customer_addresses.sql``. Helpers ``new`` and
``default_ids`` build input and read back defaults. Tests cover the single
default invariant across create, set-default and delete, ownership scoping,
soft delete, the address cap, audit events written with each change, geo point
round-tripping and concurrent writers never producing zero or two defaults.
The final PostgreSQL-only tests check the database-level guards.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest

from app.addresses.errors import AddressLimitExceeded, AddressNotFound
from app.addresses.models import Actor, NewAddress
from app.addresses.repository import InMemoryAddressRepository

MIGRATION = Path(__file__).resolve().parents[1] / "migrations" / "0001_create_customer_addresses.sql"
LIMIT = 50


def _postgres_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; PostgreSQL/PostGIS repository not exercised")
    from sqlalchemy import create_engine

    engine = create_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP SCHEMA IF EXISTS identity CASCADE")
        conn.exec_driver_sql(MIGRATION.read_text())
    return engine


@pytest.fixture(params=["memory", "postgres"])
def repository(request):
    if request.param == "memory":
        yield InMemoryAddressRepository()
        return
    from app.addresses.postgres_repository import PostgresAddressRepository

    engine = _postgres_engine()
    yield PostgresAddressRepository(engine)
    engine.dispose()


@pytest.fixture
def actor_and_customer():
    customer_id = uuid4()
    return Actor(account_id=customer_id, device_id="device-1"), customer_id


def new(label: str = "enc:home", make_default: bool = False, **overrides) -> NewAddress:
    fields = {
        "label_enc": label,
        "full_text_enc": "enc:text",
        "instructions_enc": None,
        "latitude": 12.9716,
        "longitude": 77.5946,
        "make_default": make_default,
    }
    fields.update(overrides)
    return NewAddress(**fields)


def default_ids(repository, customer_id) -> list:
    return [a.id for a in repository.list_active(customer_id) if a.is_default]


def test_first_address_is_default_and_later_ones_are_not(repository, actor_and_customer):
    actor, customer_id = actor_and_customer

    first = repository.create(customer_id, new(), actor, LIMIT)
    second = repository.create(customer_id, new(), actor, LIMIT)

    assert first.is_default is True
    assert second.is_default is False
    assert default_ids(repository, customer_id) == [first.id]


def test_set_default_unsets_the_previous_default(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    first = repository.create(customer_id, new(), actor, LIMIT)
    second = repository.create(customer_id, new(), actor, LIMIT)

    result = repository.set_default(customer_id, second.id, actor)

    assert result.id == second.id and result.is_default is True
    assert default_ids(repository, customer_id) == [second.id]
    assert [a.id for a in repository.list_active(customer_id)] == [second.id, first.id]


def test_create_as_default_unsets_the_previous_default(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    repository.create(customer_id, new(), actor, LIMIT)

    second = repository.create(customer_id, new(make_default=True), actor, LIMIT)

    assert default_ids(repository, customer_id) == [second.id]


def test_delete_default_promotes_most_recent_and_soft_deletes(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    first = repository.create(customer_id, new(), actor, LIMIT)
    repository.create(customer_id, new(), actor, LIMIT)
    third = repository.create(customer_id, new(), actor, LIMIT)

    repository.delete(customer_id, first.id, actor)

    assert first.id not in [a.id for a in repository.list_active(customer_id)]
    assert default_ids(repository, customer_id) == [third.id]
    with pytest.raises(AddressNotFound):
        repository.delete(customer_id, first.id, actor)
    with pytest.raises(AddressNotFound):
        repository.set_default(customer_id, first.id, actor)


def test_deleting_the_last_address_leaves_none_and_next_create_is_default(
    repository, actor_and_customer
):
    actor, customer_id = actor_and_customer
    only = repository.create(customer_id, new(), actor, LIMIT)

    repository.delete(customer_id, only.id, actor)

    assert repository.list_active(customer_id) == []
    again = repository.create(customer_id, new(), actor, LIMIT)
    assert default_ids(repository, customer_id) == [again.id]


def test_update_applies_changes_and_round_trips_the_geo_point(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    created = repository.create(customer_id, new(instructions_enc="enc:ring"), actor, LIMIT)

    updated = repository.update(
        customer_id,
        created.id,
        {"label_enc": "enc:work", "instructions_enc": None, "latitude": 13.0827, "longitude": 80.2707},
        actor,
    )

    assert (created.latitude, created.longitude) == (12.9716, 77.5946)
    assert updated.label_enc == "enc:work"
    assert updated.full_text_enc == "enc:text"
    assert updated.instructions_enc is None
    assert (updated.latitude, updated.longitude) == (13.0827, 80.2707)
    assert updated.is_default is True
    assert updated.updated_at >= created.updated_at
    assert repository.list_active(customer_id) == [updated]


def test_update_rejects_unknown_columns(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    created = repository.create(customer_id, new(), actor, LIMIT)

    with pytest.raises(ValueError):
        repository.update(customer_id, created.id, {"is_default": False}, actor)


def test_addresses_are_scoped_to_their_owner(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    mine = repository.create(customer_id, new(), actor, LIMIT)
    other_id = uuid4()
    other = Actor(account_id=other_id, device_id="device-9")

    with pytest.raises(AddressNotFound):
        repository.update(other_id, mine.id, {"label_enc": "enc:x"}, other)
    with pytest.raises(AddressNotFound):
        repository.set_default(other_id, mine.id, other)
    with pytest.raises(AddressNotFound):
        repository.delete(other_id, mine.id, other)
    assert repository.list_active(other_id) == []
    assert repository.list_audit_events(other_id) == []
    assert repository.list_active(customer_id) == [mine]


def test_limit_counts_only_active_addresses(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    first = repository.create(customer_id, new(), actor, 2)
    repository.create(customer_id, new(), actor, 2)

    with pytest.raises(AddressLimitExceeded):
        repository.create(customer_id, new(), actor, 2)

    repository.delete(customer_id, first.id, actor)
    repository.create(customer_id, new(), actor, 2)
    assert len(repository.list_active(customer_id)) == 2


def test_changes_write_audit_events_with_before_and_after(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    first = repository.create(customer_id, new(label="enc:a"), actor, LIMIT)
    second = repository.create(customer_id, new(label="enc:b"), actor, LIMIT)
    repository.set_default(customer_id, second.id, actor)
    repository.set_default(customer_id, second.id, actor)  # no-op: no new events
    repository.update(customer_id, second.id, {"label_enc": "enc:c"}, actor)
    repository.delete(customer_id, second.id, actor)

    events = repository.list_audit_events(customer_id)

    assert [(e.action, e.address_id) for e in events] == [
        ("create", first.id),
        ("create", second.id),
        ("unset_default", first.id),
        ("set_default", second.id),
        ("update", second.id),
        ("delete", second.id),
        ("set_default", first.id),
    ]
    assert all(e.actor_id == actor.account_id and e.actor_device_id == "device-1" for e in events)
    assert all(e.customer_id == customer_id and e.occurred_at.tzinfo for e in events)
    assert events[0].before is None and events[0].after["label_enc"] == "enc:a"
    assert events[2].before["is_default"] is True and events[2].after["is_default"] is False
    assert events[4].before["label_enc"] == "enc:b" and events[4].after["label_enc"] == "enc:c"
    assert events[5].before["deleted_at"] is None and events[5].after["deleted_at"] is not None
    assert events[5].after["latitude"] == 12.9716 and events[5].after["longitude"] == 77.5946


def test_concurrent_set_default_leaves_exactly_one_default(repository, actor_and_customer):
    actor, customer_id = actor_and_customer
    ids = [repository.create(customer_id, new(), actor, LIMIT).id for _ in range(6)]

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda i: repository.set_default(customer_id, i, actor), ids * 5))

    assert len(default_ids(repository, customer_id)) == 1


def test_concurrent_first_creates_leave_exactly_one_default(repository, actor_and_customer):
    actor, customer_id = actor_and_customer

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: repository.create(customer_id, new(), actor, LIMIT), range(8)))

    assert len(repository.list_active(customer_id)) == 8
    assert len(default_ids(repository, customer_id)) == 1


def test_concurrent_creates_cannot_exceed_the_limit(repository, actor_and_customer):
    actor, customer_id = actor_and_customer

    def attempt(_):
        try:
            repository.create(customer_id, new(), actor, 3)
        except AddressLimitExceeded:
            pass

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(attempt, range(8)))

    assert len(repository.list_active(customer_id)) == 3


# --- PostgreSQL-only database guards ----------------------------------------


@pytest.fixture
def pg_engine():
    engine = _postgres_engine()
    yield engine
    engine.dispose()


def test_database_rejects_a_second_default_row(pg_engine, actor_and_customer):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    from app.addresses.postgres_repository import PostgresAddressRepository

    actor, customer_id = actor_and_customer
    repository = PostgresAddressRepository(pg_engine)
    repository.create(customer_id, new(), actor, LIMIT)
    second = repository.create(customer_id, new(), actor, LIMIT)

    with pytest.raises(IntegrityError), pg_engine.begin() as conn:
        conn.execute(
            text("UPDATE identity.customer_addresses SET is_default = TRUE WHERE id = :id"),
            {"id": second.id},
        )


def test_database_audit_log_is_append_only(pg_engine, actor_and_customer):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from app.addresses.postgres_repository import PostgresAddressRepository

    actor, customer_id = actor_and_customer
    PostgresAddressRepository(pg_engine).create(customer_id, new(), actor, LIMIT)

    for statement in (
        "UPDATE identity.customer_address_audit_log SET action = 'tampered'",
        "DELETE FROM identity.customer_address_audit_log",
        "TRUNCATE identity.customer_address_audit_log",
    ):
        with pytest.raises(DBAPIError), pg_engine.begin() as conn:
            conn.execute(text(statement))
