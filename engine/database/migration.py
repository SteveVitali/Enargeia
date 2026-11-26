"""What every setup step shares: the connection type, the error base, the one migration lock, the
one migration runner, the one statement executor and the verification report.

Every step that changes the database (core contract, storage, isolation, row security) runs
through ``run_migration``: it refuses an autocommit or busy connection, then in one transaction
takes ``MIGRATION_LOCK_KEY`` with ``pg_advisory_xact_lock`` (G5 section 4 "Expand"), runs the
step, and commits only when the step returns (a rehearsal always rolls back); anything raised
rolls the whole transaction back. Two migration steps therefore never run at the same time: a
concurrent installer waits, then finds the database already changed and is refused.

``execute_statements`` is the declared fault-injection seam for every statement the core-contract,
storage and row-security steps execute from their declared SQL (conventions rule 26): they look it
up on this module at call time (``migration.execute_statements``), so one test patch intercepts
all three. Isolation's REVOKE/GRANT statements are composed identifiers and run directly.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import psycopg
from psycopg.pq import TransactionStatus

if TYPE_CHECKING:  # sql_script imports this module for the error base
    from .sql_script import Statement

# The one connection type of the database package.
type Connection = psycopg.Connection[Any]

# The preimage is a frozen identifier, not a name: these exact bytes were chosen when the lock was
# introduced and must never change with a rename or move, so an old and a new installer always
# exclude each other (ADR-069 §6). ``tests/engine/database/test_migration.py`` pins the bytes and
# the derived value.
MIGRATION_LOCK_KEY = int.from_bytes(
    hashlib.sha256(b"enargeia:fund01.2:j1-integrated-installation").digest()[:8],
    "big",
    signed=True,
)

# READ COMMITTED: each statement takes a fresh snapshot, so the checks after the lock wait see a
# concurrent installer's commit (a REPEATABLE READ snapshot would not).
READ_COMMITTED = "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"


class MigrationError(Exception):
    """Base of every error the database package raises.

    Each specific error also keeps its original built-in base (``RuntimeError`` or
    ``ValueError``), so ``except RuntimeError`` / ``except ValueError`` catch exactly what they
    caught before this base existed.
    """


class InstallationEvidenceError(MigrationError, ValueError):
    """An installation evidence record is malformed, a rehearsal or names other bytes."""


class CatalogReadError(MigrationError, RuntimeError):
    """A catalog read returned what its query rules out (no row, or ambiguous keys)."""


@dataclass(frozen=True, slots=True)
class InstallationReport:
    """Result of a read-only verification: no problems means every check passed."""

    definition_sha256: str
    problems: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return not self.problems


@dataclass(frozen=True, slots=True)
class SqlStep:
    """One statement a setup step executes, with the label its failure message names."""

    label: str
    sql: str


def run_migration[P, T](
    conn: Connection,
    prepare: Callable[[], P],
    step: Callable[[P], T],
    *,
    commit: bool,
    refused: Callable[[str], MigrationError],
    connection_refusal: str | None = None,
    read_committed: bool = True,
) -> T:
    """Run one setup step as its own transaction under the migration lock.

    1. Refuse (``refused``, nothing sent) an autocommit connection or one that is not idle:
       the step must be exactly one transaction. ``connection_refusal`` is the step's single
       message for both cases; without it the two cases have their own messages.
    2. ``prepare()`` runs before any SQL (pinned bytes are loaded and verified here).
    3. In the transaction: ``READ_COMMITTED`` unless ``read_committed`` is false (the step then
       keeps the connection's isolation level), the migration lock, then ``step(prepared)``.
    4. Any exception rolls the transaction back and propagates. Otherwise the transaction
       commits when ``commit`` is true and rolls back when it is false (a rehearsal).
    """
    if connection_refusal is not None:
        if conn.autocommit or conn.info.transaction_status != TransactionStatus.IDLE:
            raise refused(connection_refusal)
    else:
        if conn.autocommit:
            raise refused("refusing autocommit: the installation is one transaction")
        if conn.info.transaction_status != TransactionStatus.IDLE:
            raise refused(
                "connection must be idle so the installation is its own transaction "
                f"(status {conn.info.transaction_status.name})"
            )
    prepared = prepare()
    try:
        if read_committed:
            conn.execute(READ_COMMITTED)
        take_migration_lock(conn)
        result = step(prepared)
    except BaseException:
        conn.rollback()
        raise
    if commit:
        conn.commit()
    else:
        conn.rollback()
    return result


def take_migration_lock(conn: Connection) -> None:
    """Take the one migration lock; it is held until the enclosing transaction ends."""
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))


def execute_statements(
    conn: Connection, steps: Iterable[SqlStep], failed: Callable[[str], MigrationError]
) -> None:
    """Execute ``steps`` in order on one cursor.

    A server error raises ``failed("<label> failed; rolled back: <error>")`` chained to it; the
    caller's ``run_migration`` then rolls the whole transaction back. ``steps`` is consumed
    lazily, so a check inside a generator runs just before its statement.
    """
    with conn.cursor() as cur:
        for step in steps:
            try:
                cur.execute(step.sql.encode("utf-8"))
            except psycopg.Error as exc:
                raise failed(f"{step.label} failed; rolled back: {exc}") from exc


def numbered_steps(statements: Iterable[Statement], prefix: str = "") -> Iterator[SqlStep]:
    """Each statement labelled ``<prefix>statement <ordinal> (line <start>)``."""
    for statement in statements:
        label = f"{prefix}statement {statement.ordinal} (line {statement.start_line})"
        yield SqlStep(label, statement.text)


def one_row(conn: Connection, query: str, params: Any = None) -> tuple[Any, ...]:
    """The single row of a catalog query that always returns one (``CatalogReadError`` if not)."""
    row = conn.execute(query, params).fetchone()
    if row is None:
        raise CatalogReadError(f"catalog query returned no row: {query.split(None, 1)[0]} ...")
    return tuple(row)


__all__ = [
    "MIGRATION_LOCK_KEY",
    "READ_COMMITTED",
    "CatalogReadError",
    "Connection",
    "InstallationEvidenceError",
    "InstallationReport",
    "MigrationError",
    "SqlStep",
    "execute_statements",
    "numbered_steps",
    "one_row",
    "run_migration",
    "take_migration_lock",
]
