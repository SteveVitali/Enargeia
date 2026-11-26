"""The one verifier of byte-pinned packaged SQL and its two statement-sequence digests.

Both sequence algorithms are pinned byte for byte: the core-contract manifest's digest over its
entry records (JSON objects) and each storage artifact's digest over (ordinal, lines, statement
SHA-256) lists. The independent recomputations below are deliberate copies of the two
algorithms, so a change to either shared function fails here as well as at the pinned values.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from engine.database.core_contract import INTEGRATED, assemble
from engine.database.migration import MigrationError
from engine.database.pinned_sql import (
    SqlPin,
    record_sequence_digest,
    statement_sequence_digest,
    statement_sha256,
    verify_pinned_sql,
)
from engine.database.sql_script import split_statements
from engine.database.storage import STORAGE_ARTIFACTS, load_storage_artifacts

SQL = b"CREATE SCHEMA a;\n-- note\nCREATE TABLE a.t (x int);\n"
STATEMENTS = split_statements(SQL.decode(), first_line=7)


class Refused(MigrationError, ValueError):
    pass


def pin(**changes: object) -> SqlPin:
    fields: dict[str, object] = {
        "sha256": hashlib.sha256(SQL).hexdigest(),
        "byte_length": len(SQL),
        "line_count": 3,
        "statement_count": 2,
        "first_line": 7,
        **changes,
    }
    return SqlPin(**fields)  # type: ignore[arg-type]


def test_exact_bytes_give_their_statements_numbered_from_the_first_line() -> None:
    statements = verify_pinned_sql(SQL, pin(), label="frag", error=Refused)
    assert [(s.ordinal, s.start_line, s.text) for s in statements] == [
        (1, 7, "CREATE SCHEMA a;"),
        (2, 8, "-- note\nCREATE TABLE a.t (x int);"),
    ]


@pytest.mark.parametrize(
    ("data", "changes", "message"),
    [
        pytest.param(SQL + b" ", {}, r"^frag bytes changed: sha256 ", id="bytes"),
        pytest.param(
            SQL[:-1],
            {"sha256": hashlib.sha256(SQL[:-1]).hexdigest(), "byte_length": len(SQL) - 1},
            r"^frag line structure changed$",
            id="lines",
        ),
        pytest.param(
            b"SELECT 'x;\n\n\n",
            {"sha256": hashlib.sha256(b"SELECT 'x;\n\n\n").hexdigest(), "byte_length": 13},
            r"^frag is not complete statements: unterminated ' quote",
            id="split",
        ),
        pytest.param(
            SQL, {"statement_count": 3}, r"^frag has 2 statements, expected 3$", id="count"
        ),
        pytest.param(
            SQL,
            {"sequence_sha256": "0" * 64},
            r"^frag statement sequence [0-9a-f]{64} \(2 statements\) is not pinned 0{64} \(2\)$",
            id="sequence",
        ),
    ],
)
def test_each_difference_raises_the_callers_error_naming_its_label(
    data: bytes, changes: dict[str, object], message: str
) -> None:
    with pytest.raises(Refused, match=message):
        verify_pinned_sql(data, pin(**changes), label="frag", error=Refused)


def test_a_pinned_sequence_is_checked_with_the_count() -> None:
    sequence = statement_sequence_digest(STATEMENTS)
    assert verify_pinned_sql(SQL, pin(sequence_sha256=sequence), label="f", error=Refused)
    with pytest.raises(Refused, match=r"\(2 statements\) is not pinned .* \(1\)$"):
        verify_pinned_sql(
            SQL, pin(sequence_sha256=sequence, statement_count=1), label="f", error=Refused
        )


def _lists_copy(statements: object) -> str:
    """Deliberate copy of the storage algorithm: compact JSON lists, ``.encode()``."""
    entries = [
        [s.ordinal, s.start_line, s.end_line, hashlib.sha256(s.text.encode()).hexdigest()]
        for s in statements  # type: ignore[attr-defined]
    ]
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode()).hexdigest()


def _records_copy(records: list[dict[str, object]]) -> str:
    """Deliberate copy of the manifest algorithm: compact JSON objects in record order."""
    return hashlib.sha256(json.dumps(records, separators=(",", ":")).encode("utf-8")).hexdigest()


@pytest.mark.parametrize("identity", STORAGE_ARTIFACTS, ids=lambda i: i.name)
def test_the_list_sequence_digest_reproduces_each_storage_pin(identity: object) -> None:
    (artifact,) = [a for a in load_storage_artifacts() if a.identity == identity]
    assert statement_sequence_digest(artifact.statements) == artifact.identity.sequence_sha256
    assert _lists_copy(artifact.statements) == artifact.identity.sequence_sha256


def test_the_record_sequence_digest_reproduces_the_manifest_pin() -> None:
    records = [e.as_record() for e in assemble().entries]
    assert record_sequence_digest(records) == INTEGRATED.sequence_sha256
    assert _records_copy(records) == INTEGRATED.sequence_sha256
    manifest = assemble()
    pairs = zip(manifest.entries, manifest.statements, strict=True)
    assert all(e.sha256 == statement_sha256(s) for e, s in pairs)


def test_the_two_sequence_algorithms_are_different_digests() -> None:
    """Same statements, two pinned algorithms: neither may be replaced by the other."""
    records = [
        {"ordinal": s.ordinal, "start_line": s.start_line, "end_line": s.end_line,
         "sha256": statement_sha256(s)}
        for s in STATEMENTS
    ]  # fmt: skip
    assert record_sequence_digest(records) != statement_sequence_digest(STATEMENTS)
    assert record_sequence_digest(records) == _records_copy(records)
    assert statement_sequence_digest(STATEMENTS) == _lists_copy(STATEMENTS)
