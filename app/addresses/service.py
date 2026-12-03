"""Use cases of the customer address book.

``AddressService`` sits between the router and the repository. It is the only
place where address text exists in plaintext on the server: ``create`` and
``update`` encrypt label, full text and instructions through the ``PiiCipher``
port before calling the repository, and ``list``, ``set_default`` and the
return values decrypt them for the owning customer via ``_decrypt``.
``delete`` removes an address. The customer is always the acting principal, so
callers cannot name another customer's address book. The single default
invariant and the audit trail are enforced atomically by the repository. The
service also carries the configurable cap on active addresses per customer
(``max_addresses_per_customer``).
"""

from typing import Any
from uuid import UUID

from app.addresses.models import Actor, Address, NewAddress, StoredAddress
from app.addresses.repository import AddressRepository
from app.addresses.schemas import AddressCreate, AddressUpdate
from app.core.pii import PiiCipher

DEFAULT_MAX_ADDRESSES_PER_CUSTOMER = 50


class AddressService:
    def __init__(
        self,
        repository: AddressRepository,
        cipher: PiiCipher,
        max_addresses_per_customer: int = DEFAULT_MAX_ADDRESSES_PER_CUSTOMER,
    ) -> None:
        if max_addresses_per_customer < 1:
            raise ValueError("max_addresses_per_customer must be at least 1")
        self._repository = repository
        self._cipher = cipher
        self._max_addresses = max_addresses_per_customer

    def create(self, actor: Actor, body: AddressCreate) -> Address:
        new = NewAddress(
            label_enc=self._cipher.encrypt(body.label),
            full_text_enc=self._cipher.encrypt(body.full_text),
            instructions_enc=self._encrypt_optional(body.instructions),
            latitude=body.location.latitude,
            longitude=body.location.longitude,
            make_default=body.is_default,
        )
        stored = self._repository.create(actor.account_id, new, actor, self._max_addresses)
        return self._decrypt(stored)

    def list(self, actor: Actor) -> list[Address]:
        return [self._decrypt(a) for a in self._repository.list_active(actor.account_id)]

    def update(self, actor: Actor, address_id: UUID, body: AddressUpdate) -> Address:
        changes: dict[str, Any] = {}
        supplied = body.model_fields_set
        if "label" in supplied:
            changes["label_enc"] = self._cipher.encrypt(body.label)
        if "full_text" in supplied:
            changes["full_text_enc"] = self._cipher.encrypt(body.full_text)
        if "instructions" in supplied:
            changes["instructions_enc"] = self._encrypt_optional(body.instructions)
        if "location" in supplied:
            changes["latitude"] = body.location.latitude
            changes["longitude"] = body.location.longitude
        stored = self._repository.update(actor.account_id, address_id, changes, actor)
        return self._decrypt(stored)

    def set_default(self, actor: Actor, address_id: UUID) -> Address:
        return self._decrypt(self._repository.set_default(actor.account_id, address_id, actor))

    def delete(self, actor: Actor, address_id: UUID) -> None:
        self._repository.delete(actor.account_id, address_id, actor)

    def _encrypt_optional(self, value: str | None) -> str | None:
        return None if value is None else self._cipher.encrypt(value)

    def _decrypt(self, stored: StoredAddress) -> Address:
        return Address(
            id=stored.id,
            label=self._cipher.decrypt(stored.label_enc),
            full_text=self._cipher.decrypt(stored.full_text_enc),
            instructions=(
                None
                if stored.instructions_enc is None
                else self._cipher.decrypt(stored.instructions_enc)
            ),
            latitude=stored.latitude,
            longitude=stored.longitude,
            is_default=stored.is_default,
            created_at=stored.created_at,
            updated_at=stored.updated_at,
        )
