"""Who may review a readout (ADR-254, ADR-256 §1): nobody who made anything it rests on, by the
same list of frame inputs the frame's freezer was judged by, judged again on every read."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.evaluation_design import MINIMUM_SAMPLE_KIND, DesignRefusal
from engine.evaluation_runs import RunRefusal
from tests.support.evaluation_design import (
    FREEZER,
    REALM,
    design_world,
    minimum_sample_body,
    study_bodies,
)
from tests.support.evaluation_runs import REVIEWER, REVIEWER_ROLE, RunWorld, run_world

# Every input a frame is frozen with, by the name ``DesignWorld.build`` authors it under.
INPUTS = ("manifest", "strata", "inclusion", "exclusion", "split", "rubric", "metric", "minimum",
          "confidence", "promotion")  # fmt: skip
PERSON = "principal-only-this-input"


def _refusal(call: Any) -> tuple[str, str]:
    with pytest.raises(RunRefusal) as caught:
        call()
    return caught.value.kind, caught.value.code


def _blocker(world: RunWorld, run: Any, actor: str) -> str | None:
    return world.runs.lock_blocker(
        REALM, str(run.outcomes[0].binding.ref["id"]), tenant_id=world.design.tenant,
        actor=actor, now=world.design.tick(),
    )  # fmt: skip


@pytest.mark.parametrize("name", [*INPUTS, "frame"])
def test_the_author_of_any_frame_input_never_locks(name: str) -> None:
    world = run_world("A", by={name: PERSON})
    run = world.reviewed()
    world.design.appoint(PERSON, REVIEWER_ROLE)
    assert _blocker(world, run, PERSON) == "reviewer_not_independent"
    assert _refusal(lambda: world.lock(run, actor=PERSON)) == (
        "forbidden", "reviewer_not_independent",
    )  # fmt: skip
    world.lock(run)  # anyone else appointed still can


def test_the_freezer_never_locks(world: RunWorld) -> None:
    run = world.reviewed()
    world.design.appoint(FREEZER, REVIEWER_ROLE)
    assert _refusal(lambda: world.lock(run, actor=FREEZER))[1] == "reviewer_not_independent"


@pytest.mark.parametrize("name", INPUTS)
def test_the_freezer_and_the_reviewer_are_judged_by_one_list(name: str) -> None:
    """Whoever may not freeze a frame for having made an input is among the frame's authors."""
    design = design_world()
    design.appoint(PERSON, "freezer")
    frame = design.build(by={name: PERSON}, **study_bodies())
    with pytest.raises(DesignRefusal) as caught:
        design.freeze(frame, PERSON)
    assert caught.value.code.startswith("independent_freezer_required:")
    design.appoint(FREEZER, "freezer")
    frozen, _ = design.freeze(frame)
    assert PERSON in design.designs.frame_authors(design.realm, frozen)


def test_whoever_decided_an_earlier_freeze_is_an_author() -> None:
    design = design_world()
    design.appoint(PERSON, "freezer")
    design.appoint(FREEZER, "freezer")
    frame, _ = design.freeze(design.build(**study_bodies()), PERSON, "abstain")
    with pytest.raises(DesignRefusal) as caught:
        design.designs.frame_authors(design.realm, frame)
    assert caught.value.code == "frame_not_frozen"
    frozen, _ = design.freeze(frame)
    assert {PERSON, FREEZER} <= design.designs.frame_authors(design.realm, frozen)


def test_a_reviewer_who_later_revises_an_input_ends_the_lock(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    head = world.design.refs["minimum"]
    body = minimum_sample_body(
        version="2", expected_previous=head,
        per_stratum=[{"stratum_id": "S", "minimum_count": 2, "on_shortfall": "inconclusive"}],
    )  # fmt: skip
    world.design.author(MINIMUM_SAMPLE_KIND, body, REVIEWER)
    assert "invalidated:lock_reviewer_not_independent" in world.current(run)[1]


@pytest.mark.parametrize("member", ["rubric", "metric", "promotion"])
def test_an_input_with_no_record_has_unknown_authorship(world: RunWorld, member: str) -> None:
    run = world.reviewed()
    world.lock(run, index=1)
    key = (REALM, world.design.tenant, str(world.design.refs[member]["id"]))
    del world.design.designs._records[key]
    name = {"rubric": "rubric", "metric": "metric_policy",
            "promotion": "promotion_predicate_ref"}[member]  # fmt: skip
    expected = ("unavailable", f"authorship_unknown:{name}")
    assert _refusal(lambda: world.lock(run)) == expected
    assert _refusal(lambda: world.current(run, 1)) == expected


@pytest.mark.parametrize("authors", [frozenset(), frozenset({""})])
def test_an_arm_nobody_is_named_for_has_unknown_authorship(
    world: RunWorld, authors: frozenset[str]
) -> None:
    """An arm's owner that names no author has not said there is none: no evaluator is admitted,
    no reviewer locks and a lock already recorded is not judged to stand."""
    run = world.reviewed()
    world.lock(run, index=1)
    charter = world.charter()
    world.artifacts.arm_authors = authors
    expected = ("unavailable", f"arm_authorship_unknown:{world.arms[0]['id']}")
    assert _refusal(lambda: world.lock(run)) == expected
    assert _refusal(lambda: world.current(run, 1)) == expected
    unbound = run_world(None)
    charter = unbound.charter()
    unbound.artifacts.arm_authors = authors
    assert _refusal(lambda: unbound.admit(charter)) == (
        "unavailable", f"arm_authorship_unknown:{unbound.arms[0]['id']}",
    )  # fmt: skip


@pytest.mark.parametrize("name", [*INPUTS, "frame"])
def test_an_inputs_earlier_author_stays_barred_after_someone_else_revised_it(name: str) -> None:
    """The version the frame froze is another person's: who made the one before it still never
    locks."""
    world = run_world("A")
    run = world.reviewed()
    designs = world.design.designs
    key = (REALM, world.design.tenant, str(world.design.refs[name]["id"]))
    state = designs._records[key]
    earlier = dataclasses.replace(state.versions[0], author_id=PERSON)
    designs._records[key] = dataclasses.replace(state, versions=(earlier, *state.versions))
    assert state.head.author_id != PERSON
    world.design.appoint(PERSON, REVIEWER_ROLE)
    assert _refusal(lambda: world.lock(run, actor=PERSON)) == (
        "forbidden", "reviewer_not_independent",
    )  # fmt: skip
    world.lock(run)


def test_a_rubric_only_author_is_barred_whatever_version_they_made(world: RunWorld) -> None:
    """Any version, not only the frozen one: the stricter side of the packet's word."""
    run = world.reviewed()
    designs = world.design.designs
    key = (REALM, world.design.tenant, str(world.design.refs["rubric"]["id"]))
    state = designs._records[key]
    later = dataclasses.replace(state.head, author_id=PERSON)
    designs._records[key] = dataclasses.replace(state, versions=(*state.versions, later))
    world.design.appoint(PERSON, REVIEWER_ROLE)
    assert _refusal(lambda: world.lock(run, actor=PERSON))[1] == "reviewer_not_independent"
