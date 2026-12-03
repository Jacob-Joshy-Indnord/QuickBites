"""AES-GCM envelope cipher used by the tests as a stand-in for the platform one.

The production PII cipher (KMS-backed envelope encryption) is delivered by the
platform task task-D1TNsb3SJqs and is not part of this module's code under
test. So that the address tests still exercise real encryption through the
``PiiCipher`` port, this file defines ``EnvelopeCipher``. Its ``encrypt``
method generates a fresh data-encryption key per value, encrypts the plaintext
with AES-256-GCM, wraps the key with an in-process key-encryption key and
returns one opaque base64 token; ``decrypt`` reverses this and raises on any
tampering. ``_b64`` and ``_unb64`` are small encoding helpers. Test-only: the
key-encryption key lives in process memory.
"""

import base64
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text.encode("ascii"))


class EnvelopeCipher:
    """Per-value DEK, wrapped by a KEK; implements ``app.core.pii.PiiCipher``."""

    def __init__(self) -> None:
        self._kek = AESGCM(AESGCM.generate_key(bit_length=256))

    def encrypt(self, plaintext: str) -> str:
        dek = AESGCM.generate_key(bit_length=256)
        data_nonce, key_nonce = os.urandom(12), os.urandom(12)
        envelope = {
            "ct": _b64(AESGCM(dek).encrypt(data_nonce, plaintext.encode("utf-8"), None)),
            "dn": _b64(data_nonce),
            "wk": _b64(self._kek.encrypt(key_nonce, dek, None)),
            "kn": _b64(key_nonce),
        }
        return _b64(json.dumps(envelope).encode("ascii"))

    def decrypt(self, token: str) -> str:
        envelope = json.loads(_unb64(token))
        dek = self._kek.decrypt(_unb64(envelope["kn"]), _unb64(envelope["wk"]), None)
        plaintext = AESGCM(dek).decrypt(_unb64(envelope["dn"]), _unb64(envelope["ct"]), None)
        return plaintext.decode("utf-8")
