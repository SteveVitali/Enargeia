"""Test-only applier that executes the verified core-contract base fragment (J1 lines 1-1213).

This is not an installation and not a migration runner: it creates no role, grant,
marker or completeness record and never commits. The caller owns the transaction and
decides to roll back (tests) or commit (a throwaway fixture database). The complete
integrated installation, its rollback and its evidence belong to
``engine.database.core_contract``; production code never applies the base alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg.pq import TransactionStatus

from engine.database.core_contract import BASE, load_base


@dataclass(frozen=True)
class BaseDb:
    """A committed database holding only the base fragment; ``migrator`` owns it, ``probe`` is an
    unrelated role with no privileges."""

    name: str
    migrator: str
    probe: str


class BaseApplicationError(RuntimeError):
    """The base could not be applied; the caller's transaction must be rolled back."""


class IncompatibleServerError(BaseApplicationError):
    """The server is not the PostgreSQL major version the base was designed for."""


def apply_base_fragment(conn: psycopg.Connection[Any]) -> None:
    """Verify the base bytes, then execute its statements in order in the open transaction.

    Refuses autocommit connections (each statement would commit alone, so a failure could
    leave a partial base) and servers whose major version is not ``BASE.postgres_major``.
    On failure raises ``BaseApplicationError`` naming the statement; nothing is committed.
    """
    if conn.autocommit:
        raise BaseApplicationError("refusing autocommit: the base must run in one transaction")
    if conn.info.transaction_status not in (TransactionStatus.IDLE, TransactionStatus.INTRANS):
        raise BaseApplicationError(f"connection not usable: {conn.info.transaction_status.name}")
    major = conn.info.server_version // 10000
    if major != BASE.postgres_major:
        raise IncompatibleServerError(
            f"PostgreSQL {major} is not the designed major {BASE.postgres_major}"
        )
    artifact = load_base()
    with conn.cursor() as cur:
        for statement in artifact.statements:
            try:
                cur.execute(statement.text.encode("utf-8"))
            except psycopg.Error as exc:
                raise BaseApplicationError(
                    f"base statement {statement.ordinal} (line {statement.start_line}) failed: "
                    f"{exc}"
                ) from exc


__all__ = ["BaseApplicationError", "BaseDb", "IncompatibleServerError", "apply_base_fragment"]
