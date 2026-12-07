"""Read-only views of the installed job, lease, root-ledger and journal rows.

Every function runs on the caller's connection inside the caller's transaction (a reader opens
one ``REPEATABLE READ, READ ONLY`` transaction for one consistent snapshot) and returns typed
snapshots. Nothing here writes, locks a row or needs current control: a read never authorizes an
effect, and every positive act still goes through ``transactions`` with its own checks.

Each query is filtered by the caller's visible scopes and tenant, so another scope's or tenant's
job or ledger is never returned and a hidden row looks exactly like a missing one. The immutable
journal (``G4.JobSpec``, ``G4.Limits``, ``G4.CancellationScope`` and ``G4.Attempt`` documents,
plus any ``J1.BudgetDecision`` of a ledger) is returned in database order of its ``created_at``
and document identifier, the order it was written in. The scheduler's due-job and expired-claim
selections live here too: they only choose candidates, and the kernel's claim and reclaim decide.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .budget import RootLedger
from .leases import CancellationScope, LeaseScope
from .transactions import Connection, _job_of, _lock_ledger, _rows
from .vocabulary import CLAIMABLE_STATES, JobState


@dataclass(frozen=True, slots=True)
class JobView:
    """One job's sidecar, its G2 worker-lease projection, its lease scope and cancellation."""

    job_id: str
    scope_id: str
    tenant_id: str | None
    root_ledger_id: str
    cancellation_scope_id: str
    lease_key: str
    parent_job_id: str | None
    state: JobState
    logical_fingerprint: str
    spec: Mapping[str, Any]
    spec_document_id: str
    spec_sha256: str
    attempts: int
    max_attempts: int
    deadline: datetime
    next_attempt_at: datetime | None
    lease: LeaseScope
    cancellation: CancellationScope

    @property
    def kind(self) -> str:
        return str(self.spec["kind"])

    @property
    def effect_key(self) -> str:
        return str(self.spec["effect_key"])


@dataclass(frozen=True, slots=True)
class JournalEntry:
    """One immutable journal document (``revision`` names an attempt document's revision:
    ``claim``, ``outcome`` or ``reclaimed``; ``None`` for every other record)."""

    document_id: str
    record_type: str
    body: Mapping[str, Any]
    body_sha256: str
    created_at: datetime

    @property
    def revision(self) -> str | None:
        if self.record_type != "G4.Attempt":
            return None
        return self.document_id.rsplit("#", 1)[1]


@dataclass(frozen=True, slots=True)
class LedgerView:
    """One root ledger with the identities a reader needs: its approved-limits document, the
    root job's scope and tenant, and when it was last changed."""

    ledger: RootLedger
    limits_document_id: str
    scope_id: str
    tenant_id: str | None
    updated_at: datetime


_FROM = (
    " FROM j1_contract.job j JOIN j1_contract.document d ON d.document_id = j.job_document_id"
    " JOIN g2_contract.worker_lease w ON w.job_id = j.job_id"
    " JOIN j1_contract.lease_scope l ON l.scope_id = j.scope_id AND l.lease_key = j.lease_key"
    " JOIN j1_contract.cancellation_scope c"
    "  ON c.cancellation_scope_id = j.cancellation_scope_id"
    " WHERE j.scope_id = ANY(%s) AND j.tenant_id = %s"
)
_VIEW = (
    "SELECT j.job_id, j.scope_id, j.tenant_id, j.root_ledger_id, j.cancellation_scope_id,"
    " j.lease_key, j.parent_job_id, j.state, j.logical_fingerprint, d.body, d.policy_binding_id,"
    " d.retention_disposition_id, d.document_id, d.body_sha256, w.attempts, w.max_attempts,"
    " w.deadline, w.next_attempt_at, l.current_job_id, l.fence, l.lease_until, l.claim_state,"
    " l.cancellation_scope_id, l.claimed_cancel_generation, c.generation, c.cancelled" + _FROM
)


def _view(row: Sequence[Any]) -> JobView:
    job = _job_of(tuple(row[:12]))
    return JobView(
        job_id=job.job_id,
        scope_id=job.scope_id,
        tenant_id=job.tenant_id,
        root_ledger_id=job.root_ledger_id,
        cancellation_scope_id=job.cancellation_scope_id,
        lease_key=job.lease_key,
        parent_job_id=job.parent_job_id,
        state=job.state,
        logical_fingerprint=job.logical_fingerprint,
        spec=job.spec,
        spec_document_id=row[12],
        spec_sha256=row[13],
        attempts=row[14],
        max_attempts=row[15],
        deadline=row[16],
        next_attempt_at=row[17],
        lease=LeaseScope(job.scope_id, job.lease_key, *row[18:24]),
        cancellation=CancellationScope(job.cancellation_scope_id, row[24], row[25]),
    )


def list_jobs(
    conn: Connection,
    scope_ids: Collection[str],
    tenant_id: str,
    *,
    after: str | None = None,
    limit: int = 50,
    ledger_id: str | None = None,
    cancellation_scope_id: str | None = None,
) -> list[JobView]:
    """The caller's jobs ordered by identifier, at most ``limit`` after ``after`` (compared in
    the same ``"C"`` collation as the order, so no page skips or repeats a job), optionally
    only those of one root ledger or one cancellation scope."""
    rows = _rows(
        conn,
        _VIEW + ' AND (%s::text IS NULL OR j.job_id COLLATE "C" > %s)'
        " AND (%s::text IS NULL OR j.root_ledger_id = %s)"
        " AND (%s::text IS NULL OR j.cancellation_scope_id = %s)"
        ' ORDER BY j.job_id COLLATE "C" LIMIT %s',
        list(scope_ids),
        tenant_id,
        after,
        after,
        ledger_id,
        ledger_id,
        cancellation_scope_id,
        cancellation_scope_id,
        limit,
    )
    return [_view(r) for r in rows]


def list_job_ids(
    conn: Connection,
    scope_ids: Collection[str],
    tenant_id: str,
    *,
    ledger_id: str | None = None,
    cancellation_scope_id: str | None = None,
) -> list[str]:
    """Every identifier ``list_jobs`` pages through for the same selection, in its order."""
    rows = _rows(
        conn,
        "SELECT j.job_id" + _FROM + " AND (%s::text IS NULL OR j.root_ledger_id = %s)"
        " AND (%s::text IS NULL OR j.cancellation_scope_id = %s)"
        ' ORDER BY j.job_id COLLATE "C"',
        list(scope_ids),
        tenant_id,
        ledger_id,
        ledger_id,
        cancellation_scope_id,
        cancellation_scope_id,
    )
    return [row[0] for row in rows]


def read_job(
    conn: Connection, job_id: str, scope_ids: Collection[str], tenant_id: str
) -> JobView | None:
    """The caller's job, or ``None`` (missing, another tenant's or a hidden scope's)."""
    rows = _rows(conn, _VIEW + " AND j.job_id = %s", list(scope_ids), tenant_id, job_id)
    return _view(rows[0]) if rows else None


def _entries(rows: Sequence[Sequence[Any]]) -> list[JournalEntry]:
    return [JournalEntry(r[0], r[1], r[2], r[3], r[4]) for r in rows]


_JOURNAL = (
    "SELECT document_id, record_type, body, body_sha256, created_at FROM j1_contract.document"
)


def read_attempts(conn: Connection, view: JobView) -> list[JournalEntry]:
    """Every attempt document of the job, by ordinal then revision order (claim first)."""
    return read_attempts_of(conn, [view])[view.job_id]


def read_attempts_of(conn: Connection, views: Sequence[JobView]) -> dict[str, list[JournalEntry]]:
    """``read_attempts`` of every job of ``views`` (one tenant's), in one statement."""
    found: dict[str, list[JournalEntry]] = {view.job_id: [] for view in views}
    if not views:
        return found
    rows = _rows(
        conn,
        _JOURNAL + " WHERE record_type = 'G4.Attempt' AND body->>'job_id' = ANY(%s)"
        " AND tenant_id IS NOT DISTINCT FROM %s"
        " ORDER BY (body->>'ordinal')::int, created_at, document_id COLLATE \"C\"",
        list(found),
        views[0].tenant_id,
    )
    for entry in _entries(rows):
        found[str(entry.body["job_id"])].append(entry)
    return found


def read_journal(conn: Connection, view: JobView) -> list[JournalEntry]:
    """The job's immutable journal: its ``JobSpec``, every snapshot of its cancellation scope
    and every attempt document, in the order they were written."""
    return _entries(
        _rows(
            conn,
            _JOURNAL + " WHERE tenant_id IS NOT DISTINCT FROM %s AND ("
            " document_id = %s"
            " OR (record_type = 'G4.CancellationScope' AND body->>'cancellation_scope_id' = %s)"
            " OR (record_type = 'G4.Attempt' AND body->>'job_id' = %s))"
            ' ORDER BY created_at, document_id COLLATE "C"',
            view.tenant_id,
            view.spec_document_id,
            view.cancellation_scope_id,
            view.job_id,
        )
    )


_LEDGER_FROM = (
    " FROM j1_contract.root_budget b JOIN j1_contract.job j ON j.job_id = b.root_job_id"
    " WHERE j.scope_id = ANY(%s) AND j.tenant_id = %s"
)
_LEDGER = (
    "SELECT b.ledger_id, b.approved_limits_id, j.scope_id, j.tenant_id, b.updated_at" + _LEDGER_FROM
)


def _ledger_views(conn: Connection, rows: Sequence[Sequence[Any]]) -> list[LedgerView]:
    return [LedgerView(_lock_ledger(conn, r[0], lock=False), r[1], r[2], r[3], r[4]) for r in rows]


def list_ledgers(
    conn: Connection,
    scope_ids: Collection[str],
    tenant_id: str,
    *,
    after: str | None = None,
    limit: int = 50,
    ledger_id: str | None = None,
) -> list[LedgerView]:
    """The caller's root ledgers (by their root job's scope and tenant), ordered by identifier."""
    rows = _rows(
        conn,
        _LEDGER + ' AND (%s::text IS NULL OR b.ledger_id COLLATE "C" > %s)'
        " AND (%s::text IS NULL OR b.ledger_id = %s)"
        ' ORDER BY b.ledger_id COLLATE "C" LIMIT %s',
        list(scope_ids),
        tenant_id,
        after,
        after,
        ledger_id,
        ledger_id,
        limit,
    )
    return _ledger_views(conn, rows)


def list_ledger_ids(
    conn: Connection, scope_ids: Collection[str], tenant_id: str, *, ledger_id: str | None = None
) -> list[str]:
    """Every identifier ``list_ledgers`` pages through for the same selection, in its order."""
    rows = _rows(
        conn,
        "SELECT b.ledger_id" + _LEDGER_FROM + " AND (%s::text IS NULL OR b.ledger_id = %s)"
        ' ORDER BY b.ledger_id COLLATE "C"',
        list(scope_ids),
        tenant_id,
        ledger_id,
        ledger_id,
    )
    return [row[0] for row in rows]


def read_ledger(
    conn: Connection, ledger_id: str, scope_ids: Collection[str], tenant_id: str
) -> LedgerView | None:
    """The caller's root ledger, or ``None`` (missing, another tenant's or a hidden scope's)."""
    rows = _rows(conn, _LEDGER + " AND b.ledger_id = %s", list(scope_ids), tenant_id, ledger_id)
    return _ledger_views(conn, rows)[0] if rows else None


def read_ledger_journal(conn: Connection, view: LedgerView) -> list[JournalEntry]:
    """The ledger's immutable journal: its approved limits, the ``JobSpec`` of every job it
    funds (a child's admission charge), every attempt document of those jobs (reservations and
    settlements) and its budget decisions, in the order they were written."""
    return _entries(
        _rows(
            conn,
            _JOURNAL + " d WHERE d.tenant_id IS NOT DISTINCT FROM %s AND ("
            " d.document_id = %s"
            " OR d.document_id IN (SELECT job_document_id FROM j1_contract.job"
            "  WHERE root_ledger_id = %s)"
            " OR (d.record_type = 'G4.Attempt' AND d.body->>'job_id' IN"
            "  (SELECT job_id FROM j1_contract.job WHERE root_ledger_id = %s))"
            " OR d.document_id IN (SELECT document_id FROM j1_contract.budget_decision"
            "  WHERE root_ledger_id = %s))"
            ' ORDER BY d.created_at, d.document_id COLLATE "C"',
            view.tenant_id,
            view.limits_document_id,
            view.ledger.ledger_id,
            view.ledger.ledger_id,
            view.ledger.ledger_id,
        )
    )


def due_jobs(conn: Connection, scope_id: str, tenant_id: str, kinds: Collection[str]) -> list[str]:
    """Claim candidates of one scope and tenant: claimable jobs of ``kinds`` that are due, before
    their deadline and with an attempt left (database clock), earliest first. Every candidate is
    returned, so a refused one never hides a later one; ``claim`` re-checks everything."""
    rows = _rows(
        conn,
        "SELECT j.job_id FROM j1_contract.job j JOIN g2_contract.worker_lease w USING (job_id)"
        " JOIN j1_contract.document d ON d.document_id = j.job_document_id"
        " WHERE j.scope_id = %s AND j.tenant_id = %s AND j.state = ANY(%s)"
        " AND d.body->>'kind' = ANY(%s) AND w.deadline > clock_timestamp()"
        " AND w.attempts < w.max_attempts"
        " AND (w.next_attempt_at IS NULL OR w.next_attempt_at <= clock_timestamp())"
        ' ORDER BY w.next_attempt_at NULLS FIRST, j.job_id COLLATE "C"',
        scope_id,
        tenant_id,
        sorted(CLAIMABLE_STATES),
        sorted(kinds),
    )
    return [r[0] for r in rows]


def abandoned_cancellations(conn: Connection, scope_id: str, tenant_id: str) -> list[str]:
    """Jobs asked to stop whose last claim's lease (kept in the G2 projection) has run out with
    no outcome recorded (database clock): their holder is gone, so ``complete_cancellation``
    records the stopped attempt's effect as unknown."""
    rows = _rows(
        conn,
        "SELECT j.job_id FROM j1_contract.job j JOIN g2_contract.worker_lease w USING (job_id)"
        " WHERE j.scope_id = %s AND j.tenant_id = %s AND j.state = 'cancel_requested'"
        ' AND w.lease_until <= clock_timestamp() ORDER BY j.job_id COLLATE "C"',
        scope_id,
        tenant_id,
    )
    return [r[0] for r in rows]


def expired_claims(conn: Connection, scope_id: str, tenant_id: str) -> list[str]:
    """Running jobs of one scope and tenant whose claim has expired (database clock): the
    kernel's ``reclaim`` takes them back."""
    rows = _rows(
        conn,
        "SELECT j.job_id FROM j1_contract.job j JOIN j1_contract.lease_scope l"
        " ON l.scope_id = j.scope_id AND l.lease_key = j.lease_key"
        " WHERE j.scope_id = %s AND j.tenant_id = %s AND j.state = 'running'"
        " AND l.current_job_id = j.job_id AND l.claim_state = 'active'"
        ' AND l.lease_until <= clock_timestamp() ORDER BY j.job_id COLLATE "C"',
        scope_id,
        tenant_id,
    )
    return [r[0] for r in rows]


def lane_load(
    conn: Connection, scope_id: str, tenant_id: str, lease_keys: Collection[str]
) -> tuple[int, int]:
    """``(queued, active)`` of the lease keys' jobs of one scope and tenant: its claimable jobs,
    and its unexpired claims (database clock). A lease key is the exact source or resource scope
    the jobs compete for (G4 section 3)."""
    rows = _rows(
        conn,
        "SELECT (SELECT count(*) FROM j1_contract.job j WHERE j.scope_id = %s"
        " AND j.tenant_id = %s AND j.lease_key = ANY(%s) AND j.state = ANY(%s)),"
        " (SELECT count(*) FROM j1_contract.lease_scope l JOIN j1_contract.job j"
        "  ON j.job_id = l.current_job_id WHERE l.scope_id = %s AND j.scope_id = l.scope_id"
        "  AND j.tenant_id = %s AND l.lease_key = ANY(%s) AND l.claim_state = 'active'"
        "  AND l.lease_until > clock_timestamp())",
        scope_id,
        tenant_id,
        sorted(lease_keys),
        sorted(CLAIMABLE_STATES),
        scope_id,
        tenant_id,
        sorted(lease_keys),
    )
    return int(rows[0][0]), int(rows[0][1])


def stored_policy_epoch(conn: Connection, scope_id: str) -> int | None:
    """The control scope's stored policy epoch (``None``: no such scope). A caller builds its
    ``CurrentContext`` with it; the kernel re-checks it under the row lock."""
    rows = _rows(
        conn, "SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id = %s", scope_id
    )
    return None if not rows else int(rows[0][0])
