"""The evaluator judges truth and candidates someone else made (ADR-248 §5)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_runs import RunRefusal
from tests.support.evaluation_design import ADJUDICATOR, LABELER, REALM
from tests.support.evaluation_runs import ARM_AUTHOR, RunWorld, run_world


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
