"""The state judged is the state recorded, and a read never mixes two states (ADR-261 §7)."""

from __future__ import annotations

from collections.abc import Callable
from threading import Thread
from typing import Any

import pytest

from tests.support.evaluation_design import AUTHOR, ext_ref, plain_ref
from tests.support.evaluation_runs import REVIEWER_ROLE
from tests.support.method_comparison import (
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    cost_pair,
    next_study,
    refused,
)

SECOND = "principal-second-reviewer"


def _threshold(world: ComparisonWorld) -> None:
    design = world.base.design
    held = design.designs.record(
        world.realm, design.refs["promotion"]["id"], tenant_id=world.tenant
    )
    assert held is not None
    revised = {"version": "2", "expected_previous": plain_ref(held.head.ref),
               "expires_after_seconds": 99}  # fmt: skip
    design.author(held.kind, held.head.body() | revised, AUTHOR)


def _charter(world: ComparisonWorld) -> None:
    base = world.base
    (run,) = base.runs.runs(world.realm, tenant_id=world.tenant)
    held = base.runs.charter(world.realm, run.charter_ref["id"], tenant_id=world.tenant)
    assert held is not None
    base.runs.revise_charter(
        world.realm, held.charter_id, base.charter_body(reviewer_role="another_role"),
        expected=held.head.ref, tenant_id=world.tenant, actor=AUTHOR,
        command_id=base.design.command(), operation_id="revise", now=base.design.tick(),
    )  # fmt: skip


CHANGES: dict[str, Callable[[ComparisonWorld], Any]] = {
    "threshold": _threshold,
    "label": lambda w: w.base.label_truth("u1", "contradicted", actor="principal-relabeler"),
    "appointment": lambda w: w.base.design.authorities.appointed.discard((SECOND, REVIEWER_ROLE)),
    "authorship": lambda w: w.base.label_truth("u1", "supported", actor=SECOND),
    "charter": _charter,
    "impact": lambda w: w.base.evidence.supersede("impact", OWN),
}
OWN = ext_ref("ImpactAssessment", "impact-2")


@pytest.fixture
def ready(monkeypatch: pytest.MonkeyPatch) -> tuple[ComparisonWorld, Any]:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    world.base.evidence.hold("impact", OWN)
    return world, run


def _after_the_first_look(world: ComparisonWorld, change: Callable[[], Any], role: str) -> None:
    """``change`` lands when the ``role`` owner has just answered for the act itself, whose own
    checks before that question have all passed."""
    evidence = world.base.evidence
    answer = type(evidence).resolves
    act = OWN if role == "impact" else None
    done: list[bool] = []

    def resolves(realm: str, tenant: str, asked: str, ref: Any, about: Any) -> Any:
        found = answer(evidence, realm, tenant, asked, ref, about)
        if not done and asked == role and (act is None or ref["id"] == act["id"]):
            done.append(True)
            change()
        return found

    world.base.runs.evidence = _Answers(resolves)


class _Answers:
    def __init__(self, resolves: Any) -> None:
        self.resolves = resolves


@pytest.mark.parametrize("name", CHANGES)
def test_a_change_while_a_proposal_is_judged_records_nothing(
    ready: tuple[ComparisonWorld, Any], name: str
) -> None:
    world, run = ready
    known = world.compared(run).comparison_id
    _after_the_first_look(world, lambda: CHANGES[name](world), "impact")
    with refused("conflict", "evaluation_changed"):
        world.propose(run, decision="approve", actor=SECOND, impact_ref=OWN)
    assert world.comparisons.proposals(world.realm, known, tenant_id=world.tenant) == ()


@pytest.mark.parametrize("name", ["threshold", "label", "charter"])
def test_a_change_while_an_investigation_is_judged_records_nothing(
    ready: tuple[ComparisonWorld, Any], name: str
) -> None:
    world, run = ready
    finding = world.base.evidence.hold("basis", ext_ref("Finding", "contrary-1"))
    draft = world.draft(run, contrary_refs=(finding,), acceptance_refs=(finding,))
    _after_the_first_look(world, lambda: CHANGES[name](world), "basis")
    with refused("conflict", "evaluation_changed"):
        world.investigate(draft)
    held = world.comparisons.investigations(
        world.realm, draft.comparison_id, tenant_id=world.tenant
    )
    assert held == ()


def test_a_cost_that_changes_while_a_rejection_is_judged_is_seen(
    ready: tuple[ComparisonWorld, Any],
) -> None:
    """No registry the write holds records an arm's cost, and a rejection claims nothing about it:
    only the two judgements themselves differ."""
    world, run = ready
    known = world.compared(run).comparison_id
    dearer = {"arm-agent": [cost_pair("arm-agent", 3)]}
    _after_the_first_look(world, lambda: world.costs.answers.update(dearer), "impact")
    with refused("conflict", "evaluation_changed"):
        world.propose(run, index=2, actor=SECOND, impact_ref=OWN)
    assert world.comparisons.proposals(world.realm, known, tenant_id=world.tenant) == ()


@pytest.mark.parametrize("act", ["propose", "investigate"])
@pytest.mark.parametrize("name", ["threshold", "label", "charter"])
def test_a_change_after_the_last_look_is_seen_at_the_write(
    ready: tuple[ComparisonWorld, Any], monkeypatch: pytest.MonkeyPatch, name: str, act: str
) -> None:
    """Nothing between the second judgement and the write can slip by the held registries."""
    from engine.method_comparison import registry

    world, run = ready
    judged = registry._judged_twice

    def late(*args: Any) -> Any:
        found = judged(*args)
        CHANGES[name](world)
        return found

    monkeypatch.setattr(registry, "_judged_twice", late)
    draft = world.draft(run)
    with refused("conflict", "evaluation_changed"):
        if act == "propose":
            world.propose(run, decision="approve", actor=SECOND, impact_ref=OWN)
        else:
            world.investigate(draft)


def test_a_read_never_serves_two_states(ready: tuple[ComparisonWorld, Any]) -> None:
    """A label changes after the arms were judged, while the cost owner is asked."""
    world, run = ready
    answer, done = world.costs.readouts, list[bool]()

    def readouts(*asked: Any) -> Any:
        if not done:
            done.append(True)
            CHANGES["label"](world)
        return answer(*asked)

    world.costs.readouts = readouts  # type: ignore[method-assign]
    assert world.compared(run).eligibility == "invalidated"


def test_a_colleagues_proposal_is_no_change_of_the_evidence(
    ready: tuple[ComparisonWorld, Any],
) -> None:
    """Another reviewer's record in between changes the version only: both are kept."""
    world, run = ready
    _after_the_first_look(world, lambda: world.propose(run, decision="abstain"), "impact")
    mine = world.propose(run, decision="approve", actor=SECOND, impact_ref=OWN)
    held = world.comparisons.proposals(world.realm, mine.comparison_id, tenant_id=world.tenant)
    assert [p.decision for p in held] == ["abstain", "approve"]


def test_an_exposure_of_the_next_study_after_the_last_look_is_seen_at_the_write(
    ready: tuple[ComparisonWorld, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A next study is prospective only while nobody has seen its outcomes, and an exposure is no
    version of any record: the design owner counts it as a write all the same."""
    from engine.method_comparison import registry

    world, run = ready
    designs, study = world.base.design.designs, next_study(world)
    protocol = designs.record(world.realm, study["id"], tenant_id=world.tenant)
    assert protocol is not None
    frame = protocol.head.body()["frame_ref"]
    judged, seen_by = registry._judged_twice, run.outcomes[0].binding.ref

    def late(*args: Any) -> Any:
        found = judged(*args)
        designs.record_outcome_exposure(
            world.realm, frame, ["u1"], tenant_id=world.tenant, exposed_by=seen_by,
            at=world.base.design.tick(),
        )  # fmt: skip
        return found

    monkeypatch.setattr(registry, "_judged_twice", late)
    draft = world.draft(run, action="continue", candidate_ref=None, next_study_ref=study)
    with refused("conflict", "evaluation_changed"):
        world.investigate(draft)


def test_nobody_writes_a_run_or_a_design_while_a_judgement_is_recorded(
    ready: tuple[ComparisonWorld, Any],
) -> None:
    """Both registries are held inside ``still``: another thread gets neither."""
    world, run = ready
    runs, designs = world.base.runs, world.base.design.designs
    free: dict[str, bool] = {}

    def tried() -> dict[str, bool]:
        def take() -> None:
            for name, lock in (("runs", runs._lock), ("designs", designs._lock)):
                free[name] = lock.acquire(blocking=False)
                if free[name]:
                    lock.release()

        other = Thread(target=take)
        other.start()
        other.join()
        return dict(free)

    with runs.still(world.realm, world.compared(run).state) as unchanged:
        assert unchanged
        assert tried() == {"runs": False, "designs": False}
    assert tried() == {"runs": True, "designs": True}
