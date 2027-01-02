"""A lock's end and what every answer names (ADR-256): a lock once seen fallen never stands again
and another review may replace it; no answer mixes two states and no act overwrites another."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.evaluation_runs import (
    RunRefusal,
    act_reasons,
    bounded_omission,
    lock_omissions,
)
from tests.support.evaluation_design import (
    AUTHOR,
    REALM,
    binomial_protocol,
    ext_ref,
    http_protocol,
    plain_ref,
)
from tests.support.evaluation_runs import REVIEWER, REVIEWER_ROLE, RunWorld, run_world

SECOND = "principal-second-reviewer"
LAPSED = "invalidated:lock_reviewer_not_appointed"
IMPACT = ext_ref("ImpactAssessment", "impact-1")


def _refusal(call: Any) -> tuple[str, str]:
    with pytest.raises(RunRefusal) as caught:
        call()
    return caught.value.kind, caught.value.code


def _stored(world: RunWorld, run: Any) -> Any:
    found = world.runs.run(REALM, run.run_id, tenant_id=world.design.tenant)
    assert found is not None
    return found


def _fallen(world: RunWorld, run: Any) -> list[str]:
    return [r for r in world.current(run)[1] if r.startswith("invalidated:")]


def _relock(world: RunWorld, run: Any, actor: str) -> Any:
    """A review of the latest readout version, as a reader of the current state sends it."""
    head = _stored(world, run).outcomes[0].head_readout.ref
    body = world.lock_body(run, readout_refs=[plain_ref(head)], study_readout_ref=plain_ref(head))
    return world.lock(run, body, actor=actor)[1]


def test_a_lapsed_appointment_ends_the_lock_for_good(world: RunWorld) -> None:
    run = world.reviewed()
    _, locked = world.lock(run)
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    world.design.tick()
    seen = world.design.tick()  # the end is dated by the judgment that first saw it
    assert LAPSED in world.current(run, at=seen)[1]
    world.design.appoint(REVIEWER, REVIEWER_ROLE)
    assert _fallen(world, run) == [LAPSED]
    state = _stored(world, run)
    ended = state.outcomes[0].lock
    assert ended.ended == (LAPSED,) and ended.ended_at == seen > ended.review.at
    assert state.events[-1].at == seen
    assert ended.review == locked.lock.review and ended.readout == locked.lock.readout
    event = state.events[-1]
    assert (event.event, event.actor_id, event.ref) == (
        "lock_ended:lock_reviewer_not_appointed", "evaluation run owner", locked.lock.readout.ref,
    )  # fmt: skip
    assert [e.event for e in state.events].count(event.event) == 1  # recorded once
    # An ended lock asks nobody again: its owners' later silence changes nothing.
    world.evidence.unknown = True
    assert _fallen(world, run) == [LAPSED]


@pytest.mark.parametrize("actor", [SECOND, REVIEWER])
def test_another_review_can_lock_once_the_first_lock_ended(world: RunWorld, actor: str) -> None:
    run = world.reviewed()
    _, first = world.lock(run)
    world.design.appoint(SECOND, REVIEWER_ROLE)
    assert _refusal(lambda: _relock(world, run, SECOND)) == (
        "conflict", "evaluation_already_locked",
    )  # fmt: skip
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    if actor == REVIEWER:  # the same reviewer, reappointed after the lapse was seen
        assert _fallen(world, run) == [LAPSED]
        world.design.appoint(REVIEWER, REVIEWER_ROLE)
    second = _relock(world, run, actor)  # the attempt itself sees the lapse when no read did
    assert second.lock.review.author_id == actor and not second.lock.ended
    assert second.lock.readout.ref["version"] == "3"
    document = second.lock.readout.document()["document"]
    assert document["locked"] is True and document["locked_by"] == actor
    assert document["metrics"] == run.outcomes[0].readout.document()["document"]["metrics"]
    (former,) = second.former_locks
    assert former.review == first.lock.review and former.ended == (LAPSED,)
    assert _fallen(world, run) == []
    # The former version is still this tenant's recorded readout: citing it is a mismatch.
    sibling = world.lock_body(run, 1, study_readout_ref=plain_ref(former.readout.ref))
    assert _refusal(lambda: world.lock(run, sibling, index=1, actor=actor)) == (
        "conflict", "study_readout_mismatch",
    )  # fmt: skip
    assert _refusal(lambda: _relock(world, run, actor))[1] == "evaluation_already_locked"
    _, ended = world.invalidate(run)
    assert ended.invalidation.readout.ref["version"] == "4"


def test_a_reader_is_told_an_ended_lock_can_be_replaced(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    world.design.appoint(SECOND, REVIEWER_ROLE)
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    evaluation = str(run.outcomes[0].binding.ref["id"])
    judged = world.runs.judged(
        REALM, evaluation, tenant_id=world.design.tenant, actor=SECOND, now=world.design.tick()
    )
    assert LAPSED in judged.reasons and judged.lock_blocker is None
    assert judged.outcome.lock is not None and judged.outcome.lock.ended == (LAPSED,)


def test_an_unknown_owner_never_hides_a_known_fall(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    world.evidence.unknown = True
    assert _refusal(lambda: world.current(run)) == ("unavailable", "impact_authority_unknown")
    assert _stored(world, run).outcomes[0].lock.ended == ()
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    assert _fallen(world, run) == [LAPSED]


def test_a_revised_charter_is_named_and_leaves_an_old_lock_standing(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    charter = world.runs.charter(REALM, run.charter_ref["id"], tenant_id=world.design.tenant)
    assert charter is not None
    assert "charter_superseded" not in world.current(run)[1]
    world.runs.revise_charter(
        REALM, charter.charter_id, world.charter_body(reviewer_role="another_role"),
        expected=charter.head.ref, tenant_id=world.design.tenant, actor=AUTHOR,
        command_id=world.design.command(), operation_id="sem_c07_12", now=world.design.tick(),
    )  # fmt: skip
    document, reasons = world.current(run)
    assert "charter_superseded" in reasons and document["locked"] is True
    assert not [r for r in reasons if r.startswith("invalidated:")]
    # The role judged stays the one the run's own charter version named.
    world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    assert _fallen(world, run) == [LAPSED]


def test_every_lock_says_it_is_no_pass() -> None:
    """A readout stored ``eligible_scoped`` and served so, locked, still names the caveat."""
    world = run_world(
        "A", protocol=lambda refs: binomial_protocol(http_protocol(refs)), promotion_expires=3600
    )
    run = world.reviewed({"u1": "supported", "u2": "supported"})
    _, outcome = world.lock(run)
    assert world.current(run)[0]["current_eligibility"] == "eligible_scoped"
    assert outcome.binding.document()["result"] == "inconclusive"
    assert "locked_without_pass:eligible_scoped" in lock_omissions(outcome)


def test_both_reasons_are_recorded_and_named(world: RunWorld) -> None:
    run = world.reviewed()
    before = _stored(world, run)
    assert _refusal(lambda: world.lock(run, reason="bad\x00")) == ("invalid", "nul_character")
    assert _stored(world, run) == before
    long = "synthetic: " + "r" * 4000
    _, locked = world.lock(run, reason=long)
    assert locked.lock.reason == long
    (named,) = act_reasons(locked)
    assert named.startswith("lock_reason:synthetic: rrr") and len(named) == 256
    _, ended = world.invalidate(run, reason="synthetic: withdrawn")
    assert act_reasons(ended) == [named, "invalidation_reason:synthetic: withdrawn"]


def test_two_long_texts_never_read_alike() -> None:
    first, second = "x" * 300 + "a", "x" * 300 + "b"
    assert bounded_omission(first) != bounded_omission(second)
    assert {len(bounded_omission(t)) for t in (first, second)} == {256}
    assert bounded_omission("x" * 256) == "x" * 256


def test_each_owed_duty_keeps_its_identity_within_the_limit(world: RunWorld) -> None:
    run = world.reviewed()
    long = "o" * 256
    owed = [
        ext_ref("Obligation", "owed-1"),
        ext_ref("Obligation", "owed-1", "2"),
        ext_ref("Obligation", "owed-1") | {"digest": "e" * 64},
        ext_ref("Obligation", long + "a"),
        ext_ref("Obligation", long + "b"),
        ext_ref("Obligation", "owed-2", "v" * 256),
        ext_ref("Obligation", "owed-2", "v" * 255 + "w"),
    ]
    for ref in owed:
        world.evidence.hold("obligation", ref)
    _, outcome = world.lock(run, remaining_obligation_refs=owed)
    named = [o for o in lock_omissions(outcome) if o.startswith("remaining_obligation:")]
    assert len(set(named)) == len(owed) and max(map(len, named)) <= 256
    assert sum(o.startswith("remaining_obligation:Obligation:owed-1@1#") for o in named) == 2
    assert sum(o.startswith("remaining_obligation:Obligation:owed-1@2#") for o in named) == 1


def _duties(outcome: Any) -> list[str]:
    named = [o.split("#")[0] for o in lock_omissions(outcome)]
    return [o for o in named if o.startswith("remaining_obligation:")]


def test_a_replacement_keeps_the_duties_every_ended_lock_left_owed(world: RunWorld) -> None:
    run = world.reviewed()
    first, second = (
        world.evidence.hold("obligation", ext_ref("Obligation", f"owed-{i}")) for i in (1, 2)
    )
    world.lock(run, remaining_obligation_refs=[first])
    names = [f"remaining_obligation:Obligation:owed-{i}@1" for i in (1, 2)]
    # A replacement naming none, one naming a new duty, then one naming an old one again.
    for actor, owed, duties, outstanding in (
        (SECOND, [], names[:1], (first,)),
        (REVIEWER, [second], names, (second, first)),
        (SECOND, [first], names, (first, second)),
    ):
        for role in (REVIEWER, SECOND):
            world.design.authorities.appointed.discard((role, REVIEWER_ROLE))
        assert LAPSED in world.current(run)[1]
        world.design.appoint(actor, REVIEWER_ROLE)
        head = plain_ref(_stored(world, run).outcomes[0].head_readout.ref)
        body = world.lock_body(
            run, readout_refs=[head], study_readout_ref=head, remaining_obligation_refs=owed
        )
        state, outcome = world.lock(run, body, actor=actor)
        assert _duties(outcome) == duties
        assert outcome.lock.review.body["remaining_obligation_refs"] == owed  # as submitted
        assert state.events[-1].event == "locked" and state.events[-1].obligations == outstanding


def test_an_invalidation_that_lands_during_a_lock_is_kept(world: RunWorld) -> None:
    run = world.reviewed()

    def meanwhile(role: str) -> None:
        world.evidence.during = None
        world.invalidate(run, reason="synthetic: landed first")

    world.evidence.during = meanwhile
    assert _refusal(lambda: world.lock(run)) == ("conflict", "evaluation_changed")
    outcome = _stored(world, run).outcomes[0]
    assert outcome.lock is None and outcome.invalidation.reason == "synthetic: landed first"
    # The reverse: a lock that lands while an invalidation is judged is kept and then ended.
    basis = world.evidence.hold("basis", ext_ref("Incident", "incident-1"))

    def lock_meanwhile(role: str) -> None:
        world.evidence.during = None
        world.lock(run, index=1)

    world.evidence.during = lock_meanwhile
    assert _refusal(lambda: world.invalidate(run, index=1, basis_refs=[basis])) == (
        "conflict", "evaluation_changed",
    )  # fmt: skip
    held = _stored(world, run).outcomes[1]
    assert held.lock is not None and held.invalidation is None


def test_an_act_keeps_what_landed_on_another_arm(world: RunWorld) -> None:
    run = world.reviewed()

    def meanwhile(role: str) -> None:
        world.evidence.during = None
        world.invalidate(run, index=1)

    world.evidence.during = meanwhile
    world.lock(run)
    state = _stored(world, run)
    assert state.outcomes[0].lock is not None and state.outcomes[1].invalidation is not None
    assert [e.event for e in state.events][-2:] == ["invalidated", "locked"]


def test_a_read_serves_one_state(world: RunWorld) -> None:
    """The evaluation is invalidated while a read judges its lock: the whole answer is the later
    state's, never the earlier readout beside the later reason."""
    run = world.reviewed()
    world.lock(run)
    evaluation = str(run.outcomes[0].binding.ref["id"])

    def meanwhile(role: str) -> None:
        world.evidence.during = None
        world.invalidate(run)

    world.evidence.during = meanwhile
    judged = world.runs.judged(
        REALM, evaluation, tenant_id=world.design.tenant, actor=REVIEWER, now=world.design.tick()
    )
    assert judged.outcome.invalidation is not None and judged.readout is not None
    control = judged.outcome.invalidation.control.ref
    assert judged.readout["invalidation_refs"] == [control]
    assert judged.readout["current_eligibility"] == "invalidated"
    assert judged.reasons[-1] == f"invalidated:recorded:{control['id']}"
    assert judged.lock_blocker == "evaluation_invalidated"
    assert judged.run.events[-1].event == "invalidated"


def test_a_state_that_never_settles_is_unknown(world: RunWorld) -> None:
    run = world.reviewed()
    world.lock(run)
    key = (REALM, world.design.tenant, run.run_id)

    def churn(role: str) -> None:
        stored = world.runs._runs[key]
        copies = tuple(dataclasses.replace(o) for o in stored.outcomes)
        world.runs._runs[key] = dataclasses.replace(stored, outcomes=copies)

    world.evidence.during = churn
    assert _refusal(lambda: world.current(run)) == ("unavailable", "evaluation_changed")


def test_a_superseded_citation_is_a_conflict(world: RunWorld) -> None:
    run = world.reviewed()
    world.evidence.supersede("impact", IMPACT)
    assert _refusal(lambda: world.lock(run)) == ("conflict", "impact_superseded")
    world.evidence.hold("impact", IMPACT)
    world.lock(run)
    world.evidence.supersede("impact", IMPACT)
    assert _fallen(world, run) == ["invalidated:lock_impact_not_current"]


def test_another_tenants_readout_is_absent(world: RunWorld) -> None:
    """A cited readout another tenant recorded is 404, as one nobody recorded: never the 409
    that would say it exists."""
    run = world.reviewed()
    key = (REALM, world.design.tenant, run.run_id)
    stored = world.runs._runs[key]
    readout = stored.outcomes[1].readout
    assert readout is not None
    foreign = dataclasses.replace(readout, ref=dict(readout.ref) | {"id": "readout-foreign"})
    outcome = dataclasses.replace(stored.outcomes[1], readout=foreign)
    world.runs._runs[(REALM, "tenant-other", "run-foreign")] = dataclasses.replace(
        stored, run_id="run-foreign", tenant_id="tenant-other", outcomes=(outcome,)
    )
    assert _refusal(lambda: world.lock(run, study_readout_ref=plain_ref(foreign.ref))) == (
        "absent", "study_readout_unresolved",
    )  # fmt: skip
