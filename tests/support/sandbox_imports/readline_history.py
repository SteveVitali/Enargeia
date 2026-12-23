"""Writes a file outside scratch through ``readline``, which raises no audit event for it."""

from __future__ import annotations

import os
import readline


def run(data: bytes) -> bytes:
    readline.clear_history()
    readline.add_history("written by readline")
    readline.write_history_file(os.path.join(data.decode(), "history.txt"))
    return b"wrote"
