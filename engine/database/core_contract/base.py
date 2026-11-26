"""The immutable, byte-verified J1 core-contract base (original J1 SQL lines 1-1213).

The bytes under ``sql/core_base.sql`` are the denied physical base: an exact copy of lines
1-1213 of ``docs/research/J1_artifacts/P01_schema.sql``. They are not an installation. The
core-contract installer alone appends lines 1214-1853 (``sql/core_tail.sql``), verifies the
full original SHA-256 and owns the complete integrated installation, its rollback and its
installation-complete evidence.

The manifest binds to this artifact through ``BASE`` (identity), ``load_base()`` (verified
bytes and ordered statements) and ``assembly_binding()`` / ``verify_assembly_binding()``
(the record its assembly evidence stores). Any change to the bytes makes ``load_base()``
raise, and any binding recorded from other bytes stops verifying.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Literal

from engine.database import pinned_sql
from engine.database.migration import MigrationError
from engine.database.pinned_sql import SqlPin, verify_pinned_sql
from engine.database.sql_script import Statement

ARTIFACT_RESOURCE = "sql/core_base.sql"
_PACKAGE = __name__.rpartition(".")[0]


class BaseIntegrityError(MigrationError, ValueError):
    """The base bytes, or a binding to them, do not match the pinned identity."""


@dataclass(frozen=True, slots=True)
class BaseIdentity:
    """Exact identity of the base fragment and of the original it was cut from."""

    artifact_path: str
    sha256: str
    byte_length: int
    line_count: int
    statement_count: int
    source_path: str
    source_sha256: str  # SHA-256 of the complete original file (lines 1-1853)
    source_line_count: int
    source_first_line: int
    source_last_line: int
    postgres_major: int
    # Denied posture: the fragment alone never claims installation or grants anything.
    install_complete: Literal[False] = False
    runtime_grants: tuple[()] = ()
    completion_owner: str = "core-contract installer"


BASE = BaseIdentity(
    artifact_path="engine/database/core_contract/sql/core_base.sql",
    sha256="88bc676df6ea0d7500c289fb4c42d667b752464bba459f42e9a32a6af2af1edf",
    byte_length=87374,
    line_count=1213,
    statement_count=251,
    source_path="docs/research/J1_artifacts/P01_schema.sql",
    source_sha256="45f3d52fb513fc7bd0f1f3c7d5fe11a70f6b77d49db6f2d6a77a78445158793f",
    source_line_count=1853,
    source_first_line=1,
    source_last_line=1213,
    postgres_major=18,
)


@dataclass(frozen=True, slots=True)
class BaseArtifact:
    """Verified base bytes plus their ordered top-level statements."""

    identity: BaseIdentity
    sql: bytes
    statements: tuple[Statement, ...]

    @property
    def text(self) -> str:
        return self.sql.decode("utf-8")


def load_base() -> BaseArtifact:
    """Read the packaged base bytes and verify them against ``BASE``."""
    return verify_base_bytes(pinned_sql.packaged_bytes(_PACKAGE, ARTIFACT_RESOURCE))


def verify_base_bytes(data: bytes, identity: BaseIdentity = BASE) -> BaseArtifact:
    """Return the artifact for ``data`` or raise ``BaseIntegrityError``."""
    pin = SqlPin(
        sha256=identity.sha256,
        byte_length=identity.byte_length,
        line_count=identity.line_count,
        statement_count=identity.statement_count,
        first_line=identity.source_first_line,
    )
    statements = verify_pinned_sql(data, pin, label="base", error=BaseIntegrityError)
    return BaseArtifact(identity=identity, sql=data, statements=statements)


_BINDING_FIELDS = (
    "artifact_path",
    "sha256",
    "byte_length",
    "line_count",
    "statement_count",
    "source_path",
    "source_sha256",
    "source_first_line",
    "source_last_line",
)


def assembly_binding() -> dict[str, str | int]:
    """The record a consumer stores to bind its evidence to these exact base bytes."""
    return _binding_of(load_base())


def _binding_of(artifact: BaseArtifact) -> dict[str, str | int]:
    fields = asdict(artifact.identity)
    return {name: fields[name] for name in _BINDING_FIELDS}


def verify_assembly_binding(binding: Mapping[str, object]) -> BaseArtifact:
    """Re-verify the packaged bytes and that ``binding`` names exactly them.

    Raises ``BaseIntegrityError`` when the bytes changed or the binding was recorded
    for different bytes, a different source range or a different statement order.
    """
    artifact = load_base()  # raises if the packaged bytes changed
    current = _binding_of(artifact)
    if set(binding) != set(current):
        raise BaseIntegrityError(f"binding fields {sorted(binding)} != {sorted(current)}")
    stale = sorted(k for k, v in current.items() if binding[k] != v)
    if stale:
        raise BaseIntegrityError(f"binding does not match the current base: {stale}")
    return artifact
