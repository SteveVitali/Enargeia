"""What a refusal of a repair command says (ADR-358): for each code of the writer that a command
can meet, fixed words of what to do, and places instead of anything that somebody said."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import engine.repair_runs
from engine.canonical_commits import CommitRefusal
from engine.workbench.repairs.refusals import TEXTS, problem, refused

# The argument of each of the package's own refusals that names its code.
_CODE_AT = {"refuse": 0, "require": 1, "answered": 2, "conforming": 2}
# Only a worker's step, or a caller of the library that breaks its contract, meets these.
NOT_OF_A_COMMAND = {
    "actor_malformed", "budget_root_absent", "change_already_accepted", "change_is_another",
    "change_is_anothers", "change_malformed", "change_not_accepted", "change_not_named",
    "change_outstanding", "clock_unavailable", "comparison_differs", "comparison_unavailable",
    "connection_busy", "control_cannot_settle", "control_receipt_unavailable",
    "evidence_malformed", "group_is_anothers", "group_too_large", "group_unreadable",
    "limit_malformed", "next_action_malformed", "next_action_missing", "obligations_open",
    "outbox_owed", "receipt_is_anothers", "receipt_malformed", "reference_malformed",
    "repair_already_decided", "repair_job_absent", "repair_not_ready", "repair_state_unknown",
    "revision_malformed", "run_malformed", "scopes_malformed", "step_member_misplaced",
    "tenant_required", "transaction_left", "transaction_required", "transition_malformed",
}  # fmt: skip


def _codes() -> set[str]:
    package = Path(engine.repair_runs.__file__).parent
    found = set()
    for file in package.glob("*.py"):
        for call in ast.walk(ast.parse(file.read_text("utf-8"))):
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)):
                continue
            at = _CODE_AT.get(call.func.id)
            if at is None or len(call.args) <= at:
                continue
            for one in ast.walk(call.args[at]):
                if isinstance(one, ast.Constant) and isinstance(one.value, str):
                    found.add(one.value)
    return found


def test_every_code_that_a_command_can_meet_has_its_words() -> None:
    """A new code of the writer is given words, or is said to be none of a command's."""
    codes = _codes()
    assert len(codes) > 80
    assert codes - set(TEXTS) == NOT_OF_A_COMMAND & codes
    assert codes >= NOT_OF_A_COMMAND
    assert all(words and words[0].isupper() and words[-1] == "." for words in TEXTS.values())


@pytest.mark.parametrize("code", ["replacement_unfit", "plan_cannot_be_told"])
def test_a_place_is_named_and_what_else_the_writer_said_is_not(code: str) -> None:
    refusal = CommitRefusal(code, "conflict", "/obligations/P02/a~1b\nsomebody said this")
    told = problem(refusal, of_plan=code == "plan_cannot_be_told")
    (place,) = told.field_errors
    assert place.code == code and place.pointer.endswith("/obligations/P02/a~1b")
    assert place.pointer.startswith("/input/") == (code == "plan_cannot_be_told")
    assert told.detail == TEXTS[code] and "somebody" not in told.detail


def test_a_refusal_without_words_says_at_most_that_nothing_changed() -> None:
    down = problem(CommitRefusal("never_heard_of", "unavailable", "row 7 of somebody"))
    assert (down.status, down.code) == (503, "dependency_unavailable")
    assert down.detail == "What the step needs was not confirmed now. Nothing was changed."
    other = problem(CommitRefusal("never_heard_of", "conflict", "row 7 of somebody"))
    assert (other.status, other.detail, list(other.field_errors)) == (409, None, [])


def test_a_refusal_of_the_owner_points_into_the_input() -> None:
    told = refused("invalid_semantics", 422, "next_due_at_past", "/input/next_due_at")
    assert [(e.pointer, e.code) for e in told.field_errors] == [
        ("/input/next_due_at", "next_due_at_past")
    ]
    assert told.detail == TEXTS["next_due_at_past"]
