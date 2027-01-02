"""What became of each question, kept by question and not by plan (ADR-314 §2).

A question is one contract, predicate, pair of subjects and valid time (``question_of``): a subject
is identified by its kind and identifier whatever type it names, and a time by its bounds whatever
words explain it. Any number of plans may be recorded about it, and at most one relation is accepted
from it: two plans of one question are two ways to state the same edge. So one plan at a time is
applied, a change whose outcome is unknown holds the question until it is settled, and an accepted
one holds it for good, since no landed owner retracts or supersedes an accepted assertion
(``closure_unowned``).

``Question`` holds no lock: ``RelationPlans`` reads and changes it under its one lock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Final

from engine.semantic_rules import plain

from .records import Doc, extent_bounds

UNSETTLED: Final = "relation_unsettled"
ACCEPTED: Final = "relation_already_accepted"


def question_of(body: Doc) -> list[Any]:
    """What tells one relation from another. ``QUESTION`` is the same of a stored plan."""
    ends = [body[side][member] for side in ("left", "right") for member in ("kind", "id")]
    named = plain(body["join_contract_ref"]), plain(body["predicate"])
    return [*named, *ends, extent_bounds(body["valid_extent"])]


QUESTION: Final = (
    b"jsonb_build_array(a.body -> 'join_contract_ref', a.body -> 'predicate',"
    b" a.body #> '{left,kind}', a.body #> '{left,id}', a.body #> '{right,kind}',"
    b" a.body #> '{right,id}', (a.body -> 'valid_extent') - 'uncertainty_reason')"
)


@dataclass(slots=True)
class Question:
    """``latest``: the last plan recorded. ``applying``: the plan that an apply is about now.
    ``sent``: the plan whose change was sent and of which nobody knows what became, with that
    change. ``accepted``: the plans whose change is known to be accepted."""

    latest: str = ""
    applying: str | None = None
    sent: tuple[str, Any] | None = field(default=None, repr=False)
    accepted: set[str] = field(default_factory=set)

    def refusal(self, plan_id: str) -> str | None:
        """Why no change of the plan may be sent now, or ``None``. It names no other plan."""
        if plan_id in self.accepted:
            return "plan_applied"
        if self.accepted:
            return ACCEPTED
        return UNSETTLED if self._held() - {plan_id} else None

    def open(self, plan_id: str) -> bool:
        """Whether the plan is being applied, or nobody knows what became of its change."""
        return plan_id in self._held()

    def _held(self) -> set[str]:
        sent = None if self.sent is None else self.sent[0]
        return {held for held in (self.applying, sent) if held is not None}


__all__ = ["ACCEPTED", "QUESTION", "UNSETTLED", "Question", "question_of"]
