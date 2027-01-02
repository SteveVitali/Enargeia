"""What one attempt at a validation or a publication says of itself (ADR-326 §1), with the work, the
records and the lock scripted. What the work does is in ``test_publication_pg.py``."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.execution import ExecutionRefusal
from engine.generation_releases import (
    Operation,
    ReleaseOperationHandler,
    operation_id_of,
    operations,
)
from tests.support.generation_releases import HOME, PUBLISHER, FixtureSources, release_gates

AT = datetime(2026, 1, 1, tzinfo=UTC)
NAME = operation_id_of("t1", "command-1")
DONE = {"validation_ref": None, "release_id": "release-1", "ordinal": 1, "replayed": False}
REFUSED = {"state": "failed", "validation_ref": None, "release_id": None, "ordinal": None,
           "replayed": False}  # fmt: skip


class Connection:
    """Keeps how each transaction ended. ``lost``: the COMMIT of the work does not answer."""

    def __init__(self) -> None:
        self.ended: list[str] = []
        self.observed: list[str] = []
        self.lost = self.blind = False

    def execute(self, query: bytes, params: Any = ()) -> Any:
        if b"visibility_observed_at = " in query:
            if self.blind:
                raise psycopg.OperationalError("gone")
            self.observed.append(params[0])
        return SimpleNamespace(fetchone=lambda: (AT,), rowcount=1)

    def commit(self) -> None:
        if self.lost and self.ended:
            raise psycopg.OperationalError("lost")
        self.ended.append("commit")

    def rollback(self) -> None:
        self.ended.append("rollback")

    def close(self) -> None:
        self.ended.append("close")


def operation(outcome: Any = None, home: str = HOME, job: str = "running") -> Operation:
    plan = {"operation_id": NAME, "action": "publish", "publication_scope": home,
            "generation_ref": {"id": "generation-1"}}  # fmt: skip
    ref = VersionRef("ReleaseOperationPlan", NAME, "1", "a" * 64)
    return Operation(1, NAME, job, AT, plan, ref, outcome, None, None)


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> Any:
    found = SimpleNamespace(conn=Connection(), work=None, guard=None, recorded=[], locks=0,
                            held=operation(), unreadable=None)  # fmt: skip

    def work(*_: Any) -> Any:
        if found.work is not None:
            raise found.work
        return DONE

    def read(*_: Any) -> Any:
        if found.unreadable is not None:
            raise found.unreadable
        return found.held

    def lock(*_: Any) -> None:
        found.locks += 1

    def record(self: Any, at: Any, outcome: Any) -> None:
        if found.guard is not None:
            raise found.guard
        found.recorded.append(outcome)

    monkeypatch.setattr(operations, "lock_tenant", lock)
    monkeypatch.setattr(operations, "read_operation", read)
    monkeypatch.setattr(ReleaseOperationHandler, "_publish", work)
    monkeypatch.setattr(ReleaseOperationHandler, "_record", record)
    return found


def handler(scripted: Any, **options: Any) -> ReleaseOperationHandler:
    return ReleaseOperationHandler(
        lambda: scripted.conn, release_gates(), PUBLISHER, FixtureSources(), **options
    )


def job_of(name: str = NAME, tenant: str | None = "t1", scope: str = HOME) -> Any:
    payload = {"payload_ref": f"release-operation:{NAME}"}
    return SimpleNamespace(job_id=name, tenant_id=tenant, scope_id=scope, spec=payload)


def run(scripted: Any, job: Any = None, **options: Any) -> Any:
    claim: Any = SimpleNamespace(attempt_id="a", fence=2)
    return handler(scripted, **options).run(job or job_of(), claim, lambda: AT)


def told(outcome: Any) -> tuple[str, str | None]:
    return outcome.effect_state, outcome.failure_class


def test_a_publication_is_committed_and_then_seen_by_another_transaction(scripted: Any) -> None:
    outcome = run(scripted)
    assert told(outcome) == ("committed", None) and outcome.result_ref == NAME
    assert scripted.recorded == [{"state": "completed", "code": None, **DONE}]
    assert scripted.conn.observed == ["release-1"]
    assert scripted.conn.ended == ["commit", "commit", "commit", "close"]


def test_a_release_that_nobody_could_look_at_is_published_all_the_same(scripted: Any) -> None:
    scripted.conn.blind = True
    assert told(run(scripted)) == ("committed", None)
    assert scripted.conn.observed == []


def test_a_refusal_undoes_everything_and_is_recorded_alone(scripted: Any) -> None:
    scripted.work = CommitRefusal("stale_head", "stale")
    outcome = run(scripted)
    assert told(outcome) == ("committed", None) and outcome.result_ref == f"{NAME}:stale_head"
    assert scripted.recorded == [{**REFUSED, "code": "stale_head"}]
    assert scripted.conn.ended == ["commit", "rollback", "commit", "close"]
    assert scripted.locks == 2 and not scripted.conn.observed  # the rollback gave the first one up


@pytest.mark.parametrize(
    ("guard", "failure"),
    [(ExecutionRefusal("stale_fence", ""), "stale_fence"),
     (ExecutionRefusal("lease_expired", ""), "stale_fence"),
     (ExecutionRefusal("cancelled", ""), "stale_fence"),
     (ExecutionRefusal("deadline", ""), "deadline"),
     (ExecutionRefusal("control_unavailable", ""), "transient"),
     (CommitRefusal("control_unavailable", "unavailable"), "transient"),
     (KeyError("x"), "transient"), (psycopg.OperationalError("x"), "transient")],
)  # fmt: skip
def test_whoever_may_not_act_commits_nothing(scripted: Any, guard: Exception, failure: str) -> None:
    scripted.guard = guard
    assert told(run(scripted)) == ("known_no_effect", failure)
    assert scripted.conn.ended == ["commit", "close"] and not scripted.conn.observed


def test_without_current_control_not_even_a_refusal_is_kept(scripted: Any) -> None:
    scripted.work = CommitRefusal("control_unavailable", "unavailable")
    assert told(run(scripted)) == ("known_no_effect", "transient")
    assert not scripted.recorded


def test_a_commit_that_does_not_answer_is_never_called_no_effect(scripted: Any) -> None:
    scripted.conn.lost = True
    with pytest.raises(psycopg.OperationalError):  # the worker records an unknown effect
        run(scripted)
    assert scripted.conn.ended == ["commit", "close"] and not scripted.conn.observed


def test_what_was_recorded_settles_it(scripted: Any) -> None:
    assert handler(scripted).recorded(job_of()) == "absent"
    scripted.held = operation({"state": "completed", "code": None, **DONE})
    assert handler(scripted).recorded(job_of()) == "completed"
    assert scripted.conn.observed == ["release-1"]
    scripted.held = None
    assert handler(scripted).recorded(job_of()) == "unknown"
    scripted.unreadable = psycopg.errors.LockNotAvailable("x")
    assert handler(scripted).recorded(job_of()) == "unknown"
    assert handler(scripted).recorded(job_of(tenant=None)) == "unknown"
    assert scripted.locks == 4


def test_an_attempt_after_the_outcome_does_nothing_again(scripted: Any) -> None:
    scripted.held = operation({**REFUSED, "code": "stale_head"})
    scripted.work = AssertionError("it worked again")
    outcome = run(scripted)
    assert outcome.result_ref == f"{NAME}:stale_head" and not scripted.recorded


def test_a_publication_is_paid_by_the_root_that_its_candidate_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another root is refused when it is asked, and not by the attempt (ADR-330 §5)."""
    made, said = (VersionRef(k, "x", "1", "a" * 64) for k in ("GenerationManifest", "Validation"))
    last = SimpleNamespace(ref=said, candidate={"root_budget_id": "root-1"})
    monkeypatch.setattr(operations, "read_generation", lambda *_: SimpleNamespace(ref=made))
    monkeypatch.setattr(operations, "last_validation", lambda *_: last)
    plan = {"action": "publish", "generation_ref": made.to_json(), "budget_root_id": "root-1",
            "validation_ref": said.to_json()}  # fmt: skip
    nobody: Any = None
    assert operations._require_named(nobody, "t1", plan).ref == made
    with pytest.raises(CommitRefusal, match="budget_root_differs"):
        operations._require_named(nobody, "t1", plan | {"budget_root_id": "root-2"})


def test_only_the_jobs_own_operation_of_the_own_scope_is_run(scripted: Any) -> None:
    for job in (job_of("another"), job_of(tenant=None), job_of(scope="A")):
        assert told(run(scripted, job)) == ("known_no_effect", "payload")
    assert scripted.conn.ended == []
    for held in (None, operation(home="A")):
        scripted.held = held
        assert told(run(scripted)) == ("known_no_effect", "payload")
    assert not scripted.recorded


def test_what_no_refusal_foresaw_is_reported_once(scripted: Any) -> None:
    faults: list[Exception] = []
    scripted.work = TypeError("a fault in the code")
    assert told(run(scripted, on_fault=faults.append)) == ("known_no_effect", "transient")
    assert faults == [scripted.work]


def test_a_job_that_ended_without_an_outcome_is_not_open() -> None:
    assert operation().open and operation().state == "open"
    ended = operation(job="dead_letter")
    assert not ended.open and ended.state == "unanswered" and ended.release_id is None
    assert operation_id_of("t1", "a") != operation_id_of("t2", "a") and ":" not in NAME
