"""Opaque secrets and keyed verifier digests (G3 section 4, browser-security section 3).

Secrets are 32 cryptographically random bytes as unpadded base64url (43 characters; at least
256 bits, inside the existing 32-512-character ``token`` field). Only a keyed HMAC-SHA-256
digest is stored, under a separately held ``DigestKey`` and a purpose label, so a verifier for
one purpose never matches another. Comparison is constant time. No custom cryptography.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from typing import Final

SECRET_BYTES: Final = 32
SECRET_LENGTH: Final = 43
_ALPHABET: Final = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def new_secret() -> str:
    """A fresh 256-bit opaque secret: unpadded base64url, 43 characters."""
    return base64.urlsafe_b64encode(secrets.token_bytes(SECRET_BYTES)).rstrip(b"=").decode()


def well_formed_secret(value: object) -> bool:
    """Shape check before any lookup: exactly 43 base64url characters (no padding/whitespace)."""
    return isinstance(value, str) and len(value) == SECRET_LENGTH and set(value) <= _ALPHABET


def new_identifier(prefix: str) -> str:
    """An opaque server-assigned identifier (not a secret, not derived from user data)."""
    return f"{prefix}_{secrets.token_hex(16)}"


class DigestKey:
    """A protected digest key held apart from the verifier store; never printed or compared."""

    __slots__ = ("_key",)

    def __init__(self, key: bytes) -> None:
        if not isinstance(key, bytes) or len(key) < SECRET_BYTES:
            raise ValueError("digest key must be at least 32 bytes")
        self._key = key

    @classmethod
    def generate(cls) -> DigestKey:
        return cls(secrets.token_bytes(SECRET_BYTES))

    def digest(self, purpose: str, value: str) -> str:
        """HMAC-SHA-256 over ``purpose`` NUL ``value``; hex."""
        message = purpose.encode() + b"\x00" + value.encode()
        return hmac.new(self._key, message, hashlib.sha256).hexdigest()

    def __repr__(self) -> str:
        return "DigestKey(<redacted>)"

    def __reduce__(self) -> str:
        raise TypeError("DigestKey cannot be serialized")


def digests_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


__all__ = [
    "SECRET_BYTES",
    "SECRET_LENGTH",
    "DigestKey",
    "digests_equal",
    "new_identifier",
    "new_secret",
    "well_formed_secret",
]
