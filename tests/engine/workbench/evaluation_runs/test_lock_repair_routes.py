"""The lock and invalidation routes when an owner fails, a protocol moves on or a lock has ended
(ADR-256): typed answers, a key that works again, and every read naming the same state."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

import pytest

from engine.evaluation_design import MILESTONE_KIND
from engine.evaluation_runs import MILESTONE_ROLES
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.evaluation_runs import EVALUATION_RUNS_PURPOSE
from tests.engine.workbench.evaluation_runs.support import (
    EVALUATIONS,
    INVALIDATE,
    LOCK,
    READOUTS,
    EvaluationRouteWorld,
    FixtureRoleChain,
    control_body,
    error_codes,
    milestone_run,
    recorded_acts,
    response_body,
    shown_action,
    wire_valid,
)
from tests.support.evaluation_design import ext_ref, one_unit_protocol, sharing
from tests.support.evaluation_runs import REVIEWER, REVIEWER_ROLE, count_by_split_keys
from tests.support.milestone import TASK_KINDS
from tests.support.source_catalog import BUDGET_ROOT, REALM

Fault = Callable[[EvaluationRouteWorld, bool], None]


def _evidence(w: EvaluationRouteWorld, on: bool) -> None:
    w.world.evidence.fails = {"impact"} if on else set()


def _appointment(w: EvaluationRouteWorld, on: bool) -> None:
    w.world.design.authorities.fails = on


def _arm(w: EvaluationRouteWorld, on: bool) -> None:
    w.world.artifacts.fails = {"arm"} if on else set()


def _artifact(w: EvaluationRouteWorld, on: bool) -> None:
    w.world.artifacts.fails = {"current"} if on else set()


FAULTS = [_evidence, _appointment, _arm, _artifact]


def _reads(w: EvaluationRouteWorld, identifier: str) -> list[list[str]]:
    """What each read of one evaluation names: the evaluation, its alias and the list."""
    return [
        w.json(f"{EVALUATIONS}/{identifier}")["state"]["omissions"],
        w.json(f"{READOUTS}/{identifier}")["state"]["omissions"],
        w.json(EVALUATIONS)["omission_codes"],
    ]


@pytest.mark.parametrize("fault", FAULTS)
def test_a_lock_an_owner_failed_is_503_and_its_key_works_again(
    evaluation_routes: EvaluationRouteWorld, fault: Fault
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    body, identifier = w.world.lock_body(run), w.evaluation_id(run)
    fault(w, True)
    failed, if_match, key, _ = w.command(LOCK, body, identifier)
    assert failed.status_code == 503, failed.content
    assert response_body(failed)["code"] == "current_authority_unknown"
    assert recorded_acts(w, run) == [(False, False)] * 3
    fault(w, False)
    again, _, _, _ = w.command(LOCK, body, identifier, key=key, if_match=if_match)
    assert again.status_code == 202, again.content
    assert recorded_acts(w, run)[0] == (True, False)


@pytest.mark.parametrize("fault", FAULTS)
def test_a_read_an_owner_failed_is_503_and_the_list_names_only_that_row(
    evaluation_routes: EvaluationRouteWorld, fault: Fault
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    locked, _, _, _ = w.command(LOCK, w.world.lock_body(run), identifier)
    assert locked.status_code == 202, locked.content
    fault(w, True)
    for path in (f"{EVALUATIONS}/{identifier}", f"{READOUTS}/{identifier}"):
        response = w.get(path)
        assert response.status_code == 503, response.content
        assert response_body(response)["code"] == "current_authority_unknown"
    listed = w.json(EVALUATIONS)
    assert wire_valid(listed, "Wire_sem_c07_1") == []
    assert len(listed["items"]) == 3
    unknown = {c for c in listed["omission_codes"] if c.startswith("reliance_unknown:")}
    # Only the locked row needs its lock's owners; every row rests on current artifacts and on
    # its labelers' appointments.
    rows = range(3) if fault in (_artifact, _appointment) else (0,)
    assert unknown == {f"reliance_unknown:{w.evaluation_id(run, i)}" for i in rows}


def test_an_unlocked_evaluation_is_read_while_the_lock_owners_fail(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    _arm(w, True)
    state = w.json(f"{EVALUATIONS}/{w.evaluation_id(run)}")["state"]
    blocked, reason = shown_action(state, LOCK)
    assert blocked == "blocked" and str(reason).startswith("arm_identity_unknown:")


@pytest.mark.parametrize("operation", [LOCK, INVALIDATE])
def test_only_an_act_that_was_recorded_leaves_its_outcome_unknown(
    evaluation_routes: EvaluationRouteWorld, monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    body = w.world.lock_body(run) if operation == LOCK else control_body(run)
    name = "lock_readout" if operation == LOCK else "invalidate"
    act = getattr(w.world.runs, name)

    def before(*_: Any, **__: Any) -> None:
        raise KeyError("synthetic: a fault before anything was recorded")

    def after(*args: Any, **kwargs: Any) -> None:
        act(*args, **kwargs)
        raise KeyError("synthetic: a fault after the act was recorded")

    monkeypatch.setattr(w.world.runs, name, before)
    failed, if_match, key, _ = w.command(operation, body, identifier)
    assert failed.status_code == 503, failed.content
    assert response_body(failed)["code"] == "current_authority_unknown"
    monkeypatch.setattr(w.world.runs, name, after)
    lost, _, _, _ = w.command(operation, body, identifier, key=key, if_match=if_match)
    assert lost.status_code == 503, lost.content
    assert response_body(lost)["code"] == "outcome_unknown"
    assert recorded_acts(w, run)[0] == ((True, False) if operation == LOCK else (False, True))


@pytest.mark.parametrize("operation", [LOCK, INVALIDATE])
def test_an_unrelated_runs_kernel_never_blocks_an_act(
    evaluation_routes: EvaluationRouteWorld, monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    body = w.world.lock_body(run) if operation == LOCK else control_body(run)
    charter = w.world.charter(budget_root_id=BUDGET_ROOT, study_protocol_ref=None)
    w.world.admit(charter, root=BUDGET_ROOT)  # another run, still at its kernel

    def unreachable(*_: Any) -> None:
        raise ConnectionError("synthetic: the kernel is unreachable")

    monkeypatch.setattr(w.world.jobs, "outcome", unreachable)
    response, _, _, _ = w.command(operation, body, w.evaluation_id(run))
    assert response.status_code == 202, response.content


@pytest.mark.parametrize("raises", [TimeoutError("x"), RuntimeError("x"), ConnectionError("x")])
def test_a_raising_stored_subject_is_unknown_authority(
    evaluation_routes: EvaluationRouteWorld, raises: Exception
) -> None:
    w = evaluation_routes
    run = w.lockable_run()

    def lost(*_: Any) -> str:
        raise raises

    w.mount.command_registry = CommandRegistry(catalog()).with_handler(
        LOCK, w.owner._handler(LOCK), purpose=EVALUATION_RUNS_PURPOSE, stored_subject=lost
    )
    response, _, _, _ = w.command(LOCK, w.world.lock_body(run), w.evaluation_id(run))
    assert response.status_code == 503, response.content
    assert response_body(response)["code"] == "current_authority_unknown"
    assert recorded_acts(w, run) == [(False, False)] * 3


def test_a_caller_without_the_permission_learns_nothing_from_the_stored_subject(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """The stored author is read only after the caller's exact permission passed: without it an
    absent evaluation and a recorded one are the same 403 and the owner is never asked."""
    w = evaluation_routes
    run = w.lockable_run()
    asked: list[Any] = []

    def author(*args: Any) -> str:
        asked.append(args)
        return w.owner._run_author(*args)

    w.mount.command_registry = CommandRegistry(catalog()).with_handler(
        LOCK, w.owner._handler(LOCK), purpose=EVALUATION_RUNS_PURPOSE, stored_subject=author
    )
    w.provider.removed = frozenset({catalog().operation(LOCK).permission})
    for identifier in (w.evaluation_id(run), "binding-nobody-recorded"):
        response, _, _, _ = w.command(LOCK, w.world.lock_body(run), identifier, if_match="m")
        assert response.status_code == 403, response.content
    assert asked == []
    w.provider.removed = frozenset()
    absent, _, _, _ = w.command(
        LOCK, w.world.lock_body(run), "binding-nobody-recorded", if_match="m"
    )
    assert absent.status_code == 404 and len(asked) == 1


def test_the_study_roles_are_the_milestone_contracts() -> None:
    assert tuple(TASK_KINDS) == MILESTONE_ROLES == ("draft", "resolution", "business")


@pytest.mark.parametrize("role", ["resolution", "business"])
def test_every_milestone_role_can_be_locked(
    evaluation_routes: EvaluationRouteWorld, role: str
) -> None:
    w = evaluation_routes
    run, exact = milestone_run(w, role)
    w.owner.milestones.role_chain = FixtureRoleChain()
    identifier = w.evaluation_id(run)
    other, _, _, _ = w.command(LOCK, exact | {"study_role": "draft"}, identifier)
    assert other.status_code == 409, other.content
    assert "milestone_role_differs" in {code for _, code in error_codes(other)}
    response, _, _, _ = w.command(LOCK, exact, identifier)
    assert response.status_code == 202, response.content
    assert recorded_acts(w, run)[0] == (True, False)


def test_a_superseded_milestone_protocol_is_named_by_every_read_of_its_lock(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run, exact = milestone_run(w)
    w.owner.milestones.role_chain = FixtureRoleChain()
    identifier = w.evaluation_id(run)
    response, _, _, _ = w.command(LOCK, exact, identifier)
    assert response.status_code == 202, response.content
    reason = "invalidated:milestone_protocol_superseded"
    assert all(reason not in named for named in _reads(w, identifier))
    design, cited = w.world.design, exact["milestone_protocol_ref"]
    head = design.designs.record(REALM, cited["id"], tenant_id=w.tenant)
    assert head is not None
    later = head.head.body() | {"version": "later", "expected_previous": cited}
    design.author(MILESTONE_KIND, later)
    evaluation, alias, listed = _reads(w, identifier)
    assert reason in evaluation and reason in alias and f"invalidated:{identifier}" in listed
    served = w.json(f"{EVALUATIONS}/{identifier}")
    assert served["study_readout"]["current_eligibility"] == "invalidated"
    assert served["study_readout"]["locked"] is True
    # The same reason refuses a new lock and is what its action shows.
    sibling = exact | {"study_lock": w.world.lock_body(run, 1)}
    refused, _, _, _ = w.command(LOCK, sibling, w.evaluation_id(run, 1))
    assert refused.status_code == 409, refused.content
    assert "milestone_protocol_superseded" in {code for _, code in error_codes(refused)}
    state = w.json(f"{EVALUATIONS}/{w.evaluation_id(run, 1)}")["state"]
    assert shown_action(state, LOCK) == ("blocked", "milestone_protocol_superseded")


def test_a_newer_aggregate_readout_alone_never_ends_a_lock(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """The lock binds the exact aggregate version it cites; a newer one is named, and a new lock
    must cite it (the reading is D-EVAL02C-1's)."""
    w = evaluation_routes
    run, exact = milestone_run(w)
    w.owner.milestones.role_chain = FixtureRoleChain()
    identifier = w.evaluation_id(run)
    response, _, _, _ = w.command(LOCK, exact, identifier)
    assert response.status_code == 202, response.content
    w.world.evidence.supersede("milestone_readout", exact["milestone_readout_ref"])
    served = w.json(f"{EVALUATIONS}/{identifier}")
    assert "lock_milestone_readout_superseded" in served["state"]["omissions"]
    assert served["state"]["lifecycle"] == "locked"
    assert served["study_readout"]["current_eligibility"] == "inconclusive"
    sibling = exact | {"study_lock": w.world.lock_body(run, 1)}
    refused, _, _, _ = w.command(LOCK, sibling, w.evaluation_id(run, 1))
    assert refused.status_code == 409, refused.content
    assert error_codes(refused) == {
        ("/input/milestone_readout_ref", "milestone_readout_superseded")
    }


def test_a_raising_milestone_owner_is_unknown_authority(
    evaluation_routes: EvaluationRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = evaluation_routes
    run, exact = milestone_run(w)
    chain = FixtureRoleChain()
    w.owner.milestones.role_chain = chain

    def lost(*_: Any) -> tuple[str, ...]:
        raise TimeoutError("synthetic: the role chain owner is unreachable")

    identifier = w.evaluation_id(run)
    with monkeypatch.context() as patch:
        patch.setattr(chain, "bind", lost)
        failed, if_match, key, _ = w.command(LOCK, exact, identifier)
        assert failed.status_code == 503, failed.content
        assert response_body(failed)["code"] == "current_authority_unknown"
        assert w.get(f"{EVALUATIONS}/{identifier}").status_code == 503
    again, _, _, _ = w.command(LOCK, exact, identifier, key=key, if_match=if_match)
    assert again.status_code == 202, again.content


def test_both_reasons_are_served(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    response, _, _, sent = w.command(LOCK, w.world.lock_body(run), identifier)
    assert response.status_code == 202, response.content
    reason = sent["context"]["reason"]
    evaluation, alias, _ = _reads(w, identifier)
    assert f"lock_reason:{reason}" in evaluation and f"lock_reason:{reason}" in alias
    ended, _, _, _ = w.command(INVALIDATE, control_body(run), identifier)
    assert ended.status_code == 202, ended.content
    evaluation, alias, _ = _reads(w, identifier)
    for named in (evaluation, alias):
        assert {f"lock_reason:{reason}", f"invalidation_reason:{reason}"} <= set(named)


def test_long_names_stay_within_the_wire(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    long = "o" * 255
    owed = [w.world.evidence.hold("obligation", ext_ref("Obligation", long + end)) for end in "ab"]
    identifier = w.evaluation_id(run)
    body = w.world.lock_body(run, remaining_obligation_refs=owed)
    response, _, _, _ = w.command(LOCK, body, identifier)
    assert response.status_code == 202, response.content
    served = w.json(f"{EVALUATIONS}/{identifier}")
    assert wire_valid(served, "Wire_sem_c07_2") == []
    named = [o for o in served["state"]["omissions"] if o.startswith("remaining_obligation:")]
    assert len(named) == 2
    history = w.json(f"{EVALUATIONS}/{identifier}/history")["items"][-1]
    assert history["outstanding_obligation_refs"] == owed  # whole, in the history


def test_every_reason_a_read_names_stays_within_the_wire(
    evaluation_routes: EvaluationRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whatever the registry names (an arm's identifier may be 256 characters by itself)."""
    w = evaluation_routes
    run = w.lockable_run()
    judged = w.world.runs.judged
    long = "arm_authorship_unknown:" + "a" * 256

    def named(*args: Any, **kwargs: Any) -> Any:
        found = judged(*args, **kwargs)
        reasons = [*found.reasons, long + "1", long + "2"]
        return dataclasses.replace(found, reasons=reasons, lock_blocker=long)

    monkeypatch.setattr(w.world.runs, "judged", named)
    for path, wire in ((EVALUATIONS, "Wire_sem_c07_2"), (READOUTS, "Wire_e201_eval_5")):
        served = w.json(f"{path}/{w.evaluation_id(run)}")
        assert wire_valid(served, wire) == []
        cut = [o for o in served["state"]["omissions"] if o.startswith("arm_authorship_unknown:")]
        assert len(set(cut)) == 2 and {len(o) for o in cut} == {256}
    state = w.json(f"{EVALUATIONS}/{w.evaluation_id(run)}")["state"]
    blocked, reason = shown_action(state, LOCK)
    assert blocked == "blocked" and len(str(reason)) == 256


def test_an_ended_lock_is_served_as_ended_and_can_be_replaced(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    w.world.design.appoint(REVIEWER, REVIEWER_ROLE)
    w.world.lock(run, actor=REVIEWER, root=BUDGET_ROOT)
    held = w.json(f"{EVALUATIONS}/{identifier}")["state"]
    assert shown_action(held, LOCK) == ("blocked", "evaluation_already_locked")
    w.world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    fallen = w.json(f"{EVALUATIONS}/{identifier}")
    assert wire_valid(fallen, "Wire_sem_c07_2") == []
    assert fallen["state"]["etag"] != held["etag"]
    assert fallen["state"]["lifecycle"] == "invalidated"
    assert shown_action(fallen["state"], LOCK) == ("available", None)
    head = next(
        r for a in fallen["state"]["actions"] if a["operation_id"] == LOCK
        for r in a["prerequisite_refs"] if r["kind"] == "StudyReadout"
    )  # fmt: skip
    body = w.world.lock_body(run, readout_refs=[head], study_readout_ref=head)
    response, _, _, _ = w.command(LOCK, body, identifier)
    assert response.status_code == 202, response.content
    served = w.json(f"{EVALUATIONS}/{identifier}")
    assert served["state"]["lifecycle"] == "locked"
    history = w.json(f"{EVALUATIONS}/{identifier}/history")
    assert wire_valid(history, "Wire_sem_c07_3") == []
    assert [e["action"] for e in history["items"]] == [
        "admitted", "completed", "locked", "lock_ended:lock_reviewer_not_appointed", "locked",
    ]  # fmt: skip


def test_a_replacement_lock_still_names_the_duties_the_ended_one_left(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    owed = w.world.evidence.hold("obligation", ext_ref("Obligation", "owed-1"))
    w.world.design.appoint(REVIEWER, REVIEWER_ROLE)
    w.world.lock(run, actor=REVIEWER, root=BUDGET_ROOT, remaining_obligation_refs=[owed])
    w.world.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    fallen = w.json(f"{EVALUATIONS}/{identifier}")["state"]
    head = next(r for a in fallen["actions"] if a["operation_id"] == LOCK
                for r in a["prerequisite_refs"] if r["kind"] == "StudyReadout")  # fmt: skip
    body = w.world.lock_body(run, readout_refs=[head], study_readout_ref=head)
    response, _, _, _ = w.command(LOCK, body, identifier)
    assert response.status_code == 202, response.content
    for path in (EVALUATIONS, READOUTS):
        state = w.json(f"{path}/{identifier}")["state"]
        named = [o for o in state["omissions"] if o.startswith("remaining_obligation:")]
        assert [n.split("#")[0] for n in named] == ["remaining_obligation:Obligation:owed-1@1"]
    entry = w.json(f"{EVALUATIONS}/{identifier}/history")["items"][-1]
    assert (entry["action"], entry["outstanding_obligation_refs"]) == ("locked", [owed])


def test_a_read_whose_clock_is_behind_the_lock_is_503(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.lockable_run()
    identifier = w.evaluation_id(run)
    behind = w.world.design.tick()
    w.world.lock(run, actor=w.principal, root=BUDGET_ROOT)
    w.mount.now = lambda: behind
    for path in (f"{EVALUATIONS}/{identifier}", f"{READOUTS}/{identifier}"):
        response = w.sessions["author"][0].get(path)
        assert response.status_code == 503, response.content
        assert response_body(response)["code"] == "current_authority_unknown"
    assert w.json(f"{EVALUATIONS}/{identifier}")["state"]["lifecycle"] == "locked"


def test_a_lock_that_lands_during_a_slow_list_is_that_rows_unknown(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """The list takes its instant once. A second lock, by a reviewer appointed after that instant,
    lands while the first row is judged: the list cannot say how it stands and ends nothing."""
    w = evaluation_routes
    run = w.lockable_run()
    w.world.lock(run, actor=w.principal, root=BUDGET_ROOT)
    judge = w.world.design.authorities.judge

    def meanwhile(role: str) -> None:
        w.world.evidence.during = None
        start = w.world.design.tick()
        w.world.design.appoint(REVIEWER, REVIEWER_ROLE)

        def timed(realm: str, tenant: str, who: str, *rest: Any) -> Any:
            early = who == REVIEWER and rest[-1] < start
            return "not_appointed" if early else judge(realm, tenant, who, *rest)

        w.world.design.authorities.judge = timed  # type: ignore[method-assign]
        w.world.lock(run, index=1, actor=REVIEWER, root=BUDGET_ROOT)

    w.world.evidence.during = meanwhile
    listed = w.json(EVALUATIONS)
    assert wire_valid(listed, "Wire_sem_c07_1") == []
    assert listed["omission_codes"] == [f"reliance_unknown:{w.evaluation_id(run, 1)}"]
    assert recorded_acts(w, run)[:2] == [(True, False), (True, False)]
    assert w.json(EVALUATIONS)["omission_codes"] == []
    state = w.json(f"{EVALUATIONS}/{w.evaluation_id(run, 1)}")["state"]
    assert state["lifecycle"] == "locked"


def test_a_wrong_kind_milestone_readout_is_400_even_when_it_resolves(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run, exact = milestone_run(w)
    w.owner.milestones.role_chain = FixtureRoleChain()
    odd = w.world.evidence.hold("milestone_readout", ext_ref("LabelRubric", "not-a-readout"))
    response, _, _, _ = w.command(
        LOCK, exact | {"milestone_readout_ref": odd}, w.evaluation_id(run)
    )
    assert response.status_code == 400, response.content
    at = "/input/milestone_readout_ref"
    assert error_codes(response) == {(f"{at}/schema_uri", "const"), (f"{at}/kind", "const")}


def test_every_read_of_a_lock_on_an_earlier_count_names_it_and_serves_no_bound(
    workbench_mount: Any, workbench_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """u1 and u2 are copies, and the lock was recorded while split keys alone counted: a bound of
    0.5 and ``eligible_scoped``. Neither is served by any read (ADR-264 §2)."""

    def copies(refs: Any) -> Any:
        body = sharing(one_unit_protocol(refs), "copy_cluster_id", "u1", "u2")
        body["interval_plans"][0]["minimum_independent_groups"] = 1
        return body

    w = EvaluationRouteWorld(workbench_mount, workbench_client, protocol=copies)
    with monkeypatch.context() as earlier:
        count_by_split_keys(earlier)
        run = w.world.reviewed({"u1": "supported", "u2": "supported"})
        run, _ = w.world.lock(run)
    head = run.outcomes[0].head_readout
    assert head is not None
    assert head.document()["document"]["current_eligibility"] == "eligible_scoped"
    identifier = w.evaluation_id(run)
    evaluation, alias, listed = _reads(w, identifier)
    for omissions in (evaluation, alias):
        assert omissions.count("lock_counted_by_earlier_rule:accuracy") == 1
        assert "locked_without_pass:inconclusive" in omissions
    assert listed == [f"lock_counted_by_earlier_rule:{identifier}"]
    served = w.json(f"{EVALUATIONS}/{identifier}")
    assert wire_valid(served, "Wire_sem_c07_2") == []
    assert served["state"]["lifecycle"] == "locked"
    assert served["study_readout"]["current_eligibility"] == "inconclusive"
    (metric,) = served["study_readout"]["metrics"]
    assert (metric["confidence_lower"], metric["confidence_upper"]) == (None, None)
    for path in (f"{EVALUATIONS}/{identifier}", f"{READOUTS}/{identifier}", EVALUATIONS):
        assert b"eligible_scoped" not in w.get(path).content
