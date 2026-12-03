"""Shared pytest fixtures for the QuickBites backend test suite.

This module builds an isolated FastAPI application per test, backed by the
in-memory address repository and a real AES-GCM envelope cipher, so the address
API can be exercised without PostgreSQL or the platform KMS. It defines the
constants ``CUSTOMER_A`` and ``CUSTOMER_B``, the helper ``customer`` (builds a
customer ``Principal``) and the fixtures ``cipher``, ``address_repository``,
``app`` (whose ``get_current_principal`` dependency is overridden by a mutable
holder, failing closed when it holds ``None``), ``as_principal`` (switches the
caller, or signs out with ``None``) and ``client`` (a TestClient signed in as
customer A by default).
"""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.addresses.repository import InMemoryAddressRepository
from app.core.auth import AccountType, Principal, get_current_principal
from app.main import create_app
from tests.support.envelope import EnvelopeCipher

CUSTOMER_A = UUID("11111111-1111-4111-8111-111111111111")
CUSTOMER_B = UUID("22222222-2222-4222-8222-222222222222")


def customer(account_id: UUID, device_id: str = "device-1") -> Principal:
    return Principal(
        account_id=account_id, account_type=AccountType.CUSTOMER, device_id=device_id
    )


@pytest.fixture
def cipher() -> EnvelopeCipher:
    return EnvelopeCipher()


@pytest.fixture
def address_repository() -> InMemoryAddressRepository:
    return InMemoryAddressRepository()


@pytest.fixture
def _principal_holder() -> dict:
    return {"principal": customer(CUSTOMER_A)}


@pytest.fixture
def app(address_repository, cipher, _principal_holder):
    application = create_app(address_repository=address_repository, pii_cipher=cipher)

    def _current_principal() -> Principal:
        principal = _principal_holder["principal"]
        if principal is None:
            return get_current_principal()  # fail closed exactly like production
        return principal

    application.dependency_overrides[get_current_principal] = _current_principal
    return application


@pytest.fixture
def as_principal(_principal_holder):
    def _switch(principal: Principal | None) -> None:
        _principal_holder["principal"] = principal

    return _switch


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)
