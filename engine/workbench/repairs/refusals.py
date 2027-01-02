"""What a refusal of a repair command says: its E201 status, and in fixed words what stands in the
way and what to do about it (ADR-358 §7).

``detail`` never holds anything that the caller or a record said. Where something has to be named,
``field_errors`` has its place: in the input that was sent, or in the record that the command
named."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from engine.canonical_commits import CommitRefusal

from ..commands import CommandRefusal, FieldError

_STATUS: Final[Mapping[str, tuple[str, int]]] = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("dependency_unavailable", 503),
}
_CODES: Final[Mapping[str, tuple[str, int]]] = {
    "budget_exhausted": ("budget_exhausted", 429),
    "budget_expired": ("budget_exhausted", 429),
    "control_unavailable": ("current_authority_unknown", 503),
    # Each is of something else that the caller named than the target of the path.
    "repair_root_absent": ("conflict", 409),
    "repair_root_differs": ("conflict", 409),
    "replacement_absent": ("invalid_semantics", 422),
    "lease_held": ("conflict", 409),
    "cancelled": ("conflict", 409),
    "deadline": ("conflict", 409),
}
_CHANGED: Final = "It changed since it was read. Read it again, and decide on what stands now."
_ANOTHER_ROOT: Final = (
    "To end this repair, ask for one of the same change under a root that has room, and cancel "
    "this one under that root, naming the other as what takes over."
)
_PLAN: Final = "The plan is not sound as it was sent. Correct it where its planner made it."
_NOT_SAID: Final = "What the step needs was not confirmed now. Nothing was changed."
_ACCEPTED: Final = (
    "A change that this repair was ready with was accepted. Only the record of that acceptance "
    "takes it further, and whoever works on the repair writes it."
)
_DETAILS: Final[Mapping[str, str]] = {
    # what the command names
    "repair_absent": "There is no such repair.",
    "action_absent": "The plan of this repair declares no such obligation.",
    "repair_revision_stale": _CHANGED,
    "repair_head_differs": _CHANGED,
    "replacement_head_differs": "The repair that is to take over changed since it was read. Read "
    "it again, and name it as it stands now.",
    "action_state_stale": _CHANGED,
    "policy_epoch_changed": _CHANGED,
    "target_differs": "The input names another target than the path.",
    "reference_not_exact": "What a repair rests on is named exactly: give its version and digest.",
    "basis_ambiguous": "The basis names more than one of a kind of which the command takes one.",
    "checkpoint_not_used": "This command has no use for a checkpoint: leave it out.",
    "plan_missing": "Name the plan version that the repair is to go on with.",
    "nul_character": "No text may hold a NUL character.",
    # the root and the job
    "repair_root_absent": "The budget root that the command names is not one of this scope.",
    "repair_root_differs": "The command has to name the budget root of this repair, or, to cancel "
    "it, the root of the repair that takes over.",
    "repair_root_over": "The budget root has ended, expired or was cancelled, so nothing is done "
    "under it any more. " + _ANOTHER_ROOT,
    "budget_root_differs": "The plan is bound to another budget root than the command names.",
    "budget_exhausted": "The budget root pays for nothing more. " + _ANOTHER_ROOT,
    "budget_expired": "The budget root has expired. " + _ANOTHER_ROOT,
    "deadline": "The budget root has reached its end. " + _ANOTHER_ROOT,
    "cancelled": "The budget root was cancelled. " + _ANOTHER_ROOT,
    "lease_held": "Somebody works on this repair at the moment. Send the same command again "
    "later: a worker that stopped is released by the next one.",
    "repair_job_unfinished": "The job of this command is there, and did not end with a result.",
    "repair_policy_superseded": "The policy records under which the workbench acts on repairs are "
    "not current any more. Whoever runs it has to name the current ones.",
    "serialization_exhausted": "Others changed the same records at this moment: send it again.",
    "control_unavailable": "Current control was not confirmed, so nothing was changed.",
    "commit_refused": "The database did not take the step. Nothing was changed.",
    # asking for a repair
    "effect_conflict": "A repair of this plan under this root is there already: another "
    "command asked for it. Open that one.",
    "identifier_conflict": "A record of this name is there already. A plan is made under a name, "
    "or a version, of its own.",
    "too_many_open_repairs": "The tenant has as many open repairs as can be read at once. With "
    "one more, everything would be withheld. End or hand over an open repair first.",
    "plan_cannot_be_told": "With so many obligations, references or words, nobody could open the "
    "repair to work on it. Plan it in parts.",
    "repair_planner_unavailable": "Nothing that makes repair plans gave this exact record. Check "
    "its name, version and digest. If they are right, the planner is not connected or did not "
    "answer. Nothing was changed.",
    # taking a repair up, replanning it
    "repair_not_interrupted": "The repair is at work: there is nothing to resume.",
    "barrier_missing": "The repair has to stand behind a serving barrier: name the current one.",
    "barrier_not_current": "The serving barrier is not confirmed as current and wide enough. Name "
    "the one that is installed now.",
    "barrier_without_containment": "The plan withholds nothing, so the repair takes no barrier.",
    "stale_plan_needs_new_version": "The plan is stale: replan the repair.",
    "plan_version_not_newer": "A new plan is a later version of the plan that the repair has.",
    "plan_trigger_differs": "The plan is for another change or cause: that is another repair.",
    "plan_drops_roots": "The plan leaves out something that the repair already asks about.",
    "plan_base_older": "The plan was made on older commits than the one that the repair has.",
    "action_dropped_by_plan": "The plan leaves out an obligation of the repair, or targets of it.",
    "change_was_accepted": _ACCEPTED,
    "repair_undecided": "Nothing was accepted or confirmed for this repair yet.",
    "decided_repair_goes_on": "What this repair is for was accepted or confirmed, so it is "
    "neither cancelled nor replanned. What it owes is worked on to the end.",
    "impact_unproven": "The whole impact of the plan is not confirmed by its owner now.",
    "impact_grew": "More rests on the change than the plan says: replan the repair.",
    "impact_incomplete": "The plan does not claim to know the whole impact, and it has to here.",
    "repair_history_full": "The repair has had as many steps as it can have, but for those that "
    "end it. Hand it over, or end it.",
    "repair_is_over": "The repair is over.",
    "repair_state_skipped": "The repair does not go from its present state to that one.",
    "repair_resumes_at_its_target": "An interrupted repair is resumed before anything else.",
    # ending and handing over
    "repair_still_owed": "The repair still owes work, or holds something. Name the repair that "
    "takes over what it owes and holds.",
    "replacement_absent": "The repair that is to take over is not there.",
    "replacement_unfit": "The repair that is to take over has to be contained and open, asked for "
    "by another job, for the same change and cause, on a base as late, and it has to hold as much. "
    "It declares every obligation of this one with all its targets, and for each that is still "
    "owed it has all the evidence: a disposition of its own obligation brings evidence over. The "
    "places named here are what it lacks.",
    # obligations
    "action_kept": "What is settled is not opened again by a disposition.",
    "action_evidence_full": "The obligation has so much evidence that only what settles it still "
    "has room. Settle it, or hand the repair over.",
    "action_too_large": "An obligation takes at most 1,024 references of a kind.",
    "action_without_evidence": "Work that failed or is done is shown by a receipt or by evidence: "
    "name it.",
    "action_is_another": "The targets and the scope of an obligation are those of the plan.",
    "action_evidence_dropped": "The evidence of an obligation is never dropped.",
    "layer_unconfirmed": "The owner of this layer does not confirm now what the receipt says, so "
    "the obligation stays open.",
    "layer_says_otherwise": "The owner of this layer says otherwise of this obligation now.",
    "recipient_not_reached": "A copy that somebody else holds is settled by an actual notice to "
    "them, or a repair with them.",
    "obligation_has_no_children": "An obligation of a repair has no children to name.",
    "completion_without_receipt": "A completion names the receipt of what was done.",
    "next_due_at_past": "The time by which something happens next has to lie ahead.",
    "obligation_owner_ineligible": "Only an active member of the tenant can have an obligation.",
    "evidence_missing_or_too_large": "The command names too much evidence for one step.",
    "g4_transition_unapproved": "No transition of a repair, and none of its job, is a pause.",
    "receipt_unrepresentable": "The step could not be told in a receipt, so it was not taken.",
    "repair_exceeds_response_bound": "The plan and the last step of this repair are too long for "
    "one answer. What is said of it stands here; its steps and obligations are read in pages.",
    "repair_rows_differ": "What is stored about this repair contradicts itself. It goes on "
    "withholding what it holds, and nobody can change it here.",
}
_OF_A_PLAN: Final = (
    "action_malformed", "action_repeated", "action_end_misstated", "action_without_next_action",
    "controlled_copy_called_uncontrolled", "retention_without_basis", "effect_count_differs",
    "impact_overstated", "layer_scope_uncovered", "layer_without_action", "nothing_to_repair",
    "plan_base_differs", "plan_cause_differs", "plan_claims_work", "plan_containment_differs",
    "plan_malformed", "plan_too_large", "containment_malformed", "containment_too_large",
    "repair_record_conflict", "repair_record_digest", "repair_record_malformed",
    "repair_record_too_large", "root_malformed", "root_version_missing", "root_version_unknown",
    "identifier_malformed", "restoration_names_no_barrier",
)  # fmt: skip
TEXTS: Final[Mapping[str, str]] = dict.fromkeys(_OF_A_PLAN, _PLAN) | dict(_DETAILS)


def problem(refusal: CommitRefusal, *, of_plan: bool = False) -> CommandRefusal:
    """The closed Problem of what the writer or the kernel refused. ``of_plan``: the input was the
    plan itself, so a place in it is a place in the input."""
    default = _STATUS.get(refusal.disposition, _STATUS["unavailable"])
    code, status = _CODES.get(refusal.code, default)
    places = [place for place in refusal.detail.split("\n") if place.startswith("/")]
    within = "/input" if of_plan else ""
    told = of_plan or refusal.code == "replacement_unfit"
    return CommandRefusal(
        code, status, refusal.code,
        field_errors=[FieldError(within + place, refusal.code) for place in places if told],
        detail=TEXTS.get(refusal.code, _NOT_SAID if status == 503 else None),
    )  # fmt: skip


def refused(code: str, status: int, why: str, pointer: str | None = None) -> CommandRefusal:
    """A refusal of this owner's own, with its words."""
    errors = [] if pointer is None else [FieldError(pointer, why)]
    return CommandRefusal(code, status, why, field_errors=errors, detail=TEXTS.get(why))


__all__ = ["TEXTS", "problem", "refused"]
