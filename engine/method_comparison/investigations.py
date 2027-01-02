"""The rules of a continuing bounded investigation of an unresolved method (17 §5; G4 §8).

One record keeps the observed failure or question, the hypothesis, the competent baseline and the
credible alternatives, the original evidence with its scope and limitations and the contrary
findings (or where they were searched for), what acceptance rests on, a finite effort with its
stopping rule, the named owner and method executor, and exactly one next action:

* ``continue``: the next bounded experiment, an exact recorded study protocol its owner lets a run
  bind now and no run has looked at;
* ``reject``: the arm given up, on evidence of that arm; the baseline stays;
* ``adopt``: the arm whose independent, still current approving proposal is cited. The record itself
  promotes and activates nothing.

The effort is bounded by the stop rule's own number in the same unit (``stop_limit``); the packet
gives no cap of its own (D-EVAL02B-2). ``check_draft`` checks the members alone, every reference
typed and exact among them, and the registry resolves every reference a version adds; what the head
holds was resolved when it was recorded and is kept as it was (``added_refs``). ``check_revision``:
a next version keeps every evidence, contrary and limitation entry of the head and its stated
search, which it may only continue, and never more effort than it; ``only_evidence`` says whether it
adds evidence and nothing else, which decides nothing.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from engine.evaluation_design import FIELDS, DesignRefusal, same
from engine.evaluation_runs import RunRefusal, ref_key

from .records import Comparison, InvestigationDraft
from .vocabulary import ACTIONS, EXECUTORS, LEAST_AUTONOMOUS, SAFE_INTEGER

TEXT_MAX: Final = 4096
_TEXTS: Final = ("question", "failure", "hypothesis", "owner", "stop_rule", "effort_unit",
                 "rationale", "evidence_scope")  # fmt: skip
# What a version may add to without deciding anything; its other members are the decision.
_EVIDENCE: Final = ("evidence_refs", "contrary_refs", "limitations")
_REFERENCES: Final = (
    "baseline_ref", "alternative_refs", "evidence_refs", "contrary_refs", "acceptance_refs",
    "next_study_ref", "candidate_ref", "proposal_ref",
)  # fmt: skip
_SERVER: Final = ("comparison_ref", "decided_by", "decided_in")
# The members a reference is held in, by what it was resolved as: evidence for or against the
# method is one pool, so a finding the head cites as evidence is not new as a contrary one.
_HELD_IN: Final = {
    "evidence_refs": ("evidence_refs", "contrary_refs"),
    "contrary_refs": ("evidence_refs", "contrary_refs"),
    "acceptance_refs": ("acceptance_refs",),
}


def _invalid(code: str, member: str) -> RunRefusal:
    return RunRefusal("invalid", code, f"/{member}")


def encodable(text: str) -> bool:
    """Whether a text can be stored and hashed: no NUL and no lone surrogate."""
    return not any(char == "\x00" or "\ud800" <= char <= "\udfff" for char in text)


def _text(value: object, member: str) -> None:
    if type(value) is not str or not value.strip():
        raise _invalid("investigation_member_missing", member)
    if len(value) > TEXT_MAX or not encodable(value):
        raise _invalid("investigation_text", member)


def _reference(value: object, pointer: str) -> None:
    """Refuse a reference that is not exactly an E201 ``VersionedRef``: a member missing, of
    another type or not one of its five."""
    if not isinstance(value, Mapping):
        raise RunRefusal("invalid", "type", pointer)
    try:
        found = FIELDS.ref(dict(value), pointer)
    except DesignRefusal as refusal:
        raise RunRefusal("invalid", refusal.code, refusal.pointer) from None
    if "digest" not in found:
        raise RunRefusal("invalid", "unversioned_ref", pointer)


def check_draft(draft: InvestigationDraft) -> None:
    """Refuse (422) a draft that leaves a duty of the record open (module docstring)."""
    for member in _TEXTS:
        _text(getattr(draft, member), member)
    if draft.executor not in EXECUTORS:
        raise _invalid("executor_unknown", "executor")
    for member in ("effort_limit", "stop_limit"):
        amount = getattr(draft, member)
        if type(amount) is not int or not 1 <= amount <= SAFE_INTEGER:
            raise _invalid("effort_not_finite", member)
    if draft.effort_limit > draft.stop_limit:
        raise _invalid("effort_beyond_stop_rule", "effort_limit")
    if draft.action not in ACTIONS:
        raise _invalid("action_unknown", "action")
    if not draft.evidence_refs:
        raise _invalid("evidence_missing", "evidence_refs")
    if draft.contrary_search is not None:
        _text(draft.contrary_search, "contrary_search")
    elif not draft.contrary_refs:
        raise _invalid("contrary_findings_missing", "contrary_refs")
    if not draft.limitations:
        raise _invalid("limitations_missing", "limitations")
    for limitation in draft.limitations:
        _text(limitation, "limitations")
    if not draft.acceptance_refs:
        raise _invalid("acceptance_missing", "acceptance_refs")
    needed = {
        "continue": ("next_study_ref",),
        "reject": ("candidate_ref",),
        "adopt": ("candidate_ref", "proposal_ref"),
    }[draft.action]
    for member in ("next_study_ref", "candidate_ref", "proposal_ref"):
        if (getattr(draft, member) is not None) != (member in needed):
            raise _invalid(f"next_action_member:{draft.action}", member)
    for member in _REFERENCES:
        held = getattr(draft, member)
        if isinstance(held, tuple):
            for index, ref in enumerate(held):
                _reference(ref, f"/{member}/{index}")
        elif held is not None:
            _reference(held, f"/{member}")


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


def check_choice(draft: InvestigationDraft, comparison: Comparison) -> str | None:
    """The compared arm a ``reject`` or ``adopt`` names (``None``: a ``continue`` names none). The
    least autonomous arm is the baseline (11 §4) and is never given up, and an arm is given up only
    on its own evidence, never on another arm's alone."""
    if draft.candidate_ref is None:
        return None
    chosen = next(
        (a for a in comparison.arms if same(a.outcome.binding.ref, draft.candidate_ref)), None
    )
    if chosen is None:
        raise RunRefusal("conflict", "candidate_not_compared", "/candidate_ref")
    if draft.action == "reject":
        if chosen.method == LEAST_AUTONOMOUS or same(chosen.outcome.arm_ref, draft.baseline_ref):
            raise RunRefusal("invalid", "baseline_not_rejectable", "/candidate_ref")
        own = {ref_key(chosen.readout_ref), ref_key(chosen.outcome.binding.ref)}
        if not own & {ref_key(ref) for ref in draft.evidence_refs}:
            raise RunRefusal("invalid", "rejection_evidence_missing", "/evidence_refs")
    return chosen.arm_id


def check_revision(head: Mapping[str, Any], body: Mapping[str, Any]) -> None:
    """Refuse (422) a next version that loses anything the head keeps or takes more effort."""
    for member in _EVIDENCE:
        if any(entry not in body[member] for entry in head[member]):
            raise _invalid("investigation_evidence_dropped", member)
    if head["contrary_search"] is not None and body["contrary_search"] is None:
        raise _invalid("investigation_evidence_dropped", "contrary_search")
    if not _continues(head["contrary_search"], body["contrary_search"]):
        raise _invalid("contrary_search_overwritten", "contrary_search")
    if body["effort"]["unit"] != head["effort"]["unit"]:
        raise _invalid("effort_unit_changed", "effort_unit")
    if body["effort"]["limit"] > head["effort"]["limit"]:
        raise _invalid("effort_raised", "effort_limit")


def _continues(held: str | None, stated: str | None) -> bool:
    """Whether a stated search is the held one, or that one followed by more words: a longer last
    word (``u1`` made ``u10``) would change what was found."""
    if held is None or stated is None or stated == held:
        return True
    return stated.startswith(held) and stated[len(held)].isspace()


def added_refs(
    head: Mapping[str, Any] | None, draft: InvestigationDraft
) -> list[tuple[str, int, Mapping[str, Any]]]:
    """``(member, position, ref)`` of every reference the head does not hold, all five members
    equal: the ones to resolve now. The rest stay as recorded, whatever happened to them since."""
    found = []
    for member, pools in _HELD_IN.items():
        held = [] if head is None else [dict(r) for name in pools for r in head[name]]
        found += [(member, i, ref) for i, ref in enumerate(getattr(draft, member))
                  if dict(ref) not in held]  # fmt: skip
    return found


def only_evidence(head: Mapping[str, Any], body: Mapping[str, Any]) -> bool:
    """Whether a next version changes nothing but its evidence members."""
    aside = {*_EVIDENCE, *_SERVER}
    return all(value == head[name] for name, value in body.items() if name not in aside)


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
        "evidence_scope": draft.evidence_scope,
        "limitations": list(draft.limitations),
        "acceptance_refs": [dict(r) for r in draft.acceptance_refs],
        "effort": {"limit": draft.effort_limit, "unit": draft.effort_unit},
        "stop_rule": draft.stop_rule,
        "stop_limit": draft.stop_limit,
        "action": draft.action,
        "rationale": draft.rationale,
        "next_study_ref": ref(draft.next_study_ref),
        "candidate_ref": ref(draft.candidate_ref),
        "proposal_ref": ref(draft.proposal_ref),
    }
