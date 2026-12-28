"""The E201-EVAL wire documents: the ``ResourceState`` of a frame, label, metric policy, split
policy, rubric and authored artifact, a frame's workload ``StatusDocument``, their refs and their
immutable history.

A **frame**'s state names its lifecycle (``draft``, ``frozen``, ``rejected``) and, as omissions,
why a draft cannot be frozen as it stands (``freeze_blocked:<code>``), a partial frozen denominator
(``frame_partial``), every stratum below its minimum (``stratum_inconclusive:<cell>``) and every
cited evidence item of its labels the reader may not read now
(``evidence_inaccessible:<label>:<pointer>``, never dropped). Its workload progress counts the
frozen frame's labeled included opportunities against all included ones (``total`` is null until
the frame is frozen: no denominator is guessed). A **metric policy** with an undefined gating
threshold is a ``draft`` (``threshold_undefined:<pointer>``, ``partial``); a **split policy**
whose contamination check failed is ``failed`` and names each violating group. History is
immutable, in order, each entry naming the operation that made it; another principal is a
tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    FRAME_KIND,
    LABEL_KIND,
    METRIC_KIND,
    RUBRIC_KIND,
    SPLIT_KIND,
    Event,
    RecordState,
    Version,
    gating_thresholds_undefined,
)
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

AUTHOR_ROLE: Final = "evaluation author"
FREEZER_ROLE: Final = "evaluation freezer"
LABELER_ROLE: Final = "evaluation labeler"
ADJUDICATOR_ROLE: Final = "evaluation adjudicator"
_READ_OF: Final = {
    FRAME_KIND: "e201_evaluation_frames_read",
    LABEL_KIND: "e201_evaluation_labels_read",
    METRIC_KIND: "e201_evaluation_metric_policies_get",
    SPLIT_KIND: "e201_evaluation_split_policies_get",
    RUBRIC_KIND: "e201_evaluationrubric_inspect",
}


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a recorded ref (every ref this owner records carries its schema URI)."""
    version, digest = raw.get("version"), raw.get("digest")
    return Ref(
        str(raw["schema_uri"]),
        str(raw["kind"]),
        str(raw["id"]),
        None if version is None else str(version),
        None if digest is None else str(digest),
    )


def etag(state: RecordState) -> str:
    return f'"{str(state.head.ref["digest"])[:32]}-{len(state.events)}"'


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def metric_omissions(state: RecordState) -> list[str]:
    return [f"threshold_undefined:{p}" for p in gating_thresholds_undefined(state.head.body())]


def split_omissions(state: RecordState) -> list[str]:
    derived = state.derived or {}
    return [f"contamination_failed:{key}" for key in derived.get("violating_group_keys", ())]


def frame_omissions(state: RecordState, blockers: Sequence[str]) -> list[str]:
    omissions = [f"freeze_blocked:{code}" for code in blockers]
    frozen = state.frozen
    if frozen is not None:
        if frozen["denominator"]["completeness"] != "complete_in_frame":
            omissions.append("frame_partial")
        omissions += [
            f"stratum_inconclusive:{cell['cell_id']}"
            for cell in frozen["strata"]
            if cell["state"] != "sufficient"
        ]
    return omissions


def resource_state(
    state: RecordState,
    grant: GrantScope,
    operations: Catalog,
    now: datetime,
    *,
    omissions: Sequence[str],
    actions: Sequence[dict[str, Any]],
    links: Sequence[dict[str, str]] = (),
) -> dict[str, Any]:
    return {
        "ref": wire_ref(state.head.ref).wire(),
        "etag": etag(state),
        "lifecycle": state.lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": list(actions),
        "links": list(links),
    }


def record_actions(state: RecordState, grant: GrantScope, operations: Catalog) -> list[Any]:
    """A metric policy, split policy or rubric is immutable: its action is a new record."""
    post = {
        METRIC_KIND: "e201_evaluation_metric_policies_post",
        SPLIT_KIND: "e201_evaluation_split_policies_post",
        RUBRIC_KIND: "e201_evaluationrubric_propose",
    }
    return [action(operations, grant, post[state.kind], None, AUTHOR_ROLE)]


def frame_actions(
    state: RecordState, grant: GrantScope, operations: Catalog, blockers: Sequence[str]
) -> list[dict[str, Any]]:
    if state.lifecycle == "draft":
        blocked = blockers[0] if blockers else None
        return [action(operations, grant, "e201_evaluation_frames_decide", blocked, FREEZER_ROLE)]
    if state.lifecycle == "frozen":
        return [action(operations, grant, "e201_evaluation_labels_create", None, LABELER_ROLE)]
    return [action(operations, grant, "e201_evaluation_frames_create", None, AUTHOR_ROLE)]


def frame_links(state: RecordState) -> list[dict[str, str]]:
    return [
        _link("frame", "e201_evaluation_frames_read", state.record_id),
        _link("history", "e201_eval_3", state.record_id),
    ]


def status_document(
    state: RecordState,
    resource: dict[str, Any],
    labeled: int,
) -> dict[str, Any]:
    """The E201 ``StatusDocument`` of one frame as a workload."""
    body = state.head.body()
    related = [body[m] for m in (
        "opportunity_manifest_ref", "strata_policy_ref", "split_policy_ref",
        "inclusion_rules_ref", "exclusion_rules_ref", "contamination_check_ref",
    )]  # fmt: skip
    frozen = state.frozen
    obligations: list[Any] = []
    total = None
    if frozen is not None:
        related += [frozen["rubric_ref"], frozen["metric_policy_ref"]]
        obligations = list(frozen["remaining_obligation_refs"])
        total = frozen["denominator"]["included"]
    progress = {
        "completed": labeled if frozen is not None else 0,
        "total": total,
        "unit": "opportunity",
        "basis_ref": wire_ref(state.head.ref).wire(),
    }
    return {
        "state": resource,
        "kind": "EvaluationFrameWorkload",
        "related_refs": [wire_ref(r).wire() for r in related],
        "evidence_refs": [wire_ref(d["ref"]).wire() for d in state.decisions],
        "progress": progress,
        "latest_operation_id": state.events[-1].operation_id if state.events else None,
        "obligation_refs": [wire_ref(r).wire() for r in obligations],
    }


def authored_document(version: Version, reader: GrantScope, key: DigestKey) -> dict[str, Any]:
    """The E201 ``AuthoredDocument`` of one authored-kind version."""
    return {
        "kind": str(version.ref["kind"]),
        "artifact_ref": wire_ref(version.ref).wire(),
        "body": version.body(),
        "created_at": wire_time(version.recorded_at),
        "author_id": actor_display(version.author_id, reader, key),
        "previous_ref": None if version.previous is None else wire_ref(version.previous).wire(),
    }


def history(events: Sequence[Event], reader: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order."""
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
        for event in events
    ]


def read_link(state: RecordState) -> dict[str, str]:
    return _link("self", _READ_OF[state.kind], state.record_id)
