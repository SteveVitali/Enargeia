"""A run's trusted results are served only after the kernel committed exactly the attempt that
staged them (ADR-247 §3): before, never; a cancelled or dead-lettered job, or a success of
another attempt, withholds them; any other kernel state keeps them unserved. The handler renews
its claim before it reads and around each arm, and a refused heartbeat keeps nothing staged."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from engine.evaluation_runs import (
    ADMITTED,
    COMPLETED,
    PAYLOAD_PREFIX,
    WITHHELD,
    JobOutcome,
    Observation,
)
from engine.evaluation_runs.stepping import EvaluationRunHandler, payload_of, run_of
from engine.execution import Claim, ExecutionRefusal
from tests.support.evaluation_runs import RunWorld


def _settle(world: RunWorld, run: Any) -> Any:
    return world.runs.settle(world.design.realm, run.tenant_id, run.run_id, now=world.design.tick())


def _labeled(world: RunWorld) -> Any:
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    return world.admit(world.charter())


def test_a_staged_result_is_never_served_before_the_kernel_commits(world: RunWorld) -> None:
    run = _labeled(world)
    staged = world.stage(run)
    pending = _settle(world, run)  # the fixture kernel still says ``running``
    assert pending.state == ADMITTED and pending.outcomes == ()
    assert world.runs.evaluation(world.design.realm, staged.outcomes[0].binding.ref["id"],
                                 tenant_id=run.tenant_id) is None  # fmt: skip
    world.jobs.commit(staged)
    done = _settle(world, run)
    assert done.state == COMPLETED and done.outcomes == staged.outcomes


@pytest.mark.parametrize("state", ["reconciliation_hold", "retry_wait", "quarantined", "running"])
def test_a_job_not_yet_final_keeps_the_result_unserved(world: RunWorld, state: str) -> None:
    run = _labeled(world)
    staged = world.stage(run)
    world.jobs.outcomes[run.job_id] = JobOutcome(state, staged.attempt_id, "handoff_unknown",
                                                 None)  # fmt: skip
    held = _settle(world, run)
    assert held.state == ADMITTED and held.outcomes == () and held.staged == staged


def test_unknown_kernel_state_changes_nothing(world: RunWorld) -> None:
    run = _labeled(world)
    staged = world.stage(run)
    world.jobs.outcomes[run.job_id] = None
    assert _settle(world, run).staged == staged


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (lambda s: JobOutcome("cancelled", s.attempt_id, "handoff_unknown", None), "cancelled"),
        # The attempt reported its commit but a cancellation decided the job: never served.
        (lambda s: JobOutcome("cancelled", s.attempt_id, "committed", s.result_ref), "cancelled"),
        (lambda s: JobOutcome("dead_letter", s.attempt_id, "known_no_effect", None),
         "dead_letter"),
        (lambda s: JobOutcome("succeeded", "attempt-other", "committed", s.result_ref),
         "attempt_not_committed"),
        (lambda s: JobOutcome("succeeded", s.attempt_id, "committed", f"{PAYLOAD_PREFIX}x"),
         "attempt_not_committed"),
        (lambda s: JobOutcome("succeeded", s.attempt_id, "observed_complete", s.result_ref),
         "attempt_not_committed"),
    ],
)  # fmt: skip
def test_a_job_that_ended_otherwise_withholds_the_result(
    world: RunWorld, answer: Any, reason: str
) -> None:
    run = _labeled(world)
    staged = world.stage(run)
    world.jobs.outcomes[run.job_id] = answer(staged)
    withheld = _settle(world, run)
    assert withheld.state == WITHHELD and withheld.outcomes == () and withheld.staged is None
    assert withheld.omissions == (f"kernel_{reason}",)
    assert withheld.events[-1].event == f"withheld:{reason}"
    with pytest.raises(Exception, match="run_not_admitted"):
        world.stage(withheld)


def test_a_success_with_nothing_staged_is_withheld(world: RunWorld) -> None:
    run = _labeled(world)
    world.jobs.outcomes[run.job_id] = JobOutcome("succeeded", "attempt-x", "committed", "r")
    assert _settle(world, run).state == WITHHELD


def test_staging_is_bound_to_the_runs_own_job(world: RunWorld) -> None:
    run = _labeled(world)
    with pytest.raises(Exception, match="job_not_the_runs"):
        world.runs.stage(world.design.realm, run.tenant_id, run.run_id, job_id="job-other",
                         attempt_id="a", now=world.design.tick())  # fmt: skip


# --- the handler ------------------------------------------------------------------------------


class _Job:
    def __init__(self, job_id: str, payload: str) -> None:
        self.job_id = job_id
        self.spec = {"payload_ref": payload}


class _Beats:
    """A heartbeat that raises on call ``fail_at`` (1-based; 0: never)."""

    def __init__(self, fail_at: int = 0) -> None:
        self.calls = 0
        self.fail_at = fail_at

    def __call__(self) -> datetime:
        self.calls += 1
        if self.calls == self.fail_at:
            raise ExecutionRefusal("cancelled", "the claim was revoked")
        return datetime(2030, 1, 1)


def _claim(job_id: str) -> Claim:
    return Claim(job_id, "attempt-h", 1, datetime(2030, 1, 1), 1)


def _run(world: RunWorld, run: Any, beats: _Beats) -> Any:
    handler = EvaluationRunHandler(world.runs, world.design.tick)
    job = _Job(run.job_id, payload_of(world.design.realm, run.tenant_id, run.run_id))
    return handler.run(job, _claim(run.job_id), beats)  # type: ignore[arg-type]


def test_the_handler_stages_and_reports_the_committed_result(world: RunWorld) -> None:
    run = _labeled(world)
    beats = _Beats()
    outcome = _run(world, run, beats)
    stored = world.runs.run(world.design.realm, run.run_id, tenant_id=run.tenant_id)
    assert stored is not None and stored.staged is not None
    assert outcome.effect_state == "committed" and outcome.result_ref == stored.staged.result_ref
    assert beats.calls == 2 + len(run.request.body["arm_refs"])  # before, per arm, after
    assert stored.state == ADMITTED  # served only after settlement


@pytest.mark.parametrize("fail_at", [1, 2, 3, 5])
def test_a_refused_heartbeat_keeps_nothing_staged(world: RunWorld, fail_at: int) -> None:
    run = _labeled(world)
    with pytest.raises(ExecutionRefusal):
        _run(world, run, _Beats(fail_at))
    stored = world.runs.run(world.design.realm, run.run_id, tenant_id=run.tenant_id)
    assert stored is not None and stored.staged is None


def test_an_unreported_observation_is_a_transient_no_effect(world: RunWorld) -> None:
    run = _labeled(world)
    world.observations.reports[(str(run.request.body["arm_refs"][0]["id"]), "u1")] = None
    outcome = _run(world, run, _Beats())
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "transient")


def test_a_refused_run_is_a_payload_no_effect(world: RunWorld) -> None:
    run = _labeled(world)
    arm = str(run.request.body["arm_refs"][0]["id"])
    world.observations.reports[(arm, "u1")] = Observation("emitted")  # no claim: invalid
    outcome = _run(world, run, _Beats())
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "payload")


def test_another_owners_payload_is_never_run(world: RunWorld) -> None:
    handler = EvaluationRunHandler(world.runs, world.design.tick)
    outcome = handler.run(_Job("j", "semantic-task:r/t/x"), _claim("j"), _Beats())  # type: ignore[arg-type]
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "payload")
    assert run_of("semantic-task:r/t/x") is None and run_of(f"{PAYLOAD_PREFIX}r/t") is None
    assert run_of(f"{PAYLOAD_PREFIX}r/t/x") == ("r", "t", "x")
