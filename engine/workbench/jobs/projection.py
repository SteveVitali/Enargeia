"""The E201 documents of the job and root-budget reads, projected from the kernel's snapshots.

Every document is built from one consistent read of the installed rows
(``engine.execution``'s ``read_*``); nothing here decides or writes. The shapes are the packet's:
``JobInspection`` (the job's G4 ``JobSpec`` with its current sidecar state, its current
``Lease``, its latest ``Attempt`` documents, its root's G4 ``BudgetLedger``, its effect and an
``Operation`` presentation of the job), the G4 ``BudgetLedger`` and the E201 ``HistoryEntry``.

Readings (ADR-125 §4): a job's ``JobSpec`` document is immutable and records the admitted state,
so the projected ``spec.state`` is the current sidecar state (the G4 bridge: the sidecar is the
authority); the lease ``holder_id`` is the claiming attempt (the kernel records no other holder
identity); journal documents are referenced by their unversioned document identity (they carry
no native version, and none is fabricated); a job's ``effects`` lists its one logical effect
(effect key, logical request fingerprint, its state from the job and its latest attempt, and the
attempt documents as receipts).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.execution import JobState, JobView, JournalEntry, LedgerView

from ..commands import Ref, presentation_state
from ..registration import GrantScope
from ..resources import digest_of, wire_time

G4: Final = "urn:enargeia:schema:G4:1.0.0"
J1: Final = "urn:enargeia:schema:J1:1.0.0"
JobView = JobView
LedgerView = LedgerView
JournalEntry = JournalEntry
# The job journal's actor when no command of the caller caused the entry.
SYSTEM_ACTOR: Final = "job worker"
OTHER_ACTOR: Final = "another principal"


def job_ref(view: JobView) -> Ref:
    """The job's current head: its state, current fence, attempts and cancellation generation.

    The version changes with every transition the kernel commits; the digest binds them.
    """
    head = job_head(view)
    version = f"{view.state}.f{head['fence']}.a{view.attempts}.g{view.cancellation.generation}"
    return Ref(G4, "G4.JobSpec", view.job_id, version, digest_of(head))


def job_etag(view: JobView) -> str:
    return digest_of(job_head(view))


def job_head(view: JobView) -> dict[str, Any]:
    lease = view.lease
    return {
        "job_id": view.job_id,
        "state": view.state,
        "fence": lease.fence if lease.current_job_id == view.job_id else 0,
        "attempts": view.attempts,
        "next_attempt_at": None
        if view.next_attempt_at is None
        else wire_time(view.next_attempt_at),
        "cancellation_generation": view.cancellation.generation,
        "cancelled": view.cancellation.cancelled,
    }


def ledger_ref(view: LedgerView) -> Ref:
    ledger = view.ledger
    stored = ledger.to_json()
    version = f"r{len(ledger.reservations)}.u{len(ledger.unknown)}.{wire_time(view.updated_at)}"
    return Ref(G4, "G4.BudgetLedger", ledger.ledger_id, version, digest_of(stored))


def document_ref(entry: JournalEntry) -> Ref:
    uri = J1 if entry.record_type.startswith("J1.") else G4
    return Ref(uri, entry.record_type, entry.document_id)


def reservation_ref(reservation_id: str) -> Ref:
    return Ref(G4, "G4.BudgetReservation", reservation_id)


def budget_ledger(view: LedgerView) -> dict[str, Any]:
    """The G4 ``BudgetLedger`` of a root ledger (``authority_to_increase`` is always false)."""
    ledger = view.ledger
    return {
        "ledger_id": ledger.ledger_id,
        "root_job_id": ledger.root_job_id,
        "approved_limits": ledger.limits.to_json(),
        "spent": ledger.spent.to_json(),
        "reserved": ledger.reserved.to_json(),
        "unknown_reservations": sorted(ledger.unknown),
        "last_updated_at": wire_time(view.updated_at),
        "effect_certainty": ledger.certainty,
        "authority_to_increase": False,
    }


def latest_attempts(entries: Sequence[JournalEntry]) -> list[dict[str, Any]]:
    """Each attempt's latest document body (an outcome or reclaim supersedes its claim)."""
    latest: dict[str, dict[str, Any]] = {}
    for entry in entries:
        latest[str(entry.body["attempt_id"])] = dict(entry.body)
    return sorted(latest.values(), key=lambda body: int(body["ordinal"]))


def lease(
    view: JobView, attempts: Sequence[dict[str, Any]], now: datetime
) -> dict[str, Any] | None:
    """The job's current G4 ``Lease``, or ``None`` when no claim of this job is current."""
    current = view.lease
    if current.current_job_id != view.job_id or current.claim_state == "idle" or not attempts:
        return None
    claim = attempts[-1]
    until = current.lease_until
    if current.claim_state == "revoked":
        status = "revoked"
    elif until is None or until <= now:
        status = "expired"
    else:
        status = "active"
    return {
        "lease_key": view.lease_key,
        "job_id": view.job_id,
        "holder_id": str(claim["attempt_id"]),
        "fence": current.fence,
        "claimed_at": str(claim["started_at"]),
        "expires_at": wire_time(until) if until is not None else str(claim["started_at"]),
        "cancel_generation": current.claimed_cancel_generation,
        "status": status,
    }


_EFFECT_BY_STATE: Final[Mapping[str, str]] = {
    "succeeded": "committed",
    "running": "reserved",
    "cancel_requested": "reserved",
    "reconciliation_hold": "unknown",
}


def effect_state(view: JobView, attempts: Sequence[dict[str, Any]]) -> str:
    """``absent`` before any attempt; ``committed`` once succeeded; ``reserved`` while an
    attempt holds the reservation; ``unknown`` in a reconciliation hold; otherwise the latest
    attempt's known no-effect outcome is ``failed`` (a stopped job) or ``absent`` (queued)."""
    if view.state in _EFFECT_BY_STATE:
        return _EFFECT_BY_STATE[view.state]
    if not attempts:
        return "absent"
    queued: tuple[JobState, ...] = ("ready", "retry_wait", "waiting")
    return "absent" if view.state in queued else "failed"


def effects(
    view: JobView, attempts: Sequence[dict[str, Any]], documents: Sequence[JournalEntry]
) -> list[dict[str, Any]]:
    return [
        {
            "effect_key": view.effect_key,
            "fingerprint": view.logical_fingerprint,
            "state": effect_state(view, attempts),
            "receipt_refs": [document_ref(e).wire() for e in documents][:1000],
        }
    ]


def progress(view: JobView) -> dict[str, Any]:
    return {
        "completed": view.attempts,
        "total": view.max_attempts,
        "unit": "attempt",
        "basis_ref": None,
    }


def job_operation(
    view: JobView, attempts: Sequence[dict[str, Any]], actions: list[dict[str, Any]]
) -> dict[str, Any]:
    """The ``Operation`` presentation of a job (not a command receipt): the job's own
    identity, its exact G4 state as ``producer_state``, attempt progress, its original root,
    its successful result (if any) and the next permitted operations."""
    results = [
        Ref(G4, "G4.AttemptResult", str(a["result_ref"])).wire()
        for a in attempts
        if a.get("result_ref") is not None and a.get("effect_state") in COMPLETED
    ]
    return {
        "operation_id": "arch_c11_2",
        "command_id": str(view.spec["authority_ref"]),
        "target_ref": job_ref(view).wire(),
        "job_id": view.job_id,
        "state": presentation_state(view.state),
        "producer_state": view.state,
        "progress": progress(view),
        "budget_root_id": view.root_ledger_id,
        "result_refs": results,
        "failure": None,
        "next_actions": actions,
        "status_url": f"/v1/engine/jobs/{view.job_id}",
        "audit_ref": Ref(G4, "G4.JobSpec", view.spec_document_id).wire(),
        "etag": job_etag(view),
    }


COMPLETED: Final = ("committed", "observed_complete")


def job_inspection(
    view: JobView,
    documents: Sequence[JournalEntry],
    ledger: LedgerView,
    actions: list[dict[str, Any]],
    now: datetime,
) -> dict[str, Any]:
    """The E201 ``JobInspection`` of one job."""
    bodies = latest_attempts(documents)
    return {
        "spec": {**view.spec, "state": view.state},
        "lease": lease(view, bodies, now),
        "attempts": bodies[-1000:],
        "budget": budget_ledger(ledger),
        "effects": effects(view, bodies, documents),
        "operation": job_operation(view, bodies, actions),
    }


def resource_state(
    ref: Ref,
    etag: str,
    lifecycle: str,
    grant: GrantScope,
    now: datetime,
    actions: list[dict[str, Any]],
    links: list[dict[str, str]],
    omissions: Sequence[str] = (),
) -> dict[str, Any]:
    return {
        "ref": ref.wire(),
        "etag": etag,
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": actions,
        "links": links,
    }


def job_links(view: JobView) -> list[dict[str, str]]:
    links = [
        {"rel": "history", "operation_id": "arch_c11_3", "resource_id": view.job_id},
        {"rel": "attempts", "operation_id": "arch_c11_9", "resource_id": view.job_id},
        {"rel": "effects", "operation_id": "arch_c11_10", "resource_id": view.job_id},
        {"rel": "budget", "operation_id": "arch_c12_2", "resource_id": view.root_ledger_id},
    ]
    if view.parent_job_id is not None:
        links.append(
            {"rel": "parent", "operation_id": "arch_c11_2", "resource_id": view.parent_job_id}
        )
    return links


def ledger_links(view: LedgerView) -> list[dict[str, str]]:
    ledger_id = view.ledger.ledger_id
    return [
        {"rel": "history", "operation_id": "arch_c12_3", "resource_id": ledger_id},
        {"rel": "ledger", "operation_id": "arch_c12_4", "resource_id": ledger_id},
        {"rel": "root_job", "operation_id": "arch_c11_2", "resource_id": view.ledger.root_job_id},
    ]


Actor = Callable[[str], tuple[str, str] | None]


def _attempt_action(entry: JournalEntry) -> tuple[str, list[Ref]]:
    body = entry.body
    ordinal = body["ordinal"]
    reservation = reservation_ref(str(body["budget_reservation_ref"]))
    if entry.revision == "claim":
        return f"attempt {ordinal} claimed at fence {body['fence']}", [reservation]
    if entry.revision == "reclaimed":
        return f"attempt {ordinal} reclaimed: outcome unknown, reservation kept", [reservation]
    failure = body.get("failure_class")
    effect = str(body["effect_state"]).replace("_", " ")
    outstanding = [reservation] if body["effect_state"] == "handoff_unknown" else []
    return (
        f"attempt {ordinal} finished: {effect}" + (f" ({failure})" if failure else ""),
        outstanding,
    )


def _cancellation_action(entry: JournalEntry) -> str:
    generation = entry.body["generation"]
    if not entry.body["cancelled"]:
        return "cancellation scope opened"
    return f"cancellation scope cancelled (generation {generation})"


def history(entries: Sequence[JournalEntry], actor: Actor) -> list[dict[str, Any]]:
    """The HistoryEntry list of a job or ledger journal, in write order.

    ``actor(authority_ref)`` answers ``(actor_display, operation_id)`` for a cancellation
    caused by the reader's own retained command (else ``None``: another principal's or an
    unretained command, shown without naming it)."""
    rows: list[dict[str, Any]] = []
    for sequence, entry in enumerate(entries, start=1):
        outstanding: list[Ref] = []
        display, operation = SYSTEM_ACTOR, "job_worker"
        if entry.record_type == "G4.Attempt":
            action, outstanding = _attempt_action(entry)
        elif entry.record_type == "G4.CancellationScope":
            action = _cancellation_action(entry)
            if entry.body["cancelled"]:
                own = actor(str(entry.body["authority_ref"]))
                display, operation = own if own is not None else (OTHER_ACTOR, "arch_c11_6")
        elif entry.record_type == "G4.JobSpec":
            parent = entry.body.get("parent_job_id")
            action = f"job {entry.body['job_id']} admitted ({entry.body['state']})" + (
                f", child of {parent}: one child_jobs unit charged" if parent else ""
            )
            display, operation = "admitting owner", "job_admission"
        elif entry.record_type == "G4.Limits":
            action = "root ledger opened with approved limits"
            display, operation = "admitting owner", "job_admission"
        else:
            action = f"{entry.record_type} revision {entry.body.get('revision')} recorded"
            display, operation = "budget owner", "arch_c12_5"
        rows.append(
            {
                "sequence": sequence,
                "at": wire_time(entry.created_at),
                "actor_display": display,
                "action": action[:256],
                "before_ref": None,
                "after_ref": document_ref(entry).wire(),
                "operation_id": operation,
                "evidence_refs": [document_ref(entry).wire()],
                "outstanding_obligation_refs": [r.wire() for r in outstanding],
            }
        )
    return rows
