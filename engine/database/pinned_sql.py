"""Byte-pinned packaged SQL: the one reader, the one verifier and the two sequence digests.

Every SQL artifact a setup step executes (the core-contract base and tail, the platform overlay
and the D201 storage SQL) is a packaged resource read through ``packaged_bytes`` and checked by
``verify_pinned_sql`` against its ``SqlPin`` before any statement runs: SHA-256 and byte length,
line structure, a complete statement split and the statement count (or, for an artifact pinned
by statement sequence, the count and ``statement_sequence_digest`` together). Each caller names
its artifact (``label``) and its own integrity error, so the messages and error types stay the
caller's.

The two sequence digests are different, pinned algorithms and are both kept byte for byte:

* ``record_sequence_digest``: SHA-256 of the compact JSON list of manifest entry records
  (objects), the core-contract manifest's ``INTEGRATED.sequence_sha256``;
* ``statement_sequence_digest``: SHA-256 of the compact JSON list of
  ``[ordinal, start_line, end_line, statement SHA-256]`` lists, each storage artifact's
  ``sequence_sha256``.

``packaged_bytes`` is the declared fault-injection seam for packaged SQL bytes (conventions
rule 26): readers look it up on this module at call time (``pinned_sql.packaged_bytes``).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from importlib import resources

from .migration import MigrationError
from .sql_script import SqlSplitError, Statement, split_statements


@dataclass(frozen=True, slots=True)
class SqlPin:
    """What exact packaged SQL bytes must be: content, lines and statement split."""

    sha256: str
    byte_length: int
    line_count: int
    statement_count: int
    first_line: int = 1  # original line number of the artifact's first line
    sequence_sha256: str | None = None  # ``statement_sequence_digest``, when pinned


def packaged_bytes(package: str, resource: str) -> bytes:
    """The bytes of ``resource`` in ``package`` (``FileNotFoundError`` if it is missing)."""
    return resources.files(package).joinpath(resource).read_bytes()


def verify_pinned_sql(
    data: bytes, pin: SqlPin, *, label: str, error: Callable[[str], MigrationError]
) -> tuple[Statement, ...]:
    """The statements of ``data`` (lines numbered from ``pin.first_line``), or ``error``.

    Raises ``error`` naming ``label`` when the bytes, their line structure, their statement
    split, their statement count or (when pinned) their statement sequence differ from ``pin``.
    """
    digest = hashlib.sha256(data).hexdigest()
    if digest != pin.sha256 or len(data) != pin.byte_length:
        raise error(
            f"{label} bytes changed: sha256 {digest} ({len(data)} bytes), "
            f"expected {pin.sha256} ({pin.byte_length} bytes)"
        )
    if data.count(b"\n") != pin.line_count or not data.endswith(b"\n"):
        raise error(f"{label} line structure changed")
    try:
        statements = split_statements(data.decode("utf-8"), first_line=pin.first_line)
    except (UnicodeDecodeError, SqlSplitError) as exc:
        raise error(f"{label} is not complete statements: {exc}") from exc
    if pin.sequence_sha256 is None:
        if len(statements) != pin.statement_count:
            raise error(f"{label} has {len(statements)} statements, expected {pin.statement_count}")
        return statements
    sequence = statement_sequence_digest(statements)
    if len(statements) != pin.statement_count or sequence != pin.sequence_sha256:
        raise error(
            f"{label} statement sequence {sequence} ({len(statements)} statements) is "
            f"not pinned {pin.sequence_sha256} ({pin.statement_count})"
        )
    return statements


def statement_sha256(statement: Statement) -> str:
    """SHA-256 of one statement's text (UTF-8)."""
    return hashlib.sha256(statement.text.encode("utf-8")).hexdigest()


def statement_sequence_digest(statements: Sequence[Statement]) -> str:
    """SHA-256 of the compact JSON list of (ordinal, start, end, statement SHA-256) lists."""
    entries = [[s.ordinal, s.start_line, s.end_line, statement_sha256(s)] for s in statements]
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode()).hexdigest()


def record_sequence_digest(records: Sequence[Mapping[str, str | int]]) -> str:
    """SHA-256 of the compact JSON list of entry records (order-sensitive)."""
    payload = json.dumps([dict(r) for r in records], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


__all__ = [
    "SqlPin",
    "packaged_bytes",
    "record_sequence_digest",
    "statement_sequence_digest",
    "statement_sha256",
    "verify_pinned_sql",
]
