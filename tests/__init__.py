"""Test package for the QuickBites backend.

This file only marks ``tests`` as a Python package so that test modules can
import shared helpers with absolute imports such as
``from tests.support.envelope import EnvelopeCipher``. The suite currently
covers the customer address book: ``test_addresses_api.py`` drives the HTTP
endpoints through FastAPI's TestClient, and
``test_address_repository_contract.py`` runs one behavioural contract against
every ``AddressRepository`` implementation (in-memory always, PostgreSQL/PostGIS
when ``TEST_DATABASE_URL`` is set). Shared fixtures live in ``conftest.py`` and
reusable helpers in ``tests/support``. This module defines no functions,
classes or fixtures of its own and has no import-time side effects.
"""
