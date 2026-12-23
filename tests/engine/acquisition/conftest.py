"""Acquisition library fixtures: the network-free harness and one qualified-stream world. Fixtures
only; the builders are ``tests/support/acquisition.py``."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from tests.support.acquisition import AcquisitionWorld, acquisition_world
from tests.support.admission import TENANT
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import build_world
from tests.support.network_guard import forbid_network
from tests.support.postgres import CoreContractDb, PgCluster, build_core_contract_database



@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every acquisition test runs with real DNS and non-UNIX connects failing the test."""
    forbid_network(monkeypatch)


@pytest.fixture
def acquisition() -> AcquisitionWorld:
    """A stream qualified for ``bulk`` over one offset-paged admitted route."""
    return acquisition_world(datetime(2030, 1, 1, 12, tzinfo=UTC))


@pytest.fixture(scope="module")
def acquisition_db(pg_cluster: PgCluster) -> CoreContractDb:
    """A committed core-contract database for the kernel bridge tests of this module."""
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    return database


@pytest.fixture
def acquisition_jobs(pg_cluster: PgCluster, acquisition_db: CoreContractDb):
    """One job world of the fixtures' tenant over a fresh available control scope."""
    return build_world(pg_cluster, acquisition_db, tenant_id=TENANT, wake=False)
