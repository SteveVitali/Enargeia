"""What one attempt says of itself (ADR-319 §4), with the library scripted."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import IndexOperationHandler, operations
from engine.execution import ExecutionRefusal
from tests.support.canonical_projections import AT, BUILDER, operation

NAME = "index-operation:1"


class Connection:
    """Keeps how each transaction ended; ``lost``: the COMMIT that does not answer."""

    def __init__(self) -> None:
        self.ended: list[str] = []
        self.lost = False

    def execute(self, query: bytes, params: Any = ()) -> Any:
        return SimpleNamespace(fetchone=lambda: (AT,))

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
        conn=Connection(), work=None, recorded=[], guard=None,
        held=operation(state="planned", job="running"),
    )  # fmt: skip

    def work(*_: Any) -> Any:
        if found.work is not None:
            raise found.work
        return {"state": "completed"}

    def record(self: Any, conn: Any, tenant: str, held: Any, outcome: Any, fence: int) -> None:
        if found.guard is not None:
            raise found.guard
        found.recorded.append(outcome)

    monkeypatch.setattr(operations, "lock_tenant", lambda *_: None)
    monkeypatch.setattr(operations, "read_operation", lambda *_: found.held)
    monkeypatch.setattr(IndexOperationHandler, "_work", work)
    monkeypatch.setattr(IndexOperationHandler, "_record", record)
    return found


def run(scripted: Any, payload: str = f"index-operation:{NAME}") -> Any:
    unused: Any = None
    handler = IndexOperationHandler(lambda: scripted.conn, unused, BUILDER, "A")
    job: Any = SimpleNamespace(job_id=NAME, tenant_id="t1", spec={"payload_ref": payload})
    claim: Any = SimpleNamespace(attempt_id="a", fence=2)
    outcome = handler.run(job, claim, lambda: datetime.now(AT.tzinfo))
    return outcome.effect_state, outcome.failure_class


def test_an_attempt_commits_its_outcome(scripted: Any) -> None:
    assert run(scripted) == ("committed", None)
    assert scripted.recorded == [{"state": "completed"}]
    assert scripted.conn.ended == ["commit", "commit", "close"]


def test_a_refused_build_is_undone_and_then_recorded_as_failed(scripted: Any) -> None:
    scripted.work = CommitRefusal("projection_incomplete", "unavailable", "a detail")
    assert run(scripted) == ("committed", None)
    assert scripted.recorded == [{"state": "failed", "code": "projection_incomplete",
                                  "generation_id": None, "generation_ref": None}]  # fmt: skip
    assert scripted.conn.ended == ["commit", "rollback", "commit", "close"]


@pytest.mark.parametrize(
    ("guard", "failure"),
    [(ExecutionRefusal("stale_fence", ""), "stale_fence"),
     (ExecutionRefusal("lease_expired", ""), "stale_fence"),
     (ExecutionRefusal("cancelled", ""), "stale_fence"),
     (ExecutionRefusal("deadline", ""), "deadline"),
     (ExecutionRefusal("control_unavailable", ""), "transient"),
     (psycopg.OperationalError("x"), "transient")],
)  # fmt: skip
def test_an_attempt_that_may_not_act_commits_nothing(
    scripted: Any, guard: Exception, failure: str
) -> None:
    scripted.guard = guard
    assert run(scripted) == ("known_no_effect", failure)
    assert scripted.conn.ended == ["commit", "close"]


def test_a_commit_that_does_not_answer_is_never_called_no_effect(scripted: Any) -> None:
    scripted.conn.lost = True
    with pytest.raises(psycopg.OperationalError):  # the worker records an unknown effect
        run(scripted)


def test_an_attempt_after_the_recorded_outcome_does_nothing_again(scripted: Any) -> None:
    scripted.held = operation()
    assert run(scripted) == ("committed", None) and not scripted.recorded


@pytest.mark.parametrize("payload", ["index-operation:another", "acquisition-run:x", ""])
def test_a_job_of_another_payload_is_not_run(scripted: Any, payload: str) -> None:
    assert run(scripted, payload) == ("known_no_effect", "payload")
    scripted.held = None
    assert run(scripted) == ("known_no_effect", "payload") and not scripted.recorded
