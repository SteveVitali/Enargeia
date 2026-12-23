"""The C201-UI08/UI09/UI11 wire documents: refresh schedule, acquisition run and evidence states,
their history, and the exact producer documents each read returns.

A **schedule**'s E201 ``ResourceState`` names its exact head (E201 ``ScheduleDraft`` URI, kind
``RefreshSchedule``), its lifecycle (``active``/``paused``) and the decisive fields as omissions
and links: ``overdue:<seconds>`` when the latest due slot waits beyond ``max_lag_seconds``,
``missed_slots:<n>`` and ``coalesced_slots:<n>`` (recorded, never observed), ``never_succeeded``
until a run is staged (then a ``last_success`` link to that run), the ``budget_root`` it is
charged to and each run it triggered. A **run**'s state names the exact plan (F2 ``RunPlan``),
its F2 run state as lifecycle, each partition's state and reason, the coverage it supports
(``completeness:<...>``, ``absence:<...>``, ``denominator_unknown``), an attempt held with an
unknown outcome (``outcome_unknown``), a resumed sweep's ``widened_interval`` and a wait for a
``Retry-After`` (``retry_after_pending``); links reach the plan, every partition, attempt,
checkpoint and evidence object, and a linked run's predecessor (``recovered_from``) and successor
(``recovered_by``). An **evidence object**'s state
is ``available`` while its bytes are retained (``not_retained`` otherwise) and links its run and
availability. No source bytes, cursor or validator value is ever projected.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Final

from engine.acquisition import (
    EVIDENCE_KIND,
    RUN_KIND,
    SCHEDULE_KIND,
    SCHEMA_OF,
    Evidence,
    Proposal,
    RunView,
    ScheduleState,
    ScheduleVersion,
)
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, digest_of, wire_time

OWNER_ROLE: Final = "source acquisition"
WITHHELD_OPERATION: Final = "withheld"
SCHEDULE_ACTIONS: Final = ("c201_ui08_5", "c201_ui08_6", "c201_ui08_7", "c201_ui08_8")
RUN_ACTIONS: Final = ("c201_ui09_8", "c201_ui09_9", "c201_ui09_10")
FINISHED: Final = frozenset(
    {
        "staged",
        "accepted_observation",
        "accepted_comparable",
        "partial",
        "failed",
        "quarantined",
        "cancelled",
    }
)


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel[:256], "operation_id": operation_id, "resource_id": resource_id[:256]}


def schedule_ref(version: ScheduleVersion) -> Ref:
    return Ref(
        SCHEMA_OF[SCHEDULE_KIND],
        SCHEDULE_KIND,
        version.schedule_id,
        version.version,
        version.digest,
    )


def run_ref(run: RunView) -> Ref:
    return Ref(SCHEMA_OF[RUN_KIND], RUN_KIND, run.run_id, "1", run.digest)


def evidence_ref(evidence: Evidence) -> Ref:
    return Ref(
        SCHEMA_OF[EVIDENCE_KIND],
        EVIDENCE_KIND,
        evidence.evidence_id,
        "1",
        digest_of(dict(evidence.document)),
    )


def schedule_state(
    state: ScheduleState,
    runs: Sequence[RunView],
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
) -> dict[str, Any]:
    head = state.head
    paused = state.state == "paused"
    blocked = {
        "c201_ui08_6": "schedule_paused" if paused else None,
        "c201_ui08_7": None if paused else "schedule_active",
        "c201_ui08_8": "schedule_paused" if paused else None,
    }
    actions = [
        action(catalog, grant, op, blocked.get(op), OWNER_ROLE, [schedule_ref(head)])
        for op in SCHEDULE_ACTIONS
    ]
    omissions: list[str] = []
    lag = state.lag_seconds(now)
    if lag is not None and lag > head.given.max_lag_seconds:
        omissions.append(f"overdue:{lag}s")
    missed = sum(1 for s in state.slots if s.state == "missed")
    coalesced = sum(1 for s in state.slots if s.state == "coalesced")
    if missed:
        omissions.append(f"missed_slots:{missed}")
    if coalesced:
        omissions.append(f"coalesced_slots:{coalesced}")
    links = [
        _link("history", "c201_ui08_3", state.schedule_id),
        _link("stream", "c201_ui03_2", str(head.given.stream["id"])),
        _link("budget_root", "arch_c12_2", head.given.budget_root_id),
    ]
    staged = [r for r in runs if r.state == "staged"]
    if staged:
        links.append(_link("last_success", "c201_ui09_2", staged[-1].run_id))
    else:
        omissions.append("never_succeeded")
    links += [_link(f"run:{r.state}", "c201_ui09_2", r.run_id) for r in runs[-20:]]
    return {
        "ref": schedule_ref(head).wire(),
        "etag": state.etag,
        "lifecycle": state.state,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": actions,
        "links": links,
    }


def run_blocked(run: RunView, now: datetime) -> dict[str, str | None]:
    """Why each run control is blocked now (``None``: not blocked): the library's own refusals.
    A suspended run can be cancelled and resumed; a recovered run is controlled through its
    linked successor; nothing continues before a ``Retry-After``."""
    unknown = "outcome_unknown" if run.open_attempts else None
    recovered = "run_recovered" if run.children else None
    finished = run.state in FINISHED
    retryable = run.state in ("partial", "failed")
    waiting = (
        "retry_after_pending"
        if run.not_before is not None and now < run.not_before and run.state != "suspended"
        else None
    )
    return {
        "c201_ui09_8": recovered or ("run_finished" if finished else None),
        "c201_ui09_9": unknown or recovered or ("run_finished" if finished else None) or waiting,
        "c201_ui09_10": unknown
        or recovered
        or (None if retryable else f"run_{run.state}")
        or waiting,
    }


def run_state(run: RunView, grant: GrantScope, catalog: Catalog, now: datetime) -> dict[str, Any]:
    blocked = run_blocked(run, now)
    actions = [
        action(catalog, grant, op, blocked[op], OWNER_ROLE, [run_ref(run)]) for op in RUN_ACTIONS
    ]
    omissions = [
        f"partition:{pid.rsplit('/', 1)[-1]}:{state}" + (f":{reason}" if reason else "")
        for pid, state, reason in run.partition_states
        if state != "validated"
    ]
    coverage = run.coverage
    omissions.append(f"completeness:{coverage['completeness']}")
    omissions.append(f"absence:{coverage['absence']}")
    omissions.append("denominator_unknown")
    if run.open_attempts:
        omissions.append("outcome_unknown")
    if run.widened:
        omissions.append("widened_interval")
    if run.reason:
        omissions.append(f"stopped:{run.reason}")
    if run.not_before is not None and now < run.not_before:
        omissions.append("retry_after_pending")
    links = [
        _link("history", "c201_ui09_3", run.run_id),
        _link("plan", "c201_ui09_4", run.run_id),
        _link("stream", "c201_ui03_2", run.stream_id),
        _link("budget_root", "arch_c12_2", run.budget_root_id),
    ]
    if run.schedule_id is not None:
        links.append(_link("schedule", "c201_ui08_2", run.schedule_id))
    if run.parent_run_id is not None:
        links.append(_link("recovered_from", "c201_ui09_2", run.parent_run_id))
    links += [_link("recovered_by", "c201_ui09_2", child) for child in run.children]
    links += [
        _link(f"partition:{p['id'].rsplit('/', 1)[-1]}", "c201_ui09_5", p["id"])
        for p in run.partitions
    ]
    links += [_link(f"attempt:{a['status']}", "c201_ui09_6", a["id"]) for a in run.attempts[-50:]]
    links += [
        _link("checkpoint", "c201_ui09_7", c["envelope"]["id"]) for c in run.checkpoints[-50:]
    ]
    links += [_link("job", "arch_c11_2", job) for job in run.job_ids[-10:]]
    return {
        "ref": run_ref(run).wire(),
        "etag": run.etag,
        "lifecycle": run.state,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available" if run.state == "staged" else "partial",
        "omissions": sorted(set(omissions)),
        "actions": actions,
        "links": links,
    }


def evidence_state(
    evidence: Evidence, retained: bool, grant: GrantScope, now: datetime
) -> dict[str, Any]:
    links = [
        _link("run", "c201_ui09_2", evidence.run_id),
        _link("availability", "c201_ui11_4", evidence.evidence_id),
        _link("history", "c201_ui11_3", evidence.evidence_id),
    ]
    links += [_link("attempt", "c201_ui09_6", a) for a in evidence.document["attempt_refs"]]
    omissions = [] if retained else ["not_retained"]
    return {
        "ref": evidence_ref(evidence).wire(),
        "etag": f'"{evidence.sha256[:32]}"',
        "lifecycle": "available" if retained else "not_retained",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available" if retained else "unavailable",
        "omissions": omissions,
        "actions": [],
        "links": links,
    }


def schedule_history(
    state: ScheduleState,
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> list[dict[str, Any]]:
    versions = {(v.schedule_id, v.version, v.digest): v for v in state.versions}

    def ref(found: tuple[str, str, str] | None) -> dict[str, str] | None:
        return None if found is None else schedule_ref(versions[found]).wire()

    return [
        {
            "sequence": e.sequence,
            "at": wire_time(e.at),
            "actor_display": actor_display(e.actor_id, reader, key),
            "action": e.action,
            "before_ref": ref(e.before),
            "after_ref": ref(e.after),
            "operation_id": receipt(e.command_id) or WITHHELD_OPERATION,
            "evidence_refs": [dict(r) for r in e.basis],
            "outstanding_obligation_refs": [],
        }
        for e in state.events
    ]


def run_history(
    run: RunView, receipt: Callable[[str], str | None], reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    head = run_ref(run).wire()
    return [
        {
            "sequence": e.sequence,
            "at": wire_time(e.at),
            "actor_display": actor_display(e.actor_id, reader, key),
            "action": e.action,
            "before_ref": None if e.sequence == 1 else head,
            "after_ref": head,
            "operation_id": receipt(e.command_id) or WITHHELD_OPERATION,
            "evidence_refs": [dict(r) for r in e.basis],
            "outstanding_obligation_refs": [],
        }
        for e in run.events
    ]


def evidence_history(
    evidence: Evidence,
    proposals: Sequence[Proposal],
    reader: GrantScope,
    key: DigestKey,
    receipt: Callable[[str], str | None],
) -> list[dict[str, Any]]:
    """The capture, then every replay or retention proposal naming the evidence object."""
    ref = evidence_ref(evidence).wire()
    entries = [
        {
            "sequence": 1,
            "at": wire_time(evidence.captured_at),
            "actor_display": "acquisition runs",
            "action": "capture",
            "before_ref": None,
            "after_ref": ref,
            "operation_id": WITHHELD_OPERATION,
            "evidence_refs": [],
            "outstanding_obligation_refs": [],
        }
    ]
    for index, proposal in enumerate(proposals, start=2):
        named = Ref(SCHEMA_OF[proposal.kind], proposal.kind, proposal.proposal_id)
        entries.append(
            {
                "sequence": index,
                "at": wire_time(proposal.recorded_at),
                "actor_display": actor_display(proposal.recorded_by, reader, key),
                "action": f"{proposal.kind} {proposal.state}"[:256],
                "before_ref": ref,
                "after_ref": ref,
                "operation_id": receipt(proposal.command_id) or WITHHELD_OPERATION,
                "evidence_refs": [named.wire()],
                "outstanding_obligation_refs": [],
            }
        )
    return entries
