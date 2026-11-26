"""AC1/AC2 offline: every incompatible target is refused with its reason, before any SQL."""

from __future__ import annotations

import dataclasses
from typing import Any
from unittest import mock

import pytest
from psycopg.pq import TransactionStatus

from engine.database.storage import (
    StorageInstallationRefusedError,
    StoragePreflightFacts,
    dry_run,
    install,
    preflight_problems,
)

COMPATIBLE = StoragePreflightFacts(
    database="db",
    role="migrator",
    server_version="18.6",
    server_version_num=180006,
    transaction_started_at="now",
    superuser=False,
    bypass_rls=False,
    owns_j1=True,
    owner_members=0,
    default_acl_entries=0,
    j1_problems=(),
    j1_definition_sha256="j1",
    postgis_version="3.6.4",
    postgis_schema="public",
    postgis_usable=True,
)


def test_a_compatible_target_has_no_problems() -> None:
    assert preflight_problems(COMPATIBLE) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"server_version": "17.5", "server_version_num": 170005}, "is not major 18"),
        ({"superuser": True}, "must be NOSUPERUSER NOBYPASSRLS"),
        ({"bypass_rls": True}, "must be NOSUPERUSER NOBYPASSRLS"),
        ({"owns_j1": False}, "does not own the J1 installation"),
        ({"owner_members": 1}, "members of the owner role"),
        ({"j1_problems": ("J1 schemas are not installed",)}, "J1 installation (core contract)"),
        ({"default_acl_entries": 1}, "default privilege entries"),
        ({"postgis_version": None, "postgis_schema": None}, "PostGIS is a prerequisite"),
        ({"postgis_schema": "gis"}, "PostGIS is in schema gis"),
        ({"postgis_version": "3.5.2"}, "is not the supported 3.6"),
        ({"postgis_version": "3.60.0"}, "is not the supported 3.6"),
        ({"postgis_usable": False}, "cannot use the PostGIS geometry type"),
        ({"other_extensions": ("pg_trgm",)}, "unsupported extensions present"),
        ({"foreign_objects": ("schema:platform_contract",)}, "outside J1 that no extension"),
    ],
)
def test_each_incompatibility_is_reported(change: dict[str, Any], message: str) -> None:
    problems = preflight_problems(dataclasses.replace(COMPATIBLE, **change))
    assert len(problems) == 1 and message in problems[0], problems


@pytest.mark.parametrize("entrypoint", [install, dry_run])
def test_autocommit_is_refused(entrypoint: Any) -> None:
    conn = mock.Mock(autocommit=True)
    with pytest.raises(StorageInstallationRefusedError, match="autocommit"):
        entrypoint(conn)
    conn.execute.assert_not_called()


@pytest.mark.parametrize("status", [TransactionStatus.INTRANS, TransactionStatus.INERROR])
def test_a_connection_already_in_a_transaction_is_refused(status: TransactionStatus) -> None:
    conn = mock.Mock(autocommit=False)
    conn.info.transaction_status = status
    with pytest.raises(StorageInstallationRefusedError, match="must be idle"):
        install(conn)
    conn.execute.assert_not_called()
