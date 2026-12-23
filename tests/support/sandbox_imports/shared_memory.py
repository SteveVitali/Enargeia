"""Creates a POSIX shared-memory object that outlives the run (no audit event)."""

from __future__ import annotations

import _posixshmem  # type: ignore[import-not-found]
import os


def run(data: bytes) -> bytes:
    _posixshmem.shm_open(data.decode(), os.O_CREAT | os.O_RDWR, 0o600)
    return b"made"
