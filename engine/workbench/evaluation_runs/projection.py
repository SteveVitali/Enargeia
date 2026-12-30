"""The SEM-C07 charter and evaluation wire documents: their E201 ``ResourceState``, refs and
immutable history.

A charter's state names its exact head (``EvaluationCharter`` ref, version = revision); its one
action is a revision under the caller's exact permission. An evaluation's state names its exact
C202 ``EvaluationBinding``, the run's lifecycle and the omissions the read must keep naming (the
current reliance reasons, the BR-PROOF read states, the duties a lock left owed and
``milestone_readout_unavailable``), with its lock and invalidation actions and why each is blocked
for this caller now. Its ETag changes with either act and when a lock is recorded as ended.
Every omission and blocking reason fits the wire's 256 characters (``bounded_omission``).
Another principal in history is a tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_runs import (
    ArmOutcome,
    CharterState,
    HistoryEvent,
    RunState,
    bounded_omission,
)
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import E201, action, actor_display, wire_time

ROLE: Final = "evaluation charter author"
LOCK_ROLE: Final = "independent evaluation reviewer"
INVALIDATE_ROLE: Final = "evaluation operator"


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a recorded ref (an ``ArtifactRef`` names its kind's E201 home)."""
    version, digest = raw.get("version"), raw.get("digest")
    return Ref(
        str(raw.get("schema_uri", E201)),
        str(raw["kind"]),
        str(raw["id"]),
        None if version is None else str(version),
        None if digest is None else str(digest),
    )


def etag(ref: Mapping[str, Any]) -> str:
    return f'"{str(ref["digest"])[:32]}-{ref["version"]}"'


def evaluation_etag(outcome: ArmOutcome) -> str:
    """The evaluation's validator: its binding's until a lock or invalidation is recorded, then
    that act's own record's (a lock recorded as ended has its own)."""
    if outcome.invalidation is not None:
        return etag(outcome.invalidation.control.ref)
    if outcome.lock is None:
        return etag(outcome.binding.ref)
    held = etag(outcome.lock.review.ref)
    return f'{held[:-1]}-ended"' if outcome.lock.ended else held


def evaluation_heads(outcome: ArmOutcome) -> tuple[Ref, ...]:
    """The exact C202 binding, then the latest ``StudyReadout`` version if the run had one."""
    head = outcome.head_readout
    refs = (outcome.binding.ref,) if head is None else (outcome.binding.ref, head.ref)
    return tuple(wire_ref(ref) for ref in refs)


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def charter_state(
    charter: CharterState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    head = charter.head.ref
    return {
        "ref": wire_ref(head).wire(),
        "etag": etag(head),
        "lifecycle": "current",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [],
        "actions": [action(operations, grant, "sem_c07_12", None, ROLE)],
        "links": [
            _link("history", "sem_c07_10", charter.charter_id),
            _link("charter", "sem_c07_9", charter.charter_id),
        ],
    }


def evaluation_state(
    run: RunState,
    outcome: ArmOutcome,
    grant: GrantScope,
    now: datetime,
    omissions: Sequence[str],
    operations: Catalog,
    lock_blocked: str | None,
) -> dict[str, Any]:
    binding = outcome.binding
    identifier = str(binding.ref["id"])
    heads = evaluation_heads(outcome)
    ended = None if outcome.invalidation is None else "evaluation_invalidated"
    lifecycle = run.state if outcome.lock is None else "locked"
    blocked = None if lock_blocked is None else bounded_omission(lock_blocked)
    return {
        "ref": wire_ref(binding.ref).wire(),
        "etag": evaluation_etag(outcome),
        # A result current reliance invalidates now is served as ``invalidated`` (SP-READ); an
        # ended lock always names the ``invalidated:`` reason that ended it.
        "lifecycle": (
            "invalidated" if any(o.startswith("invalidated:") for o in omissions) else lifecycle
        ),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(dict.fromkeys(bounded_omission(o) for o in omissions)),
        "actions": [
            action(operations, grant, "sem_c07_6", blocked, LOCK_ROLE, heads),
            action(operations, grant, "sem_c07_7", ended, INVALIDATE_ROLE, heads),
        ],
        "links": [
            _link("history", "sem_c07_3", identifier),
            _link("evaluation", "sem_c07_2", identifier),
            _link("readout", "e201_eval_5", identifier),
        ],
    }


def history(
    events: Sequence[HistoryEvent], reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order."""
    return [
        {
            "sequence": index,
            "at": wire_time(event.at),
            "actor_display": actor_display(event.actor_id, reader, key),
            "action": event.event,
            "before_ref": None,
            "after_ref": wire_ref(event.ref).wire(),
            "operation_id": event.operation_id,
            "evidence_refs": [wire_ref(r).wire() for r in event.evidence],
            "outstanding_obligation_refs": [wire_ref(r).wire() for r in event.obligations],
        }
        for index, event in enumerate(events, start=1)
    ]
