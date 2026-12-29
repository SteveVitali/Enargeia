"""The SEM-C06/SEM-C13 task wire documents: the E201 ``ResourceState`` of a task and of its
operation, their E201 refs and their immutable history.

A task's state names its exact head (``TaskInvocation`` ref, version = revision), its
lifecycle as an exact G4 job state (``ready``, ``running``, ``cancel_requested``, ``retry_wait``,
``succeeded``, ``cancelled``, ``dead_letter``, ``reconciliation_hold``), the semantic result status
as an omission (``status:<status>``), that cost is never zero when unknown (``cost_unknown`` when an
attempt's spend is unknown), the milestone states the read guard names and whether the outcome
awaits reconciliation (``partial``). Its actions are cancel and retry under the caller's exact
permission, blocked by the head's state; retry is offered for a task held only because its
admission answer was lost, which it reconciles, and blocked with the kernel's reason when the task's
budget root admits no new attempt (``root_closed``). History is immutable, in order, each entry
naming the operation that made it; another principal is a tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey
from engine.semantic_tasks import TERMINAL as TERMINAL
from engine.semantic_tasks import Event, TaskState

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

ROLE: Final = "semantic task author"


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a recorded E201 ref (every ref this owner records carries one)."""
    version, digest = raw.get("version"), raw.get("digest")
    return Ref(
        str(raw["schema_uri"]),
        str(raw["kind"]),
        str(raw["id"]),
        None if version is None else str(version),
        None if digest is None else str(digest),
    )


def etag(task: TaskState) -> str:
    return f'"{str(task.ref["digest"])[:32]}-{task.ref["version"]}"'


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def omissions(task: TaskState, pending: Sequence[str]) -> list[str]:
    found = [*pending]
    if task.status is not None:
        found.append(f"status:{task.status}")
    if task.state == "reconciliation_hold":
        found.append("outcome_unknown")
    if any(a.cash_used is None and a.used is not None for a in task.attempts) or (
        task.state == "reconciliation_hold"
    ):
        found.append("cost_unknown")
    return found


def resource_state(
    task: TaskState,
    grant: GrantScope,
    operations: Catalog,
    now: datetime,
    *,
    pending: Sequence[str] = (),
    operation: bool = False,
) -> dict[str, Any]:
    cancel_blocked = {
        "reconciliation_hold": "outcome_unknown",
        "cancel_requested": "cancel_already_requested",
    }.get(task.state, "task_terminal" if task.state in TERMINAL else None)
    # Retry admits a new attempt of a retryable failure, and reconciles a task held only because
    # its admission answer was lost (the same admission again): both are offered (ADR-244 §4),
    # unless the kernel's budget root admits no new attempt: blocked with its reason (ADR-245 §1).
    retry_blocked = (
        None
        if task.admission_unknown
        else task.root_closed
        if task.state == "retry_wait" and task.status == "failed_transient"
        else ("outcome_unknown" if task.state == "reconciliation_hold" else "task_not_retryable")
    )
    held = omissions(task, pending)
    return {
        "ref": wire_ref(task.ref).wire(),
        "etag": etag(task),
        "lifecycle": task.state,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial"
        if task.state == "reconciliation_hold" or pending
        else "available",
        "omissions": held,
        "actions": [
            action(operations, grant, "sem_c06_6", cancel_blocked, ROLE),
            action(operations, grant, "sem_c13_5", retry_blocked, ROLE),
        ],
        "links": [
            _link("history", "sem_c13_3" if operation else "sem_c06_3", task.task_id),
            _link("task", "sem_c06_2", task.task_id),
            _link("operation", "sem_c13_2", task.task_id),
            _link("attempts", "sem_c13_6", task.task_id),
            _link("trace", "sem_c13_7", task.task_id),
        ],
    }


def history(events: Sequence[Event], reader: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """The task's events as E201 ``HistoryEntry`` values, in order."""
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
