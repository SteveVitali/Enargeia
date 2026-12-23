"""Cost readouts (``c201_ui16_4``): what the installed rows say one original root has cost.

One E201 ``CostReadout`` per root ledger, over its recorded attempts, work entries and cash
entries, under the exact allocation policy reference the mount supplies (no installed record or
route holds one, so without it the page is an unknown frame). Allocation views never add: each
attempt, entry and payment is counted once, whole, whatever its allocation weights say.

* An attempt (its latest ``G4.Attempt`` document) has no recorded cash or human time: both null,
  basis ``unknown``; its receipt is its outcome document, once finished.
* A work entry is an activity row naming this root, counted once per entry document: its active
  and waiting time as recorded (unknown stays null, waiting is never active time), no cash.
* A cash entry is a ``J1.CashEntry`` whose ``budget_ref`` is this root: an outflow's amount, or a
  refund's as a negative one, only when it is paid or reconciled; any other status is unknown
  cash. An inflow is a receipt, not a cost, and is not a line.

Cash is in the currency's major unit (the adopted scenario oracle states ``8.0`` USD), exact to the
minor unit, and subtotals are per currency and never mixed. A null cash line's stage is an
unpriced category, so ``whole_cost_known`` is always false; the count of correct useful results is
its evaluation owner's, so it and the cost per result are null. The root's ledger cash is not added
(a payment would be counted twice).

Period reading (the route has none): the original root's life so far, from its opening to this
observation, widened to contain every line. Rows are filtered by tenant and visible scope; an entry
whose work item is hidden is withheld (``cost_lines_restricted``). A root with a row that disagrees
with its document (``cost_readout_inconsistent``) or with more lines than one readout may hold
(``cost_readout_too_large``) is withheld whole, since a partial subtotal would be wrong; the other
roots of the page are still served. A page holds at most ``PAGE_MAX`` readouts, each a whole root.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from engine.execution import JobView, JournalEntry, LedgerView, list_jobs, read_attempts_of

from ..commands import Ref
from ..resources import wire_time
from .projection import G4, J1, ledger_ref
from .work_items import (
    INCONSISTENT,
    Activity,
    Inspection,
    RowMismatch,
    Withheld,
    entry,
    inspect,
    moment,
    read_heads,
)

Connection = Any
RESTRICTED: Final = "cost_lines_restricted"
TOO_LARGE: Final = "cost_readout_too_large"
INCONSISTENT_ROOT: Final = "cost_readout_inconsistent"
LINES_MAX: Final = 1000
# The most readouts of one page (the cursor continues with the next root).
PAGE_MAX: Final = 20
# ISO 4217 minor units of the currencies a J1 ``CashEntry`` may carry.
_EXPONENT: Final = 2
_PAID: Final = ("paid", "reconciled")
_CASH: Final = (
    "entry_id", "realm_id", "invoice_key", "line_id", "payment_event_id", "amount_minor",
    "currency", "status", "refund_of",
)  # fmt: skip
_DIRECTIONS: Final = ("outflow", "inflow", "refund")


@dataclass(frozen=True, slots=True)
class _Line:
    wire: dict[str, Any]
    moments: tuple[datetime, ...]
    minor: int | None = None


def readout(
    conn: Connection,
    view: LedgerView,
    tenant_id: str,
    visible: Collection[str],
    policy: Ref,
    now: datetime,
) -> tuple[dict[str, Any] | None, set[str]]:
    """One root's ``CostReadout`` (``None``: withheld) and the omissions that qualify it."""
    try:
        return _readout(conn, view, tenant_id, visible, policy, now)
    except RowMismatch:
        return None, {INCONSISTENT_ROOT}


def _readout(
    conn: Connection,
    view: LedgerView,
    tenant_id: str,
    visible: Collection[str],
    policy: Ref,
    now: datetime,
) -> tuple[dict[str, Any] | None, set[str]]:
    ledger_id = view.ledger.ledger_id
    jobs = list_jobs(conn, visible, tenant_id, limit=LINES_MAX + 1, ledger_id=ledger_id)
    if len(jobs) > LINES_MAX:
        return None, {TOO_LARGE}
    attempts = read_attempts_of(conn, jobs)
    lines = [line for job in jobs for line in _attempt_lines(job, attempts[job.job_id])]
    work, restricted = _work_lines(conn, ledger_id, tenant_id, visible, now)
    lines += [*work, *_cash_lines(conn, ledger_id, tenant_id)]
    if len(lines) > LINES_MAX:
        return None, {TOO_LARGE}
    subtotals: dict[str, int] = {}
    for line in lines:
        if line.minor is not None:
            currency = str(line.wire["currency"])
            subtotals[currency] = subtotals.get(currency, 0) + line.minor
    instants = [view.ledger.opened_at, now, *(m for line in lines for m in line.moments)]
    document = {
        "basis": "actual",
        "period_start": wire_time(min(instants)),
        "period_end": wire_time(max(instants)),
        "root_refs": [ledger_ref(view).wire()],
        "lines": [line.wire for line in lines],
        "known_subtotals": [
            {"currency": currency, "amount": _major(amount)}
            for currency, amount in sorted(subtotals.items())
        ],
        "unpriced_categories": sorted(
            {str(line.wire["stage"]) for line in lines if line.minor is None}
        ),
        "whole_cost_known": False,
        "correct_useful_count": None,
        "cost_per_correct_useful": None,
        "allocation_policy_ref": policy.wire(),
    }
    return document, {RESTRICTED} if restricted else set()


def _line(line_id: str, stage: str, basis: str, **known: Any) -> dict[str, Any]:
    empty: dict[str, Any] = dict.fromkeys(
        ("effect_key", "attempt_id", "scenario_ref", "cash", "currency", "active_seconds",
         "wait_seconds", "receipt_ref")
    )  # fmt: skip
    return empty | {"line_id": line_id, "stage": stage, "basis": basis} | known


def _attempt_lines(job: JobView, documents: Sequence[JournalEntry]) -> list[_Line]:
    latest = {str(e.body["attempt_id"]): e for e in documents}
    lines = []
    for attempt_id, found in latest.items():
        finished = found.body["finished_at"]
        receipt = None if finished is None else Ref(G4, "G4.Attempt", found.document_id).wire()
        wire = _line(
            found.document_id,
            job.kind,
            "unknown",
            effect_key=found.body["effect_key"],
            attempt_id=attempt_id,
            receipt_ref=receipt,
        )
        lines.append(_Line(wire, _moments(found.body["started_at"], finished)))
    return lines


def _work_lines(
    conn: Connection, ledger_id: str, tenant_id: str, visible: Collection[str], now: datetime
) -> tuple[list[_Line], bool]:
    """The root's work entries, and whether one was withheld (its document is not the tenant's
    or its work item may not be shown)."""
    rows = conn.execute(
        b"SELECT DISTINCT ON (a.evidence_id) a.work_item_id, a.authoritative_effect_ref,"
        b" a.evidence_id, a.started_at, a.ended_at, a.active_seconds, d.body, a.wait_seconds,"
        b" (SELECT count(DISTINCT o.root_ledger_id) FROM j1_contract.work_activity o"
        b"  WHERE o.evidence_id = a.evidence_id)"
        b" FROM j1_contract.work_activity a"
        b" LEFT JOIN j1_contract.document d ON d.document_id = a.evidence_id"
        b"  AND d.record_type = 'J1.WorkEntry' AND d.tenant_id = %s"
        b' WHERE a.root_ledger_id = %s ORDER BY a.evidence_id, a.activity_id COLLATE "C"',
        (tenant_id, ledger_id),
    ).fetchall()
    heads = read_heads(conn, {row[0] for row in rows}, tenant_id, visible)
    found = inspect(conn, heads, tenant_id, visible, now)
    if any(isinstance(item, Withheld) and item.omission == INCONSISTENT for item in found):
        raise RowMismatch("cost_row_mismatch")
    shown = {item.head.work_id for item in found if isinstance(item, Inspection)}
    lines, restricted = [], False
    for row in rows:
        activity, wait, roots = Activity(*row[:7]), row[7], row[8]
        if activity.body is None or activity.work_id not in shown:
            restricted = True
            continue
        body = entry(activity)
        if roots != 1 or body["budget_ref"] not in (None, ledger_id):
            raise RowMismatch("cost_row_mismatch")
        known = activity.active_seconds is not None or wait is not None
        wire = _line(
            activity.document_id,
            body["phase"],
            "actual" if known else "unknown",
            active_seconds=activity.active_seconds,
            wait_seconds=wait,
            receipt_ref=Ref(J1, "J1.WorkEntry", activity.document_id).wire(),
        )
        moments = (activity.started_at, activity.ended_at)
        lines.append(_Line(wire, tuple(m for m in moments if m is not None)))
    return lines, restricted


def _cash_lines(conn: Connection, ledger_id: str, tenant_id: str) -> list[_Line]:
    rows = conn.execute(
        b"SELECT c.entry_id, c.realm_id, c.invoice_key, c.line_id, c.payment_event_id,"
        b" c.amount_minor, c.currency, c.status, c.refund_of, c.paid_at, d.body"
        b" FROM j1_contract.cash_entry c JOIN j1_contract.document d"
        b" ON d.document_id = c.entry_id AND d.record_type = 'J1.CashEntry'"
        b" WHERE d.tenant_id = %s AND d.body->>'budget_ref' = %s ORDER BY c.entry_id COLLATE \"C\"",
        (tenant_id, ledger_id),
    ).fetchall()
    lines = []
    for row in rows:
        stored, paid_at, body = dict(zip(_CASH, row[:9], strict=True)), row[9], row[10]
        _require_cash(stored, paid_at, body)
        if body["direction"] == "inflow":
            continue
        minor: int | None = None
        if stored["status"] in _PAID:
            minor = stored["amount_minor"] * (-1 if body["direction"] == "refund" else 1)
        entry_id = str(stored["entry_id"])
        wire = _line(
            entry_id,
            body["category"],
            "unknown" if minor is None else "actual",
            cash=None if minor is None else _major(minor),
            currency=stored["currency"],
            receipt_ref=None if minor is None else Ref(J1, "J1.CashEntry", entry_id).wire(),
        )
        lines.append(_Line(wire, () if minor is None else (paid_at,), minor))
    return lines


def _require_cash(
    stored: Mapping[str, Any], paid_at: datetime | None, body: Mapping[str, Any]
) -> None:
    """The row and its ``J1.CashEntry`` say the same thing, or ``RowMismatch``."""
    category = body.get("category")
    paid = body.get("paid_at")
    if (
        any(body.get(name) != value for name, value in stored.items())
        or (paid is None) != (paid_at is None)
        or (paid_at is not None and moment(paid) != paid_at)
        or body.get("direction") not in _DIRECTIONS
        or type(category) is not str
        or not 1 <= len(category) <= 256
        or (stored["status"] in _PAID and (stored["amount_minor"] is None or paid_at is None))
    ):
        raise RowMismatch("cost_row_mismatch")


def _moments(*values: object) -> tuple[datetime, ...]:
    return tuple(found for found in map(moment, values) if found is not None)


def _major(minor: int) -> int | float:
    """The exact major-unit JSON number of a minor-unit amount (``RowMismatch`` if none is)."""
    exact = Decimal(minor).scaleb(-_EXPONENT)
    if exact == exact.to_integral_value():
        return int(exact)
    value = float(exact)
    if Decimal(repr(value)) != exact:
        raise RowMismatch("amount_unrepresentable")
    return value
