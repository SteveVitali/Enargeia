"""The registry never holds its lock while it asks the kernel (ADR-268 §1): the kernel waits for a
control scope row, and the current eligibility check holds such rows while it reads this registry.
What may change while the kernel is asked is judged again before anything is recorded, so every
guarantee of ADR-246 and ADR-247 stands. The scope row is a ``threading.Lock`` here;
``test_kernel_and_scope_rows_pg.py`` has the real one."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from typing import Any

import pytest

from engine.evaluation_runs import (
    ADMITTED,
    COMPLETED,
    WITHHELD,
    JobOutcome,
    RunAdmission,
    RunRefusal,
    RunState,
    registry,
)
from engine.evaluation_runs.stepping import EvaluationRunHandler, payload_of
from engine.execution import Claim
from tests.support.evaluation_design import AUTHOR
from tests.support.evaluation_runs import EVALUATOR, ROOT, FixtureJobs, RunWorld, run_world

WAIT = 5  # seconds a thread that should not wait is given
BOUND = 30  # seconds nothing here may exceed


@dataclass
class IdempotentJobs(FixtureJobs):
    """The kernel's rule: one job per run, however often it is registered. ``during`` runs once,
    inside the first question after it is set, as whatever happens while the kernel is asked."""

    during: Callable[[], Any] | None = None
    ids: dict[str, str] = field(default_factory=dict)

    def _meanwhile(self) -> None:
        act, self.during = self.during, None
        if act is not None:
            act()

    def register(self, admission: RunAdmission) -> str:
        if self.refuse is None:
            self.ids.setdefault(admission.run_id, f"job-of-{admission.run_id}")
        self._meanwhile()
        if self.refuse is not None:
            raise RunRefusal("exhausted", self.refuse)
        return self.ids[admission.run_id]

    def outcome(self, realm: str, tenant_id: str, job_id: str) -> JobOutcome | None:
        found = super().outcome(realm, tenant_id, job_id)
        if self.during is None:
            return found
        self._meanwhile()
        return super().outcome(realm, tenant_id, job_id)


def kernel_of(world: RunWorld) -> IdempotentJobs:
    jobs = IdempotentJobs()
    world.jobs = world.runs.jobs = jobs
    return jobs


@pytest.fixture
def jobs(world: RunWorld) -> IdempotentJobs:
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    return kernel_of(world)


def admit(world: RunWorld, charter: Any, command: str) -> RunState:
    return world.runs.admit_run(
        world.design.realm, world.run_body(charter), tenant_id=world.design.tenant,
        actor=EVALUATOR, command_id=command, operation_id="sem_c07_4", now=world.design.tick(),
        admitted_root=ROOT,
    )  # fmt: skip


def refusal(act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(RunRefusal) as caught:
        act()
    return caught.value.kind, caught.value.code


def recorded(world: RunWorld) -> tuple[RunState, ...]:
    return world.runs.runs(world.design.realm, tenant_id=world.design.tenant)


def named(world: RunWorld) -> list[tuple[str, str]]:
    found = world.runs.refused_admissions(world.design.realm, tenant_id=world.design.tenant)
    return [(r.job_id, r.code) for r in found]


def stage(world: RunWorld, run: RunState, attempt: str, step: Callable[[], object]) -> Any:
    return world.runs.stage(
        world.design.realm, run.tenant_id, run.run_id, job_id=run.job_id, attempt_id=attempt,
        now=world.design.tick(), step=step,
    )  # fmt: skip


def settle(world: RunWorld, run: RunState) -> RunState:
    return world.runs.settle(world.design.realm, run.tenant_id, run.run_id, now=world.design.tick())


class Started(threading.Thread):
    """``act`` in a thread of its own, with what it returned or raised."""

    def __init__(self, act: Callable[[], Any]) -> None:
        super().__init__(daemon=True)
        self.act, self.found = act, None
        self.start()

    def run(self) -> None:
        try:
            self.found = self.act()
        except BaseException as failure:
            self.found = failure  # type: ignore[assignment]

    def result(self) -> Any:
        self.join(BOUND)
        assert not self.is_alive()
        return self.found


# --- two callers -----------------------------------------------------------------------------


@pytest.mark.parametrize("question", ["root_state", "register", "outcome", "heartbeat"])
def test_a_caller_that_holds_the_scope_row_reads_while_the_kernel_waits_for_it(
    world: RunWorld, jobs: IdempotentJobs, monkeypatch: pytest.MonkeyPatch, question: str
) -> None:
    charter = world.charter()
    run = admit(world, charter, "cmd-run") if question in ("outcome", "heartbeat") else None
    row, asked = threading.Lock(), threading.Event()

    def waits() -> None:  # the kernel's ``FOR SHARE``/``FOR UPDATE`` on its control scope row
        asked.set()
        assert row.acquire(timeout=BOUND)
        row.release()

    if question != "heartbeat":
        answer = getattr(jobs, question)
        monkeypatch.setattr(jobs, question, lambda *a: (waits(), answer(*a))[1])
    act: Callable[[], Any] = {
        "heartbeat": partial(stage, world, run, "attempt-1", waits),  # type: ignore[arg-type]
        "outcome": partial(settle, world, run),  # type: ignore[arg-type]
    }.get(question, partial(admit, world, charter, "cmd-run"))
    row.acquire()  # the check: its scope rows first
    try:
        waiting = Started(act)
        assert asked.wait(BOUND)
        reading = Started(  # then the evaluation it rests on (``LandedOwners.evaluation``)
            lambda: world.runs.evaluation(world.design.realm, "any", tenant_id=world.design.tenant)
        )
        reading.join(WAIT)
        assert not reading.is_alive(), "the check waits for the registry, the registry for its row"
    finally:
        row.release()
    assert not isinstance(waiting.result(), BaseException), waiting.found
    assert reading.found is None and len(recorded(world)) == 1


# --- what changes while the kernel is asked --------------------------------------------------


def revised(world: RunWorld, charter: Any) -> None:
    world.runs.revise_charter(
        world.design.realm, charter.charter_id,
        world.charter_body(task_kind="revised_fixture"), expected=charter.head.ref,
        tenant_id=world.design.tenant, actor=AUTHOR, command_id="cmd-revise",
        operation_id="sem_c07_12", now=world.design.tick(),
    )  # fmt: skip


CHANGED: dict[str, tuple[Callable[[RunWorld, Any], Any], tuple[str, str]]] = {
    "a revised charter": (revised, ("conflict", "charter_superseded")),
    "another run over the protocol": (
        lambda w, c: admit(w, c, "cmd-other"), ("conflict", "protocol_outcomes_exposed"),
    ),
    "a label by the evaluator": (
        lambda w, c: w.label_truth("u1", "supported", actor=EVALUATOR),
        ("forbidden", "evaluator_not_independent"),
    ),
    "an oracle nobody can judge": (
        lambda w, c: w.artifacts.fails.add("current"),
        ("unavailable", "artifact_authority_unknown"),
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", CHANGED)
def test_what_changed_while_the_kernel_registered_the_job_refuses_the_run(
    world: RunWorld, jobs: IdempotentJobs, name: str
) -> None:
    """The refusal is the one the change gives an admission asked for now, and the job that was
    registered in between is named."""
    change, expected = CHANGED[name]
    charter = world.charter()
    jobs.during = lambda: change(world, charter)
    assert refusal(lambda: admit(world, charter, "cmd-run")) == expected
    (job,) = [j for j in jobs.ids.values() if j not in {r.job_id for r in recorded(world)}]
    assert named(world) == [(job, expected[1])]


def test_the_job_of_a_refused_run_runs_nothing(world: RunWorld, jobs: IdempotentJobs) -> None:
    charter = world.charter()
    jobs.during = lambda: revised(world, charter)
    refusal(lambda: admit(world, charter, "cmd-run"))
    (left,) = world.runs.refused_admissions(world.design.realm, tenant_id=world.design.tenant)
    asked: list[Any] = []
    world.runs.observations.observe = lambda *a: asked.append(a)  # type: ignore[method-assign]
    outcome = handled(world, left.run_id, left.job_id)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "payload")
    assert asked == [] and recorded(world) == ()
    assert world.runs.refused_admissions(world.design.realm, tenant_id="another-tenant") == ()


def handled(
    world: RunWorld, run_id: str, job_id: str, beat: Callable[[], Any] = lambda: None
) -> Any:
    class Job:
        def __init__(self) -> None:
            self.job_id = job_id
            self.spec = {"payload_ref": payload_of(world.design.realm, world.design.tenant,
                                                   run_id)}  # fmt: skip

    def heartbeat() -> datetime:
        beat()
        return datetime(2030, 1, 1)

    claim = Claim(job_id, "attempt-1", 1, datetime(2030, 1, 1), 1)
    handler = EvaluationRunHandler(world.runs, world.design.tick)
    return handler.run(Job(), claim, heartbeat)  # type: ignore[arg-type]


def test_a_refused_admission_that_holds_again_takes_the_same_job(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    charter = world.charter()
    jobs.during = lambda: world.artifacts.fails.add("current")
    refusal(lambda: admit(world, charter, "cmd-run"))
    ((job, _),) = named(world)
    world.artifacts.fails.clear()
    run = admit(world, charter, "cmd-run")
    assert run.job_id == job and named(world) == [] and recorded(world) == (run,)
    assert len(jobs.ids) == 1


def lost() -> None:
    raise TimeoutError("synthetic: the answer was lost")


@pytest.mark.parametrize("first", ["refused", "answer lost"])
def test_a_job_whose_handler_found_no_run_is_never_admitted_again(
    world: RunWorld, jobs: IdempotentJobs, first: str
) -> None:
    """The kernel ends that job for good, so a run recorded on it would use the protocol's one
    look and serve nothing (ADR-269 §1). A new command is admitted on a job of its own."""
    charter = world.charter()
    jobs.during = lost if first == "answer lost" else lambda: world.artifacts.fails.add("current")
    with pytest.raises(TimeoutError if first == "answer lost" else RunRefusal):
        admit(world, charter, "cmd-run")
    world.artifacts.fails.clear()
    ((run_id, job_id),) = jobs.ids.items()
    assert handled(world, run_id, job_id).failure_class == "payload"
    for _ in range(2):
        assert refusal(lambda: admit(world, charter, "cmd-run")) == ("conflict", "run_job_ended")
        assert recorded(world) == () and named(world) == [(job_id, "run_job_ended")]
    run = admit(world, charter, "cmd-again")
    assert run.job_id != job_id and recorded(world) == (run,)


def test_a_root_exhausted_after_it_was_read_admits_nothing(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    """The kernel judges the root again when it registers: nothing was registered to name."""
    charter = world.charter()
    jobs.refuse = "budget_exhausted"
    assert refusal(lambda: admit(world, charter, "cmd-run")) == ("exhausted", "budget_exhausted")
    assert recorded(world) == () and named(world) == [] and jobs.ids == {}


def test_a_lost_registration_answer_records_nothing_and_a_retry_finds_the_job(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    charter = world.charter()
    jobs.during = lost
    with pytest.raises(TimeoutError):
        admit(world, charter, "cmd-run")
    assert recorded(world) == () and len(jobs.ids) == 1
    run = admit(world, charter, "cmd-run")
    assert [run.job_id] == list(jobs.ids.values())


# --- one run, two callers --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("study", "code"), [("A", "protocol_outcomes_exposed"), (None, "command_reused")]
)
def test_the_same_command_twice_at_once_registers_one_job(study: str | None, code: str) -> None:
    world = run_world(study)
    jobs = kernel_of(world)
    charter, twin = world.charter(), []

    def second() -> None:
        twin.append(Started(lambda: admit(world, charter, "cmd-run")))
        twin[0].join(0.5)
        assert twin[0].is_alive()  # it waits for the first one's outcome

    registered: list[str] = []
    register = jobs.register
    jobs.register = lambda a: (registered.append(a.run_id), register(a))[1]  # type: ignore[method-assign]
    jobs.during = second
    run = admit(world, charter, "cmd-run")
    refused = twin[0].result()
    assert isinstance(refused, RunRefusal) and refused.code == code
    assert registered == [run.run_id] and recorded(world) == (run,) and named(world) == []


def test_a_job_claimed_before_its_run_is_recorded_waits_for_the_run(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    """The kernel's commit makes the job claimable at once: a worker that took it before the
    run was recorded would find no run and end a good job for good."""
    charter, worker = world.charter(), []

    def claimed() -> None:
        ((run_id, job_id),) = jobs.ids.items()
        beaten = threading.Event()
        worker.append(Started(lambda: handled(world, run_id, job_id, beaten.set)))
        assert beaten.wait(BOUND)
        worker[0].join(0.5)
        assert worker[0].is_alive()

    jobs.during = claimed
    admit(world, charter, "cmd-run")
    assert worker[0].result().effect_state == "committed"


def test_an_admission_that_never_ends_is_unknown_not_awaited_for_ever(
    world: RunWorld, jobs: IdempotentJobs, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(registry, "_ADMISSION_WAIT", 0.05)
    charter, found = world.charter(), []

    def claimed() -> None:
        ((run_id, job_id),) = jobs.ids.items()
        found.append(handled(world, run_id, job_id))
        found.append(refusal(lambda: admit(world, charter, "cmd-run")))

    jobs.during = claimed
    run = admit(world, charter, "cmd-run")
    assert (found[0].effect_state, found[0].failure_class) == ("known_no_effect", "transient")
    assert found[1] == ("unavailable", "run_admission_pending")
    assert recorded(world) == (run,)


def test_a_failed_admission_ends_its_wait(world: RunWorld, jobs: IdempotentJobs) -> None:
    charter = world.charter()
    jobs.refuse = "budget_exhausted"
    refusal(lambda: admit(world, charter, "cmd-run"))
    jobs.refuse = None
    assert Started(lambda: admit(world, charter, "cmd-run")).result().state == ADMITTED


# --- one run, two attempts -------------------------------------------------------------------


def once(act: Callable[[], object]) -> Callable[[], object]:
    left = [act]
    return lambda: left.pop()() if left else None


def test_an_attempt_never_replaces_what_a_later_one_staged(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    run = admit(world, world.charter(), "cmd-run")
    later = once(lambda: stage(world, run, "attempt-2", lambda: None))
    assert refusal(lambda: stage(world, run, "attempt-1", later)) == (
        "conflict", "attempt_superseded",
    )  # fmt: skip
    (held,) = recorded(world)
    assert held.staged is not None and held.staged.attempt_id == "attempt-2"
    jobs.commit(held.staged)
    assert settle(world, run).state == COMPLETED


def test_an_attempt_whose_run_ended_meanwhile_stages_nothing(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    run = admit(world, world.charter(), "cmd-run")

    def ended() -> None:
        jobs.outcomes[run.job_id] = JobOutcome("cancelled", None, None, None)
        assert settle(world, run).state == WITHHELD

    assert refusal(lambda: stage(world, run, "attempt-1", once(ended))) == (
        "conflict", "run_not_admitted",
    )  # fmt: skip
    (held,) = recorded(world)
    assert held.state == WITHHELD and held.staged is None


def test_a_settlement_judges_the_run_as_it_stands_when_the_kernel_answered(
    world: RunWorld, jobs: IdempotentJobs
) -> None:
    """The attempt staged and committed while the kernel was being asked."""
    run = admit(world, world.charter(), "cmd-run")
    jobs.during = lambda: jobs.commit(stage(world, run, "attempt-1", lambda: None))
    assert settle(world, run).state == COMPLETED


def test_two_settlements_at_once_serve_the_run_once(world: RunWorld, jobs: IdempotentJobs) -> None:
    run = admit(world, world.charter(), "cmd-run")
    jobs.commit(stage(world, run, "attempt-1", lambda: None))
    jobs.during = lambda: settle(world, run)
    done = settle(world, run)
    assert done.state == COMPLETED
    assert [e.event for e in done.events] == ["admitted", "completed"]
