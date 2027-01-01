"""The accepted rows of one change: ``engine_p2.assertion_version``, the authority, and the index
rows derived from it (``index_rows``; canonical §11.3; ADR-285 §§4-5, ADR-286 §§5-6, ADR-316).

The proposal is stored as it was accepted, its ``knowledge_commit`` null. What acceptance adds
(identity, scope, commit, digests, retention) is in the other columns only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import psycopg

from engine.codec import encode
from engine.schemas import C202

from .index_rows import IndexedAssertion, insert, resolve_body, semantic_digest, write_rows
from .records import AssertionIdentity, Connection, refuse, require


@dataclass(frozen=True, slots=True)
class Provenance:
    """What every row of one change shares."""

    validator_digest: str
    retention_id: str
    lineage_id: str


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
    resolved = resolve_body(conn, body)
    digest = semantic_digest(identity, body)
    activation = body["activation_ref"]
    require(not _held(conn, identity.assertion_id), "identifier_conflict", "conflict",
            "an assertion identity is in use")  # fmt: skip
    is_source = subject["kind"] == "source_record"
    insert(conn, b"engine_p2.assertion_version", {
        "assertion_id": identity.assertion_id, "version": identity.version,
        "scope_id": cut[0], "known_from": cut[1],
        "proposal_effect_id": body["effect_id"], "proposal_body": encode(body).decode("utf-8"),
        "schema_digest": C202.sha256, "semantic_digest": digest,
        "validator_digest": provenance.validator_digest,
        "activation_id": activation["id"], "activation_version": activation["version"],
        "retention_ref": provenance.retention_id, "subject_kind": subject["kind"],
        "source_record_id": subject["id"] if is_source else None,
        "entity_id": None if is_source else subject["id"],
        "predicate_id": predicate["id"], "predicate_version": predicate["version"],
        "polarity": body["polarity"], "origin": body["origin"],
    })  # fmt: skip
    write_rows(
        conn, IndexedAssertion(identity, *cut, provenance.lineage_id), body, digest, resolved
    )


def _held(conn: Connection, assertion_id: str) -> bool:
    """Whether any version of the identity is stored, whoever holds it. A further version of an
    accepted assertion replaces it, which needs its closure's owner (ADR-285 §4)."""
    query = b"SELECT 1 FROM engine_p2.assertion_version WHERE assertion_id = %s LIMIT 1"
    return conn.execute(query, (assertion_id,)).fetchone() is not None


__all__ = ["Provenance", "write_assertion"]
