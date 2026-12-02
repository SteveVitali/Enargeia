"""Budget adoption: whether a root ledger's approved limits are adopted by its budget owner.

A root ledger's ``G4.Limits`` names its adoption evidence (``adoption_ref``); the kernel never
creates one. The evidence is a ``J1.BudgetDecision`` recorded for the ledger
(``j1_contract.budget_decision``, one row per revision). The ledger is adopted exactly when

* it has at least one recorded decision, and its latest revision's document is a
  ``J1.BudgetDecision`` of this ledger (``root_budget_id`` and ``current_root_budget_id`` both the
  ledger, ``revision`` the row's revision),
* that decision adopts exactly the ledger's approved limits (``limits_ref`` is the ledger's
  ``G4.Limits`` document),
* its ``authority_ref`` is one of the appointed budget-owner authorities the caller passes,
* it has not expired (database clock), and
* the limits' ``adoption_ref`` names one of the ledger's recorded decisions.

The appointed authorities are a human appointment (H104) passed in by the mount, never inferred
from a role label or a stored record; with none appointed nothing is adopted. A later revision
supersedes the earlier ones, so an expired or re-pointed latest decision un-adopts the ledger.
Read-only: it locks nothing and needs no current control.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal

from .refusals import ExecutionRefusal
from .transactions import Connection, _one, _rows

AdoptionReason = Literal[
    "adopted",
    "ledger_absent",
    "decision_absent",
    "decision_invalid",
    "limits_differ",
    "authority_unappointed",
    "decision_expired",
    "adoption_unrecorded",
]
DECISION_RECORD: Final = "J1.BudgetDecision"


@dataclass(frozen=True, slots=True)
class Adoption:
    """The adoption answer for one ledger: the latest decision it rests on, if any."""

    reason: AdoptionReason
    decision_document_id: str | None
    revision: int | None

    @property
    def adopted(self) -> bool:
        return self.reason == "adopted"


def budget_adoption(conn: Connection, ledger_id: str, authorities: Collection[str]) -> Adoption:
    """Whether ``ledger_id``'s approved limits are adopted (module docstring)."""
    root = _one(
        conn,
        "SELECT b.approved_limits_id, d.body->>'adoption_ref' FROM j1_contract.root_budget b"
        " JOIN j1_contract.document d ON d.document_id = b.approved_limits_id"
        " WHERE b.ledger_id = %s",
        ledger_id,
    )
    if root is None:
        return Adoption("ledger_absent", None, None)
    limits_id, adoption_ref = root
    decisions = _rows(
        conn,
        "SELECT r.revision, r.document_id, d.record_type, d.body,"
        " clock_timestamp() FROM j1_contract.budget_decision r LEFT JOIN j1_contract.document d"
        " ON d.document_id = r.document_id WHERE r.root_ledger_id = %s ORDER BY r.revision DESC",
        ledger_id,
    )
    if not decisions:
        return Adoption("decision_absent", None, None)
    revision, document_id, record_type, body, now = decisions[0]
    found = Adoption("adopted", document_id, revision)
    if (
        record_type != DECISION_RECORD  # also a latest document row security hides
        or body.get("root_budget_id") != ledger_id
        or body.get("current_root_budget_id") != ledger_id
        or body.get("revision") != revision
    ):
        return Adoption("decision_invalid", document_id, revision)
    if body.get("limits_ref") != limits_id:
        return Adoption("limits_differ", document_id, revision)
    if body.get("authority_ref") not in authorities:
        return Adoption("authority_unappointed", document_id, revision)
    expires = _instant(body.get("expires_at"))
    if expires is None:
        return Adoption("decision_invalid", document_id, revision)
    if expires <= now:
        return Adoption("decision_expired", document_id, revision)
    if adoption_ref not in {row[1] for row in decisions}:
        return Adoption("adoption_unrecorded", document_id, revision)
    return found


def _instant(value: object) -> datetime | None:
    try:
        found = datetime.fromisoformat(value) if type(value) is str else None
    except ValueError:
        return None
    return None if found is None or found.tzinfo is None else found


def require_adopted(conn: Connection, ledger_id: str, authorities: Collection[str]) -> Adoption:
    """``budget_adoption``, refusing ``budget_unadopted`` (with the reason) unless adopted."""
    adoption = budget_adoption(conn, ledger_id, authorities)
    if not adoption.adopted:
        raise ExecutionRefusal("budget_unadopted", adoption.reason)
    return adoption
