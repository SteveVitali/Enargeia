"""Fault-injection access to the named seams of ``engine.database`` (conventions rule 26).

The setup steps read every packaged SQL artifact through ``engine.database.pinned_sql.
packaged_bytes`` and execute every declared statement through ``engine.database.migration.
execute_statements``; both are looked up on their module at call time, so one patch intercepts
every step. ``replace_packaged_sql`` patches the reader for exactly one resource and leaves every
other resource to the real reader.
"""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType

import pytest

from engine.database import pinned_sql


def packaged_sql(package: ModuleType, resource: str) -> bytes:
    """The real packaged bytes of ``resource`` in ``package``."""
    return pinned_sql.packaged_bytes(package.__name__, resource)


def replace_packaged_sql(
    monkeypatch: pytest.MonkeyPatch,
    package: ModuleType,
    resource: str,
    replace: Callable[[bytes], bytes],
) -> None:
    """Serve ``replace(original)`` for ``resource`` of ``package``; every other resource is read
    unchanged."""
    real = pinned_sql.packaged_bytes

    def reader(name: str, wanted: str) -> bytes:
        data = real(name, wanted)
        return replace(data) if (name, wanted) == (package.__name__, resource) else data

    monkeypatch.setattr(pinned_sql, "packaged_bytes", reader)


__all__ = ["packaged_sql", "replace_packaged_sql"]
