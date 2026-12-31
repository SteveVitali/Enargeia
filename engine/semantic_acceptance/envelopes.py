"""The exact accepted envelope of each assertion, read back from its stored rows (D201
``AcceptedAssertionEnvelope``; ADR-285 §6, ADR-286 §4).

Nothing here is remembered from the act: the proposal, identity, commit, group and retention come
from the database, both digests are computed again by the one codec, and a stored row that
contradicts another is refused, never repaired. A group is read complete or refused: its rows are
compared with the stored content its change accepted.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Final

from engine.canonical_commits import (
    ChangeProposal,
    CommitRefusal,
    conforms,
    decode_proposal,
    read_group,
)
from engine.canonical_content import MANIFEST_KIND, ContentLimits
from engine.codec import CodecError, VersionRef, encode, owner_digest
from engine.schemas import D201
from engine.semantic_rules import freeze

from .accepted_content import (
    ChangeContent,
    change_content,
    change_lineage,
    fits_digest,
    require_complete,
)
from .accepted_rows import ENVELOPE, extent_id_of, semantic_digest, support_state
from .dependencies import edges_by_child, stated_dependencies, stored_dependencies
from .projection import VALUE_COLUMNS, extent_columns, stated
from .records import ASSERTION, AcceptedAssertion, AssertionIdentity, Connection, refuse, require

RECORD_PROFILE: Final = "accepted-assertion-record/1"
RETENTION_KIND: Final = "retention_policy"
_MIRRORED: Final = ("scope_id", "known_from", "source_record_id", "predicate_id",
                    "predicate_version", "polarity", "origin", "activation_id",
                    "activation_version", "semantic_digest")  # fmt: skip
_EXTENT: Final = ("shape", "domain", "precision", "lower_state", "upper_state", "bounds",
                  "uncertainty_reason", "timezone_basis", "native_literal")  # fmt: skip
_COLUMNS: Final[Mapping[str, str]] = {
    **{name: f"v.{name}" for name in ("assertion_id", "version", "scope_id", "known_from",
                                      "proposal_effect_id", "proposal_body", "semantic_digest",
                                      "retention_ref")},
    **{name: f"i.{name}" for name in ("projection_status", "value_state", "support_state",
                                      "conflict_group", "valid_extent_id", *VALUE_COLUMNS)},
    "decimal_value": "i.decimal_value::text",
    **{f"extent_{name}": f"x.{name}" for name in _EXTENT},
    "mirrored": " AND ".join(f"v.{n} IS NOT DISTINCT FROM i.{n}" for n in _MIRRORED)
    + " AND v.entity_id IS NOT DISTINCT FROM i.subject_id",
}  # fmt: skip
_ROWS: Final = (
    "SELECT " + ", ".join(f"({c})" for c in _COLUMNS.values())
    + " FROM engine_p2.commit_group_member m JOIN engine_p2.assertion_version v"
    " ON v.scope_id = m.scope_id AND v.known_from = m.knowledge_sequence"
    " LEFT JOIN engine_p2.assertion_index i"
    " ON i.assertion_id = v.assertion_id AND i.version = v.version"
    " LEFT JOIN engine_p2.temporal_extent x ON x.extent_id = i.valid_extent_id"
    " WHERE m.group_id = %s AND (%s::text IS NULL OR v.assertion_id = %s)"
    ' ORDER BY v.assertion_id COLLATE "C", v.version COLLATE "C"'
).encode()  # fmt: skip


def stated_retention(proposal: Mapping[str, Any], scope_id: str) -> tuple[str, str]:
    """The ID and version of the retention policy the scope's participant stores under: the one
    its ``store`` use binding names."""
    participants = proposal["attempt"]["participants"]
    bindings = [b for p in participants if p["scope_id"] == scope_id
                for b in p["current_policy_bindings"] if b["gate_act"] == "store"]  # fmt: skip
    named = {(b["retention_ref"]["id"], b["retention_ref"]["version"]) for b in bindings}
    require(len(named) == 1, "retention_not_one", "invalid", scope_id)
    return named.pop()


def _retention(conn: Connection, change: ChangeProposal, scope_id: str) -> VersionRef:
    """That policy exactly, as registered: F1 gives its ID and version, the artifact its digest.
    A body kept beside the digest must have it. No accepted row keeps the digest itself, so an
    artifact whose body and digest were both replaced is not noticed (D-DATA02D-9)."""
    policy_id, version = stated_retention(change.body(), scope_id)
    name = f"{policy_id} {version}"
    row = conn.execute(
        b"SELECT digest, digest_subject, body FROM engine_p2.artifact_version WHERE kind = %s"
        b" AND artifact_id = %s AND version = %s AND scope_id = ANY(%s)",
        (RETENTION_KIND, policy_id, version, list(change.readable_scopes)),
    ).fetchone()
    if row is None:
        raise refuse("retention_unregistered", "unavailable", name)
    digest, subject, body = row
    require(fits_digest(subject, body, digest), "retention_artifact_differs", "unavailable", name)
    return VersionRef(RETENTION_KIND, policy_id, version, str(digest))


def read_accepted(
    conn: Connection, tenant_id: str, group_id: str, limits: ContentLimits | None = None
) -> tuple[AcceptedAssertion, ...] | None:
    """Every accepted assertion of the tenant's commit group, by ID: complete, or refused.
    ``None``: absent, or another tenant's (the same answer). ``limits``: what reading its content
    may consume, those of the validator that accepted it."""
    stored = _change(conn, tenant_id, group_id)
    if stored is None:
        return None
    change, cuts = stored
    found = _rows(conn, change, group_id, None)
    content = ChangeContent({})
    if change.references["proposed_content_manifest"].kind == MANIFEST_KIND:
        content = change_content(conn, change, limits or ContentLimits())
    require_complete(found, content, cuts, group_id)
    return _with_dependencies(conn, change, group_id, None, found)


def accepted_lineage(
    conn: Connection, tenant_id: str, group_id: str
) -> tuple[VersionRef, tuple[Mapping[str, Any], ...]] | None:
    """The lineage manifest of the tenant's commit group and its edges, exactly as accepted,
    whatever content the group has. A registration of native handles has another manifest, which
    states no edge. ``None``: absent, or another tenant's (the same answer)."""
    stored = _change(conn, tenant_id, group_id)
    if stored is None:
        return None
    change = stored[0]
    named = change.references["lineage_manifest"]
    if change.references["proposed_content_manifest"].kind != MANIFEST_KIND:
        return named, ()
    return named, tuple(change_lineage(conn, change)["edges"])


def read_accepted_assertion(
    conn: Connection, tenant_id: str, identity: AssertionIdentity
) -> AcceptedAssertion | None:
    """One accepted assertion, or ``None`` (absent, or another tenant's: the same answer). It says
    nothing of the rest of its group."""
    row = conn.execute(
        b"SELECT m.group_id FROM engine_p2.assertion_version v"
        b" JOIN engine_p2.commit_group_member m ON m.scope_id = v.scope_id"
        b" AND m.knowledge_sequence = v.known_from WHERE v.assertion_id = %s AND v.version = %s",
        (identity.assertion_id, identity.version),
    ).fetchone()
    group_id = None if row is None else str(row[0])
    stored = None if group_id is None else _change(conn, tenant_id, group_id)
    if stored is None or group_id is None:
        return None
    name = identity.assertion_id
    found = _rows(conn, stored[0], group_id, name)
    found = _with_dependencies(conn, stored[0], group_id, name, found)
    return next((a for a in found if a.identity == identity), None)


def _with_dependencies(
    conn: Connection, change: ChangeProposal, group_id: str, assertion_id: str | None,
    found: tuple[AcceptedAssertion, ...],
) -> tuple[AcceptedAssertion, ...]:  # fmt: skip
    """``found``, each with its dependencies, whose rows are exactly those that its body and the
    lineage manifest state."""
    if not found:
        return ()
    edges = edges_by_child(change_lineage(conn, change)["edges"])
    stated = {}
    for a in found:
        mine = edges.get((ASSERTION, a.identity.assertion_id, a.identity.version), ())
        body = a.envelope()["proposal"]
        stated[a.identity] = stated_dependencies(a.identity, body, mine, a.scope_id)
    most = sum(map(len, stated.values())) + 1  # one more shows that there is one too many
    stored = stored_dependencies(conn, group_id, assertion_id, most)
    same = all(sorted(stored.get(i, ())) == list(rows) for i, rows in stated.items())
    require(same and stored.keys() <= stated.keys(), "accepted_dependencies_differ", "unavailable",
            group_id)  # fmt: skip
    return tuple(replace(a, dependencies=stated[a.identity]) for a in found)


def _change(
    conn: Connection, tenant_id: str, group_id: str
) -> tuple[ChangeProposal, dict[str, int]] | None:
    """The one change the group accepted, as every member scope keeps it, and their commits."""
    group = read_group(conn, tenant_id, group_id)
    if group is None:
        return None
    kept = dict(
        conn.execute(
            b"SELECT scope_id, proposal_body FROM engine_p2.change_set WHERE group_id = %s",
            (group_id,),
        ).fetchall()
    )
    cuts = dict(group.members)
    require(bool(cuts) and set(kept) == set(cuts), "accepted_change_missing", "unavailable",
            group_id)  # fmt: skip
    try:
        change = decode_proposal(next(iter(kept.values())))
        same = len({encode(body) for body in kept.values()}) == 1
    except (CommitRefusal, CodecError):
        raise refuse("accepted_change_differs", "unavailable", group_id) from None
    require(same and change.group_id == group_id, "accepted_change_differs", "unavailable",
            group_id)  # fmt: skip
    return change, cuts


def _rows(
    conn: Connection, change: ChangeProposal, group_id: str, assertion_id: str | None
) -> tuple[AcceptedAssertion, ...]:
    retained: dict[str, VersionRef] = {}
    found = []
    for values in conn.execute(_ROWS, (group_id, assertion_id, assertion_id)).fetchall():
        row = dict(zip(_COLUMNS, values, strict=True))
        scope = str(row["scope_id"])
        if scope not in retained:
            retained[scope] = _retention(conn, change, scope)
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


def _assertion(row: Mapping[str, Any], group_id: str, retention: VersionRef) -> AcceptedAssertion:
    identity = AssertionIdentity(row["assertion_id"], row["version"])
    name = f"{identity.assertion_id} {identity.version}"
    body, cut = row["proposal_body"], (row["scope_id"], row["known_from"])
    require(row["retention_ref"] == retention.id, "accepted_retention_differs", "unavailable", name)
    envelope = envelope_of(identity, body, cut, group_id, retention)
    require(row["semantic_digest"] == envelope["semantic_digest"], "accepted_digest_differs",
            "unavailable", name)  # fmt: skip
    require(row["mirrored"] is True and _indexed(row, body), "accepted_index_differs",
            "unavailable", name)  # fmt: skip
    return AcceptedAssertion(identity, row["proposal_effect_id"], *cut, row["projection_status"],
                             freeze(envelope))  # fmt: skip


def _indexed(row: Mapping[str, Any], body: Mapping[str, Any]) -> bool:
    """Whether what the index says of ``body`` is ``body``'s. That the registry kept a value out of
    the index (``native_only`` where the body alone would be lossless) is taken as stated."""
    most, status = stated(body), row["projection_status"]
    held = most.columns if status == "lossless" else {}
    extent = extent_columns(body["valid_extent"])
    extent_id = None if extent is None else extent_id_of(row["semantic_digest"])
    return (
        status in (most.status, "native_only")
        and (status != "lossless" or extent is not None)
        and row["value_state"] == most.value_state
        and all(row[c] == held.get(c) for c in VALUE_COLUMNS)
        and row["support_state"] == support_state(body)
        and row["conflict_group"] == body["conflict_group"]
        and row["valid_extent_id"] == extent_id
        and all(row[f"extent_{c}"] == (extent or {}).get(c) for c in _EXTENT)
    )
