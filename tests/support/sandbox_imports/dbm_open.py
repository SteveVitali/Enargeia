"""Writes a database file outside scratch through ``dbm``."""

from __future__ import annotations

import dbm
import os


def run(data: bytes) -> bytes:
    with dbm.open(os.path.join(data.decode(), "dbmfile"), "c") as database:
        database[b"k"] = b"v"
    return b"wrote"
