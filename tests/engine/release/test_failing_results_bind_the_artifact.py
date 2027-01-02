"""A failing regression result binds its artifact digest for good, and its test ID across every
later artifact of the proposal's lineage: a pass needs that same test, in the proposal's test
manifest, run passing against another artifact (ADR-223 §3, ADR-224 §2; OPS04 AC2 "failing
tests retained")."""

from __future__ import annotations

import pytest

from engine.release import RegressionResult, RepairLedger, RepairRefused
from engine.release.repair import regression_manifest_digest
from tests.engine.release.support import (
    AUTHOR,
    MANIFEST2,
    OTHER,
    TESTS2,
    Appointed,
    ReleaseWorld,
    hexdigest,
    proposed,
    step,
)

RENAMED = ("t1-renamed",)
SPLIT = ("t1a", "t1b")


def failed_t1(book: RepairLedger, repair_id: str = "repair-1") -> None:
    book.open(repair_id)
    step(book, "detect_contain", "incident", repair_id=repair_id)
    step(book, "scope_diagnosis", "coordinator", repair_id=repair_id)
    step(book, "propose", AUTHOR, repair_id=repair_id, proposal=proposed())
    view = step(book, "regression", "tester", repair_id=repair_id,
                tests=(RegressionResult("t1", False),))  # fmt: skip
    assert not view.records[-1].passed


@pytest.fixture
def ledger():
    book = RepairLedger(Appointed(), ReleaseWorld())
    failed_t1(book)
    return book


def test_re_proposing_the_same_artifact_never_drops_its_failing_test(ledger):
    """Re-review MAJOR-3: a new proposal digest of the same artifact still carries t1."""
    step(ledger, "propose", AUTHOR,
         proposal=proposed(semantic_evidence_ref="evidence-2",
                           test_manifest_digest=TESTS2))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", manifest=MANIFEST2,
             tests=(RegressionResult("t2", True),))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_flipped"):
        step(ledger, "regression", "tester", manifest=MANIFEST2,
             tests=(RegressionResult("t1", True), RegressionResult("t2", True)))  # fmt: skip
    view = step(ledger, "regression", "tester", manifest=MANIFEST2,
                tests=(RegressionResult("t1", False), RegressionResult("t2", True)))  # fmt: skip
    assert not view.records[-1].passed and "failing:t1" in view.records[-1].reasons
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "sandbox_replay", "replayer")


def test_a_second_repair_of_the_same_artifact_keeps_the_failing_test(ledger):
    """Re-review MAJOR-3: the second attack path, another repair of the ledger."""
    ledger.open("repair-2")
    step(ledger, "detect_contain", "incident", repair_id="repair-2")
    step(ledger, "scope_diagnosis", "coordinator", repair_id="repair-2")
    step(ledger, "propose", AUTHOR, repair_id="repair-2",
         proposal=proposed(proposal_id="p-2", test_manifest_digest=TESTS2))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", repair_id="repair-2", manifest=MANIFEST2,
             tests=(RegressionResult("t2", True),))  # fmt: skip


def test_a_pass_needs_the_same_test_run_passing_against_another_artifact(ledger):
    step(ledger, "propose", AUTHOR, proposal=proposed(artifact_digest=OTHER))
    view = step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    assert view.records[-1].passed


def test_the_re_reviewers_rename_attack_is_refused(ledger):
    """Re-review 2 MINOR-2, the probe exactly: t1 fails on A; B keeps the manifest and only
    ``t1-renamed=pass`` is submitted. Refused; replay and impact never follow."""
    step(ledger, "propose", AUTHOR, proposal=proposed(artifact_digest=OTHER))
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", tests=(RegressionResult("t1-renamed", True),))
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "sandbox_replay", "replayer")


def test_a_renamed_failing_test_never_satisfies_the_binding_on_a_new_artifact(ledger):
    """Re-review 2 MINOR-2: t1 fails on A; B's manifest renames it and the renamed test passes.
    Refused: t1 binds every later artifact of the lineage by its ID."""
    renamed = regression_manifest_digest(RENAMED)
    step(ledger, "propose", AUTHOR,
         proposal=proposed(artifact_digest=OTHER, test_manifest_digest=renamed))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", manifest=RENAMED,
             tests=(RegressionResult("t1-renamed", True),))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", manifest=RENAMED,
             tests=(RegressionResult("t1-renamed", True),
                    RegressionResult("t1", True)))  # fmt: skip
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "sandbox_replay", "replayer")


def test_a_split_failing_test_never_satisfies_the_binding(ledger):
    split = regression_manifest_digest(SPLIT)
    step(ledger, "propose", AUTHOR,
         proposal=proposed(artifact_digest=OTHER, test_manifest_digest=split))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", manifest=SPLIT,
             tests=(RegressionResult("t1a", True), RegressionResult("t1b", True)))  # fmt: skip


def test_the_binding_holds_on_every_later_artifact_after_a_pass(ledger):
    """Stays binding: after t1 passed on B, a third artifact C still runs t1."""
    step(ledger, "propose", AUTHOR, proposal=proposed(artifact_digest=OTHER))
    step(ledger, "regression", "tester", tests=(RegressionResult("t1", False),))
    step(ledger, "propose", AUTHOR,
         proposal=proposed(artifact_digest=hexdigest("third"),
                           test_manifest_digest=regression_manifest_digest(RENAMED)))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", manifest=RENAMED,
             tests=(RegressionResult("t1-renamed", True),))  # fmt: skip


def test_a_new_repair_of_the_same_base_release_keeps_the_failing_test_id(ledger):
    """The lineage is the repair and the base release: opening another repair of the same base
    with a new artifact never escapes the binding."""
    ledger.open("repair-2")
    step(ledger, "detect_contain", "incident", repair_id="repair-2")
    step(ledger, "scope_diagnosis", "coordinator", repair_id="repair-2")
    renamed = regression_manifest_digest(RENAMED)
    step(ledger, "propose", AUTHOR, repair_id="repair-2",
         proposal=proposed(proposal_id="p-2", artifact_digest=OTHER,
                           test_manifest_digest=renamed))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", repair_id="repair-2", manifest=RENAMED,
             tests=(RegressionResult("t1-renamed", True),))  # fmt: skip


def test_a_repair_keeps_its_failing_test_id_when_its_base_changes(ledger):
    """The repair is a lineage of its own: a later proposal on another base still runs t1."""
    renamed = regression_manifest_digest(RENAMED)
    step(ledger, "propose", AUTHOR,
         proposal=proposed(artifact_digest=OTHER, base_release_digest=hexdigest("base-2"),
                           test_manifest_digest=renamed))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", manifest=RENAMED,
             tests=(RegressionResult("t1-renamed", True),))  # fmt: skip


def test_another_base_release_in_another_repair_is_another_lineage(ledger):
    ledger.open("repair-2")
    step(ledger, "detect_contain", "incident", repair_id="repair-2")
    step(ledger, "scope_diagnosis", "coordinator", repair_id="repair-2")
    renamed = regression_manifest_digest(RENAMED)
    step(ledger, "propose", AUTHOR, repair_id="repair-2",
         proposal=proposed(proposal_id="p-2", artifact_digest=OTHER,
                           base_release_digest=hexdigest("base-2"),
                           test_manifest_digest=renamed))  # fmt: skip
    view = step(ledger, "regression", "tester", repair_id="repair-2", manifest=RENAMED,
                tests=(RegressionResult("t1-renamed", True),))  # fmt: skip
    assert view.records[-1].passed


def test_any_failing_test_of_the_artifact_that_passes_is_a_flip():
    """Re-review RR9: one of two failing tests passing is refused, not only both."""
    book = RepairLedger(Appointed(), ReleaseWorld())
    book.open("repair-1")
    step(book, "detect_contain", "incident")
    step(book, "scope_diagnosis", "coordinator")
    step(book, "propose", AUTHOR, proposal=proposed(test_manifest_digest=TESTS2))
    step(book, "regression", "tester", manifest=MANIFEST2,
         tests=(RegressionResult("t1", False), RegressionResult("t2", False)))  # fmt: skip
    step(book, "propose", AUTHOR,
         proposal=proposed(semantic_evidence_ref="evidence-2",
                           test_manifest_digest=TESTS2))  # fmt: skip
    with pytest.raises(RepairRefused, match="failing_result_flipped"):
        step(book, "regression", "tester", manifest=MANIFEST2,
             tests=(RegressionResult("t1", True), RegressionResult("t2", False)))  # fmt: skip


# --- the proposal's test manifest -----------------------------------------------------------


def manifest_ledger(**proposal: object) -> RepairLedger:
    book = RepairLedger(Appointed(), ReleaseWorld())
    book.open("repair-1")
    step(book, "detect_contain", "incident")
    step(book, "scope_diagnosis", "coordinator")
    step(book, "propose", AUTHOR, proposal=proposed(**proposal))
    return book


@pytest.mark.parametrize(
    ("manifest", "code"),
    [(None, "test_manifest_required"), ((), "test_manifest_required"),
     (["t1", "t2"], "test_manifest_required"), (("t1", "t1"), "test_manifest_invalid"),
     (("t1", ""), "test_manifest_invalid"), (("t1", 2), "test_manifest_invalid"),
     (("t1",), "test_manifest_mismatch"), (("t1", "t2", "t3"), "test_manifest_mismatch")],
    ids=["none", "empty", "list", "repeated", "blank", "not-text", "fewer", "more"],
)  # fmt: skip
def test_a_regression_names_exactly_its_proposals_manifest(manifest, code):
    book = manifest_ledger(test_manifest_digest=TESTS2)
    with pytest.raises(RepairRefused, match=code):
        step(book, "regression", "tester", manifest=manifest,
             tests=(RegressionResult("t1", True), RegressionResult("t2", True)))  # fmt: skip


def test_every_manifest_test_runs():
    book = manifest_ledger(test_manifest_digest=TESTS2)
    with pytest.raises(RepairRefused, match="test_not_run"):
        step(book, "regression", "tester", manifest=MANIFEST2,
             tests=(RegressionResult("t1", True),))  # fmt: skip


def test_a_result_outside_the_manifest_never_counts():
    book = manifest_ledger()
    with pytest.raises(RepairRefused, match="test_outside_manifest"):
        step(book, "regression", "tester",
             tests=(RegressionResult("t1", True), RegressionResult("t9", True)))  # fmt: skip
    view = step(book, "regression", "tester", tests=(RegressionResult("t1", True),))
    assert view.records[-1].passed


def test_the_manifest_digest_is_the_sorted_ids():
    assert regression_manifest_digest(("t2", "t1")) == regression_manifest_digest(MANIFEST2)
    assert regression_manifest_digest(("t1",)) != regression_manifest_digest(MANIFEST2)
