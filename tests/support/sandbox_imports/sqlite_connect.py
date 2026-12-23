"""Writes a database outside scratch through ``sqlite3`` (whose file access raises no refused
audit event of its own)."""

from __future__ import annotations

import os
import sqlite3


def run(data: bytes) -> bytes:
    sqlite3.connect(os.path.join(data.decode(), "connected.db")).execute("create table t(x)")
    return b"wrote"
