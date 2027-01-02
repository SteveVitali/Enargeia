"""What one attempt says of itself, what an admission asks for and in which order, and what the
recorded rows must agree on (ADR-319, ADR-321 §§6-8), with the library scripted."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal, seal_artifact
from engine.canonical_projections import (
    BUILT,
    ROW_QUERY,
    IndexOperationHandler,
    Request,
    admit,
    operation_id_of,
    operations,
    read_operations,
)
from engine.canonical_projections.generations import generation_id_of
from engine.execution import ExecutionRefusal
from tests.support.canonical_commits import context
from tests.support.canonical_projections import (
    AT,
    BUILDER,
    TENANT,
    generation,
    head_ref,
    operation,
)
from tests.support.execution import AUTHORITY, limits

NAME = "index-operation-1"
CUT = (("A", 1),)
HELD = generation({kind: str(n) * 64 for n, kind in enumerate(BUILT)}, CUT)


class Connection:
    """Keeps how each transaction ended; ``lost``: the COMMIT that does not answer."""

    def __init__(self) -> None:
        self.ended: list[str] = []
        self.asked: list[tuple[bytes, Any]] = []
        self.lost = False

    def execute(self, query: bytes, params: Any = ()) -> Any:
        self.asked.append((query, params))
        return SimpleNamespace(fetchone=lambda: (AT,), fetchall=lambda: [])

    def commit(self) -> None:
        if self.lost and self.ended:
            raise psycopg.OperationalError("lost")
        self.ended.append("commit")

    def rollback(self) -> None:
        self.ended.append("rollback")

    def close(self) -> None:
        self.ended.append("close")


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> Any:
    found = SimpleNamespace(
        conn=Connection(), work=None, recorded=[], guard=None, unreadable=None, locks=[],
        held=operation(state="planned", job="running"),
    )  # fmt: skip

    def work(*_: Any) -> Any:
        if found.work is not None:
            raise found.work
        return {"state": "completed", "code": None}

    def read(*_: Any) -> Any:
        if found.unreadable is not None:
            raise found.unreadable
        return found.held

    def lock(conn: Any, tenant: str) -> None:
        found.locks.append([params for q, params in conn.asked if b"lock_timeout" in q][-1])

    def record(self: Any, conn: Any, tenant: str, held: Any, outcome: Any, fence: int) -> None:
        if found.guard is not None:
            raise found.guard
        found.recorded.append(outcome)

    monkeypatch.setattr(operations, "lock_tenant", lock)
    monkeypatch.setattr(operations, "read_operation", read)
    monkeypatch.setattr(IndexOperationHandler, "_work", work)
    monkeypatch.setattr(IndexOperationHandler, "_record", record)
    return found


def handler(scripted: Any) -> IndexOperationHandler:
    unused: Any = None
    return IndexOperationHandler(lambda: scripted.conn, unused, BUILDER, "A")


def job_of(payload: str = f"index-operation:{NAME}") -> Any:
    return SimpleNamespace(job_id=NAME, tenant_id="t1", spec={"payload_ref": payload})


def attempt(scripted: Any, payload: str = f"index-operation:{NAME}") -> Any:
    claim: Any = SimpleNamespace(attempt_id="a", fence=2)
    return handler(scripted).run(job_of(payload), claim, lambda: datetime.now(AT.tzinfo))


def run(scripted: Any, payload: str = f"index-operation:{NAME}") -> Any:
    outcome = attempt(scripted, payload)
    return outcome.effect_state, outcome.failure_class


def test_an_attempt_commits_its_outcome(scripted: Any) -> None:
    outcome = attempt(scripted)
    assert (outcome.effect_state, outcome.failure_class) == ("committed", None)
    assert outcome.result_ref == NAME
    assert scripted.recorded == [{"state": "completed", "code": None}]
    assert scripted.conn.ended == ["commit", "commit", "close"]


def test_a_refused_build_is_undone_and_then_recorded_as_failed(scripted: Any) -> None:
    """Its exact code is in the attempt's result, for whoever may read the job (ADR-321 §6)."""
    scripted.work = CommitRefusal("projection_incomplete", "unavailable", "a detail")
    outcome = attempt(scripted)
    assert (outcome.effect_state, outcome.failure_class) == ("committed", None)
    assert outcome.result_ref == f"{NAME}:projection_incomplete"
    assert scripted.recorded == [{"state": "failed", "code": "projection_incomplete",
                                  "generation_id": None, "generation_ref": None}]  # fmt: skip
    assert scripted.conn.ended == ["commit", "rollback", "commit", "close"]
    assert scripted.locks == [("5s",), ("5s",)]  # the rollback gave the first one up


@pytest.mark.parametrize(
    ("guard", "failure"),
    [(ExecutionRefusal("stale_fence", ""), "stale_fence"),
     (ExecutionRefusal("lease_expired", ""), "stale_fence"),
     (ExecutionRefusal("cancelled", ""), "stale_fence"),
     (ExecutionRefusal("deadline", ""), "deadline"),
     (ExecutionRefusal("control_unavailable", ""), "transient"),
     (CommitRefusal("projection_exceeds_bound", "unavailable"), "payload"),
     (KeyError("x"), "transient"),
     (psycopg.OperationalError("x"), "transient")],
)  # fmt: skip
def test_an_attempt_that_may_not_act_commits_nothing(
    scripted: Any, guard: Exception, failure: str
) -> None:
    scripted.guard = guard
    assert run(scripted) == ("known_no_effect", failure)
    assert scripted.conn.ended == ["commit", "close"]


@pytest.mark.parametrize(
    ("error", "failure"),
    [(CommitRefusal("index_operation_records_differ", "unavailable"), "payload"),
     (psycopg.errors.LockNotAvailable("x"), "transient"), (TypeError("x"), "transient")],
)  # fmt: skip
def test_records_that_cannot_be_read_never_leave_an_unknown_effect(
    scripted: Any, error: Exception, failure: str
) -> None:
    scripted.unreadable = error
    assert run(scripted) == ("known_no_effect", failure)
    assert handler(scripted).recorded(job_of()) == "unknown"
    assert scripted.conn.ended == ["commit", "close"] * 2


@pytest.mark.parametrize("also_raises", [False, True])
def test_what_no_refusal_foresaw_is_reported_and_changes_no_outcome(also_raises: bool) -> None:
    fault, told = TypeError("a fault in the code"), list[Exception]()

    def broken() -> Any:
        raise fault

    def on_fault(found: Exception) -> None:
        told.append(found)
        if also_raises:
            raise RuntimeError("the report fails too")

    unused: Any = None
    alone = IndexOperationHandler(broken, unused, BUILDER, "A", on_fault=on_fault)
    claim: Any = SimpleNamespace(attempt_id="a", fence=2)
    outcome = alone.run(job_of(), claim, lambda: AT)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "transient")
    assert told == [fault]


def test_a_database_that_does_not_answer_had_no_effect(scripted: Any) -> None:
    def refuse() -> Any:
        raise psycopg.OperationalError("no connection")

    unused: Any = None
    alone = IndexOperationHandler(refuse, unused, BUILDER, "A")
    claim: Any = SimpleNamespace(attempt_id="a", fence=2)
    outcome = alone.run(job_of(), claim, lambda: AT)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "transient")
    assert alone.recorded(job_of()) == "unknown"


def test_what_was_recorded_is_asked_for_a_bounded_time(scripted: Any) -> None:
    assert handler(scripted).recorded(job_of()) == "absent"
    scripted.held = operation()
    assert handler(scripted).recorded(job_of()) == "completed"
    scripted.held = None
    assert handler(scripted).recorded(job_of()) == "unknown"
    assert scripted.locks == [("5s",)] * 3
    # the lock is free when it answers: whoever asks for an operation then only tries it
    assert scripted.conn.ended == ["commit", "commit", "close"] * 3


def test_a_commit_that_does_not_answer_is_never_called_no_effect(scripted: Any) -> None:
    scripted.conn.lost = True
    with pytest.raises(psycopg.OperationalError):  # the worker records an unknown effect
        run(scripted)
    assert scripted.conn.ended == ["commit", "close"]


def test_an_attempt_after_the_recorded_outcome_does_nothing_again(scripted: Any) -> None:
    scripted.held = operation(state="failed", code="projection_incomplete")
    outcome = attempt(scripted)
    assert outcome.effect_state == "committed" and not scripted.recorded
    assert outcome.result_ref == f"{NAME}:projection_incomplete"


@pytest.mark.parametrize("payload", ["index-operation:another", "acquisition-run:x", ""])
def test_a_job_of_another_payload_is_not_run(scripted: Any, payload: str) -> None:
    assert run(scripted, payload) == ("known_no_effect", "payload")
    scripted.held = None
    assert run(scripted) == ("known_no_effect", "payload") and not scripted.recorded


# --- the work itself ------------------------------------------------------------------------
def planned(action: str = "rebuild", **plan: Any) -> Any:
    held = operation(action, "planned", job="running", held=HELD)
    own = {"vector": [["A", 1]], "projection_version": "assertion-index/2",
           "capabilities": list(ROW_QUERY)}  # fmt: skip
    return replace(held, plan={**held.plan, **own, **plan})


def worked(held: Any) -> Any:
    unused: Any = None
    conn: Any = Connection()
    return IndexOperationHandler(unused, unused, BUILDER, "A")._work(conn, TENANT, held, unused)


@pytest.mark.parametrize("action", ["rebuild", "validate"])
def test_a_plan_of_an_older_projection_version_is_refused(
    monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    for name in ("read_generation", "current_generation"):
        monkeypatch.setattr(operations, name, lambda *_: HELD)
    for name in ("build", "compare"):
        monkeypatch.setattr(operations, name, lambda *_, **__: pytest.fail("it worked"))
    with pytest.raises(CommitRefusal, match="projection_version_changed"):
        worked(planned(action, projection_version="assertion-index/1"))


def test_a_validation_is_of_exactly_the_generation_it_was_given_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever is newest by then."""
    asked: list[str] = []
    found = [HELD, replace(HELD, digest="0" * 64), None]
    result = SimpleNamespace(differing=(), coverage=SimpleNamespace(counts={}))
    monkeypatch.setattr(operations, "compare", lambda conn, tenant, held, *_: result)

    def read(conn: Any, tenant: str, name: str) -> Any:
        asked.append(name)
        return found.pop(0)

    monkeypatch.setattr(operations, "read_generation", read)
    assert worked(planned("validate"))["generation_ref"] == HELD.ref.to_json()
    for _ in range(2):
        with pytest.raises(CommitRefusal, match="generation_changed"):
            worked(planned("validate"))
    assert asked == [HELD.generation_id] * 3


@pytest.mark.parametrize(
    ("current", "same"),
    [(HELD, True), (None, False), (generation({}, CUT, name="generation-other"), False),
     (generation({}, CUT, name=generation_id_of(TENANT, CUT, BUILT)), True),
     (generation({}, CUT, name=f"{generation_id_of(TENANT, CUT, BUILT)}-3"), True)],
)  # fmt: skip
def test_a_rebuild_goes_on_only_from_what_it_was_given_for(
    monkeypatch: pytest.MonkeyPatch, current: Any, same: bool
) -> None:
    """The generation of the command, or one that the same work has given since."""
    done = SimpleNamespace(generation=HELD, coverage=SimpleNamespace(counts={}), resumed=True,
                           rewritten=0)  # fmt: skip
    monkeypatch.setattr(operations, "current_generation", lambda *_: current)
    monkeypatch.setattr(operations, "build", lambda *_, **__: done)
    if same:
        assert worked(planned())["state"] == "completed"
        return
    with pytest.raises(CommitRefusal, match="generation_changed"):
        worked(planned())


def test_the_rows_of_a_published_head_are_written_as_it_had_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-323 §3. Another build needs the name of the release that gives way."""
    done = SimpleNamespace(generation=HELD, coverage=SimpleNamespace(counts={}), resumed=True,
                           rewritten=0)  # fmt: skip
    told: list[tuple[str, Any]] = []
    served = head_ref("release-1")
    heads = {served: HELD.generation_id}
    monkeypatch.setattr(operations, "served_generations", lambda *_: heads)
    monkeypatch.setattr(operations, "current_generation", lambda *_: HELD)
    for name in ("build", "restore"):
        monkeypatch.setattr(operations, name, lambda *_, act=name, **options: (
            told.append((act, options.get("yielding"))), done)[1])  # fmt: skip
    worked(planned())
    worked(planned(yields=served.to_json()))
    assert told == [("restore", None), ("build", (served,))]
    for other in (head_ref("release-0"), head_ref("release-1", "0" * 64)):
        with pytest.raises(CommitRefusal, match="release_changed"):
            worked(planned(yields=other.to_json()))
    heads.clear()
    worked(planned())
    assert told[2:] == [("build", ())]


# --- the admission --------------------------------------------------------------------------
@pytest.fixture
def admission(monkeypatch: pytest.MonkeyPatch) -> Any:
    """``free``: nobody holds the tenant's lock. ``steps``: what was asked, in order."""
    found = SimpleNamespace(
        free=True, open=False, recorded=None, held=HELD, vector=(("A", 2),),
        expires=AT + timedelta(days=1), steps=[], plans=[], jobs=[],
    )  # fmt: skip

    def step(name: str, answer: Any) -> Any:
        def told(*_: Any) -> Any:
            found.steps.append(name)
            return answer() if callable(answer) else answer

        return told

    def store(conn: Any, builder: Any, plan: Any, kind: str, name: str, now: Any) -> Any:
        found.plans.append(plan)
        found.recorded = replace(
            operation(plan["action"], "planned", job="ready", name=name, held=found.held),
            plan=plan,
        )
        return found.recorded.plan_ref

    def register(conn: Any, plan: Any, *_: Any) -> Any:
        found.steps.append("kernel")
        found.jobs.append(plan)
        return SimpleNamespace(job_id=plan.job_id)

    def ledger(*_: Any) -> Any:
        approved = limits(expires_at=found.expires)
        return SimpleNamespace(
            ledger=SimpleNamespace(root_job_id="root", limits=approved, ledger_id="ledger")
        )

    for name, answer in {
        "try_lock_tenant": step("lock", lambda: found.free),
        "read_operation": lambda *_: found.recorded,
        "has_open_operation": lambda *_: found.open,
        "latest_vector": step("vector", lambda: found.vector),
        "current_generation": lambda *_: found.held, "require_vector": lambda *_: None,
        "read_ledger": ledger, "store_record": store, "_now": lambda *_: AT,
        "read_job": lambda *_: SimpleNamespace(job_id="root", cancellation_scope_id="c"),
        "register_job": register,
    }.items():  # fmt: skip
        monkeypatch.setattr(operations, name, answer)
    return found


def asked(action: Any = "rebuild", expected: Any = HELD, yields: Any = None, **options: Any) -> Any:
    named = None if expected is None else expected.ref
    wanted = Request(action, "key", named, "c1", "p1", "r", yields)
    conn: Any = Connection()
    return admit(
        conn, wanted, context=context("A"), authority=AUTHORITY, builder=BUILDER, **options
    )  # fmt: skip


def test_the_tenants_lock_comes_before_the_kernel_and_the_vector(admission: Any) -> None:
    asked()
    assert admission.steps == ["lock", "vector", "kernel"]


def test_while_the_indexes_are_worked_on_a_command_is_one_too_many(admission: Any) -> None:
    """Nothing waits, and nothing of the kernel was asked."""
    admission.free = False
    with pytest.raises(CommitRefusal) as caught:
        asked()
    assert (caught.value.disposition, caught.value.code) == ("conflict", "index_operation_open")
    admission.free, admission.open = True, True
    with pytest.raises(CommitRefusal, match="index_operation_open"):
        asked()
    assert "kernel" not in admission.steps and not admission.plans


def test_the_same_command_is_answered_while_its_job_runs(admission: Any) -> None:
    first = asked()
    admission.free, admission.open = False, True
    assert asked() == first and len(admission.jobs) == 1
    with pytest.raises(CommitRefusal, match="index_operation_differs"):
        asked("validate")


def test_a_rebuild_is_of_the_last_commits_and_a_validation_of_the_generation(
    admission: Any,
) -> None:
    asked()
    admission.recorded = None
    asked("validate")
    assert [plan["vector"] for plan in admission.plans] == [[["A", 2]], [["A", 1]]]


def test_nothing_to_validate_and_another_generation_are_refused(admission: Any) -> None:
    with pytest.raises(CommitRefusal, match="generation_changed"):
        asked(expected=None)
    admission.held = None
    with pytest.raises(CommitRefusal, match="generation_absent"):
        asked("validate", None)


def test_only_a_published_head_can_give_way(
    admission: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    served = head_ref("release-1")
    monkeypatch.setattr(operations, "served_generations", lambda *_: {served: "generation-1"})
    for other in (head_ref("release-0"), head_ref("release-1", "0" * 64)):
        with pytest.raises(CommitRefusal, match="release_changed"):
            asked(yields=other)
    assert "vector" not in admission.steps and not admission.plans
    asked(yields=served)
    assert admission.plans[0]["yields"] == served.to_json()


def test_a_release_that_may_not_be_told_is_refused_as_one_that_is_not_served(
    admission: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-330 §5. What was recorded under this very command is answered as before."""
    served, none = head_ref("release-1"), head_ref("release-0")
    monkeypatch.setattr(operations, "served_generations", lambda *_: {served: "generation-1"})
    about: list[Any] = []

    def told(release: Any) -> bool:
        about.append(release)
        return False

    said = set()
    for named in (served, none):
        with pytest.raises(CommitRefusal) as caught:
            asked(yields=named, told=told)
        said.add(str(caught.value))
    assert about == [served, none] and len(said) == 1 and not admission.plans
    first = asked(yields=served)
    assert asked(yields=served, told=told) == first and len(about) == 2


@pytest.mark.parametrize(("left", "given"), [(1, 1), (100, 6)], ids=["the root's", "its own"])
def test_the_jobs_deadline_is_within_its_roots(admission: Any, left: int, given: int) -> None:
    admission.expires = AT + timedelta(hours=left)
    asked()
    assert admission.jobs[0].deadline_at == AT + timedelta(hours=given)


# --- the recorded rows ----------------------------------------------------------------------
def rows_of(stands: str = "completed", job: str = "succeeded", **changes: Any) -> tuple[Any, ...]:
    """One line of ``_OPERATIONS`` with sealed records."""
    ref = HELD.ref.to_json()
    plan: dict[str, Any] = {
        "operation_id": NAME, "tenant_id": TENANT, "action": "rebuild", "index": "key",
        "expected_ref": ref, "actor_ref": "p1",
    }  # fmt: skip
    plan = seal_artifact(plan | changes.pop("plan", {}), "IndexOperationPlan", NAME)
    body: dict[str, Any] = {
        "state": stands,
        "code": None,
        "generation_id": "generation-1",
        "generation_ref": ref,
    }
    outcome: dict[str, Any] | None = None
    if stands in ("completed", "failed"):
        outcome = seal_artifact(body | changes.pop("said", {}), "IndexOperationOutcome", NAME)
    told = None if outcome is None else outcome["artifact"]["digest"]
    line = {
        "place": 1, "name": NAME, "job_id": NAME, "job_state": job, "state": stands,
        "result": None if outcome is None else "generation-1",
        "plan_digest": plan["artifact"]["digest"], "kind": "index_rebuild",
        "expected": HELD.generation_id, "at": AT, "sealed": plan["artifact"]["digest"],
        "plan": plan, "outcome": outcome, "outcome_digest": told,
        "ended": None if outcome is None else AT + timedelta(minutes=1),
        "stopped": AT + timedelta(minutes=9),
    }  # fmt: skip
    return tuple((line | changes).values())


def reading(row: tuple[Any, ...], tried: Any = ()) -> Any:
    answers = [[row], list(tried)]
    conn: Any = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchall=lambda: answers.pop(0)))
    (found,) = read_operations(conn, TENANT, 1)
    return found


def test_an_operation_is_read_as_it_was_recorded() -> None:
    found = reading(rows_of())
    assert (found.state, found.result, found.open) == ("completed", "generation-1", False)
    assert reading(rows_of("planned", "ready")).open


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "verify"}, {"expected": "generation-2"}, {"expected": None},
        {"result": "generation-2"}, {"state": "failed"}, {"state": "planned"},
        {"plan_digest": "0" * 64}, {"outcome_digest": "0" * 64}, {"outcome": {}},
        {"plan": {"tenant_id": "t2"}}, {"plan": {"operation_id": "another"}},
        {"plan": {"action": "another"}}, {"said": {"generation_id": "generation-3"}},
    ],
)  # fmt: skip
def test_an_operation_whose_row_and_records_disagree_is_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(CommitRefusal, match="index_operation_records_differ"):
        reading(rows_of(**changes))


@pytest.mark.parametrize(
    ("job", "tried", "minutes", "failure"),
    [("dead_letter", 4, 4, "job_dead_letter"), ("succeeded", None, 0, "job_succeeded"),
     ("cancelled", 4, 9, None), ("cancelled", None, 9, None)],
)  # fmt: skip
def test_an_operation_whose_job_ended_without_an_outcome_ended_then(
    job: str, tried: int | None, minutes: int, failure: str | None
) -> None:
    """By the last thing the kernel wrote of the job: its last attempt, or that it was stopped."""
    last = [] if tried is None else [(NAME, AT + timedelta(minutes=tried))]
    found = reading(rows_of("planned", job), last)
    assert found.ended_at == AT + timedelta(minutes=minutes)
    assert (found.open, found.unanswered, found.failure) == (False, True, failure)


def test_an_operation_is_named_by_its_tenant_and_command() -> None:
    names = {operation_id_of(t, c) for t in ("t1", "t2") for c in ("c1", "c2")}
    assert len(names) == 4
