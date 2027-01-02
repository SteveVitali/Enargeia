"""The evaluator judges truth and candidates someone else made (ADR-248 §5)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_runs import RunRefusal
from tests.support.evaluation_design import ADJUDICATOR, LABELER, REALM
from tests.support.evaluation_runs import ARM_AUTHOR, EVALUATOR, RunWorld, run_world


def _refused(call: Any, kind: str, code: str) -> None:
    with pytest.raises(RunRefusal) as caught:
        call()
    assert (caught.value.kind, caught.value.code) == (kind, code)


def _nothing_recorded(world: RunWorld) -> None:
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == ()
    assert world.jobs.admitted == []


def test_a_labeler_of_the_frame_never_evaluates() -> None:
    """Audit p1."""
    world = run_world("A")
    world.label_truth("u1", "supported")
    _refused(lambda: world.admit(world.charter(), actor=LABELER), "forbidden",
             "evaluator_not_independent")  # fmt: skip
    _nothing_recorded(world)


def test_an_adjudicator_of_the_frame_never_evaluates() -> None:
    """Audit p1b."""
    world = run_world("A")
    first = world.label_truth("u2", "supported")
    second = world.label_truth("u2", "contradicted", actor="principal-labeler-2")
    world.design.appoint(ADJUDICATOR, "adjudicator")
    world.design.adjudicate(first, [world.design.ref_of(first), world.design.ref_of(second)])
    _refused(lambda: world.admit(world.charter(), actor=ADJUDICATOR), "forbidden",
             "evaluator_not_independent")  # fmt: skip
    _nothing_recorded(world)


def test_an_arms_author_never_evaluates_and_an_unknown_arm_identity_refuses() -> None:
    world = run_world("A")
    charter = world.charter()
    _refused(lambda: world.admit(charter, actor=ARM_AUTHOR), "forbidden",
             "evaluator_not_independent")  # fmt: skip
    world.artifacts.arms_unknown = True
    _refused(lambda: world.admit(charter), "unavailable",
             f"arm_identity_unknown:{world.arms[0]['id']}")  # fmt: skip
    _nothing_recorded(world)
    world.artifacts.arms_unknown = False
    assert world.admit(charter).state == "admitted"


def _rows(run: Any, index: int = 0) -> dict[str, tuple[str, Any]]:
    accounting = run.outcomes[index].accounting
    assert sum(accounting["buckets"].values()) == accounting["opportunity_count"]
    return {r["opportunity_id"]: (r["bucket"], r["reason"]) for r in accounting["rows"]}


@pytest.mark.parametrize("study", ["A", None], ids=["protocol", "protocol_less"])
def test_the_evaluators_own_labels_after_admission_are_never_its_runs_truth(
    study: str | None,
) -> None:
    """Re-review MINOR-1 (probe q2a): the evaluator, admitted while independent, is appointed
    labeler afterwards and labels u1 and u2; production sets those labels aside, so each row
    is unknown truth and stays in the denominator (ADR-249 §1), with or without a protocol."""
    world = run_world(study)
    run = world.admit(world.charter())
    world.label_truth("u1", "supported", actor=EVALUATOR)
    world.label_truth("u2", "supported", actor=EVALUATOR)
    done = world.produce(run)
    for index in range(len(done.outcomes)):
        rows = _rows(done, index)
        assert rows["u1"] == rows["u2"] == ("unknown_truth", "truth_by_evaluator")
        accounting = done.outcomes[index].accounting
        assert accounting["buckets"]["correct"] == 0
        assert accounting["opportunity_count"] == len(rows)


def test_an_independent_label_still_counts_beside_the_evaluators_own() -> None:
    """The evaluator's label is set aside, never a veto: another labeler's answer decides."""
    world = run_world("A")
    run = world.admit(world.charter())
    world.label_truth("u1", "supported")
    world.label_truth("u1", "contradicted", actor=EVALUATOR)
    rows = _rows(world.produce(run))
    assert rows["u1"] == ("correct", None)


def test_the_evaluators_adjudication_after_admission_never_settles_its_runs_truth() -> None:
    """A disagreement the evaluator adjudicates after admission stays disputed for its run."""
    world = run_world("A")
    first = world.label_truth("u2", "supported")
    second = world.label_truth("u2", "contradicted", actor="principal-labeler-2")
    run = world.admit(world.charter())
    world.design.appoint(EVALUATOR, "adjudicator")
    world.design.adjudicate(first, [world.design.ref_of(first), world.design.ref_of(second)],
                            actor=EVALUATOR)  # fmt: skip
    rows = _rows(world.produce(run))
    assert rows["u2"] == ("unknown_truth", "truth_disputed")


def test_the_evaluators_labels_after_production_never_change_a_current_read() -> None:
    """On every current read the evaluator's own labels are set aside too: an unknown row it
    labels afterwards is still unknown, so nothing it does is read as changed truth."""
    world = run_world("A")
    world.label_truth("u1", "supported")
    run = world.produce(world.admit(world.charter()))
    assert _rows(run)["u2"] == ("unknown_truth", "truth_unlabeled")
    world.label_truth("u2", "supported", actor=EVALUATOR)
    for outcome in run.outcomes:
        reasons = world.runs.current_reliance(REALM, world.design.tenant, run, outcome,
                                              world.design.tick())  # fmt: skip
        assert reasons == []
