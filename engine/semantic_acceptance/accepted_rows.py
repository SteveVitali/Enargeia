"""The accepted rows of one change: ``engine_p2.assertion_version`` (the authority),
``engine_p2.assertion_index`` and the extent it points at (canonical §11.3; ADR-285 §§4-5,
ADR-286 §§5-6).

The proposal is stored as it was accepted, its ``knowledge_commit`` null. What acceptance adds
(identity, scope, commit, digests, retention) is in the other columns only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.codec import CodecError, encode, owner_digest
from engine.schemas import C202

from .projection import (
    VERSION,
    Predicate,
    Projection,
    extent_columns,
    extent_reason,
    project,
)
from .records import AssertionIdentity, Connection, refuse, require

SEMANTIC_PROFILE: Final = "accepted-assertion-semantic/1"
ENVELOPE: Final = "AcceptedAssertionEnvelope"
SUPPORTED: Final = "supported"
UNRESOLVED: Final = "unresolved"  # contrary evidence is stated; nobody has decided it
# The column must name a projection receipt. No contract defines one and nobody issues one
# (D-DATA02D-8), so the column says so and names no other receipt.
NO_PROJECTION_RECEIPT: Final = f"unissued:{VERSION}"


@dataclass(frozen=True, slots=True)
class Provenance:
    """What every row of one change shares."""

    validator_digest: str
    retention_id: str
    lineage_id: str


def semantic_digest(identity: AssertionIdentity, proposal: Mapping[str, Any]) -> str:
    """D201 ``accepted-assertion-semantic/1`` over exactly {assertion_id, version, proposal}."""
    subject: Any = {"contract_type": ENVELOPE, "assertion_id": identity.assertion_id,
                    "version": identity.version, "proposal": proposal}  # fmt: skip
    try:
        return owner_digest(SEMANTIC_PROFILE, subject).hex
    except CodecError as error:
        raise refuse("assertion_not_exact", "invalid", str(error)) from None


def support_state(body: Mapping[str, Any]) -> str:
    return UNRESOLVED if body["contrary"] else SUPPORTED


def extent_id_of(digest: str) -> str:
    """The valid extent of the assertion whose semantic digest is ``digest``."""
    return f"valid-extent:{digest}"


def write_assertion(
    conn: Connection, identity: AssertionIdentity, body: Mapping[str, Any], cut: tuple[str, int],
    provenance: Provenance,
) -> None:  # fmt: skip
    """Write the rows of one accepted proposal at its owning scope's commit."""
    try:
        _write(conn, identity, body, cut, provenance)
    except psycopg.errors.UniqueViolation:
        raise refuse("identifier_conflict", "conflict", "an assertion identity is in use") from None
    except (psycopg.IntegrityError, psycopg.DataError, psycopg.errors.RaiseException) as error:
        name = type(error).__name__
        raise refuse("accepted_row_refused", "invalid", f"{body['effect_id']}: {name}") from None


def _write(
    conn: Connection, identity: AssertionIdentity, body: Mapping[str, Any], cut: tuple[str, int],
    provenance: Provenance,
) -> None:  # fmt: skip
    predicate, subject = body["predicate"], body["subject"]
    registered = _predicate(conn, predicate)
    is_source = subject["kind"] == "source_record"
    subject_type = _subject_type(conn, subject, predicate)
    if body["object"] is not None:
        kind = _entity_type(conn, body["object"], "object")
        _require_endpoint(conn, b"engine_p2.predicate_range", predicate, kind, "/object")
    digest = semantic_digest(identity, body)
    activation = body["activation_ref"]
    require(not _held(conn, identity.assertion_id), "identifier_conflict", "conflict",
            "an assertion identity is in use")  # fmt: skip
    shared = {
        "assertion_id": identity.assertion_id, "version": identity.version,
        "scope_id": cut[0], "known_from": cut[1],
        "source_record_id": subject["id"] if is_source else None,
        "predicate_id": predicate["id"], "predicate_version": predicate["version"],
        "polarity": body["polarity"], "origin": body["origin"], "semantic_digest": digest,
        "activation_id": activation["id"], "activation_version": activation["version"],
    }  # fmt: skip
    _insert(conn, b"engine_p2.assertion_version", shared | {
        "proposal_effect_id": body["effect_id"], "proposal_body": encode(body).decode("utf-8"),
        "schema_digest": C202.sha256, "validator_digest": provenance.validator_digest,
        "retention_ref": provenance.retention_id, "subject_kind": subject["kind"],
        "entity_id": None if is_source else subject["id"],
    })  # fmt: skip
    projection = project(conn, body, registered)
    extent = extent_columns(body["valid_extent"])
    extent_id = None
    if extent is None:
        missing = extent_reason(body["valid_extent"])
        reason = "; ".join(r for r in (projection.reason, missing) if r)
        status = "native_only" if projection.status == "lossless" else projection.status
        projection = Projection(status, projection.value_state, reason)
    else:
        extent_id = extent_id_of(digest)
        _insert(conn, b"engine_p2.temporal_extent", extent | {"extent_id": extent_id})
    _insert(conn, b"engine_p2.assertion_index", shared | dict(projection.columns) | {
        "subject_id": None if is_source else subject["id"],
        "subject_type": subject_type[0], "subject_type_version": subject_type[1],
        "value_kind": registered.value_kind, "value_state": projection.value_state,
        "valid_extent_id": extent_id, "temporal_role": registered.temporal_role,
        "projection_version": VERSION, "projection_status": projection.status,
        "projection_receipt_ref": NO_PROJECTION_RECEIPT,
        "support_state": support_state(body),
        "conflict_group": body["conflict_group"], "unknown_reason": projection.reason,
        "lineage_ref": provenance.lineage_id,
    })  # fmt: skip


def _insert(conn: Connection, table: bytes, row: Mapping[str, Any]) -> None:
    """Every column name is this module's own literal."""
    names = ", ".join(row).encode("ascii")
    marks = ", ".join(["%s"] * len(row)).encode("ascii")
    statement = b"INSERT INTO " + table + b" (" + names + b") VALUES (" + marks + b")"
    conn.execute(statement, tuple(row.values()))


def _held(conn: Connection, assertion_id: str) -> bool:
    """Whether any version of the identity is stored, whoever holds it. A further version of an
    accepted assertion replaces it, which needs its closure's owner (ADR-285 §4)."""
    query = b"SELECT 1 FROM engine_p2.assertion_version WHERE assertion_id = %s LIMIT 1"
    return conn.execute(query, (assertion_id,)).fetchone() is not None


def _predicate(conn: Connection, ref: Mapping[str, Any]) -> Predicate:
    row = conn.execute(
        b"SELECT value_kind, unit_rule, unit_dimension, allowed_temporal_role"
        b" FROM engine_p2.predicate_revision WHERE predicate_id = %s AND version = %s",
        (ref["id"], ref["version"]),
    ).fetchone()
    if row is None:
        raise refuse("predicate_unregistered", "absent", f"{ref['id']} {ref['version']}")
    return Predicate(*row)


def _subject_type(
    conn: Connection, subject: Mapping[str, Any], predicate: Mapping[str, Any]
) -> tuple[str, str]:
    """The registered type the subject is stored under, which the predicate must accept."""
    if subject["kind"] == "source_record":
        row = conn.execute(
            b"SELECT registered_type, type_version FROM engine_p2.source_subject"
            b" WHERE source_record_id = %s",
            (subject["id"],),
        ).fetchone()
        if row is None:
            raise refuse("subject_unregistered", "absent", str(subject["id"]))
        kind = (str(row[0]), str(row[1]))
    else:
        kind = _entity_type(conn, subject, "subject")
    _require_endpoint(conn, b"engine_p2.predicate_domain", predicate, kind, "/subject")
    return kind


def _entity_type(conn: Connection, entity: Mapping[str, Any], role: str) -> tuple[str, str]:
    """The type of a registered entity, stated exactly as it is registered."""
    row = conn.execute(
        b"SELECT type_id, type_version, identity_scope FROM engine_p2.entity_anchor"
        b" WHERE entity_id = %s",
        (entity["id"],),
    ).fetchone()
    if row is None:
        raise refuse(f"{role}_unregistered", "absent", str(entity["id"]))
    stated = entity["type"]["id"], entity["type"]["version"], entity["identity_scope"]
    require(stated == tuple(row), f"{role}_type_differs", "invalid", str(entity["id"]))
    return str(row[0]), str(row[1])


def _require_endpoint(
    conn: Connection, table: bytes, predicate: Mapping[str, Any], kind: tuple[Any, ...],
    pointer: str,
) -> None:  # fmt: skip
    found = conn.execute(
        b"SELECT 1 FROM " + table + b" WHERE predicate_id = %s AND predicate_version = %s"
        b" AND type_id = %s AND type_version = %s",
        (predicate["id"], predicate["version"], *kind),
    ).fetchone()
    require(found is not None, "predicate_endpoint_differs", "invalid", pointer)


__all__ = [
    "ENVELOPE",
    "Provenance",
    "extent_id_of",
    "semantic_digest",
    "support_state",
    "write_assertion",
]
