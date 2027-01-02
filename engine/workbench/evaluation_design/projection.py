"""The E201-EVAL wire documents: the ``ResourceState`` of a frame, label, metric policy, split
policy, rubric and authored artifact, a frame's workload ``StatusDocument``, their refs and their
immutable history.

A **frame**'s state names its lifecycle (``draft``, ``frozen``, ``rejected``) and, as omissions,
why a draft cannot be frozen as it stands (``freeze_blocked:<code>``), a partial frozen denominator
(``frame_partial``), every stratum below its minimum (``stratum_inconclusive:<cell>``) and every
cited evidence item of the reader's own labels the reader may not read now
(``evidence_inaccessible:<label>:<pointer>``, never dropped; another's label is never named,
ADR-228). Its workload progress counts the
frozen frame's labeled included opportunities against all included ones (``total`` is null until
the frame is frozen: no denominator is guessed). A **metric policy** with an undefined gating
threshold is a ``draft`` (``threshold_undefined:<pointer>``, ``partial``); a **split policy**
whose contamination check failed is ``failed`` and names each violating group. History is
immutable, in order, each entry naming the operation that made it; another principal is a
tenant-scoped pseudonym.

A **frozen frame's corpus** (ADR-226 §2, a reading for the operator: the packet defines no
frozen-frame document, so each member is the nearest exact E201 shape, a ``StatusDocument``) is
served by the workload reads: one ``EvaluationOpportunity`` per enumerated opportunity (its server
ref, which a label cites; the reader's own current labels as related refs, never another's;
``lifecycle`` ``included`` or ``excluded``; each exclusion named by the
rule that decided it, ``excluded_by:<pointer>``, the reason readable at that pointer of the cited
rule set, or ``inclusion_rules_not_met``; its partition, sources and evidence kept, each evidence
item the reader may not read now named, never dropped; progress 1 of 1 once labeled, 0 of 0 when
excluded), one per omitted ref (``omitted``, progress total null), one ``EvaluationPartition`` per
partition (labeled of included members) and one ``EvaluationStratum`` per strata cell in the strata
policy's order (``sufficient``/``inconclusive``; progress count of its minimum). Counting the items
by lifecycle gives the enumerated, excluded and omitted counts; the page's ``completeness`` is the
frozen denominator's.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    CONFIDENCE_KIND,
    FRAME_KIND,
    LABEL_KIND,
    METRIC_KIND,
    PROMOTION_KIND,
    PROTOCOL_KIND,
    RUBRIC_KIND,
    SPLIT_KIND,
    Event,
    RecordState,
    Version,
    confidence_undefined,
    gating_thresholds_undefined,
    promotion_undefined,
    protocol_blockers,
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


def authored_omissions(version: Version) -> list[str]:
    """A confidence method, promotion predicate or study protocol's null value that its act needs
    (a protocol's blockers too): kept null and
    named (``undefined:<pointer>``); the readout or promotion it blocks is its owner's."""
    kind, body = str(version.ref["kind"]), version.body()
    if kind == CONFIDENCE_KIND:
        return [f"undefined:{p}" for p in confidence_undefined(body)]
    if kind == PROMOTION_KIND:
        return [f"undefined:{p}" for p in promotion_undefined(body)]
    if kind == PROTOCOL_KIND:
        # An undecided cap, count or seed (``undefined:``) or an exposed untouched row: kept as
        # authored and named; the run it blocks is its owner's (ADR-230).
        return protocol_blockers(body)
    return []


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
        omissions += [f"undefined:{pointer}" for pointer in frozen["undefined"]]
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


def label_action(grant: GrantScope, operations: Catalog) -> dict[str, Any]:
    """A frozen included opportunity's action: a label citing it."""
    created: dict[str, Any] = action(
        operations, grant, "e201_evaluation_labels_create", None, LABELER_ROLE
    )
    return created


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


def corpus_status(
    frame: RecordState,
    kind: str,
    ref: Mapping[str, Any],
    lifecycle: str,
    grant: GrantScope,
    now: datetime,
    *,
    omissions: Sequence[str] = (),
    actions: Sequence[dict[str, Any]] = (),
    related: Sequence[Mapping[str, Any]] = (),
    evidence: Sequence[Mapping[str, Any]] = (),
    progress: tuple[int, int | None],
    basis: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(state, document)`` of one member of a frozen frame's corpus (module docstring)."""
    wire = wire_ref(ref).wire()
    resource = {
        "ref": wire,
        "etag": f'"{str(ref.get("digest") or ref["id"])[:32]}-{len(frame.events)}"',
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": list(actions),
        "links": [_link("frame", "e201_eval_2", frame.record_id)],
    }
    frame_ref = wire_ref(frame.head.ref).wire()
    completed, total = progress
    document = {
        "state": resource,
        "kind": kind,
        "related_refs": [frame_ref, *(wire_ref(r).wire() for r in related)],
        "evidence_refs": [wire_ref(r).wire() for r in evidence],
        "progress": {
            "completed": completed,
            "total": total,
            "unit": "opportunity",
            "basis_ref": frame_ref if basis is None else wire_ref(basis).wire(),
        },
        "latest_operation_id": frame.events[-1].operation_id,
        "obligation_refs": [],
    }
    return resource, document


def exclusion_omissions(entry: Mapping[str, Any]) -> list[str]:
    """Why a frozen opportunity is excluded: each deciding rule by its pointer into the cited
    rule set (its reason is readable there), and ``inclusion_rules_not_met`` when no inclusion
    held."""
    if entry["disposition"] != "excluded":
        return []
    named = [f"excluded_by:{pointer}" for pointer in entry["exclusion_rules"]]
    if "inclusion_rules_not_met" in entry["exclusion_reasons"]:
        named.insert(0, "inclusion_rules_not_met")
    return named


# The milestone-bound operations a protocol's later duties go through, with the reason each is
# not yet possible on its milestone branch (PROOF03A, ADR-238 §6): the role-chain binding of a run
# or lock (PROOF03D) and the complete-readiness judgement of a claim (PROOF03B) are not connected.
MILESTONE_NEXT: Final = (
    ("sem_c07_4", "milestone_role_chain_unavailable"),
    ("sem_c06_4", "milestone_role_chain_unavailable"),
    ("sem_c07_6", "milestone_role_chain_unavailable"),
    ("sem_c09_5", "complete_readiness_unavailable"),
    ("sem_c09_4", "complete_readiness_unavailable"),
    ("arch_c04_5", "complete_readiness_unavailable"),
)


def milestone_actions(catalog: Catalog, protocol_ref: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The next owner of each later milestone duty: its operation, the catalog's handler owner
    and the typed reason its milestone branch is unsupported now (never shown as available)."""
    prerequisite = wire_ref(protocol_ref).wire()
    return [
        {
            "operation_id": operation_id,
            "state": "unsupported",
            "reason_code": reason,
            "prerequisite_refs": [prerequisite],
            "owner_role": catalog.operation(operation_id).handler,
            "precondition_operation_id": None,
        }
        for operation_id, reason in MILESTONE_NEXT
    ]
