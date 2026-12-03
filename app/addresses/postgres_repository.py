"""PostgreSQL/PostGIS implementation of the address repository.

``PostgresAddressRepository`` implements the ``AddressRepository`` contract on
the tables created by ``migrations/0001_create_customer_addresses.sql``, using
SQLAlchemy 2.x Core. Every write method (``create``, ``update``,
``set_default``, ``delete``) runs in one transaction that first takes a
per-customer advisory lock, so concurrent writers serialise and the single
default invariant holds; a partial unique index backs it at database level.
Audit rows are inserted in the same transaction. The geo point is stored as
``geometry(Point, 4326)``. Module helpers: ``_to_address`` and ``_to_event``
map rows to domain records; private methods ``_lock``, ``_active``, ``_get``,
``_change`` and ``_record`` are the shared building blocks.
"""

import json
from collections.abc import Mapping
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, Row, text

from app.addresses.errors import AddressLimitExceeded, AddressNotFound
from app.addresses.models import Actor, AuditEvent, NewAddress, StoredAddress, snapshot
from app.addresses.repository import validate_changes

_COLUMNS = """
    id, customer_id, label_enc, full_text_enc, instructions_enc,
    ST_Y(location) AS latitude, ST_X(location) AS longitude,
    is_default, created_at, updated_at, deleted_at
"""
_POINT = "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)"

# Fixed SET fragments per updatable column; never built from caller input.
_SET_FRAGMENTS = {
    "label_enc": "label_enc = :label_enc",
    "full_text_enc": "full_text_enc = :full_text_enc",
    "instructions_enc": "instructions_enc = :instructions_enc",
    "latitude": f"location = {_POINT}",
}


def _to_address(row: Row) -> StoredAddress:
    return StoredAddress(
        id=row.id,
        customer_id=row.customer_id,
        label_enc=row.label_enc,
        full_text_enc=row.full_text_enc,
        instructions_enc=row.instructions_enc,
        latitude=row.latitude,
        longitude=row.longitude,
        is_default=row.is_default,
        created_at=row.created_at,
        updated_at=row.updated_at,
        deleted_at=row.deleted_at,
    )


def _to_event(row: Row) -> AuditEvent:
    return AuditEvent(
        id=row.id,
        address_id=row.address_id,
        customer_id=row.customer_id,
        actor_id=row.actor_id,
        actor_device_id=row.actor_device_id,
        action=row.action,
        occurred_at=row.occurred_at,
        before=row.before_state,
        after=row.after_state,
    )


class PostgresAddressRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(
        self, customer_id: UUID, new: NewAddress, actor: Actor, max_addresses: int
    ) -> StoredAddress:
        with self._engine.begin() as conn:
            self._lock(conn, customer_id)
            active = self._active(conn, customer_id)
            if len(active) >= max_addresses:
                raise AddressLimitExceeded(max_addresses)
            make_default = new.make_default or not active
            if make_default:
                self._unset_current_default(conn, active, actor)
            row = conn.execute(
                text(
                    f"""
                    INSERT INTO identity.customer_addresses
                        (id, customer_id, label_enc, full_text_enc, instructions_enc,
                         location, is_default)
                    VALUES
                        (:id, :customer_id, :label_enc, :full_text_enc, :instructions_enc,
                         {_POINT}, :is_default)
                    RETURNING {_COLUMNS}
                    """
                ),
                {
                    "id": uuid4(),
                    "customer_id": customer_id,
                    "label_enc": new.label_enc,
                    "full_text_enc": new.full_text_enc,
                    "instructions_enc": new.instructions_enc,
                    "latitude": new.latitude,
                    "longitude": new.longitude,
                    "is_default": make_default,
                },
            ).one()
            created = _to_address(row)
            self._record(conn, actor, "create", None, created)
            return created

    def list_active(self, customer_id: UUID) -> list[StoredAddress]:
        with self._engine.connect() as conn:
            newest_first = reversed(self._active(conn, customer_id))
            return sorted(newest_first, key=lambda a: not a.is_default)

    def update(
        self, customer_id: UUID, address_id: UUID, changes: Mapping[str, Any], actor: Actor
    ) -> StoredAddress:
        validate_changes(changes)
        assignments = ", ".join(
            _SET_FRAGMENTS[column] for column in sorted(changes) if column in _SET_FRAGMENTS
        )
        with self._engine.begin() as conn:
            self._lock(conn, customer_id)
            current = self._get(conn, customer_id, address_id)
            return self._change(conn, current, actor, "update", assignments, dict(changes))

    def set_default(self, customer_id: UUID, address_id: UUID, actor: Actor) -> StoredAddress:
        with self._engine.begin() as conn:
            self._lock(conn, customer_id)
            current = self._get(conn, customer_id, address_id)
            if current.is_default:
                return current
            self._unset_current_default(conn, self._active(conn, customer_id), actor)
            return self._change(conn, current, actor, "set_default", "is_default = TRUE")

    def delete(self, customer_id: UUID, address_id: UUID, actor: Actor) -> None:
        with self._engine.begin() as conn:
            self._lock(conn, customer_id)
            current = self._get(conn, customer_id, address_id)
            self._change(
                conn, current, actor, "delete", "is_default = FALSE, deleted_at = clock_timestamp()"
            )
            remaining = self._active(conn, customer_id)
            if current.is_default and remaining:
                self._change(conn, remaining[-1], actor, "set_default", "is_default = TRUE")

    def list_audit_events(self, customer_id: UUID) -> list[AuditEvent]:
        with self._engine.connect() as conn:
            rows = conn.execute(
                text(
                    """
                    SELECT id, address_id, customer_id, actor_id, actor_device_id, action,
                           occurred_at, before_state, after_state
                    FROM identity.customer_address_audit_log
                    WHERE customer_id = :customer_id
                    ORDER BY id
                    """
                ),
                {"customer_id": customer_id},
            )
            return [_to_event(row) for row in rows]

    @staticmethod
    def _lock(conn: Connection, customer_id: UUID) -> None:
        """Serialise writers per customer until the transaction ends."""
        conn.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"identity.customer_addresses:{customer_id}"},
        )

    @staticmethod
    def _active(conn: Connection, customer_id: UUID) -> list[StoredAddress]:
        """Active addresses in creation order (oldest first)."""
        rows = conn.execute(
            text(
                f"""
                SELECT {_COLUMNS}
                FROM identity.customer_addresses
                WHERE customer_id = :customer_id AND deleted_at IS NULL
                ORDER BY seq
                """
            ),
            {"customer_id": customer_id},
        )
        return [_to_address(row) for row in rows]

    @staticmethod
    def _get(conn: Connection, customer_id: UUID, address_id: UUID) -> StoredAddress:
        row = conn.execute(
            text(
                f"""
                SELECT {_COLUMNS}
                FROM identity.customer_addresses
                WHERE id = :id AND customer_id = :customer_id AND deleted_at IS NULL
                """
            ),
            {"id": address_id, "customer_id": customer_id},
        ).one_or_none()
        if row is None:
            raise AddressNotFound(str(address_id))
        return _to_address(row)

    def _unset_current_default(
        self, conn: Connection, active: list[StoredAddress], actor: Actor
    ) -> None:
        for address in active:
            if address.is_default:
                self._change(conn, address, actor, "unset_default", "is_default = FALSE")

    def _change(
        self,
        conn: Connection,
        current: StoredAddress,
        actor: Actor,
        action: str,
        assignments: str,
        params: Mapping[str, Any] | None = None,
    ) -> StoredAddress:
        """Run one UPDATE built from fixed fragments and audit the before/after."""
        row = conn.execute(
            text(
                f"""
                UPDATE identity.customer_addresses
                SET {assignments}, updated_at = clock_timestamp()
                WHERE id = :id
                RETURNING {_COLUMNS}
                """
            ),
            {**(params or {}), "id": current.id},
        ).one()
        updated = _to_address(row)
        self._record(conn, actor, action, current, updated)
        return updated

    @staticmethod
    def _record(
        conn: Connection,
        actor: Actor,
        action: str,
        before: StoredAddress | None,
        after: StoredAddress,
    ) -> None:
        conn.execute(
            text(
                """
                INSERT INTO identity.customer_address_audit_log
                    (address_id, customer_id, actor_id, actor_device_id, action,
                     before_state, after_state)
                VALUES
                    (:address_id, :customer_id, :actor_id, :actor_device_id, :action,
                     CAST(:before_state AS JSONB), CAST(:after_state AS JSONB))
                """
            ),
            {
                "address_id": after.id,
                "customer_id": after.customer_id,
                "actor_id": actor.account_id,
                "actor_device_id": actor.device_id,
                "action": action,
                "before_state": json.dumps(snapshot(before)) if before else None,
                "after_state": json.dumps(snapshot(after)),
            },
        )
