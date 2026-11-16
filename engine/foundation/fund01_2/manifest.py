"""The sole integrated J1 installation manifest: FUND01.1 base + original tail, verified.

The complete original J1 SQL (``docs/research/J1_artifacts/P01_schema.sql``, 1853 lines) is
rebuilt from two byte-pinned pieces and nothing else:

* lines 1-1213 come from FUND01.1 through ``load_base()`` (never copied or edited here);
* lines 1214-1853 are the packaged tail under ``sql/`` (an exact copy of the original range).

``assemble()`` verifies both pieces, concatenates them, checks the full original SHA-256 and
proves that splitting the whole file gives exactly the base statements followed by the tail
statements (original order, nothing duplicated, dropped or reordered). The embedded G2 DDL is
part of the base bytes; no G2 source is ever concatenated separately.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from typing import Literal

from engine.foundation.fund01_1 import (
    BASE,
    BaseArtifact,
    SqlSplitError,
    Statement,
    assembly_binding,
    load_base,
    split_statements,
)

TAIL_RESOURCE = "sql/j1_tail_lines_1214_1853.sql"


class ManifestIntegrityError(ValueError):
    """The tail bytes, the assembled SQL or its statement sequence is not the original."""


@dataclass(frozen=True, slots=True)
class TailIdentity:
    """Exact identity of the packaged tail (original lines 1214-1853)."""

    artifact_path: str
    sha256: str
    byte_length: int
    line_count: int
    statement_count: int
    source_first_line: int
    source_last_line: int


TAIL = TailIdentity(
    artifact_path=f"engine/foundation/fund01_2/{TAIL_RESOURCE}",
    sha256="6d8c5bc508a34e9d41a89c924d38472528b62ce7c4ab6a5fc127c2438f9970fd",
    byte_length=86744,
    line_count=640,
    statement_count=394,
    source_first_line=1214,
    source_last_line=1853,
)


@dataclass(frozen=True, slots=True)
class IntegratedIdentity:
    """Exact identity of the complete original J1 SQL that the installation executes."""

    source_path: str
    sha256: str
    byte_length: int
    line_count: int
    statement_count: int
    # SHA-256 over the ordered statement list (see ``sequence_digest``): pins the split.
    sequence_sha256: str
    postgres_major: int


INTEGRATED = IntegratedIdentity(
    source_path=BASE.source_path,
    sha256=BASE.source_sha256,
    byte_length=174118,
    line_count=BASE.source_line_count,
    statement_count=BASE.statement_count + TAIL.statement_count,
    sequence_sha256="e7a101a999926c3d1ae2aac4fe13a6b98cc2d299574a7ae23985b1f592b393a8",
    postgres_major=BASE.postgres_major,
)

Segment = Literal["base", "tail"]


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    """One statement of the installation, in execution order."""

    ordinal: int  # 1-based position in the complete original file
    segment: Segment
    start_line: int  # lines of the complete original file
    end_line: int
    sha256: str  # of the statement text

    def as_record(self) -> dict[str, str | int]:
        return {
            "ordinal": self.ordinal,
            "segment": self.segment,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "sha256": self.sha256,
        }


@dataclass(frozen=True, slots=True)
class InstallationManifest:
    """The verified complete SQL, its ordered statements and the base binding it rests on."""

    identity: IntegratedIdentity
    sql: bytes
    statements: tuple[Statement, ...]
    entries: tuple[ManifestEntry, ...]
    base_binding: dict[str, str | int]  # FUND01.1 ``assembly_binding()`` for the base used

    @property
    def base_statements(self) -> tuple[Statement, ...]:
        return self.statements[: BASE.statement_count]

    @property
    def tail_statements(self) -> tuple[Statement, ...]:
        return self.statements[BASE.statement_count :]

    def record(self) -> dict[str, object]:
        """A JSON-ready summary for evidence: identities, binding and the entry digest."""
        return {
            "source_path": self.identity.source_path,
            "sha256": self.identity.sha256,
            "byte_length": self.identity.byte_length,
            "line_count": self.identity.line_count,
            "statement_count": self.identity.statement_count,
            "sequence_sha256": self.identity.sequence_sha256,
            "base_binding": dict(self.base_binding),
            "tail": {
                "artifact_path": TAIL.artifact_path,
                "sha256": TAIL.sha256,
                "source_first_line": TAIL.source_first_line,
                "source_last_line": TAIL.source_last_line,
                "statement_count": TAIL.statement_count,
            },
        }


def load_tail_bytes() -> bytes:
    return resources.files(__package__).joinpath(TAIL_RESOURCE).read_bytes()


def verify_tail_bytes(data: bytes) -> tuple[Statement, ...]:
    """Return the tail statements (numbered by original line) or raise."""
    if not data:
        raise ManifestIntegrityError("missing tail: no bytes for original lines 1214-1853")
    digest = hashlib.sha256(data).hexdigest()
    if digest != TAIL.sha256 or len(data) != TAIL.byte_length:
        raise ManifestIntegrityError(
            f"tail bytes changed: sha256 {digest} ({len(data)} bytes), "
            f"expected {TAIL.sha256} ({TAIL.byte_length} bytes)"
        )
    if data.count(b"\n") != TAIL.line_count or not data.endswith(b"\n"):
        raise ManifestIntegrityError("tail line structure changed")
    try:
        statements = split_statements(data.decode("utf-8"), first_line=TAIL.source_first_line)
    except (UnicodeDecodeError, SqlSplitError) as exc:
        raise ManifestIntegrityError(f"tail is not complete statements: {exc}") from exc
    if len(statements) != TAIL.statement_count:
        raise ManifestIntegrityError(
            f"tail has {len(statements)} statements, expected {TAIL.statement_count}"
        )
    return statements


def assemble() -> InstallationManifest:
    """Build and verify the manifest from the packaged base (FUND01.1) and tail bytes."""
    return assemble_from(load_base(), load_tail_bytes())


def assemble_from(base: BaseArtifact, tail_bytes: bytes) -> InstallationManifest:
    """Verify ``base`` + ``tail_bytes`` is exactly the original J1 SQL, in original order.

    ``base`` must come from FUND01.1's ``load_base()`` / ``verify_base_bytes()``, which already
    rejected changed or missing base bytes.
    """
    if base.identity != BASE:
        raise ManifestIntegrityError("base identity is not FUND01.1's pinned BASE")
    tail_statements = verify_tail_bytes(tail_bytes)
    sql = base.sql + tail_bytes
    digest = hashlib.sha256(sql).hexdigest()
    if digest != INTEGRATED.sha256 or len(sql) != INTEGRATED.byte_length:
        raise ManifestIntegrityError(
            f"assembled SQL is not the original: sha256 {digest} ({len(sql)} bytes)"
        )
    if sql.count(b"\n") != INTEGRATED.line_count:
        raise ManifestIntegrityError("assembled SQL line count is not the original")
    statements = split_statements(sql.decode("utf-8"))
    expected = base.statements + tail_statements
    if [(s.text, s.start_line, s.end_line) for s in statements] != [
        (s.text, s.start_line, s.end_line) for s in expected
    ]:
        raise ManifestIntegrityError(
            "statement sequence differs from base statements followed by tail statements"
        )
    entries = tuple(
        ManifestEntry(
            ordinal=s.ordinal,
            segment="base" if s.ordinal <= BASE.statement_count else "tail",
            start_line=s.start_line,
            end_line=s.end_line,
            sha256=hashlib.sha256(s.text.encode("utf-8")).hexdigest(),
        )
        for s in statements
    )
    sequence = sequence_digest(entries)
    if len(entries) != INTEGRATED.statement_count or sequence != INTEGRATED.sequence_sha256:
        raise ManifestIntegrityError(
            f"statement sequence digest {sequence} ({len(entries)} statements) is not pinned "
            f"{INTEGRATED.sequence_sha256} ({INTEGRATED.statement_count})"
        )
    return InstallationManifest(
        identity=INTEGRATED,
        sql=sql,
        statements=statements,
        entries=entries,
        base_binding=assembly_binding(),
    )


def sequence_digest(entries: tuple[ManifestEntry, ...]) -> str:
    """SHA-256 of the canonical JSON list of entry records (order-sensitive)."""
    payload = json.dumps([e.as_record() for e in entries], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
