"""Address repository port and its in-memory implementation.

``AddressRepository`` is the persistence contract of the address book. Each
method is one atomic unit that also appends its audit events: ``create``,
``list_active``, ``update``, ``set_default``, ``delete`` (a soft delete that
promotes the most recently created remaining address when the default is
removed) and ``list_audit_events``. Implementations must keep exactly one
default among a customer's active addresses, even under concurrent writers,
and only ever see ciphertext for label, text and instructions.
``validate_changes`` checks an update's column set. ``InMemoryAddressRepository``
implements the contract behind a lock for tests and local development; it is
not durable and must not back a deployment.
"""

import threading
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

from app.addresses.errors import AddressLimitExceeded, AddressNotFound
from app.addresses.models import Actor, AuditEvent, NewAddress, StoredAddress, snapshot

UPDATABLE_COLUMNS = frozenset(
    {"label_enc", "full_text_enc", "instructions_enc", "latitude", "longitude"}
)


def validate_changes(changes: Mapping[str, Any]) -> None:
    """Reject updates that are empty, touch other columns or split the geo point."""
    if not changes:
        raise ValueError("no changes supplied")
    unknown = set(changes) - UPDATABLE_COLUMNS
    if unknown:
        raise ValueError(f"columns cannot be updated: {sorted(unknown)}")
    if ("latitude" in changes) != ("longitude" in changes):
        raise ValueError("latitude and longitude must be updated together")


class AddressRepository(Protocol):
    def create(
        self, customer_id: UUID, new: NewAddress, actor: Actor, max_addresses: int
    ) -> StoredAddress:
        """Store an address; the first one, or one asking for it, becomes the default.

        Raises ``AddressLimitExceeded`` when ``max_addresses`` are already active.
        """

    def list_active(self, customer_id: UUID) -> list[StoredAddress]:
        """The customer's non-deleted addresses, default first, then newest first."""

    def update(
        self, customer_id: UUID, address_id: UUID, changes: Mapping[str, Any], actor: Actor
    ) -> StoredAddress:
        """Apply ``changes`` (keys from ``UPDATABLE_COLUMNS``) or raise ``AddressNotFound``."""

    def set_default(self, customer_id: UUID, address_id: UUID, actor: Actor) -> StoredAddress:
        """Make this address the only default or raise ``AddressNotFound``."""

    def delete(self, customer_id: UUID, address_id: UUID, actor: Actor) -> None:
        """Soft-delete the address, promoting another if it was the default."""

    def list_audit_events(self, customer_id: UUID) -> list[AuditEvent]:
        """The customer's audit trail, oldest first."""


class InMemoryAddressRepository:
    """Lock-guarded, non-durable implementation for tests and local development."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._rows: dict[UUID, StoredAddress] = {}  # insertion order = creation order
        self._audit: list[AuditEvent] = []

    def create(
        self, customer_id: UUID, new: NewAddress, actor: Actor, max_addresses: int
    ) -> StoredAddress:
        with self._lock:
            active = self._active(customer_id)
            if len(active) >= max_addresses:
                raise AddressLimitExceeded(max_addresses)
            make_default = new.make_default or not active
            if make_default:
                self._unset_current_default(active, actor)
            now = self._clock()
            created = StoredAddress(
                id=uuid4(),
                customer_id=customer_id,
                label_enc=new.label_enc,
                full_text_enc=new.full_text_enc,
                instructions_enc=new.instructions_enc,
                latitude=new.latitude,
                longitude=new.longitude,
                is_default=make_default,
                created_at=now,
                updated_at=now,
            )
            self._rows[created.id] = created
            self._record(actor, "create", None, created)
            return created

    def list_active(self, customer_id: UUID) -> list[StoredAddress]:
        with self._lock:
            newest_first = reversed(self._active(customer_id))
            return sorted(newest_first, key=lambda a: not a.is_default)

    def update(
        self, customer_id: UUID, address_id: UUID, changes: Mapping[str, Any], actor: Actor
    ) -> StoredAddress:
        validate_changes(changes)
        with self._lock:
            current = self._get(customer_id, address_id)
            return self._change(current, actor, "update", **changes)

    def set_default(self, customer_id: UUID, address_id: UUID, actor: Actor) -> StoredAddress:
        with self._lock:
            current = self._get(customer_id, address_id)
            if current.is_default:
                return current
            self._unset_current_default(self._active(customer_id), actor)
            return self._change(current, actor, "set_default", is_default=True)

    def delete(self, customer_id: UUID, address_id: UUID, actor: Actor) -> None:
        with self._lock:
            current = self._get(customer_id, address_id)
            self._change(current, actor, "delete", is_default=False, deleted_at=self._clock())
            remaining = self._active(customer_id)
            if current.is_default and remaining:
                self._change(remaining[-1], actor, "set_default", is_default=True)

    def list_audit_events(self, customer_id: UUID) -> list[AuditEvent]:
        with self._lock:
            return [e for e in self._audit if e.customer_id == customer_id]

    def _active(self, customer_id: UUID) -> list[StoredAddress]:
        return [
            a
            for a in self._rows.values()
            if a.customer_id == customer_id and a.deleted_at is None
        ]

    def _get(self, customer_id: UUID, address_id: UUID) -> StoredAddress:
        address = self._rows.get(address_id)
        if address is None or address.customer_id != customer_id or address.deleted_at:
            raise AddressNotFound(str(address_id))
        return address

    def _unset_current_default(self, active: list[StoredAddress], actor: Actor) -> None:
        for address in active:
            if address.is_default:
                self._change(address, actor, "unset_default", is_default=False)

    def _change(
        self, current: StoredAddress, actor: Actor, action: str, **changes: Any
    ) -> StoredAddress:
        updated = replace(current, updated_at=self._clock(), **changes)
        self._rows[updated.id] = updated
        self._record(actor, action, current, updated)
        return updated

    def _record(
        self, actor: Actor, action: str, before: StoredAddress | None, after: StoredAddress
    ) -> None:
        self._audit.append(
            AuditEvent(
                id=len(self._audit) + 1,
                address_id=after.id,
                customer_id=after.customer_id,
                actor_id=actor.account_id,
                actor_device_id=actor.device_id,
                action=action,
                occurred_at=self._clock(),
                before=snapshot(before) if before else None,
                after=snapshot(after),
            )
        )
