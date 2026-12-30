"""When a lock may be judged (ADR-257 §1): the caller's instant is only its clock's word. One before
the lock, or before the authorship that would end it, is unknown (503) and records nothing, so no
recorded end is ever earlier than what it ended or what it rests on."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from engine.evaluation_design import MINIMUM_SAMPLE_KIND
from engine.evaluation_runs import RunRefusal
from tests.support.evaluation_design import (
    REALM,
    ext_ref,
    minimum_sample_body,
    plain_ref,
)
from tests.support.evaluation_runs import ARM_AUTHOR, REVIEWER, REVIEWER_ROLE, RunWorld

EARLY = ("unavailable", "instant_before_record")
SECOND = "principal-second-reviewer"
LAPSED = "invalidated:lock_reviewer_not_appointed"
AUTHORED = "invalidated:lock_reviewer_not_independent"


def _refusal(call: Any) -> tuple[str, str]:
    with pytest.raises(RunRefusal) as caught:
        call()
    return caught.value.kind, caught.value.code


def _stored(world: RunWorld, run: Any) -> Any:
    found = world.runs.run(REALM, run.run_id, tenant_id=world.design.tenant)
    assert found is not None
    return found


def _fallen(world: RunWorld, run: Any, at: datetime | None = None) -> list[str]:
    return [r for r in world.current(run, at=at)[1] if r.startswith("invalidated:")]


def _appointed_from(world: RunWorld, start: datetime) -> None:
    """The appointment owner answers for the asked instant: REVIEWER holds the role from
    ``start``."""
    judge = world.design.authorities.judge

    def timed(realm: str, tenant: str, who: str, role: str, *rest: Any) -> Any:
        if (who, role) == (REVIEWER, REVIEWER_ROLE):
            return "appointed" if start <= rest[-1] else "not_appointed"
        return judge(realm, tenant, who, role, *rest)

    world.design.authorities.judge = timed  # type: ignore[method-assign]


def test_a_clock_that_steps_back_ends_no_lock(world: RunWorld) -> None:
    run = world.reviewed()
    before, start = world.design.tick(), world.design.tick()
    _appointed_from(world, start)
    world.lock(run)
    held = _stored(world, run)
    assert _refusal(lambda: world.current(run, at=before)) == EARLY
    assert _stored(world, run) == held
    assert _fallen(world, run) == []


def test_an_end_is_never_recorded_before_the_lock(world: RunWorld) -> None:
    """Even a real withdrawal is not recorded at an instant before the lock; at the lock's own
    instant it is."""
    run = world.reviewed()
    before = world.design.tick()
    _, locked = world.lock(run)
    at = locked.lock.review.at
    world.evidence.drop("impact", ext_ref("ImpactAssessment", "impact-1"))
    assert _refusal(lambda: world.current(run, at=before)) == EARLY
    assert _stored(world, run).outcomes[0].lock.ended == ()
    assert _fallen(world, run, at) == ["invalidated:lock_impact_not_current"]
    state = _stored(world, run)
    assert state.outcomes[0].lock.ended_at == at == state.events[-1].at


def _revise_input(world: RunWorld, run: Any) -> None:
    body = minimum_sample_body(
        version="2", expected_previous=world.design.refs["minimum"],
        per_stratum=[{"stratum_id": "S", "minimum_count": 2, "on_shortfall": "inconclusive"}],
    )  # fmt: skip
    world.design.author(MINIMUM_SAMPLE_KIND, body, REVIEWER)


def _label(world: RunWorld, run: Any) -> None:
    world.label_truth("u1", "supported", actor=REVIEWER)


def _revise_charter(world: RunWorld, run: Any) -> None:
    charter = world.runs.charter(REALM, run.charter_ref["id"], tenant_id=world.design.tenant)
    assert charter is not None
    world.runs.revise_charter(
        REALM, charter.charter_id, world.charter_body(task_kind="revised_fixture"),
        expected=charter.head.ref, tenant_id=world.design.tenant, actor=REVIEWER,
        command_id=world.design.command(), operation_id="sem_c07_12", now=world.design.tick(),
    )  # fmt: skip


def _adjudicate(world: RunWorld, run: Any) -> None:
    """The stored label as if REVIEWER had adjudicated it now."""
    designs = world.design.designs
    opportunity = world.design.opportunity_ref(world.frame, "u1")["id"]
    label = designs.labels_on(REALM, world.design.tenant, opportunity)[0]
    decision = {"actor_id": REVIEWER, "at": world.design.tick().isoformat()}
    designs._records[(REALM, world.design.tenant, label.record_id)] = dataclasses.replace(
        label, decisions=(*label.decisions, decision)
    )


def _version_protocol(world: RunWorld, run: Any) -> None:
    """The stored protocol as if REVIEWER had recorded a version of it now."""
    assert world.protocol is not None
    key = (REALM, world.design.tenant, world.protocol.record_id)
    state = world.design.designs._records[key]
    later = dataclasses.replace(state.head, author_id=REVIEWER, recorded_at=world.design.tick())
    world.design.designs._records[key] = dataclasses.replace(
        state, versions=(*state.versions, later)
    )


@pytest.mark.parametrize(
    "author", [_revise_input, _label, _revise_charter, _adjudicate, _version_protocol]
)
def test_an_authorship_ends_a_lock_only_once_it_was_recorded(
    world: RunWorld, author: Callable[[RunWorld, Any], None]
) -> None:
    run = world.reviewed()
    world.lock(run)
    before = world.design.tick()
    author(world, run)
    recorded = world.design.clock
    assert _refusal(lambda: world.current(run, at=before)) == EARLY
    assert _stored(world, run).outcomes[0].lock.ended == ()
    assert AUTHORED in _fallen(world, run, recorded)
    assert _stored(world, run).outcomes[0].lock.ended_at == recorded


def test_one_authorship_already_recorded_is_enough(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    _label(world, run)
    between = world.design.tick()
    _revise_charter(world, run)
    assert AUTHORED in _fallen(world, run, between)
    assert _stored(world, run).outcomes[0].lock.ended_at == between


def test_an_early_authorship_never_hides_a_known_fall(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    before = world.design.tick()
    _revise_input(world, run)
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    assert LAPSED in _fallen(world, run, before)
    assert _stored(world, run).outcomes[0].lock.ended == (LAPSED,)


def test_an_arms_author_ends_the_lock_without_an_instant(world: RunWorld) -> None:
    """The arm owner says who, never when: its word counts as of the read."""
    run = world.reviewed()
    world.lock(run)
    world.artifacts.arm_authors = frozenset({ARM_AUTHOR, REVIEWER})
    at = world.design.tick()
    assert _fallen(world, run, at) == [AUTHORED]
    assert _stored(world, run).outcomes[0].lock.ended_at == at


def test_a_lock_is_never_older_than_what_it_locks_or_replaces(world: RunWorld) -> None:
    run = world.completed()
    completed = _stored(world, run).events[-1].at
    before = run.outcomes[0].binding.at
    assert before < completed
    world.design.appoint(REVIEWER, REVIEWER_ROLE)
    world.design.appoint(SECOND, REVIEWER_ROLE)
    world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
    held = _stored(world, run)
    assert _refusal(lambda: world.lock(run, at=before)) == EARLY
    assert _stored(world, run) == held
    world.lock(run, index=1)  # another arm's later act never holds this one back
    _, first = world.lock(run, at=completed)
    assert first.lock.review.at == completed
    between, ended = world.design.tick(), world.design.tick()
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    assert _fallen(world, run, ended) == [LAPSED]
    head = plain_ref(_stored(world, run).outcomes[0].head_readout.ref)
    body = world.lock_body(run, readout_refs=[head], study_readout_ref=head)
    assert _refusal(lambda: world.lock(run, body, actor=SECOND, at=between)) == EARLY
    _, second = world.lock(run, body, actor=SECOND, at=ended)
    assert second.former_locks[0].ended_at == second.lock.review.at == ended
