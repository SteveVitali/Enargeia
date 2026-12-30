"""One run's arms compared on their one frozen frame (E201 ``EvaluationComparison``; 11 §3-§4).

``compare`` is a pure function of what the owners answered at one instant: the stored run and its
exact charter version, the frozen frame with its strata, each arm judged now, each arm's method and
cost evidence. It decides nothing about the world; it checks and names:

* **the same frame, proved**: every arm accounts for exactly the frozen included opportunities and
  its own recorded evidence names the same frame, split, rubric, metric policy, protocol, oracle,
  truth, groups and units (``frames``); any difference refuses the comparison (409), so differently
  scoped arms are never presented as one comparison;
* **complete**: all three methods present, the frame itself complete and no opportunity unexecuted;
* **what stands against a scoped claim** (``blockers``, in order). ``eligible_scoped`` needs an
  exact study protocol, a complete same frame, the least autonomous arm as the baseline, every
  required stratum sufficient by its independent untouched groups (never by its rows), every
  required metric measured, independent truth, and every arm's scope within the predicate's
  ``max_scope``, its readout currently eligible, under a standing lock with no pending milestone
  duty and decided by the run owner. The run owner decides ``pass`` or ``fail`` only under an
  adopted threshold policy (none exists), so today every comparison is ``inconclusive``;
* arms whose C202 bindings state different scopes stay visible but support no common claim;
* an invalidated arm invalidates the comparison; a run in which no arm executed anything is
  ``unexecuted``. Cost is cited beside quality and never turns either one.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    INDEPENDENT_BASES,
    UNTOUCHED,
    content_digest,
    digest_of,
    same,
)
from engine.evaluation_runs import (
    ArmOutcome,
    EvaluatedState,
    JudgedEvaluation,
    RunRefusal,
    RunState,
    act_reasons,
    bounded_omission,
    lock_omissions,
    owed_obligations,
    recorded_rows,
    ref_key,
)

from .costs import ArmCost
from .frames import accounting_problems, binding_problems, frame_differences, frame_identity
from .metrics import interval_readouts, study_readouts
from .records import ComparedArm, Comparison
from .scopes import scope_beyond
from .vocabulary import (
    CHARTER_SUPERSEDED,
    COMPARISON_KIND,
    E201,
    ELIGIBLE,
    INCONCLUSIVE,
    INVALIDATED,
    LEAST_AUTONOMOUS,
    METHODS,
    UNEXECUTED,
)

_INVALIDATED_REASON: Final = "invalidated:"
_OBLIGATION: Final = "remaining_obligation:"


@dataclass(frozen=True, slots=True)
class Stratum:
    """One frozen stratum cell: its exact ref, whether a claim needs it, its independent groups of
    untouched evidence that reach it (``StudyGroups.untouched``; none without a study protocol) with
    the frozen minimum they must reach, and which included opportunities of any role it holds."""

    cell_id: str
    ref: Mapping[str, Any]
    required: bool
    groups: int
    minimum: int
    opportunity_ids: frozenset[str]

    @property
    def needed(self) -> int:
        """The frozen minimum, and at least one: the packet lets a minimum of zero be authored, and
        a cell nobody measured supports nothing."""
        return max(self.minimum, 1)

    @property
    def sufficient(self) -> bool:
        return self.groups >= self.needed


@dataclass(frozen=True, slots=True)
class FrozenFrame:
    """The frozen frame as its owner records it, with what its promotion predicate requires."""

    document: Mapping[str, Any]
    strata: tuple[Stratum, ...]
    required_metric_ids: tuple[str, ...]
    estimand_metrics: Mapping[str, str]  # the metric each estimand of the run's protocol states
    max_scope: Mapping[str, Any]


def comparison_id_of(run_id: str) -> str:
    return f"comparison-{content_digest(['method-comparison', run_id])[:24]}"


def readout_ref_of(outcome: ArmOutcome) -> Mapping[str, Any]:
    """The exact evidence an arm is cited by: its latest study readout version, else its C202
    binding (a run with no protocol has no study readout)."""
    head = outcome.head_readout
    return outcome.binding.ref if head is None else head.ref


def evidence_basis(arms: Sequence[ComparedArm]) -> tuple[Any, ...]:
    """What each arm rests on now: its exact evidence, its lock (and why it ended) and its
    invalidation. A run with no protocol has no readout version that would show either act."""
    basis: list[Any] = []
    for arm in arms:
        lock, invalidation = arm.outcome.lock, arm.outcome.invalidation
        basis.append((
            ref_key(arm.readout_ref),
            None if lock is None else (ref_key(lock.review.ref), lock.ended),
            None if invalidation is None else ref_key(invalidation.control.ref),
        ))  # fmt: skip
    return tuple(basis)


def _eligibility(judged: JudgedEvaluation) -> str:
    """The arm's eligibility now: a recorded or re-judged invalidation first, else its readout's
    current word; a result with no study readout claims nothing."""
    if any(r.startswith(_INVALIDATED_REASON) for r in judged.reasons):
        return INVALIDATED
    if judged.readout is None:
        return INCONCLUSIVE
    return str(judged.readout["current_eligibility"])


def _same_frame(
    run: RunState,
    arms: Sequence[JudgedEvaluation],
    charter: Mapping[str, Any],
    frozen: Mapping[str, Any],
) -> None:
    included = [str(o["opportunity_id"]) for o in frozen["opportunities"]
                if o["disposition"] == "included"]  # fmt: skip
    first = frame_identity(run, arms[0].outcome, charter, frozen)
    for judged in arms:
        arm = judged.outcome.arm_ref["id"]
        problems = binding_problems(run, judged.outcome, charter)
        problems += accounting_problems(judged.outcome.accounting, included)
        problems += frame_differences(first, frame_identity(run, judged.outcome, charter, frozen))
        if problems:
            raise RunRefusal("conflict", f"arms_not_same_frame:{problems[0]}:{arm}")


def _arm_metrics(
    judged: JudgedEvaluation, frame: FrozenFrame, charter: Mapping[str, Any], run: RunState
) -> list[dict[str, Any]]:
    outcome, method_ref = judged.outcome, charter["metric_policy_ref"]
    rows = recorded_rows(outcome.accounting)
    metrics = interval_readouts(list(rows.values()), run.request.body["frame_ref"], method_ref)
    for stratum in frame.strata:
        held = [row for name, row in rows.items() if name in stratum.opportunity_ids]
        metrics += interval_readouts(held, stratum.ref, method_ref)
    head = outcome.head_readout
    if head is not None:
        metrics += study_readouts(
            head.body["document"], run.request.body["frame_ref"], frame.estimand_metrics
        )
    return metrics


def compare(
    state: EvaluatedState,
    charter: Mapping[str, Any],
    frame: FrozenFrame,
    judged: Sequence[JudgedEvaluation],
    methods: Sequence[str],
    costs: Sequence[ArmCost],
    at: datetime,
    recorded: Sequence[Mapping[str, Any]] = (),
) -> Comparison:
    """The comparison of one completed run judged ``at`` (module docstring). ``recorded``: the
    exact refs of the proposals and investigations recorded on it, part of its version and never of
    its document."""
    run, frozen = state.run, frame.document
    _same_frame(run, judged, charter, frozen)
    arms: list[ComparedArm] = []
    documents: list[dict[str, Any]] = []
    blockers: list[str] = []
    omissions: list[str] = []
    for held, method, cost in zip(judged, methods, costs, strict=True):
        outcome, name = held.outcome, str(held.outcome.arm_ref["id"])
        lock = outcome.lock
        arms.append(ComparedArm(
            arm_id=name, method=method, outcome=outcome, readout_ref=readout_ref_of(outcome),
            eligibility=_eligibility(held), locked=lock is not None and not lock.ended,
            result=str(outcome.binding.body["result"]), cost_known=cost.known,
            whole_cost_known=cost.whole,
        ))  # fmt: skip
        documents.append({
            "arm_ref": dict(outcome.arm_ref),
            "readout_ref": dict(readout_ref_of(outcome)),
            "method": method,
            "opportunity_count": outcome.accounting["opportunity_count"],
            "outcome_counts": dict(outcome.accounting["buckets"]),
            "metrics": _arm_metrics(held, frame, charter, run),
            "cost_readout_refs": [dict(ref) for ref in cost.refs],
        })  # fmt: skip
        omissions += cost.omissions
        for text in (*held.reasons, *lock_omissions(outcome), *act_reasons(outcome)):
            omissions.append(text if text.startswith(_OBLIGATION) else f"{name}:{text}")
    gaps = [f"method_missing:{m}" for m in METHODS if m not in methods]
    gaps += [
        f"unexecuted:{arm.arm_id}:{count}"
        for arm in arms
        if (count := arm.outcome.accounting["buckets"]["unexecuted"])
    ]
    if frozen["denominator"]["completeness"] != "complete_in_frame":
        gaps.append(f"frame_partial:{frozen['denominator']['omitted']}")
    missing = [s for s in frame.strata if s.required and not s.sufficient]
    protocol_bound = all(arm.outcome.head_readout is not None for arm in arms)
    if not protocol_bound:
        blockers.append("study_protocol_absent")
    blockers += gaps
    blockers += [
        f"baseline_not_least_autonomous:{arm.arm_id}"
        for arm in arms
        if same(arm.outcome.arm_ref, charter["baseline_ref"]) and arm.method != LEAST_AUTONOMOUS
    ]
    blockers += [f"stratum_insufficient:{s.cell_id}" for s in missing]
    omissions += [
        f"stratum_independent_groups:{s.cell_id}:{s.groups}_of_{s.needed}" for s in missing
    ]
    blockers += _unmeasured(frame, arms)
    basis = str(charter["truth_basis"])
    if basis not in INDEPENDENT_BASES:
        blockers.append(f"truth_not_independent:{basis}")
    scope = arms[0].outcome.binding.body["eligible_scope"]
    for arm in arms:
        if arm.outcome.binding.body["eligible_scope"] != scope:
            # Another scope is another claim: shown beside the others, never qualified with them.
            blockers.append(f"scope_differs:{arm.arm_id}")
        if arm.eligibility != ELIGIBLE:
            blockers.append(f"readout_{arm.eligibility}:{arm.arm_id}")
        if not arm.locked:
            blockers.append(f"readout_not_locked:{arm.arm_id}")
        elif arm.outcome.lock is not None:
            blockers += [f"lock_pending:{arm.arm_id}:{duty}" for duty in arm.outcome.lock.pending]
        if arm.result == INCONCLUSIVE:
            blockers.append(f"result_undecided:{arm.arm_id}")
    for arm in arms:
        beyond = scope_beyond(arm.outcome.binding.body["eligible_scope"], frame.max_scope)
        if beyond:
            blockers.append(f"scope_beyond_maximum:{arm.arm_id}:{','.join(beyond)}")
    invalidations = [
        dict(o.invalidation.control.ref) for a in arms if (o := a.outcome).invalidation is not None
    ]
    document: dict[str, Any] = {
        "frame_ref": dict(run.request.body["frame_ref"]),
        "split_ref": dict(run.request.body["split_manifest_ref"]),
        "charter_ref": dict(run.charter_ref),
        "arms": documents,
        "complete_same_frame": not gaps,
        "claim_eligibility": _claim(arms, blockers),
        "missing_strata_refs": [dict(s.ref) for s in missing],
        "invalidation_refs": invalidations,
    }
    if protocol_bound:
        document["study_readout_refs"] = [dict(arm.readout_ref) for arm in arms]
    identifier = comparison_id_of(run.run_id)
    # Judged now: another judgment (a lock, an invalidation, a lapse) or another recorded proposal
    # or investigation is another exact version, whether or not the document shows it.
    acts = [evidence_basis(arms), sorted(ref_key(r) for r in recorded)]
    version = f"judged-{content_digest([document, acts])[:24]}"
    ref = {
        "schema_uri": E201,
        "kind": COMPARISON_KIND,
        "id": identifier,
        "version": version,
        "digest": digest_of(COMPARISON_KIND, identifier, version, document),
    }
    return Comparison(
        comparison_id=identifier, ref=ref, at=at, state=state, charter=charter,
        rubric_ref=frozen["rubric_ref"], document=document, arms=tuple(arms),
        blockers=tuple(bounded_omission(b) for b in blockers),
        omissions=tuple(dict.fromkeys(bounded_omission(o) for o in (*blockers, *omissions))),
        obligations=tuple(owed_obligations(*(arm.outcome for arm in arms))),
        charter_superseded=any(CHARTER_SUPERSEDED in held.reasons for held in judged),
    )  # fmt: skip


def _unmeasured(frame: FrozenFrame, arms: Sequence[ComparedArm]) -> list[str]:
    """Each metric the promotion predicate requires that some arm's study does not estimate on its
    untouched rows. An estimand measures the metric its frozen protocol states (``metric_id``),
    whatever the estimand is called, and an exposed challenge or development estimate never measures
    a required one (SP-CLAIM)."""
    found = []
    for name in frame.required_metric_ids:
        for arm in arms:
            head = arm.outcome.head_readout
            results = [] if head is None else head.body["document"]["metrics"]
            held = [r for r in results
                    if frame.estimand_metrics[r["estimand_id"]] == name
                    and r["analytic_role"] == UNTOUCHED]  # fmt: skip
            if not held or any(r["estimate"] is None for r in held):
                found.append(f"required_metric_unmeasured:{name}:{arm.arm_id}")
    return found


def _claim(arms: Sequence[ComparedArm], blockers: Sequence[str]) -> str:
    if any(arm.eligibility == INVALIDATED for arm in arms):
        return INVALIDATED
    if all(
        arm.outcome.accounting["buckets"]["unexecuted"]
        == arm.outcome.accounting["opportunity_count"]
        for arm in arms
    ):
        return UNEXECUTED
    return INCONCLUSIVE if blockers else ELIGIBLE
