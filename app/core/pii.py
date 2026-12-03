"""Port for application-level encryption of personal data before persistence.

Platform Foundations requires phone numbers, address text and partner
documents to be envelope-encrypted before they reach the database. Capability
modules must not know how keys are generated, wrapped or rotated, so they
depend only on the ``PiiCipher`` protocol defined here. It has two methods:
``encrypt(plaintext)`` returns one opaque text token that carries the
ciphertext together with the wrapped data-encryption key, and
``decrypt(token)`` returns the original plaintext or raises if the token was
altered. The KMS-backed implementation is delivered by task-D1TNsb3SJqs; this
module intentionally ships no default and no pass-through cipher, so plaintext
storage cannot be configured by accident.
"""

from typing import Protocol


class PiiCipher(Protocol):
    """Encrypts and decrypts a single PII value as an opaque text token."""

    def encrypt(self, plaintext: str) -> str: ...

    def decrypt(self, token: str) -> str: ...
