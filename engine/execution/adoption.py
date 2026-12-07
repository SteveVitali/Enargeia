"""Budget adoption: whether a root ledger's approved limits are adopted by its budget owner.

A root ledger's ``G4.Limits`` names its adoption evidence (``adoption_ref``); the kernel never
creates one. The evidence is a ``J1.BudgetDecision`` recorded for the ledger
(``j1_contract.budget_decision``, one row per revision). The ledger is adopted exactly when

* it has at least one recorded decision, and its latest revision's document is a
  ``J1.BudgetDecision`` of this ledger (``root_budget_id`` and ``current_root_budget_id`` both the
  ledger, ``revision`` the row's revision),
* the decision is complete (G6 ``BudgetDecision`` invariant): the root's tenant and exact scope,
  one known currency in every cash part, non-negative integers and ``spent + reserved + next <=
  limit`` in cash, requests and review seconds,
* that decision adopts exactly the ledger's approved limits (``limits_ref`` is the ledger's
  ``G4.Limits`` document) and its own caps are no tighter than them: the kernel enforces the
  approved limits, so a tighter adopted cap would not hold (G4 ``spent+reserved<=adopted cap``),
* its ``authority_ref`` is appointed budget owner for the root's own tenant (an ``Appointment``
  of exactly that tenant and principal among those the caller passes): an appointment for one
  tenant never adopts another tenant's root,
* that authority is an active principal with an active membership in the root's tenant
  (``j1_contract.principal`` and ``j1_contract.membership``),
* it has not expired (database clock), and
* the limits' ``adoption_ref`` names one of the ledger's recorded decisions.

The appointments are a human act (H104) passed in by the mount, never inferred from a role label
or a stored record; with none appointed nothing is adopted. A later revision supersedes the
earlier ones, so an expired or re-pointed latest decision un-adopts the ledger. Read-only: it
locks nothing and needs no current control.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal

from .budget import Limits
from .refusals import ExecutionRefusal
from .transactions import Connection, _one, _rows

AdoptionReason = Literal[
    "adopted",
    "ledger_absent",
    "decision_absent",
    "decision_invalid",
    "limits_differ",
    "authority_unappointed",
    "authority_not_member",
    "decision_expired",
    "adoption_unrecorded",
]
DECISION_RECORD: Final = "J1.BudgetDecision"
# The currencies and unit a decision's cash parts may carry (J1 ``BudgetDecision``).
DECISION_CURRENCIES: Final = ("USD", "CAD", "GBP")
CASH_UNIT: Final = "minor_currency"
_PARTS: Final = ("limit", "spent", "reserved", "next")


@dataclass(frozen=True, slots=True)
class Appointment:
    """One human appointment (H104) of a budget owner: ``principal_id`` decides the budgets of
    ``tenant_id``'s root ledgers only."""

    tenant_id: str
    principal_id: str


def appointments(values: Iterable[object]) -> frozenset[Appointment]:
    """The appointments a mount passes, each an exact ``Appointment`` of two 1-256 character
    identifiers; anything else (a bare principal set above all) is refused (``TypeError``)."""
    found: set[Appointment] = set()
    for value in values:
        if type(value) is not Appointment or not all(
            type(part) is str and 1 <= len(part) <= 256
            for part in (value.tenant_id, value.principal_id)
        ):
            raise TypeError("a budget owner is appointed for one tenant: pass Appointment values")
        found.add(value)
    return frozenset(found)


def is_member(conn: Connection, principal_id: object, tenant_id: str) -> bool:
    """Whether ``principal_id`` is an active principal with an active membership in
    ``tenant_id`` (read-only; locks nothing)."""
    if type(principal_id) is not str:
        return False
    row = _one(
        conn,
        "SELECT 1 FROM j1_contract.principal p JOIN j1_contract.membership m"
        " ON m.principal_id = p.principal_id WHERE p.principal_id = %s AND p.state = 'active'"
        " AND m.tenant_id = %s AND m.state = 'active'",
        principal_id,
        tenant_id,
    )
    return row is not None


@dataclass(frozen=True, slots=True)
class Adoption:
    """The adoption answer for one ledger: the latest decision it rests on, if any (its digest
    is ``None`` when that document is not readable by the caller)."""

    reason: AdoptionReason
    decision_document_id: str | None
    revision: int | None
    body_sha256: str | None = None

    @property
    def adopted(self) -> bool:
        return self.reason == "adopted"


def budget_adoption(
    conn: Connection, ledger_id: str, appointed: Collection[Appointment]
) -> Adoption:
    """Whether ``ledger_id``'s approved limits are adopted (module docstring)."""
    root = _one(
        conn,
        "SELECT b.approved_limits_id, d.body, j.scope_id, j.tenant_id"
        " FROM j1_contract.root_budget b"
        " JOIN j1_contract.document d ON d.document_id = b.approved_limits_id"
        " JOIN j1_contract.job j ON j.job_id = b.root_job_id WHERE b.ledger_id = %s",
        ledger_id,
    )
    if root is None:
        return Adoption("ledger_absent", None, None)
    limits_id, limits_body, scope_id, tenant_id = root
    limits = Limits.from_json(limits_body)
    decisions = _rows(
        conn,
        "SELECT r.revision, r.document_id, d.record_type, d.body, d.body_sha256,"
        " clock_timestamp() FROM j1_contract.budget_decision r LEFT JOIN j1_contract.document d"
        " ON d.document_id = r.document_id AND d.tenant_id IS NOT DISTINCT FROM %s"
        " WHERE r.root_ledger_id = %s ORDER BY r.revision DESC",
        tenant_id,
        ledger_id,
    )
    if not decisions:
        return Adoption("decision_absent", None, None)
    revision, document_id, record_type, body, digest, now = decisions[0]

    def answer(reason: AdoptionReason) -> Adoption:
        return Adoption(reason, document_id, revision, digest)

    if (
        record_type != DECISION_RECORD  # also a latest document row security hides
        or body.get("root_budget_id") != ledger_id
        or body.get("current_root_budget_id") != ledger_id
        or type(body.get("revision")) is not int  # JSON true and 1.0 equal 1
        or body["revision"] != revision
        or body.get("scope_ref") != scope_id
    ):
        return answer("decision_invalid")
    amounts = decision_amounts(body)
    if amounts is None:
        return answer("decision_invalid")
    if body.get("limits_ref") != limits_id or _tighter(amounts, str(body["cash_currency"]), limits):
        return answer("limits_differ")
    authority = body.get("authority_ref")
    if type(authority) is not str or Appointment(tenant_id, authority) not in appointed:
        return answer("authority_unappointed")
    if not is_member(conn, authority, tenant_id):
        return answer("authority_not_member")
    expires = _instant(body.get("expires_at"))
    if expires is None:
        return answer("decision_invalid")
    if expires <= now:
        return answer("decision_expired")
    if limits.adoption_ref not in {row[1] for row in decisions}:
        return answer("adoption_unrecorded")
    return answer("adopted")


def decision_amounts(body: Mapping[str, Any]) -> dict[str, tuple[int, int, int, int]] | None:
    """The decision's ``(limit, spent, reserved, next)`` in cash, requests and review seconds, or
    ``None`` unless every value is a non-negative integer, every cash part carries the decision's
    one supported currency and unit, and ``spent + reserved + next <= limit`` in each."""
    found: dict[str, tuple[int, int, int, int]] = {}
    for dimension in ("cash", "request", "review_seconds"):
        values: list[int] = []
        for part in _PARTS:
            value = body.get(f"{dimension}_{part}")
            if dimension == "cash":
                if not _known_cash(value, body.get("cash_currency")):
                    return None
                value = value["value"]  # type: ignore[index]
            if type(value) is not int or value < 0:
                return None
            values.append(value)
        limit, spent, reserved, following = values
        if spent + reserved + following > limit:
            return None
        found[dimension] = (limit, spent, reserved, following)
    return found


def _known_cash(part: object, currency: object) -> bool:
    return (
        isinstance(part, Mapping)
        and set(part) == {"value", "currency", "unit"}
        and currency in DECISION_CURRENCIES
        and part["currency"] == currency
        and part["unit"] == CASH_UNIT
    )


def _tighter(
    amounts: Mapping[str, tuple[int, int, int, int]], currency: str, limits: Limits
) -> bool:
    """Whether any cap the decision adopts is below what the approved limits let the kernel
    reserve (unset approved cash permits no paid use, so any cash cap holds)."""
    cash = limits.cash_minor_units
    return (
        amounts["request"][0] < limits.counts["requests"]
        or amounts["review_seconds"][0] < limits.counts["review_seconds"]
        or (cash is not None and (currency != limits.cash_currency or amounts["cash"][0] < cash))
    )


def _instant(value: object) -> datetime | None:
    try:
        found = datetime.fromisoformat(value) if type(value) is str else None
    except ValueError:
        return None
    return None if found is None or found.tzinfo is None else found


def require_adopted(
    conn: Connection, ledger_id: str, appointed: Collection[Appointment]
) -> Adoption:
    """``budget_adoption``, refusing ``budget_unadopted`` (with the reason) unless adopted."""
    adoption = budget_adoption(conn, ledger_id, appointed)
    if not adoption.adopted:
        raise ExecutionRefusal("budget_unadopted", adoption.reason)
    return adoption
