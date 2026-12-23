"""Imports the user and group databases at module level, as ``shutil`` does, and lists them."""

from __future__ import annotations

try:
    import grp
    import pwd
except ImportError as error:  # reached in the sandbox: the modules are unavailable there
    UNAVAILABLE: str | None = type(error).__name__
else:
    UNAVAILABLE = None


def run(_data: bytes) -> bytes:
    if UNAVAILABLE is not None:
        return f"unavailable: {UNAVAILABLE}".encode()
    return f"{len(pwd.getpwall())} users, {len(grp.getgrall())} groups".encode()
