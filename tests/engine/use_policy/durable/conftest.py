"""Durable policy-record fixtures (fixtures only; builders in ``tests/support/policy_store.py``).

These tests choose their own databases and registries, so the parent's per-backend run is
replaced by one run (``policy_backend`` is overridden).
"""

from __future__ import annotations

import pytest

from tests.support.policy_store import PolicyStoreDb, build_policy_store_database
from tests.support.postgres import PgCluster, RowSecurityFactory


@pytest.fixture
def policy_backend() -> str:
    """One run: the tests below build their durable registries themselves."""
    return "explicit"


@pytest.fixture
def committed_policy_db(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> PolicyStoreDb:
    """A fresh row-security database of this test's own (it may commit)."""
    return build_policy_store_database(pg_cluster, row_security_factory)


@pytest.fixture(scope="session")
def shared_policy_db(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> PolicyStoreDb:
    """One row-security database for the tests that roll back."""
    return build_policy_store_database(pg_cluster, row_security_factory)
