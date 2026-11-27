"""Codec test support: the SHA-256 pins of the accepted C201/C202 design sources and the pinned
read the codec fixtures take them through (conventions rule 23: the conftest declares fixtures
only). A changed source fails the read; the pins are never edited to pass a test.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

C201_CONTRACTS_SHA256 = "c5579c0f53999666e7b9c273d8069a3a77f95d54ce975646817a22e93c1cca57"
C202_CONTRACTS_SHA256 = "b6b6855f8fa77ab0a749b6a83e480680a294fe337c96be763352dbbc6aa89786"


def pinned_bytes(path: Path, sha256: str) -> bytes:
    """The bytes of ``path``, asserted to hash to ``sha256``."""
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path} changed"
    return data
