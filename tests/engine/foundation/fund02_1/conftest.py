"""FUND02.1 fixtures: connections to the shared committed ``storage_db`` and fresh targets.

Owner connections act as the NOSUPERUSER NOBYPASSRLS migration role, so FORCE ROW LEVEL SECURITY
binds them. ``admin_conn`` is the superuser and is used ONLY to seed rows for constraint/trigger
semantics that RLS would otherwise hide; it never stands in for a privilege or RLS check.
Everything is rolled back.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

Conn = psycopg.Connection[Any]


@pytest.fixture
def owner_conn(pg_cluster: Any, storage_db: Any) -> Iterator[Conn]:
    conn = pg_cluster.connect(storage_db.name, role=storage_db.migrator)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def admin_conn(pg_cluster: Any, storage_db: Any) -> Iterator[Conn]:
    conn = pg_cluster.connect(storage_db.name)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def target(storage_factory: Any) -> Any:
    """A fresh database with J1 installed and PostGIS created, storage schema NOT installed."""
    return storage_factory("fund021_target", storage=False)


@pytest.fixture
def target_conn(pg_cluster: Any, target: Any) -> Iterator[Conn]:
    """Idle connection to ``target`` as its J1 owner (the installer opens its own transaction)."""
    conn = pg_cluster.connect(target.name, role=target.migrator)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()
