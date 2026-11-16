"""The two exact successor SQL artifacts FUND02.1 installs after the integrated J1 schema.

Both are byte-exact packaged copies of accepted design sources, executed whole and in order:

1. ``sql/platform_overlay.sql`` = ``docs/design/platform_v0_4/storage/platform_overlay.sql``
   (lines 1-1123, schema ``platform_contract``);
2. ``sql/d201_schema.sql`` = ``docs/design/engine-phase2/D201-schema.sql`` (lines 1-924, schema
   ``engine_p2``; PostGIS is a prerequisite).

``load_successor()`` verifies each file's SHA-256, byte length, line structure, statement count
and a pinned digest over the ordered statement list, so a changed, truncated or reordered
artifact is refused before any SQL runs. Nothing here edits a byte of either artifact.

Two installer-side facts are declared here rather than inferred at run time:

* ``DEFERRED_BODY_CHECKS``: the one overlay function whose PL/pgSQL body PostgreSQL 18 cannot
  compile (finding in ADR-005). It is created byte-exact with ``check_function_bodies`` off, so
  its trigger fails closed; every other function body is compiled and must succeed.
* ``D201_HANDLE_REGISTRATION``: the ``g2_contract.schema_catalog`` row the D201 SQL says the
  installer registers ("D201.SourceRecordHandleV2, owner D201, identity_shape=id,
  tenant_private=false, exact D201 schema URI/digest"). The digest is the accepted SHA-256 of
  ``docs/design/engine-phase2/D201-contracts.json``; a test re-derives it from that file.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources

from engine.foundation.fund01_1 import SqlSplitError, Statement, split_statements


class SuccessorIntegrityError(ValueError):
    """A packaged successor artifact is missing, changed, truncated or reordered."""


@dataclass(frozen=True, slots=True)
class SqlArtifactIdentity:
    """Exact identity of one packaged successor SQL artifact."""

    name: str
    artifact_path: str
    source_path: str  # the accepted design source the packaged bytes equal
    sha256: str
    byte_length: int
    line_count: int
    statement_count: int
    sequence_sha256: str  # over the ordered (ordinal, lines, statement SHA-256) list
    schema: str  # the one new schema the artifact creates


_PKG = "engine/foundation/fund02_1"

PLATFORM_OVERLAY = SqlArtifactIdentity(
    name="platform_overlay",
    artifact_path=f"{_PKG}/sql/platform_overlay.sql",
    source_path="docs/design/platform_v0_4/storage/platform_overlay.sql",
    sha256="6ab3d5b1f9d50ac84e9a14a6e9e1703a77883c66b894fa0d1d90371e0297c4f1",
    byte_length=84755,
    line_count=1123,
    statement_count=313,
    sequence_sha256="97a70b250c526c98038683f1c302d132988bb8b21f8ef3f9488fbbc9de54cb16",
    schema="platform_contract",
)

D201_SCHEMA = SqlArtifactIdentity(
    name="d201_schema",
    artifact_path=f"{_PKG}/sql/d201_schema.sql",
    source_path="docs/design/engine-phase2/D201-schema.sql",
    sha256="ea84e76ea175ddc53e25d174cc268f421e5ae125ed898844ab86360a019bc480",
    byte_length=64866,
    line_count=924,
    statement_count=109,
    sequence_sha256="45c48816f7d06ccf440dc6931288b95f41f9f7be18ca1df001520ed62452ead1",
    schema="engine_p2",
)

# Composition order is fixed: J1 (FUND01.2) first, then the overlay, then D201, once.
SUCCESSORS: tuple[SqlArtifactIdentity, ...] = (PLATFORM_OVERLAY, D201_SCHEMA)
NEW_SCHEMAS: tuple[str, ...] = tuple(a.schema for a in SUCCESSORS)


@dataclass(frozen=True, slots=True)
class DeferredBodyCheck:
    """A function created byte-exact without body validation, because PG18 cannot compile it."""

    artifact: str
    ordinal: int
    start_line: int
    statement_sha256: str
    function: str  # regprocedure text
    reason: str


DEFERRED_BODY_CHECKS: tuple[DeferredBodyCheck, ...] = (
    DeferredBodyCheck(
        artifact="platform_overlay",
        ordinal=59,
        start_line=535,
        statement_sha256="8d14ea9536778ec1071b39b5093971f09204ae6e0e39fcb0b46382eeb9b90229",
        function="platform_contract.check_page_tokens()",
        reason=(
            "PL/pgSQL reads an IF condition up to the first THEN, so the unparenthesized "
            "'<> CASE WHEN ... THEN 1 ELSE 2 END THEN' cannot compile; the page_tokens trigger "
            "therefore rejects every page_result insert (fail closed) until a canonical "
            "correction lands (ADR-005, D-FUND02.1-2)"
        ),
    ),
)

# PostGIS is a prerequisite the installer verifies, never creates (it needs a superuser).
POSTGIS_EXTENSION = "postgis"
POSTGIS_SCHEMA = "public"
POSTGIS_SUPPORTED_MINOR = "3.6"  # the pinned harness image postgis/postgis:18-3.6

# The installer-side registration the D201 SQL comment requires (see module docstring).
D201_CONTRACTS_PATH = "docs/design/engine-phase2/D201-contracts.json"
D201_CONTRACTS_SHA256 = "716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13"
D201_CONTRACTS_SCHEMA_ID = "urn:enargeia:phase2:D201:contracts:1"


@dataclass(frozen=True, slots=True)
class CatalogRegistration:
    """One ``g2_contract.schema_catalog`` row, in the table's column order."""

    record_type: str
    semantic_owner: str
    schema_uri: str
    artifact_sha256: str
    identity_shape: str
    tenant_private: bool

    def insert_statement(self) -> str:
        values = ", ".join(
            [
                _literal(self.record_type),
                _literal(self.semantic_owner),
                _literal(self.schema_uri),
                _literal(self.artifact_sha256),
                _literal(self.identity_shape),
                "true" if self.tenant_private else "false",
            ]
        )
        return f"INSERT INTO g2_contract.schema_catalog VALUES ({values});"


D201_HANDLE_REGISTRATION = CatalogRegistration(
    record_type="D201.SourceRecordHandleV2",
    semantic_owner="D201",
    schema_uri=f"{D201_CONTRACTS_SCHEMA_ID}#/$defs/SourceRecordHandleV2",
    artifact_sha256=D201_CONTRACTS_SHA256,
    identity_shape="id",
    tenant_private=False,
)


@dataclass(frozen=True, slots=True)
class SuccessorArtifact:
    """Verified bytes of one successor artifact plus its ordered statements."""

    identity: SqlArtifactIdentity
    sql: bytes
    statements: tuple[Statement, ...]

    def record(self) -> dict[str, str | int]:
        i = self.identity
        return {
            "name": i.name,
            "artifact_path": i.artifact_path,
            "source_path": i.source_path,
            "sha256": i.sha256,
            "byte_length": i.byte_length,
            "line_count": i.line_count,
            "statement_count": i.statement_count,
            "sequence_sha256": i.sequence_sha256,
            "schema": i.schema,
        }


def load_successor() -> tuple[SuccessorArtifact, ...]:
    """Read and verify both packaged artifacts, in composition order."""
    return tuple(verify_artifact_bytes(_read(identity), identity) for identity in SUCCESSORS)


def _read(identity: SqlArtifactIdentity) -> bytes:
    resource = identity.artifact_path.removeprefix(f"{_PKG}/")
    try:
        return resources.files(__package__).joinpath(resource).read_bytes()
    except FileNotFoundError as exc:
        raise SuccessorIntegrityError(f"missing successor artifact {identity.name}") from exc


def verify_artifact_bytes(data: bytes, identity: SqlArtifactIdentity) -> SuccessorArtifact:
    """Return the verified artifact for ``data`` or raise ``SuccessorIntegrityError``."""
    if not data:
        raise SuccessorIntegrityError(f"missing successor artifact {identity.name}: no bytes")
    digest = hashlib.sha256(data).hexdigest()
    if digest != identity.sha256 or len(data) != identity.byte_length:
        raise SuccessorIntegrityError(
            f"{identity.name} bytes changed: sha256 {digest} ({len(data)} bytes), "
            f"expected {identity.sha256} ({identity.byte_length} bytes)"
        )
    if data.count(b"\n") != identity.line_count or not data.endswith(b"\n"):
        raise SuccessorIntegrityError(f"{identity.name} line structure changed")
    try:
        statements = split_statements(data.decode("utf-8"))
    except (UnicodeDecodeError, SqlSplitError) as exc:
        raise SuccessorIntegrityError(f"{identity.name} is not complete statements: {exc}") from exc
    sequence = sequence_digest(statements)
    if len(statements) != identity.statement_count or sequence != identity.sequence_sha256:
        raise SuccessorIntegrityError(
            f"{identity.name} statement sequence {sequence} ({len(statements)} statements) is "
            f"not pinned {identity.sequence_sha256} ({identity.statement_count})"
        )
    return SuccessorArtifact(identity=identity, sql=data, statements=statements)


def statement_sha256(statement: Statement) -> str:
    return hashlib.sha256(statement.text.encode("utf-8")).hexdigest()


def sequence_digest(statements: tuple[Statement, ...]) -> str:
    """SHA-256 of the canonical JSON list of (ordinal, start, end, statement SHA-256)."""
    entries = [[s.ordinal, s.start_line, s.end_line, statement_sha256(s)] for s in statements]
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode()).hexdigest()


def deferred_body_check(artifact: str, statement: Statement) -> DeferredBodyCheck | None:
    """The declared deferral for exactly this statement, or ``None``."""
    for check in DEFERRED_BODY_CHECKS:
        if check.artifact == artifact and check.ordinal == statement.ordinal:
            if (check.start_line, check.statement_sha256) != (
                statement.start_line,
                statement_sha256(statement),
            ):
                raise SuccessorIntegrityError(
                    f"deferred body check {check.function} no longer matches its statement"
                )
            return check
    return None


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"
