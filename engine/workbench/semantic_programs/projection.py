"""The SEM-C05 program wire documents: a compiled program's E201 ``ResourceState``, its E201
refs, its target head and its immutable history.

A program is one immutable version: its state names its exact ref and digest (the ETag), the
lifecycle ``compiled`` (a compile never activates), and, when its compile no longer holds now
(judged again at every read), the omission ``stale:<code>`` with availability ``partial``; unknown
authority is never ``available`` (the owner answers 503, and 403 for a use a dependency's
owner withholds, before any document is served; ADR-204 §1). It links its
history; it offers no action (a changed dependency is a new compile, never an edit).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey
from engine.semantic_programs import SCHEMA_URI as PROGRAM_SCHEMA_URI
from engine.semantic_programs import ProgramState
from engine.semantic_proposals import SCHEMA_URI as PROPOSAL_SCHEMA_URI
from engine.semantic_proposals import RecordState

from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import actor_display, wire_time

_SCHEMA_OF: Final = {**PROPOSAL_SCHEMA_URI, **PROGRAM_SCHEMA_URI}


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a C202 ``ArtifactRef`` of a kind this owner renders; any other kind is
    refused (503: no schema URI is invented for it)."""
    schema = _SCHEMA_OF.get(str(raw.get("kind")))
    if schema is None:
        raise CommandRefusal("current_authority_unknown", 503, "record_kind_unknown")
    return Ref(schema, str(raw["kind"]), str(raw["id"]), str(raw["version"]), str(raw["digest"]))


def etag(state: ProgramState) -> str:
    return f'"{str(state.compiled.program.ref["digest"])[:32]}-1"'


def proposal_etag(state: RecordState) -> str:
    """The compile target's transport head: the proposal head's digest, its own events and the
    decisions recorded on it (a revision or a review changes it)."""
    digest = str(state.head.ref["digest"])[:32]
    return f'"{digest}-{len(state.events)}-{len(state.all_decisions)}"'


def resource_state(state: ProgramState, grant: GrantScope, now: datetime) -> dict[str, Any]:
    omissions = [] if state.stale is None else [f"stale:{state.stale}"[:256]]
    if state.unknown:
        omissions.append("current_authority_unknown")
    program = state.compiled.program
    return {
        "ref": wire_ref(program.ref).wire(),
        "etag": etag(state),
        "lifecycle": "compiled",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": [],
        "links": [
            {"rel": "history", "operation_id": "sem_c05_3", "resource_id": program.record_id}
        ],
    }


def history(state: ProgramState, reader: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """The program's own immutable events (one per compile), in order."""
    return [
        {
            "sequence": event.sequence,
            "at": wire_time(event.at),
            "actor_display": actor_display(event.actor_id, reader, key),
            "action": event.action,
            "before_ref": None if event.before is None else wire_ref(event.before).wire(),
            "after_ref": None if event.after is None else wire_ref(event.after).wire(),
            "operation_id": event.operation_id,
            "evidence_refs": [wire_ref(e).wire() for e in event.evidence],
            "outstanding_obligation_refs": [],
        }
        for event in state.compiled.program.events
    ]
