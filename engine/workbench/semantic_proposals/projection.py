"""The SEM-C04, join and SEM-C12 wire documents: each record's E201 ``ResourceState``, its E201
ref, its immutable history and an extension draft's E201 ``AuthoredDocument``.

A **mapping proposal**'s state names its exact head, its owner lifecycle (``draft``,
``proposed``, ``reviewed``, ``needs_evidence``, ``rejected``; never active) and, as omissions,
every edge's unresolved meaning, every unmapped selector and every abstaining edge; its actions
are revise, propose, join diagnostics (always blocked: no diagnostic executor, D-SEM01C-3) and the
shared review decision. A **joinability proposal**'s state names its lifecycle
(``opportunity_only`` is inspectable, never reviewable) and an unknown cardinality or time as
omissions. An **approved join contract**'s state is ``approved_schema`` with the omission
``pair_truth_not_reviewed``: it reviews relation-schema admissibility only. An **extension
draft**'s state names its lifecycle and the ontology owner's adjudication; its actions are revise
and decide. History is immutable, in order, each entry naming the operation that made it; another
principal is a tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any, Final

from engine.review_decisions import DECISION_KIND, DECISION_SCHEMA
from engine.security import DigestKey
from engine.semantic_proposals import (
    CONTRACT_KIND,
    EXTENSION_KIND,
    JOIN_KIND,
    MAPPING_KIND,
    SCHEMA_URI,
    Event,
    RecordState,
    e201_ref,
)

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

REVIEW: Final = "sem_review_decisions_create"
_C202: Final = "urn:enargeia:design:phase2:C202:contracts:1"
_SCHEMA_OF: Final = {
    **{kind: SCHEMA_URI[kind] for kind in (MAPPING_KIND, JOIN_KIND, CONTRACT_KIND)},
    EXTENSION_KIND: SCHEMA_URI[EXTENSION_KIND],
    DECISION_KIND: DECISION_SCHEMA,
    "SemanticEvidenceView": f"{_C202}#/$defs/SemanticEvidenceView",
}
_MAPPING_OPERATION: Final = {
    "created": "sem_c04_4",
    "revised": "sem_c04_5",
    "proposed": "sem_c04_6",
    "review": REVIEW,
}
_JOIN_OPERATION: Final = {"created": "e201_semantic_join_proposals_post", "review": REVIEW}
_EXTENSION_OPERATION: Final = {
    "created": "sem_c12_4",
    "revised": "sem_c12_5",
    "review": "sem_c12_6",
    "registered": "sem_c12_6",
}
DIAGNOSTICS_BLOCKED: Final = "diagnostic_executor_unavailable"


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a C202 ``ArtifactRef`` of a kind this owner renders, or of an E201
    ``Ref`` already; any other kind is refused (503: no schema URI is invented for it)."""
    if "schema_uri" in raw:
        return Ref(str(raw["schema_uri"]), str(raw["kind"]), str(raw["id"]),
                   str(raw["version"]), str(raw["digest"]))  # fmt: skip
    schema = _SCHEMA_OF.get(str(raw.get("kind")))
    if schema is None:
        raise CommandRefusal("current_authority_unknown", 503, "record_kind_unknown")
    return Ref(schema, str(raw["kind"]), str(raw["id"]), str(raw["version"]), str(raw["digest"]))


def etag(state: RecordState) -> str:
    digest = str(state.head.ref["digest"])[:32]
    return f'"{digest}-{len(state.events)}-{len(state.all_decisions)}"'


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def _state(
    state: RecordState,
    grant: GrantScope,
    now: datetime,
    omissions: Sequence[str],
    actions: list[dict[str, Any]],
    links: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "ref": wire_ref(state.head.ref).wire(),
        "etag": etag(state),
        "lifecycle": state.lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [o[:256] for o in omissions],
        "actions": actions,
        "links": links,
    }


def mapping_state(
    state: RecordState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    body = state.head.document()
    omissions = [f"unmapped:{s}" for s in body["unmapped_selectors"]]
    for edge in body["edges"]:
        omissions += [f"unresolved:{edge['edge_id']}" for _ in edge["unresolveds"][:1]]
        if edge["target_predicate_ref"] is None:
            omissions.append(f"abstains:{edge['edge_id']}")
    draft = None if state.lifecycle == "draft" else f"proposal_{state.lifecycle}"
    proposed = None if state.lifecycle == "proposed" else f"proposal_{state.lifecycle}"
    role = "semantic mapping author"
    return _state(
        state,
        grant,
        now,
        omissions,
        [
            action(operations, grant, "sem_c04_5", None, role),
            action(operations, grant, "sem_c04_6", draft, role),
            action(operations, grant, "sem_c04_7", DIAGNOSTICS_BLOCKED, role),
            action(operations, grant, REVIEW, proposed, "semantic reviewer"),
        ],
        [_link("history", "sem_c04_3", state.record_id)],
    )


def join_state(
    state: RecordState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    body = state.head.document()
    omissions = [
        f"{name}_unknown"
        for name in ("cardinality", "temporal_predicate")
        if body[name] == "unknown"
    ]
    if state.lifecycle == "opportunity_only":
        omissions.append("opportunity_only")
    proposed = None if state.lifecycle == "proposed" else f"proposal_{state.lifecycle}"
    return _state(
        state, grant, now, omissions,
        [action(operations, grant, REVIEW, proposed, "semantic reviewer")], [],
    )  # fmt: skip


def contract_state(state: RecordState, grant: GrantScope, now: datetime) -> dict[str, Any]:
    return _state(state, grant, now, ["pair_truth_not_reviewed"], [], [])


def extension_state(
    state: RecordState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    omissions = [] if state.adjudication is None else [f"adjudication:{state.adjudication}"]
    closed = None if state.lifecycle != "registered" else "extension_registered"
    decided = closed or (None if state.lifecycle == "draft" else f"extension_{state.lifecycle}")
    role = "ontology owner"
    return _state(
        state,
        grant,
        now,
        omissions,
        [
            action(operations, grant, "sem_c12_5", closed, "semantic extension author"),
            action(operations, grant, "sem_c12_6", decided, role),
        ],
        [_link("history", "sem_c12_3", state.record_id)],
    )


def authored_document(
    state: RecordState, version: Any, reader: GrantScope, key: DigestKey
) -> dict[str, Any]:
    """The E201 ``AuthoredDocument`` of one extension draft version."""
    index = state.versions.index(version)
    previous = None if index == 0 else e201_ref(state.versions[index - 1].ref)
    return {
        "kind": EXTENSION_KIND,
        "artifact_ref": e201_ref(version.ref),
        "body": version.document(),
        "created_at": wire_time(version.recorded_at),
        "author_id": actor_display(version.author_id, reader, key),
        "previous_ref": previous,
    }


def history(state: RecordState, reader: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """The record's own events and the decisions recorded on its versions (the separate
    append-only authority), merged in time order and numbered in that order."""
    operation_of = {
        MAPPING_KIND: _MAPPING_OPERATION,
        JOIN_KIND: _JOIN_OPERATION,
        EXTENSION_KIND: _EXTENSION_OPERATION,
    }[state.kind]
    decided = [
        Event(
            0,
            datetime.fromisoformat(str(d["decided_at"]).replace("Z", "+00:00")),
            str(d["reviewer_id"]),
            f"review:{d['decision']}",
            d["subject_ref"],
            d["subject_ref"],
            (d["artifact"],),
        )
        for d in state.all_decisions
    ]
    merged = sorted([*state.events, *decided], key=lambda e: e.at)
    entries = []
    for i, event in enumerate(replace(e, sequence=n + 1) for n, e in enumerate(merged)):
        entries.append(
            {
                "sequence": i + 1,
                "at": wire_time(event.at),
                "actor_display": actor_display(event.actor_id, reader, key),
                "action": event.action,
                "before_ref": None if event.before is None else wire_ref(event.before).wire(),
                "after_ref": None if event.after is None else wire_ref(event.after).wire(),
                "operation_id": operation_of[event.action.split(":", 1)[0]],
                "evidence_refs": [wire_ref(e).wire() for e in event.evidence],
                "outstanding_obligation_refs": [],
            }
        )
    return entries
