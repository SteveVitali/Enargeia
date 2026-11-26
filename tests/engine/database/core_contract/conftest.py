"""Core-contract fixtures, for the base fragment alone and for the integrated installation.

Integrated installation: the committed shared ``core_contract_db`` (``core_contract_conn``),
fresh empty databases for installer tests (``empty_db``, ``empty_db_conn``) and row building
that satisfies the integrated guards (``core_rows``, ``refused_in_savepoint``).

Base fragment (J1 lines 1-1213 only, applied by the test-only ``apply_base_fragment``): a
session database holding only the denied base (``base_db``, ``base_conn``) and base row building
(``base_rows``, ``base_refused_in_savepoint``).

Every role is NOSUPERUSER NOBYPASSRLS, so FORCE ROW LEVEL SECURITY binds it. Connections come
from ``PgCluster.role_conn``: they act as their role from connection start and are rolled back.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

import pytest

from tests.support.database.base_fragment import BaseDb, apply_base_fragment
from tests.support.database.contract_rows import CoreContractRows
from tests.support.postgres import Connection, CoreContractDb, EmptyDb, PgCluster

RefusedInSavepoint = Callable[..., AbstractContextManager[None]]


def _refused_in_savepoint(conn: Connection) -> RefusedInSavepoint:
    @contextmanager
    def check(error: type[Exception], match: str | None = None) -> Iterator[None]:
        with pytest.raises(error, match=match), conn.transaction():
            yield

    return check


@pytest.fixture
def core_contract_conn(
    pg_cluster: PgCluster, core_contract_db: CoreContractDb
) -> Iterator[Connection]:
    """Connection to the integrated installation as its owner; everything is rolled back."""
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as conn:
        yield conn


@pytest.fixture
def empty_db(pg_cluster: PgCluster) -> EmptyDb:
    """A fresh empty database owned by a new NOSUPERUSER NOBYPASSRLS role."""
    owner = pg_cluster.role("core_owner")
    return EmptyDb(name=pg_cluster.database("core_empty", owner=owner), owner=owner)


@pytest.fixture
def empty_db_conn(pg_cluster: PgCluster, empty_db: EmptyDb) -> Iterator[Connection]:
    """Idle connection to ``empty_db`` as its owner (an installer opens its own transaction)."""
    with pg_cluster.role_conn(empty_db.name, empty_db.owner) as conn:
        yield conn


@pytest.fixture
def core_rows(core_contract_conn: Connection) -> CoreContractRows:
    """Integrated-installation rows on ``core_contract_conn`` (tenant t1, scope s1)."""
    return CoreContractRows(core_contract_conn, integrated=True)


@pytest.fixture
def refused_in_savepoint(core_contract_conn: Connection) -> RefusedInSavepoint:
    """``with refused_in_savepoint(ErrorType, "message"):`` runs the block in a savepoint of
    ``core_contract_conn`` that must fail with that error."""
    return _refused_in_savepoint(core_contract_conn)


# --- the base fragment alone ---------------------------------------------------------------


@pytest.fixture(scope="session")
def base_db(pg_cluster: PgCluster) -> BaseDb:
    migrator = pg_cluster.role("base_migrator")
    probe = pg_cluster.role("base_probe")
    name = pg_cluster.database("core_base", owner=migrator)
    with pg_cluster.connect(name, role=migrator) as conn:
        apply_base_fragment(conn)
        conn.commit()
    return BaseDb(name=name, migrator=migrator, probe=probe)


@pytest.fixture
def base_conn(pg_cluster: PgCluster, base_db: BaseDb) -> Iterator[Connection]:
    """Connection to the base database as ``migrator``; everything is rolled back."""
    with pg_cluster.role_conn(base_db.name, base_db.migrator) as conn:
        yield conn


@pytest.fixture
def base_rows(base_conn: Connection) -> CoreContractRows:
    """Base-fragment rows on ``base_conn`` (tenant t1, scope s1)."""
    return CoreContractRows(base_conn, integrated=False)


@pytest.fixture
def base_refused_in_savepoint(base_conn: Connection) -> RefusedInSavepoint:
    """``with base_refused_in_savepoint(ErrorType, "message"):`` runs the block in a savepoint of
    ``base_conn`` that must fail with that error."""
    return _refused_in_savepoint(base_conn)
