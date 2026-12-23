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
finished attempt documents as receipts: a claim records that an attempt began, not an outcome).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final
from urllib.parse import quote

from engine.execution import JobState, JobView, JournalEntry, LedgerView, Usage

from ..commands import Ref, presentation_state
from ..registration import GrantScope
from ..resources import digest_of, wire_time

G4: Final = "urn:enargeia:schema:G4:1.0.0"
J1: Final = "urn:enargeia:schema:J1:1.0.0"
# The job journal's actor when no command of the caller caused the entry.
SYSTEM_ACTOR: Final = "job worker"
OTHER_ACTOR: Final = "another principal"
# A budget decision's recorded authority, unnamed (a principal ID is never disclosed).
BUDGET_AUTHORITY: Final = "the decision's recorded authority"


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


# The most attempts and receipt references one inspection shows (E201 ``JobInspection``).
SHOWN_MAX: Final = 1000
ATTEMPTS_TRUNCATED: Final = "attempts_truncated"
RECEIPTS_TRUNCATED: Final = "effect_receipts_truncated"


def inspection_omissions(documents: Sequence[JournalEntry]) -> list[str]:
    """What a job's inspection leaves out: only its latest ``SHOWN_MAX`` attempts and receipts
    are shown (the attempts route pages them all)."""
    found = []
    if len(latest_attempts(documents)) > SHOWN_MAX:
        found.append(ATTEMPTS_TRUNCATED)
    if len(_receipts(documents)) > SHOWN_MAX:
        found.append(RECEIPTS_TRUNCATED)
    return found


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
    attempt holds the reservation; ``unknown`` in a reconciliation hold; ``absent`` for a
    cancelled job (it ends only with no effect: a committed or unknown one is succeeded or held)
    and a queued one; otherwise the latest attempt's known no-effect outcome is ``failed`` (a
    stopped job that owes its failure)."""
    if view.state in _EFFECT_BY_STATE:
        return _EFFECT_BY_STATE[view.state]
    if not attempts:
        return "absent"
    no_effect: tuple[JobState, ...] = ("ready", "retry_wait", "waiting", "cancelled")
    return "absent" if view.state in no_effect else "failed"


def _receipts(documents: Sequence[JournalEntry]) -> list[JournalEntry]:
    """The recorded outcomes among a job's attempt documents (a claim is not one)."""
    return [entry for entry in documents if entry.body.get("finished_at") is not None]


def effects(
    view: JobView, attempts: Sequence[dict[str, Any]], documents: Sequence[JournalEntry]
) -> list[dict[str, Any]]:
    return [
        {
            "effect_key": view.effect_key,
            "fingerprint": view.logical_fingerprint,
            "state": effect_state(view, attempts),
            "receipt_refs": [document_ref(e).wire() for e in _receipts(documents)[-SHOWN_MAX:]],
        }
    ]


def progress(view: JobView) -> dict[str, Any]:
    return {
        "completed": view.attempts,
        "total": view.max_attempts,
        "unit": "attempt",
        "basis_ref": None,
    }


def _problem(
    view: JobView, code: str, status: int, detail: str, following: Sequence[str] = ()
) -> dict[str, Any]:
    return {
        "type": "urn:enargeia:engine:error",
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": view.job_id,
        "operation_id": "arch_c11_2",
        "retryable": False,
        "next_operation_ids": list(following),
        "field_errors": [],
    }


# What one reconciliation lookup reserves and charges in its original root.
LOOKUP_CHARGE: Final = Usage.of(requests=1)


def job_failure(
    view: JobView, attempts: Sequence[dict[str, Any]], ledger: LedgerView, now: datetime
) -> dict[str, Any] | None:
    """The closed Problem of a job that stopped without success, waits on a pending duty or
    cannot be dispatched any more; ``None`` while nothing is owed. It never names the
    authority, payload or result of the job and never offers a retry of an unknown effect."""
    root = ledger.ledger
    spent_attempts = view.attempts >= view.max_attempts
    root_exhausted = root.state(now) == "exhausted"
    exhausted = spent_attempts or root_exhausted
    used = f"{view.attempts} of {view.max_attempts} attempts used"
    if view.state == "reconciliation_hold":
        # A lookup is admitted past the counted limits (operator decision B70), never past the
        # approval's expiry, its wall time or the outstanding bound.
        if not root.admits_past_limit(LOOKUP_CHARGE, now):
            return _problem(
                view, "budget_exhausted", 429,
                f"The effect is unknown ({used}) and the original root admits no reconciliation"
                " lookup (its approval or wall time has ended, or too many reservations are"
                " outstanding): an owned hold, the reservation kept.",
                ("arch_c12_2",),
            )  # fmt: skip
        past = ""
        if root.remaining().counts["requests"] < LOOKUP_CHARGE.counts["requests"]:
            past = (
                " The original root has no request left: the lookup is charged past its limit"
                " and recorded as overspend."
            )
        return _problem(
            view, "outcome_unknown", 503,
            f"The effect is unknown ({used}); a reconciliation is pending and the reservation"
            f" is kept.{past}",
            ("arch_c11_8",),
        )  # fmt: skip
    failure = attempts[-1].get("failure_class") if attempts else None
    last = f"last failure: {failure or 'none recorded'}; {used}"
    if view.state == "dead_letter":
        if failure == "deadline" or view.deadline <= now:
            code, status = "expired", 410
        elif exhausted or failure == "budget":
            code, status = "budget_exhausted", 429
        else:
            code, status = "conflict", 409
        return _problem(
            view, code, status,
            f"Dead letter: stopped without success ({last}). Its required duty stays pending.",
            ("arch_c11_3",),
        )  # fmt: skip
    if view.state == "quarantined":
        return _problem(
            view, "invalid_semantics", 422, f"Quarantined for review ({last}).", ("arch_c11_3",)
        )
    if view.state == "suspended":
        return _problem(
            view, "forbidden", 403, f"Suspended by access or policy ({last}).", ("arch_c11_3",)
        )
    if view.state == "blocked_dependency":
        return _problem(
            view, "dependency_unavailable", 503, "A required dependency failed.", ("arch_c11_3",)
        )
    if view.state in ("waiting", "ready", "retry_wait") and view.deadline <= now:
        return _problem(
            view, "expired", 410,
            f"Pending without dispatch: the job's deadline has passed ({used}).",
            ("arch_c11_3",),
        )  # fmt: skip
    if view.state in ("waiting", "ready", "retry_wait") and exhausted:
        return _problem(
            view, "budget_exhausted", 429,
            f"Pending without dispatch: the attempts or the original root are exhausted ({used}).",
            ("arch_c12_2",),
        )  # fmt: skip
    return None


def status_url(job_id: str) -> str:
    """The job's own read; the route's pattern when an identifier is too long for the field or
    holds a slash or is a dot segment, which no path segment routes (the Operation's ``job_id``
    is what fills it)."""
    url = f"/v1/engine/jobs/{quote(job_id, safe='')}"
    routable = "/" not in job_id and job_id not in (".", "..")  # a client resolves dot segments
    return url if len(url) <= 256 and routable else "/v1/engine/jobs/{id}"


def job_operation(
    view: JobView,
    attempts: Sequence[dict[str, Any]],
    actions: list[dict[str, Any]],
    ledger: LedgerView,
    now: datetime,
) -> dict[str, Any]:
    """The ``Operation`` presentation of a job (not a command receipt): the job's own
    identity, its exact G4 state as ``producer_state``, attempt progress, its original root,
    its successful result (if any) and the next permitted operations.

    A result is listed only once the job has succeeded. A held job (``outcome_unknown``) lists
    none, even when its stopped holder reported a committed effect: that word is not success
    (operator decision B57); its effect is shown as ``unknown`` with the reconcile action."""
    results = [
        Ref(G4, "G4.AttemptResult", str(a["result_ref"])).wire()
        for a in attempts
        if view.state == "succeeded"
        and a.get("result_ref") is not None
        and a.get("effect_state") in COMPLETED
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
        "failure": job_failure(view, attempts, ledger, now),
        "next_actions": actions,
        "status_url": status_url(view.job_id),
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
        "attempts": bodies[-SHOWN_MAX:],
        "budget": budget_ledger(ledger),
        "effects": effects(view, bodies, documents),
        "operation": job_operation(view, bodies, actions, ledger, now),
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


def _attempt_action(entry: JournalEntry) -> str:
    body = entry.body
    ordinal = body["ordinal"]
    if entry.revision == "claim":
        return f"attempt {ordinal} claimed at fence {body['fence']}"
    if entry.revision == "reclaimed":
        return f"attempt {ordinal} reclaimed: outcome unknown, reservation kept"
    failure = body.get("failure_class")
    effect = str(body["effect_state"]).replace("_", " ")
    return f"attempt {ordinal} finished: {effect}" + (f" ({failure})" if failure else "")


def _cancellation_action(entry: JournalEntry) -> str:
    generation = entry.body["generation"]
    if not entry.body["cancelled"]:
        return "cancellation scope opened"
    return f"cancellation scope cancelled (generation {generation})"


def history(
    entries: Sequence[JournalEntry], actor: Actor, reader: GrantScope, root: LedgerView
) -> list[dict[str, Any]]:
    """The HistoryEntry list of a job or ledger journal, in write order.

    ``actor(authority_ref)`` answers ``(actor_display, operation_id)`` for a cancellation
    caused by the reader's own retained command (else ``None``: another principal's or an
    unretained command, shown without naming it). A budget decision's document names no
    command: its actor is its recorded authority, ``you`` for the reader's own principal
    and otherwise unnamed. An attempt's reservation is an outstanding obligation only while
    ``root`` still holds it."""
    rows: list[dict[str, Any]] = []
    for sequence, entry in enumerate(entries, start=1):
        outstanding: list[Ref] = []
        display, operation = SYSTEM_ACTOR, "job_worker"
        if entry.record_type == "G4.Attempt":
            action = _attempt_action(entry)
            reservation = str(entry.body["budget_reservation_ref"])
            if reservation in root.ledger.reservations:
                outstanding = [reservation_ref(reservation)]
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
            own_decision = entry.body.get("authority_ref") == reader.principal_id
            display = "you" if own_decision else BUDGET_AUTHORITY
            operation = "budget_decision_record"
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
