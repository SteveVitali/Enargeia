"""The SEM-C02 and SEM-C03 wire documents: a profile's and a package's E201 ``ResourceState``,
their E201 refs and their immutable history.

A **profile**'s state names its exact head version, the owner's lifecycle of that version
(``draft``, ``proposed``, ``reviewed``, ``needs_evidence``, ``rejected``; never active), and as
omissions every required unresolved and every contradicted claim and an authored review snapshot
that differs from the lifecycle; its actions are revise, propose and the shared review decision.
A **package**'s state names its exact head, its lifecycle (``draft``, ``proposed``, ``retired``)
and, as omissions, its retirement and the searched-space limits of its latest retrieval; its
actions are revise, propose, retire and retrieve. History is immutable, in order, each entry
naming the operation that made it; another principal is a tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any, Final

from engine.review_decisions import DECISION_KIND, DECISION_SCHEMA
from engine.security import DigestKey
from engine.semantic_intake import VIEW_KIND, VIEW_SCHEMA_URI
from engine.semantic_knowledge import (
    PACKAGE_KIND,
    PACKAGE_SCHEMA_URI,
    PROFILE_KIND,
    PROFILE_SCHEMA_URI,
    Event,
    PackageState,
    ProfileState,
)

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

_SCHEMA_OF: Final = {
    PROFILE_KIND: PROFILE_SCHEMA_URI,
    PACKAGE_KIND: PACKAGE_SCHEMA_URI,
    VIEW_KIND: VIEW_SCHEMA_URI,
    DECISION_KIND: DECISION_SCHEMA,
}
# The operation that made each history action (by its prefix).
_PROFILE_OPERATION: Final = {
    "created": "sem_c02_4",
    "revised": "sem_c02_5",
    "proposed": "sem_c02_6",
}
_PACKAGE_OPERATION: Final = {
    "created": "sem_c03_4",
    "revised": "sem_c03_5",
    "proposed": "sem_c03_6",
    "retired": "sem_c03_7",
    "retrieved": "sem_c03_8",
}
REVIEW: Final = "sem_review_decisions_create"


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a recorded E201 ``Ref`` or of a C202 ``ArtifactRef`` of a kind this
    owner renders; any other kind is refused (503: no schema URI is invented for it)."""
    if "schema_uri" in raw:
        version, digest = raw.get("version"), raw.get("digest")
        return Ref(
            str(raw["schema_uri"]),
            str(raw["kind"]),
            str(raw["id"]),
            None if version is None else str(version),
            None if digest is None else str(digest),
        )
    schema = _SCHEMA_OF.get(str(raw.get("kind")))
    if schema is None:
        raise CommandRefusal("current_authority_unknown", 503, "record_kind_unknown")
    return Ref(schema, str(raw["kind"]), str(raw["id"]), str(raw["version"]), str(raw["digest"]))


def profile_etag(state: ProfileState) -> str:
    return f'"{str(state.head.ref["digest"])[:32]}-{len(state.events)}-{len(state.decisions)}"'


def package_etag(state: PackageState) -> str:
    return f'"{str(state.head.ref["digest"])[:32]}-{len(state.events)}"'


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def profile_state(
    state: ProfileState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    body = state.head.document()
    omissions = [f"unresolved:{c}" for c in body["required_unresolved_claims"]]
    omissions += [
        f"contradicted:{c['claim_id']}" for c in body["claims"] if c["basis"] == "contradicted"
    ]
    if body["review_state"] != state.lifecycle:
        omissions.append(f"authored_review_state:{body['review_state']}")
    draft = None if state.lifecycle == "draft" else f"profile_{state.lifecycle}"
    proposed = None if state.lifecycle == "proposed" else f"profile_{state.lifecycle}"
    role = "semantic profile author"
    return {
        "ref": wire_ref(state.head.ref).wire(),
        "etag": profile_etag(state),
        "lifecycle": state.lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": omissions,
        "actions": [
            action(operations, grant, "sem_c02_5", None, role),
            action(operations, grant, "sem_c02_6", draft, role),
            action(operations, grant, REVIEW, proposed, "semantic reviewer"),
        ],
        "links": [_link("history", "sem_c02_3", state.profile_id)],
    }


def package_state(
    state: PackageState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    retired = "package_retired" if state.lifecycle == "retired" else None
    omissions = ["retired"] if retired else []
    if state.retrievals:
        omissions += state.retrievals[-1].omissions()
    draft = retired or (None if state.lifecycle == "draft" else f"package_{state.lifecycle}")
    role = "domain knowledge owner"
    return {
        "ref": wire_ref(state.head.ref).wire(),
        "etag": package_etag(state),
        "lifecycle": state.lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": omissions,
        "actions": [
            action(operations, grant, "sem_c03_5", retired, role),
            action(operations, grant, "sem_c03_6", draft, role),
            action(operations, grant, "sem_c03_7", retired, role),
            action(operations, grant, "sem_c03_8", retired, "semantic task author"),
        ],
        "links": [_link("history", "sem_c03_3", state.package_id)],
    }


def history(
    events: Sequence[Event], operation_of: Mapping[str, str], reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order."""
    entries = []
    for event in events:
        before = None if event.before is None else wire_ref(event.before).wire()
        after = None if event.after is None else wire_ref(event.after).wire()
        entries.append(
            {
                "sequence": event.sequence,
                "at": wire_time(event.at),
                "actor_display": actor_display(event.actor_id, reader, key),
                "action": event.action,
                "before_ref": before,
                "after_ref": after,
                "operation_id": operation_of[event.action.split(":", 1)[0]],
                "evidence_refs": [wire_ref(e).wire() for e in event.evidence],
                "outstanding_obligation_refs": [],
            }
        )
    return entries


def profile_history(
    state: ProfileState, reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    """The profile's own events and the review decisions recorded on its versions (the separate
    append-only authority), merged in time order and numbered in that order."""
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
    numbered = [replace(e, sequence=i + 1) for i, e in enumerate(merged)]
    return history(numbered, _PROFILE_OPERATION | {"review": REVIEW}, reader, key)


def package_history(
    state: PackageState, reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    return history(state.events, _PACKAGE_OPERATION, reader, key)
