"""Durable identity record fixtures (fixtures only; builders in
``tests/support/identity_store.py``).

These tests choose their own stores, connections and databases, so the parent's per-backend run
is replaced by one run (``identity_backend`` is overridden).
"""

from __future__ import annotations

import pytest

from tests.support.identity_store import IdentityStoreDb, build_identity_store_database
from tests.support.postgres import PgCluster, RowSecurityFactory


@pytest.fixture
def identity_backend() -> str:
    """One run: the tests below build their durable authorities themselves."""
    return "explicit"


@pytest.fixture
def committed_identity_db(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> IdentityStoreDb:
    """A fresh identity store database of this test's own (it may commit)."""
    return build_identity_store_database(pg_cluster, row_security_factory)
