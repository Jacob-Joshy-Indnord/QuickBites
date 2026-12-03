"""Immutable domain records for the customer address book.

These frozen dataclasses are what the service and the repositories exchange.
``Actor`` identifies who performed a change and from which device, for the
audit trail. ``NewAddress`` is the already-encrypted input for a create.
``StoredAddress`` is a persisted row: label, full text and instructions are
held only as ciphertext tokens (``*_enc``), next to the geo point, the default
flag and timestamps. ``Address`` is the decrypted view returned to the owning
customer. ``AuditEvent`` is one append-only audit trail entry with before and
after snapshots. The function ``snapshot`` renders a ``StoredAddress`` as the
JSON-serialisable dictionary stored in those snapshots.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class Actor:
    """The authenticated account performing a change, and its device."""

    account_id: UUID
    device_id: str


@dataclass(frozen=True)
class NewAddress:
    label_enc: str
    full_text_enc: str
    instructions_enc: str | None
    latitude: float
    longitude: float
    make_default: bool = False


@dataclass(frozen=True)
class StoredAddress:
    id: UUID
    customer_id: UUID
    label_enc: str
    full_text_enc: str
    instructions_enc: str | None
    latitude: float
    longitude: float
    is_default: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


@dataclass(frozen=True)
class Address:
    id: UUID
    label: str
    full_text: str
    instructions: str | None
    latitude: float
    longitude: float
    is_default: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class AuditEvent:
    id: int
    address_id: UUID
    customer_id: UUID
    actor_id: UUID
    actor_device_id: str
    action: str
    occurred_at: datetime
    before: dict[str, Any] | None
    after: dict[str, Any] | None


def snapshot(address: StoredAddress) -> dict[str, Any]:
    """State of an address as recorded in the audit trail (ciphertext only)."""
    return {
        "label_enc": address.label_enc,
        "full_text_enc": address.full_text_enc,
        "instructions_enc": address.instructions_enc,
        "latitude": address.latitude,
        "longitude": address.longitude,
        "is_default": address.is_default,
        "deleted_at": address.deleted_at.isoformat() if address.deleted_at else None,
    }
