"""Recording a budget decision: one immutable ``J1.BudgetDecision`` revision of a root ledger.

A decision restates the approved limits of one original root ledger under an appointed budget
authority, so ``adoption`` can answer that they are adopted. It changes no limit, reservation or
spend (``authority_to_increase`` is false) and reserves nothing itself: its ``next`` amounts are
zero and its ``spent`` and ``reserved`` are the ledger's own at the moment of recording.

``lock_root`` holds the root (control scope, then root ledger: the kernel's order) inside the
caller's open transaction under current control; ``record_decision`` then appends exactly the next
revision. Revision 0 is recorded under the limits' own ``adoption_ref``, the identity the limits
name as their adoption evidence; every later revision has a derived identity. The answer of
``budget_adoption`` is taken again after the append, in the same transaction, so a decision that
would not adopt its root is refused and nothing is kept.

The caller proves who decides (a human appointment), the source gate, the independent reviews and
that the records the document cites are current; nothing here appoints or infers them.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Final

import psycopg

from .adoption import (
    CASH_UNIT,
    DECISION_CURRENCIES,
    DECISION_RECORD,
    Adoption,
    Appointment,
    budget_adoption,
)
from .budget import RootLedger
from .context import CurrentContext
from .plans import scoped_ref
from .refusals import ExecutionRefusal
from .transactions import (
    Connection,
    RecordAuthority,
    _document,
    _lock_ledger,
    _now,
    _one,
    _require_control,
    _text,
    _x,
)

_NEXT: Final = 0  # a restatement reserves nothing


@dataclass(frozen=True, slots=True)
class HeldRoot:
    """A root ledger held for update with its limits document, the F1 and F6 records that
    document cites and the latest recorded decision."""

    ledger: RootLedger
    limits_document_id: str
    scope_id: str
    tenant_id: str | None
    records: RecordAuthority
    adoption: Adoption


def lock_root(
    conn: Connection,
    ledger_id: str,
    authorities: Collection[Appointment],
    context: CurrentContext,
) -> HeldRoot:
    """Hold the root ledger of the caller's scope and tenant until its transaction ends, under
    current control (``control_unavailable``); ``budget_root_absent`` for a missing, hidden or
    other tenant's root. Changes nothing."""
    _text("ledger_id", ledger_id)
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise ExecutionRefusal("transaction_required", "the caller's transaction holds the locks")
    row = _one(
        conn,
        "SELECT j.scope_id, j.tenant_id, b.approved_limits_id, d.policy_binding_id,"
        " d.retention_disposition_id FROM j1_contract.root_budget b"
        " JOIN j1_contract.job j ON j.job_id = b.root_job_id"
        " JOIN j1_contract.document d ON d.document_id = b.approved_limits_id"
        " WHERE b.ledger_id=%s",
        ledger_id,
    )
    if row is None or not context.acts_for(row[0], row[1]):
        raise ExecutionRefusal("budget_root_absent", "no such root ledger")
    _require_control(conn, context, row[0], row[1], _now(conn))
    ledger = _lock_ledger(conn, ledger_id)
    adoption = budget_adoption(conn, ledger_id, authorities)
    return HeldRoot(ledger, row[2], row[0], row[1], RecordAuthority(row[3], row[4]), adoption)


def record_decision(
    conn: Connection,
    held: HeldRoot,
    *,
    authority_ref: str,
    source_gate_ref: str,
    expires_at: datetime,
    authorities: Collection[Appointment],
) -> Adoption:
    """Append the next decision revision of the held root and return its adoption.

    Refused with nothing kept: cash that is not known in a supported currency (``cash_unset``),
    a decision identity already used (``decision_identity_used``), and a decision the adoption
    gate would not accept (``budget_unadopted`` with its reason)."""
    ledger, limits = held.ledger, held.ledger.limits
    _text("source_gate_ref", source_gate_ref)
    _text("authority_ref", authority_ref)
    spent, reserved = ledger.spent, ledger.reserved
    cash = (limits.cash_minor_units, spent.cash_minor_units, reserved.cash_minor_units, _NEXT)
    if limits.cash_currency not in DECISION_CURRENCIES or None in cash:
        raise ExecutionRefusal("cash_unset", "a decision states known cash in one currency")
    previous = held.adoption.revision
    revision = 0 if previous is None else previous + 1
    body: dict[str, object] = {
        "root_budget_id": ledger.ledger_id,
        "current_root_budget_id": ledger.ledger_id,
        "revision": revision,
        "authority_ref": authority_ref,
        "scope_ref": held.scope_id,
        "expires_at": expires_at.isoformat(),
        "source_gate_ref": source_gate_ref,
        "limits_ref": held.limits_document_id,
        "cash_currency": limits.cash_currency,
    }
    for part, value in zip(("limit", "spent", "reserved", "next"), cash, strict=True):
        body[f"cash_{part}"] = {
            "value": value,
            "currency": limits.cash_currency,
            "unit": CASH_UNIT,
        }
    for name, dimension in (("request", "requests"), ("review_seconds", "review_seconds")):
        body |= {
            f"{name}_limit": limits.counts[dimension],
            f"{name}_spent": spent.counts[dimension],
            f"{name}_reserved": reserved.counts[dimension],
            f"{name}_next": _NEXT,
        }
    document_id = (
        limits.adoption_ref
        if previous is None
        else scoped_ref("budget-decision", ledger.ledger_id, str(revision))
    )
    try:
        with conn.transaction():  # a savepoint: a refused decision leaves nothing behind
            _document(
                conn, document_id, DECISION_RECORD, body, held.tenant_id, held.records, _now(conn)
            )
            _x(
                conn,
                "INSERT INTO j1_contract.budget_decision (root_ledger_id, revision, document_id)"
                " VALUES (%s, %s, %s)",
                ledger.ledger_id,
                revision,
                document_id,
            )
            adoption = budget_adoption(conn, ledger.ledger_id, authorities)
            if not adoption.adopted:
                raise ExecutionRefusal("budget_unadopted", adoption.reason)
    except psycopg.errors.UniqueViolation:
        raise ExecutionRefusal("decision_identity_used", "the identity is taken") from None
    return adoption
