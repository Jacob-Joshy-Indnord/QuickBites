"""Reusable helpers for the QuickBites backend test suite.

This file marks ``tests.support`` as a package. It holds code that tests need
but that is not itself a test or a fixture. Today that is ``envelope.py``,
which provides ``EnvelopeCipher`` — a real AES-256-GCM envelope cipher that
implements the application's ``PiiCipher`` port — so tests can prove that
address fields reach the repository as ciphertext and still decrypt on an
authorised read. Nothing in this package is imported by production code under
``app/``; the production cipher is delivered by the platform PII encryption
task. This module defines no functions or classes of its own and has no
import-time side effects.
"""
