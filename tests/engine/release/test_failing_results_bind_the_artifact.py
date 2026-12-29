"""A failing regression result binds its artifact digest for good: across every proposal, every
repair and the whole ledger (ADR-223 §3; OPS04 AC2 "failing tests retained")."""

from __future__ import annotations

import pytest

from engine.release import RegressionResult, RepairLedger, RepairRefused
from tests.engine.release.support import AUTHOR, OTHER, Appointed, ReleaseWorld, proposed, step


@pytest.fixture
def ledger():
    book = RepairLedger(Appointed(), ReleaseWorld())
    book.open("repair-1")
    step(book, "detect_contain", "incident")
    step(book, "scope_diagnosis", "coordinator")
    step(book, "propose", AUTHOR, proposal=proposed())
    view = step(book, "regression", "tester", tests=(RegressionResult("t1", False),))
    assert not view.records[-1].passed
    return book


def test_re_proposing_the_same_artifact_never_drops_its_failing_test(ledger):
    """Re-review MAJOR-3: a new proposal digest of the same artifact still carries t1."""
    step(ledger, "propose", AUTHOR, proposal=proposed(semantic_evidence_ref="evidence-2"))
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", tests=(RegressionResult("t2", True),))
    with pytest.raises(RepairRefused, match="failing_result_flipped"):
        step(ledger, "regression", "tester",
             tests=(RegressionResult("t1", True), RegressionResult("t2", True)))  # fmt: skip
    view = step(ledger, "regression", "tester",
                tests=(RegressionResult("t1", False), RegressionResult("t2", True)))  # fmt: skip
    assert not view.records[-1].passed and "failing:t1" in view.records[-1].reasons
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "sandbox_replay", "replayer")


def test_a_second_repair_of_the_same_artifact_keeps_the_failing_test(ledger):
    """Re-review MAJOR-3: the second attack path, another repair of the ledger."""
    ledger.open("repair-2")
    step(ledger, "detect_contain", "incident", repair_id="repair-2")
    step(ledger, "scope_diagnosis", "coordinator", repair_id="repair-2")
    step(ledger, "propose", AUTHOR, repair_id="repair-2", proposal=proposed(proposal_id="p-2"))
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", repair_id="repair-2",
             tests=(RegressionResult("t2", True),))  # fmt: skip


def test_a_pass_needs_another_artifact_the_test_passed_against(ledger):
    step(ledger, "propose", AUTHOR, proposal=proposed(artifact_digest=OTHER))
    view = step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    assert view.records[-1].passed


def test_any_failing_test_of_the_artifact_that_passes_is_a_flip():
    """Re-review RR9: one of two failing tests passing is refused, not only both."""
    book = RepairLedger(Appointed(), ReleaseWorld())
    book.open("repair-1")
    step(book, "detect_contain", "incident")
    step(book, "scope_diagnosis", "coordinator")
    step(book, "propose", AUTHOR, proposal=proposed())
    step(book, "regression", "tester",
         tests=(RegressionResult("t1", False), RegressionResult("t2", False)))  # fmt: skip
    step(book, "propose", AUTHOR, proposal=proposed(semantic_evidence_ref="evidence-2"))
    with pytest.raises(RepairRefused, match="failing_result_flipped"):
        step(book, "regression", "tester",
             tests=(RegressionResult("t1", True), RegressionResult("t2", False)))  # fmt: skip
