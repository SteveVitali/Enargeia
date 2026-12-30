"""The rules of a continuing bounded investigation of an unresolved method (17 §5; G4 §8).

One record keeps the observed failure or question, the hypothesis, the competent baseline and the
credible alternatives, the original evidence with the contrary findings (or where they were searched
for), a finite effort with its stopping rule, the named owner and method executor, and exactly one
next action:

* ``continue``: the next bounded experiment, an exact recorded study protocol no run has looked at;
* ``reject``: the arm given up, on the evidence cited; the baseline stays;
* ``adopt``: the arm whose independent, still current approving proposal is cited. The record itself
  promotes and activates nothing.

``draft_problem`` checks the members alone; the registry resolves every reference.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from engine.evaluation_design import same
from engine.evaluation_runs import RunRefusal, ref_key

from .records import Comparison, InvestigationDraft
from .vocabulary import ACTIONS, EXECUTORS

TEXT_MAX: Final = 4096
_TEXTS: Final = ("question", "failure", "hypothesis", "owner", "stop_rule", "effort_unit",
                 "rationale")  # fmt: skip


def _invalid(code: str, member: str) -> RunRefusal:
    return RunRefusal("invalid", code, f"/{member}")


def _text(value: object, member: str) -> None:
    if type(value) is not str or not value.strip():
        raise _invalid("investigation_member_missing", member)
    if len(value) > TEXT_MAX or "\x00" in value:
        raise _invalid("investigation_text", member)


def check_draft(draft: InvestigationDraft) -> None:
    """Refuse (422) a draft that leaves a duty of the record open (module docstring)."""
    for member in _TEXTS:
        _text(getattr(draft, member), member)
    if draft.executor not in EXECUTORS:
        raise _invalid("executor_unknown", "executor")
    if type(draft.effort_limit) is not int or draft.effort_limit < 1:
        raise _invalid("effort_not_finite", "effort_limit")
    if draft.action not in ACTIONS:
        raise _invalid("action_unknown", "action")
    if not draft.evidence_refs:
        raise _invalid("evidence_missing", "evidence_refs")
    if not draft.contrary_refs:
        if draft.contrary_search is None:
            raise _invalid("contrary_findings_missing", "contrary_refs")
        _text(draft.contrary_search, "contrary_search")
    needed = {
        "continue": ("next_study_ref",),
        "reject": ("candidate_ref",),
        "adopt": ("candidate_ref", "proposal_ref"),
    }[draft.action]
    for member in ("next_study_ref", "candidate_ref", "proposal_ref"):
        if (getattr(draft, member) is not None) != (member in needed):
            raise _invalid(f"next_action_member:{draft.action}", member)


def check_alternatives(draft: InvestigationDraft, comparison: Comparison) -> None:
    """The baseline is the charter's own and each alternative another arm of the comparison."""
    if not same(draft.baseline_ref, comparison.charter["baseline_ref"]):
        raise RunRefusal("conflict", "baseline_not_comparisons", "/baseline_ref")
    if not draft.alternative_refs:
        raise _invalid("alternatives_missing", "alternative_refs")
    arms = {ref_key(arm.outcome.arm_ref) for arm in comparison.arms}
    seen = {ref_key(draft.baseline_ref)}
    for index, ref in enumerate(draft.alternative_refs):
        pointer = f"/alternative_refs/{index}"
        if ref_key(ref) not in arms:
            raise RunRefusal("conflict", "alternative_not_compared", pointer)
        if ref_key(ref) in seen:
            raise RunRefusal("invalid", "alternative_repeated", pointer)
        seen.add(ref_key(ref))


def body_of(draft: InvestigationDraft, comparison_ref: Mapping[str, Any]) -> dict[str, Any]:
    """The immutable recorded body: every member as authored, and the exact comparison judged."""

    def ref(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
        return None if value is None else dict(value)

    return {
        "comparison_ref": dict(comparison_ref),
        "question": draft.question,
        "failure": draft.failure,
        "hypothesis": draft.hypothesis,
        "owner": draft.owner,
        "executor": draft.executor,
        "baseline_ref": dict(draft.baseline_ref),
        "alternative_refs": [dict(r) for r in draft.alternative_refs],
        "evidence_refs": [dict(r) for r in draft.evidence_refs],
        "contrary_refs": [dict(r) for r in draft.contrary_refs],
        "contrary_search": draft.contrary_search,
        "effort": {"limit": draft.effort_limit, "unit": draft.effort_unit},
        "stop_rule": draft.stop_rule,
        "action": draft.action,
        "rationale": draft.rationale,
        "next_study_ref": ref(draft.next_study_ref),
        "candidate_ref": ref(draft.candidate_ref),
        "proposal_ref": ref(draft.proposal_ref),
    }
