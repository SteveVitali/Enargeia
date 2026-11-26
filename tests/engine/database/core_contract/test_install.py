"""AC3 offline: incompatible targets are refused before any SQL is sent."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

import pytest
from psycopg.pq import TransactionStatus

from engine.database.catalog_inventory import SchemaObjects
from engine.database.core_contract import (
    InstallationRefusedError,
    PreflightFacts,
    dry_run,
    install,
    preflight_problems,
)

COMPATIBLE = PreflightFacts(
    database="db",
    role="migrator",
    server_version="18.6",
    server_version_num=180006,
    transaction_started_at="(stub)",
    encoding="UTF8",
    superuser=False,
    bypass_rls=False,
    can_create=True,
    default_acl_entries=0,
    existing_objects=SchemaObjects(),
)


def test_a_compatible_empty_target_has_no_problems() -> None:
    assert preflight_problems(COMPATIBLE) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"server_version": "17.9", "server_version_num": 170009}, "not major 18"),
        ({"server_version": "19.0", "server_version_num": 190000}, "not major 18"),
        ({"encoding": "LATIN1"}, "encoding LATIN1 is not UTF8"),
        ({"superuser": True}, "NOSUPERUSER NOBYPASSRLS"),
        ({"bypass_rls": True}, "NOSUPERUSER NOBYPASSRLS"),
        ({"can_create": False}, "lacks CREATE"),
        ({"default_acl_entries": 2}, "default privilege entries"),
        ({"existing_objects": SchemaObjects(schemas=frozenset({"g2_contract"}))}, "not empty"),
        ({"existing_objects": SchemaObjects(tables=frozenset({"public.marker"}))}, "not empty"),
        ({"other_objects": ("relation:public.marker_seq",)}, "not empty"),
        ({"other_objects": ("extension:postgis",)}, "not empty"),
    ],
)
def test_each_incompatibility_is_reported(change: dict[str, Any], message: str) -> None:
    problems = preflight_problems(replace(COMPATIBLE, **change))
    assert len(problems) == 1 and message in problems[0]


@dataclass
class Info:
    transaction_status: TransactionStatus = TransactionStatus.IDLE


@dataclass
class StubConnection:
    autocommit: bool = False
    info: Info = field(default_factory=Info)

    def execute(self, *args: Any) -> Any:
        raise AssertionError("no SQL may be sent")

    def cursor(self) -> Any:
        raise AssertionError("no SQL may be sent")


@pytest.mark.parametrize("entrypoint", [install, dry_run])
def test_autocommit_is_refused(entrypoint: Any) -> None:
    with pytest.raises(InstallationRefusedError, match="autocommit"):
        entrypoint(StubConnection(autocommit=True))


@pytest.mark.parametrize(
    "status", [TransactionStatus.INTRANS, TransactionStatus.INERROR, TransactionStatus.UNKNOWN]
)
def test_a_connection_already_in_a_transaction_is_refused(status: TransactionStatus) -> None:
    """The installation must be its own transaction, never part of a caller's."""
    with pytest.raises(InstallationRefusedError, match="must be idle"):
        install(StubConnection(info=Info(transaction_status=status)))
