"""The recorded values of the method comparison and the two seams it reads but never owns.

* ``ArmMethods`` says which of the experimental arms (least autonomous, fixed model, bounded
  adaptive proposal) an evaluated arm is. Nothing in an arm's identity states it and it is never
  inferred from a name: no owner, no answer or an answer outside ``METHODS`` is unknown (503).
* ``ArmCosts`` answers the actual ``CostReadout``s of one arm in one run, each with its exact ref.
  Every answer is checked again (``costs``) and none is ever recomputed here.

Neither is connected in production. Refusals are the evaluation run owner's ``RunRefusal``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from engine.evaluation_runs import ArmOutcome, Recorded, RunState


class ArmMethods(Protocol):
    def method(self, realm: str, tenant_id: str, arm_ref: Mapping[str, Any]) -> str | None:
        """The arm's method (one of ``METHODS``; ``None``: unknown)."""
        ...


class ArmCosts(Protocol):
    def readouts(
        self,
        realm: str,
        tenant_id: str,
        run_ref: Mapping[str, Any],
        arm_ref: Mapping[str, Any],
    ) -> Sequence[tuple[Mapping[str, Any], Mapping[str, Any]]] | None:
        """The ``(CostReadout ref, document)`` pairs of the arm's own actual costs in the run
        (empty: none recorded; ``None``: unknown)."""
        ...


@dataclass(frozen=True, slots=True)
class ComparedArm:
    """One arm of a comparison as judged now: its method, its run outcome, the exact evidence it is
    cited by (``readout_ref``: the latest ``StudyReadout`` version, or the C202 binding of a run
    with no protocol), its current eligibility and whether its cost is known to be its own."""

    arm_id: str
    method: str
    outcome: ArmOutcome
    readout_ref: Mapping[str, Any]
    eligibility: str
    locked: bool
    result: str
    cost_known: bool


@dataclass(frozen=True, slots=True)
class Comparison:
    """One same-frame comparison judged at one instant on one unchanged run: its E201 document,
    exact ref, arms, what it must keep naming (``omissions``) and, in order, everything that
    stands between it and a scoped claim (``blockers``; empty: nothing found)."""

    comparison_id: str
    ref: Mapping[str, Any]
    run: RunState
    charter: Mapping[str, Any]
    rubric_ref: Mapping[str, Any]
    document: Mapping[str, Any]
    arms: tuple[ComparedArm, ...]
    blockers: tuple[str, ...]
    omissions: tuple[str, ...]
    obligations: tuple[Mapping[str, Any], ...]

    @property
    def eligibility(self) -> str:
        return str(self.document["claim_eligibility"])


@dataclass(frozen=True, slots=True)
class PromotionProposal:
    """One immutable proposal: the reviewer's recorded E201 ``ReviewInput`` on one arm, the exact
    comparison it was judged on, and what that comparison named. It is never a promotion: C202's
    decision owner alone accepts one, activates anything or confers a scope."""

    review: Recorded
    comparison_ref: Mapping[str, Any]
    comparison_id: str
    arm_id: str
    decision: str
    reason: str
    eligibility: str
    omissions: tuple[str, ...]
    obligations: tuple[Mapping[str, Any], ...] = field(default=())


@dataclass(frozen=True, slots=True)
class InvestigationDraft:
    """The authored members of a bounded investigation (``investigations``)."""

    comparison_id: str
    question: str
    failure: str
    hypothesis: str
    owner: str
    executor: str
    baseline_ref: Mapping[str, Any]
    alternative_refs: tuple[Mapping[str, Any], ...]
    evidence_refs: tuple[Mapping[str, Any], ...]
    contrary_refs: tuple[Mapping[str, Any], ...]
    contrary_search: str | None
    effort_limit: int
    effort_unit: str
    stop_rule: str
    action: str
    rationale: str
    next_study_ref: Mapping[str, Any] | None = None
    candidate_ref: Mapping[str, Any] | None = None
    proposal_ref: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class InvestigationState:
    """One investigation: its immutable versions, oldest first."""

    investigation_id: str
    comparison_id: str
    versions: tuple[Recorded, ...]

    @property
    def head(self) -> Recorded:
        return self.versions[-1]
