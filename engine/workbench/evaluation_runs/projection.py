"""The SEM-C07 charter and evaluation wire documents: their E201 ``ResourceState``, refs and
immutable history.

A charter's state names its exact head (``EvaluationCharter`` ref, version = revision); its one
action is a revision under the caller's exact permission. An evaluation's state names its exact
C202 ``EvaluationBinding``, the run's lifecycle and the omissions the read must keep naming (the
current reliance reasons, the BR-PROOF read states and ``milestone_readout_unavailable``); its
lock and invalidation actions are EVAL02C's and are not offered here. Another principal in
history is a tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_runs import ArmOutcome, CharterState, HistoryEvent, RunState
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import E201, action, actor_display, wire_time

ROLE: Final = "evaluation charter author"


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
) -> dict[str, Any]:
    binding = outcome.binding
    identifier = str(binding.ref["id"])
    return {
        "ref": wire_ref(binding.ref).wire(),
        "etag": etag(binding.ref),
        # A result current reliance invalidates now is served as ``invalidated`` (SP-READ).
        "lifecycle": (
            "invalidated" if any(o.startswith("invalidated:") for o in omissions) else run.state
        ),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": [],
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
            "evidence_refs": [],
            "outstanding_obligation_refs": [],
        }
        for index, event in enumerate(events, start=1)
    ]
