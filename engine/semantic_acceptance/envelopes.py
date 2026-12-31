"""The exact accepted envelope of each assertion, read back from its stored rows (D201
``AcceptedAssertionEnvelope``; ADR-285 §6).

Nothing here is remembered from the act: the proposal, identity, commit, group and retention come
from the database, both digests are computed again by the one codec, and a stored row that
contradicts another is refused, never repaired.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from engine.canonical_commits import conforms, read_group
from engine.codec import VersionRef, owner_digest
from engine.schemas import D201
from engine.semantic_rules import freeze

from .accepted_rows import ENVELOPE, semantic_digest
from .records import AcceptedAssertion, AssertionIdentity, Connection, refuse, require

RECORD_PROFILE: Final = "accepted-assertion-record/1"
RETENTION_KIND: Final = "retention_policy"
_MIRRORED: Final = ("scope_id", "known_from", "source_record_id", "predicate_id",
                    "predicate_version", "polarity", "origin", "activation_id",
                    "activation_version", "semantic_digest")  # fmt: skip
_ROWS: Final = (
    b"SELECT v.assertion_id, v.version, v.scope_id, v.known_from, v.proposal_effect_id,"
    b" v.proposal_body, v.semantic_digest, v.retention_ref, i.projection_status, ("
    + b" AND ".join(
        b"v.%s IS NOT DISTINCT FROM i.%s" % (name.encode(), name.encode()) for name in _MIRRORED
    )
    + b" AND v.entity_id IS NOT DISTINCT FROM i.subject_id)"
    b" FROM engine_p2.commit_group_member m JOIN engine_p2.assertion_version v"
    b" ON v.scope_id = m.scope_id AND v.known_from = m.knowledge_sequence"
    b" LEFT JOIN engine_p2.assertion_index i"
    b" ON i.assertion_id = v.assertion_id AND i.version = v.version"
    b" WHERE m.group_id = %s AND (%s::text IS NULL OR v.assertion_id = %s)"
    b' ORDER BY v.assertion_id COLLATE "C", v.version COLLATE "C"'
)


def stated_retention(proposal: Mapping[str, Any], scope_id: str) -> tuple[str, str]:
    """The ID and version of the retention policy the scope's participant stores under: the one
    its ``store`` use binding names."""
    participants = proposal["attempt"]["participants"]
    bindings = [b for p in participants if p["scope_id"] == scope_id
                for b in p["current_policy_bindings"] if b["gate_act"] == "store"]  # fmt: skip
    named = {(b["retention_ref"]["id"], b["retention_ref"]["version"]) for b in bindings}
    require(len(named) == 1, "retention_not_one", "invalid", scope_id)
    return named.pop()


def _retention(conn: Connection, proposal: Mapping[str, Any], scope_id: str) -> VersionRef:
    """That policy exactly, as registered: F1 gives its ID and version, the artifact its digest."""
    policy_id, version = stated_retention(proposal, scope_id)
    effect = proposal["effect"]
    readable = sorted({*effect["owning_scope_ids"], *effect["read_scope_ids"]})
    row = conn.execute(
        b"SELECT digest FROM engine_p2.artifact_version WHERE kind = %s AND artifact_id = %s"
        b" AND version = %s AND scope_id = ANY(%s)",
        (RETENTION_KIND, policy_id, version, readable),
    ).fetchone()
    if row is None:
        raise refuse("retention_unregistered", "unavailable", f"{policy_id} {version}")
    return VersionRef(RETENTION_KIND, policy_id, version, str(row[0]))


def read_accepted(
    conn: Connection, tenant_id: str, group_id: str
) -> tuple[AcceptedAssertion, ...] | None:
    """Every accepted assertion of the tenant's commit group, by ID, or ``None`` (absent, or
    another tenant's: the same answer)."""
    return _read(conn, tenant_id, group_id, None)


def read_accepted_assertion(
    conn: Connection, tenant_id: str, identity: AssertionIdentity
) -> AcceptedAssertion | None:
    """One accepted assertion, or ``None`` (absent, or another tenant's: the same answer)."""
    row = conn.execute(
        b"SELECT m.group_id FROM engine_p2.assertion_version v"
        b" JOIN engine_p2.commit_group_member m ON m.scope_id = v.scope_id"
        b" AND m.knowledge_sequence = v.known_from WHERE v.assertion_id = %s AND v.version = %s",
        (identity.assertion_id, identity.version),
    ).fetchone()
    found = None if row is None else _read(conn, tenant_id, str(row[0]), identity.assertion_id)
    return next((a for a in found or () if a.identity == identity), None)


def _read(
    conn: Connection, tenant_id: str, group_id: str, assertion_id: str | None
) -> tuple[AcceptedAssertion, ...] | None:
    if read_group(conn, tenant_id, group_id) is None:
        return None
    proposals = {
        str(scope): body
        for scope, body in conn.execute(
            b"SELECT scope_id, proposal_body FROM engine_p2.change_set WHERE group_id = %s",
            (group_id,),
        ).fetchall()
    }
    retained = {}
    found = []
    for row in conn.execute(_ROWS, (group_id, assertion_id, assertion_id)).fetchall():
        scope = str(row[2])
        if scope not in retained:
            retained[scope] = _retention(conn, proposals[scope], scope)
        found.append(_assertion(row, group_id, retained[scope]))
    return tuple(found)


def envelope_of(
    identity: AssertionIdentity, proposal: Mapping[str, Any], cut: tuple[str, int],
    group_id: str, retention: VersionRef,
) -> dict[str, Any]:  # fmt: skip
    """The D201 ``AcceptedAssertionEnvelope`` of one accepted proposal, both digests computed:
    the semantic one first, since the record digest covers it."""
    envelope: Any = {
        "contract_type": ENVELOPE, "assertion_id": identity.assertion_id,
        "version": identity.version, "proposal": proposal,
        "knowledge_commit": {"scope_id": cut[0], "sequence": cut[1]},
        "semantic_digest": semantic_digest(identity, proposal),
        "retention_ref": retention.to_json(), "acceptance_group_id": group_id,
    }  # fmt: skip
    envelope["record_digest"] = owner_digest(RECORD_PROFILE, envelope).hex
    name = f"{identity.assertion_id} {identity.version}"
    require(conforms(envelope, D201, ENVELOPE), "envelope_invalid", "unavailable", name)
    return dict(envelope)


def _assertion(row: Sequence[Any], group_id: str, retention: VersionRef) -> AcceptedAssertion:
    (assertion_id, version, scope, sequence, effect_id, body, digest, retention_id, status,
     mirrored) = row  # fmt: skip
    identity = AssertionIdentity(assertion_id, version)
    name = f"{assertion_id} {version}"
    require(mirrored is True, "accepted_index_differs", "unavailable", name)
    require(retention_id == retention.id, "accepted_retention_differs", "unavailable", name)
    envelope = envelope_of(identity, body, (scope, sequence), group_id, retention)
    require(digest == envelope["semantic_digest"], "accepted_digest_differs", "unavailable", name)
    return AcceptedAssertion(identity, effect_id, scope, sequence, status, freeze(envelope))
