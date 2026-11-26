"""The two exact successor SQL artifacts the storage installer runs after the J1 core contract.

Both are packaged copies of accepted design sources, executed whole and in order:

1. ``sql/platform_overlay.sql`` = ``docs/design/platform_v0_4/storage/platform_overlay.sql``
   (lines 1-1123, schema ``platform_contract``) with exactly the declared ``SOURCE_AMENDMENTS``
   applied: AM-01 (operator decision B7, ADR-014) parenthesizes the ``CASE`` inside statement 59's
   ``IF`` condition so ``platform_contract.check_page_tokens()`` compiles. The design source and
   the frozen storage packet copy stay byte-identical (``source_sha256``);
2. ``sql/engine_storage.sql`` = ``docs/design/engine-phase2/D201-schema.sql`` (lines 1-924, schema
   ``engine_p2``; PostGIS is a prerequisite), byte-equal to its source.

``load_storage_artifacts()`` verifies each file's SHA-256, byte length, line structure,
statement count and a pinned digest over the ordered statement list, so a changed, truncated
or reordered artifact is refused before any SQL runs. ``apply_source_amendments`` re-derives
the packaged bytes from the source (each amendment's old bytes must occur exactly once).

Two installer-side facts are declared here rather than inferred at run time:

* ``DEFERRED_BODY_CHECKS``: functions created without body validation because PostgreSQL 18
  cannot compile them. Empty since AM-01 (it held ``check_page_tokens``, ADR-005); the type and
  mechanism stay so any future deferral is a declared record, and every other body is compiled
  and must succeed.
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

from engine.database.sql_script import SqlSplitError, Statement, split_statements


class StorageArtifactIntegrityError(ValueError):
    """A packaged successor artifact is missing, changed, truncated or reordered."""


@dataclass(frozen=True, slots=True)
class SqlArtifactIdentity:
    """Exact identity of one packaged successor SQL artifact."""

    name: str
    artifact_path: str  # where the packaged bytes live in the repository (ADR-069 §5)
    resource: str  # the same file as a resource of this package (``importlib.resources``)
    source_path: str  # the accepted design source (plus any declared SOURCE_AMENDMENTS)
    source_sha256: str  # that source file's SHA-256, unchanged by any amendment
    sha256: str
    byte_length: int
    line_count: int
    statement_count: int
    sequence_sha256: str  # over the ordered (ordinal, lines, statement SHA-256) list
    schema: str  # the one new schema the artifact creates


PLATFORM_OVERLAY = SqlArtifactIdentity(
    name="platform_overlay",
    artifact_path="engine/database/storage/sql/platform_overlay.sql",
    resource="sql/platform_overlay.sql",
    source_path="docs/design/platform_v0_4/storage/platform_overlay.sql",
    source_sha256="6ab3d5b1f9d50ac84e9a14a6e9e1703a77883c66b894fa0d1d90371e0297c4f1",
    sha256="cdffa6b49eba5449556cfcf79296c62f49f297f656a781de68a2fa12ff1fad19",  # AM-01 applied
    byte_length=84757,
    line_count=1123,
    statement_count=313,
    sequence_sha256="53833553325027cbae43444bb4b9c9b60c986d7d1afbe292d019bd879a90571a",
    schema="platform_contract",
)

ENGINE_STORAGE = SqlArtifactIdentity(
    name="d201_schema",
    artifact_path="engine/database/storage/sql/engine_storage.sql",
    resource="sql/engine_storage.sql",
    source_path="docs/design/engine-phase2/D201-schema.sql",
    source_sha256="ea84e76ea175ddc53e25d174cc268f421e5ae125ed898844ab86360a019bc480",
    sha256="ea84e76ea175ddc53e25d174cc268f421e5ae125ed898844ab86360a019bc480",
    byte_length=64866,
    line_count=924,
    statement_count=109,
    sequence_sha256="45c48816f7d06ccf440dc6931288b95f41f9f7be18ca1df001520ed62452ead1",
    schema="engine_p2",
)

# Composition order is fixed: the J1 core contract first, then the overlay, then D201, once.
STORAGE_ARTIFACTS: tuple[SqlArtifactIdentity, ...] = (PLATFORM_OVERLAY, ENGINE_STORAGE)
NEW_SCHEMAS: tuple[str, ...] = tuple(a.schema for a in STORAGE_ARTIFACTS)


@dataclass(frozen=True, slots=True)
class DeferredBodyCheck:
    """A function created byte-exact without body validation, because PG18 cannot compile it."""

    artifact: str
    ordinal: int
    start_line: int
    statement_sha256: str
    function: str  # regprocedure text
    reason: str


# Empty since AM-01 (ADR-014): check_page_tokens compiles. A future entry is a declared record.
DEFERRED_BODY_CHECKS: tuple[DeferredBodyCheck, ...] = ()


@dataclass(frozen=True, slots=True)
class SourceAmendment:
    """One operator-approved byte substitution applied on top of an unchanged design source."""

    id: str
    artifact: str
    ordinal: int  # statement ordinal in the packaged artifact
    line: int  # line of the substitution
    old: bytes  # must occur exactly once in the source
    new: bytes
    source_sha256: str  # the design source the substitution applies to
    old_statement_sha256: str
    new_statement_sha256: str
    record: str  # the amendment record (operator decision)


AM_01 = SourceAmendment(
    id="AM-01",
    artifact="platform_overlay",
    ordinal=59,
    line=537,
    old=b"<> CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END",
    new=b"<> (CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END)",
    source_sha256="6ab3d5b1f9d50ac84e9a14a6e9e1703a77883c66b894fa0d1d90371e0297c4f1",
    old_statement_sha256="8d14ea9536778ec1071b39b5093971f09204ae6e0e39fcb0b46382eeb9b90229",
    new_statement_sha256="d3bdeba14fbc5d73f6528f819399ffc664b8f1e7a632754b33476a8f76d702fe",
    record="docs/build/planning/v09/amendments/AM-2026-11-17-operator-rulings.md",
)
SOURCE_AMENDMENTS: tuple[SourceAmendment, ...] = (AM_01,)


def apply_source_amendments(source: bytes, artifact: str) -> bytes:
    """The packaged bytes of ``artifact`` from its unchanged design ``source`` bytes.

    Each declared amendment requires the exact source digest and replaces its old bytes, which
    must occur exactly once; anything else raises ``StorageArtifactIntegrityError``.
    """
    data = source
    for amendment in SOURCE_AMENDMENTS:
        if amendment.artifact != artifact:
            continue
        if hashlib.sha256(source).hexdigest() != amendment.source_sha256:
            raise StorageArtifactIntegrityError(
                f"{amendment.id}: {artifact} source is not the pinned one"
            )
        if data.count(amendment.old) != 1:
            raise StorageArtifactIntegrityError(
                f"{amendment.id}: old bytes do not occur exactly once"
            )
        data = data.replace(amendment.old, amendment.new, 1)
    return data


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
class StorageArtifact:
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
            "source_sha256": i.source_sha256,
            "sha256": i.sha256,
            "byte_length": i.byte_length,
            "line_count": i.line_count,
            "statement_count": i.statement_count,
            "sequence_sha256": i.sequence_sha256,
            "schema": i.schema,
        }


def load_storage_artifacts() -> tuple[StorageArtifact, ...]:
    """Read and verify both packaged artifacts, in composition order."""
    return tuple(verify_artifact_bytes(_read(identity), identity) for identity in STORAGE_ARTIFACTS)


def _read(identity: SqlArtifactIdentity) -> bytes:
    try:
        return resources.files(__package__).joinpath(identity.resource).read_bytes()
    except FileNotFoundError as exc:
        raise StorageArtifactIntegrityError(f"missing successor artifact {identity.name}") from exc


def verify_artifact_bytes(data: bytes, identity: SqlArtifactIdentity) -> StorageArtifact:
    """Return the verified artifact for ``data`` or raise ``StorageArtifactIntegrityError``."""
    if not data:
        raise StorageArtifactIntegrityError(f"missing successor artifact {identity.name}: no bytes")
    digest = hashlib.sha256(data).hexdigest()
    if digest != identity.sha256 or len(data) != identity.byte_length:
        raise StorageArtifactIntegrityError(
            f"{identity.name} bytes changed: sha256 {digest} ({len(data)} bytes), "
            f"expected {identity.sha256} ({identity.byte_length} bytes)"
        )
    if data.count(b"\n") != identity.line_count or not data.endswith(b"\n"):
        raise StorageArtifactIntegrityError(f"{identity.name} line structure changed")
    try:
        statements = split_statements(data.decode("utf-8"))
    except (UnicodeDecodeError, SqlSplitError) as exc:
        raise StorageArtifactIntegrityError(
            f"{identity.name} is not complete statements: {exc}"
        ) from exc
    sequence = sequence_digest(statements)
    if len(statements) != identity.statement_count or sequence != identity.sequence_sha256:
        raise StorageArtifactIntegrityError(
            f"{identity.name} statement sequence {sequence} ({len(statements)} statements) is "
            f"not pinned {identity.sequence_sha256} ({identity.statement_count})"
        )
    return StorageArtifact(identity=identity, sql=data, statements=statements)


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
                raise StorageArtifactIntegrityError(
                    f"deferred body check {check.function} no longer matches its statement"
                )
            return check
    return None


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"
