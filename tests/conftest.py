"""Root fixtures and hooks: the isolated PostgreSQL 18 test server, its layered databases, the one
test Django configuration, the ``pg`` marker rule and the guard that no test commits to the shared
``storage_db``.

The harness itself (server start and cleanup, ``PgCluster``, the database builders and handle
types) lives in ``tests.support.postgres``; the Django settings in ``tests.support.django``. This
file only declares fixtures and hooks. Without Docker or ``ENARGEIA_TEST_PG_DSN`` every ``pg``
test fails loudly; it never skips. Run the offline subset with ``uv run pytest -m "not pg"``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support import django as test_django
from tests.support import postgres
from tests.support.postgres import (
    CommittedStateGuard,
    CoreContractDb,
    PgCluster,
    RowSecurityDb,
    RowSecurityFactory,
    StorageDb,
    StorageFactory,
    build_core_contract_database,
    build_row_security_database,
    build_storage_database,
)


def pytest_configure(config: pytest.Config) -> None:
    """Configure Django once for the whole process, before any test module is collected."""
    test_django.configure()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Fail collection when a test reaches the PostgreSQL server without the ``pg`` marker, so
    ``-m "not pg"`` (``make test-offline``) never silently runs a database test."""
    unmarked = postgres.unmarked_server_tests(items)
    if unmarked:
        raise pytest.UsageError(
            "tests use the PostgreSQL server without the pg marker "
            "(add `pytestmark = pytest.mark.pg`):\n  " + "\n  ".join(unmarked)
        )


@pytest.fixture(autouse=True)
def _pg_marker_at_run_time(request: pytest.FixtureRequest) -> Iterator[None]:
    """Fail a test that reached the server through ``request.getfixturevalue`` without ``pg``
    (the collection hook sees only the static fixture closure)."""
    yield
    unmarked = postgres.unmarked_server_use(request)
    if unmarked:
        pytest.fail(f"{unmarked} used the PostgreSQL server without the pg marker", pytrace=False)


@pytest.fixture(scope="session")
def pg_dsn() -> Iterator[str]:
    """Superuser DSN of the session's isolated PostgreSQL 18 server."""
    yield from postgres.session_server()


@pytest.fixture(scope="session")
def pg_cluster(pg_dsn: str) -> Iterator[PgCluster]:
    yield from postgres.open_cluster(pg_dsn)


@pytest.fixture(scope="session")
def core_contract_db(pg_cluster: PgCluster) -> CoreContractDb:
    """Setup step 1: the committed J1 core-contract installation."""
    return build_core_contract_database(pg_cluster)


@pytest.fixture(scope="session")
def storage_db(pg_cluster: PgCluster) -> StorageDb:
    return build_storage_database(pg_cluster, "storage_installed")


@pytest.fixture(scope="session")
def storage_db_guard(pg_cluster: PgCluster, storage_db: StorageDb) -> CommittedStateGuard:
    """The committed state of the shared ``storage_db`` as built, before any test used it."""
    return CommittedStateGuard.capture(pg_cluster, storage_db.name)


@pytest.fixture(autouse=True)
def _storage_db_never_committed(request: pytest.FixtureRequest) -> Iterator[None]:
    """Fail a test that uses the shared ``storage_db`` and leaves a commit in it: tests that need
    committed state use a fresh database (``storage_factory``) or roll back (``role_conn``). Only
    that test fails: the guard then takes the current state as its baseline (ADR-083)."""
    if "storage_db" not in request.fixturenames:
        yield
        return
    guard: CommittedStateGuard = request.getfixturevalue("storage_db_guard")
    yield
    if guard.changed_since_last_check():  # re-baselines: later tests are judged on their own
        pytest.fail(
            f"{request.node.nodeid} committed to the shared storage_db; use storage_factory for "
            "committed state, or roll back",
            pytrace=False,
        )


@pytest.fixture(scope="session")
def storage_factory(pg_cluster: PgCluster) -> StorageFactory:
    """``factory(prefix, storage=True) -> StorageDb``: a fresh database of its own."""

    def factory(prefix: str = "storage", *, storage: bool = True) -> StorageDb:
        return build_storage_database(pg_cluster, prefix, storage=storage)

    return factory


@pytest.fixture(scope="session")
def row_security_db(pg_cluster: PgCluster) -> RowSecurityDb:
    """Setup steps 1-5: core contract, PostGIS, storage, isolation and row security."""
    return build_row_security_database(pg_cluster, "row_security")


@pytest.fixture(scope="session")
def row_security_factory(pg_cluster: PgCluster) -> RowSecurityFactory:
    """``factory(prefix, with_policies=True) -> RowSecurityDb``: a fresh database of its own."""

    def factory(prefix: str = "row_security", *, with_policies: bool = True) -> RowSecurityDb:
        return build_row_security_database(pg_cluster, prefix, with_policies=with_policies)

    return factory
