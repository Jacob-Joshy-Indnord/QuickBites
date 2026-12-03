"""FastAPI application factory for the QuickBites backend.

``create_app`` builds a fresh FastAPI instance, wires an ``AddressService``
from an address repository and a PII cipher onto ``app.state`` and mounts the
address router. Tests inject ``InMemoryAddressRepository`` and a test cipher.
The factory fails closed: without a ``PiiCipher`` it raises ``RuntimeError``
instead of falling back to plaintext storage, because the KMS-backed cipher is
delivered by task-D1TNsb3SJqs. When no repository is given,
``_default_address_repository`` builds a ``PostgresAddressRepository`` from
the ``DATABASE_URL`` environment variable with a pooled, pre-pinged SQLAlchemy
engine. Using a factory rather than a module-level global keeps tests isolated
and avoids creating an engine at import time.
"""

import os

from fastapi import FastAPI

from app.addresses.repository import AddressRepository
from app.addresses.router import router as addresses_router
from app.addresses.service import DEFAULT_MAX_ADDRESSES_PER_CUSTOMER, AddressService
from app.core.pii import PiiCipher


def _default_address_repository() -> AddressRepository:
    from sqlalchemy import create_engine

    from app.addresses.postgres_repository import PostgresAddressRepository

    engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
    return PostgresAddressRepository(engine)


def create_app(
    address_repository: AddressRepository | None = None,
    pii_cipher: PiiCipher | None = None,
    max_addresses_per_customer: int = DEFAULT_MAX_ADDRESSES_PER_CUSTOMER,
) -> FastAPI:
    if pii_cipher is None:
        raise RuntimeError(
            "No PII cipher configured: address fields must be encrypted before "
            "persistence. Pass the platform envelope cipher (task-D1TNsb3SJqs)."
        )
    app = FastAPI(title="QuickBites API", version="0.1.0")
    app.state.address_service = AddressService(
        address_repository or _default_address_repository(),
        pii_cipher,
        max_addresses_per_customer,
    )
    app.include_router(addresses_router)
    return app
