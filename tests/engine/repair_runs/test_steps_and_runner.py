"""The shape of a step, and what the one-step runner says of its COMMIT."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.repair_runs import (
    Receipt,
    RepairOutcomeUnknown,
    Replan,
    Request,
    Step,
    change_ref,
    transact,
)
from engine.repair_runs import steps as rules
from tests.support.canonical_commits import TENANT, context
from tests.support.repair_runs import BARRIER, CONTROL, SEEN, FixtureOwners, new_plan

STEP = Step("run", 0, "contained", [SEEN], "owner")


def code_of(work: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        work()
    return caught.value.code


@pytest.mark.parametrize(
    ("members", "code"),
    [
        ({"run_id": ""}, "identifier_malformed"), ({"run_id": "a\0"}, "identifier_malformed"),
        ({"run_id": "é" * 200}, "identifier_malformed"), ({"owner": 3}, "identifier_malformed"),
        ({"run_id": "\ud800"}, "identifier_malformed"),
        ({"expected": True}, "revision_malformed"),
        ({"to_state": "paused"}, "repair_state_unknown"),
        ({"barrier": BARRIER.to_json()}, "reference_malformed"),
        ({"change": BARRIER}, "change_malformed"),
        ({"to_state": "failed"}, "next_action_missing"),
        ({"to_state": "failed", "next_action": "\0"}, "next_action_malformed"),
        ({"to_state": "ready", "barrier": BARRIER}, "step_member_misplaced"),
        ({"change": change_ref("e", "a" * 64)}, "step_member_misplaced"),
        ({"receipt": Receipt("control_only", CONTROL)}, "step_member_misplaced"),
        ({"to_state": "ready", "replan": Replan("e", new_plan())}, "step_member_misplaced"),
        ({"replacement": "other"}, "step_member_misplaced"),
        ({"to_state": "propagating", "receipt": Receipt("semantic_commit", CONTROL)},  # type: ignore[arg-type]
         "receipt_malformed"),
        ({"to_state": "propagating", "receipt": Receipt("no_change", CONTROL)},
         "receipt_malformed"),
        ({"frontier": change_ref("e", "a" * 64)}, "reference_malformed"),
        ({"barrier": change_ref("e", "a" * 64)}, "reference_malformed"),
    ],
)  # fmt: skip
def test_a_malformed_step_is_refused_before_anything_is_read(members: Any, code: str) -> None:
    rules.require_step(STEP)
    assert code_of(lambda: rules.require_step(replace(STEP, **members))) == code


@pytest.mark.parametrize(
    "evidence",
    [
        [], None, [SEEN] * (rules.STATED_MAX + 1), [{}], [{**SEEN, "digest": "x"}], ["text"],
        [{**SEEN, "more": 1}], [change_ref("e", "a" * 64).to_json()],
    ],
)  # fmt: skip
def test_evidence_is_exact_references_within_the_bound(evidence: Any) -> None:
    assert code_of(lambda: rules.evidence_of(evidence)).startswith("evidence_")


def test_the_writer_needs_the_callers_transaction() -> None:
    from engine.repair_runs import RepairRuns

    conn: Any = SimpleNamespace(
        info=SimpleNamespace(transaction_status=psycopg.pq.TransactionStatus.IDLE)
    )
    runs, asked = RepairRuns(FixtureOwners().owners()), Request("r", "e", new_plan(), [SEEN], "o")
    actor: Any = SimpleNamespace(context=context("A"), tenant=TENANT)
    assert code_of(lambda: runs.request(conn, actor, asked)) == "transaction_required"
    assert code_of(lambda: runs.advance(conn, actor, STEP)) == "transaction_required"


def test_a_change_is_named_by_its_effect_key_and_fingerprint() -> None:
    assert change_ref("effect-AB", "a" * 64) == VersionRef(
        "CanonicalChangeReservation", "effect-AB", "1", "a" * 64
    )
    assert code_of(lambda: change_ref("effect", "short")) == "change_malformed"


class ScriptedConnection:
    """A connection whose COMMIT answers what the test says, one word for each attempt."""

    def __init__(self, *answers: Any) -> None:
        self.answers, self.log = list(answers), list[str]()
        self.closed = self.broken = False
        self.notices = True
        self.info = SimpleNamespace(transaction_status=psycopg.pq.TransactionStatus.IDLE)
        self.began = 0

    def execute(self, query: Any, *params: Any) -> Any:
        if query.startswith(b"BEGIN"):
            self.log.append("begin")
            self.began += 1
            self.info.transaction_status = psycopg.pq.TransactionStatus.INTRANS
        return SimpleNamespace(fetchone=lambda: (self.began, "serializable"))

    def rollback(self) -> None:
        self.log.append("rollback")
        self.info.transaction_status = psycopg.pq.TransactionStatus.IDLE

    def commit(self) -> None:
        self.log.append("commit")
        self.info.transaction_status = psycopg.pq.TransactionStatus.IDLE
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            self.broken = self.notices and isinstance(answer, psycopg.OperationalError)
            raise answer


def run(conn: ScriptedConnection, work: Any = lambda: "done") -> Any:
    return transact(conn, work)  # type: ignore[arg-type]


def test_a_step_is_committed_or_known_not_to_be() -> None:
    assert run(ScriptedConnection(None)) == "done"
    retried = ScriptedConnection(psycopg.errors.SerializationFailure(), None)
    assert run(retried) == "done" and retried.log.count("begin") == 2
    lost = [psycopg.errors.DeadlockDetected() for _ in range(3)]
    assert code_of(lambda: run(ScriptedConnection(*lost))) == "serialization_exhausted"
    assert code_of(lambda: run(ScriptedConnection(psycopg.errors.ForeignKeyViolation()))) == (
        "commit_refused"
    )


@pytest.mark.parametrize("noticed", [True, False])
@pytest.mark.parametrize(
    "lost",
    [psycopg.OperationalError("lost"), psycopg.errors.AdminShutdown(), psycopg.InterfaceError("?")],
)
def test_a_commit_that_does_not_answer_is_an_unknown_outcome(lost: Any, noticed: bool) -> None:
    """Whether or not the driver has noticed that the connection is gone."""
    conn = ScriptedConnection(lost)
    conn.notices = noticed
    with pytest.raises(RepairOutcomeUnknown, match="not looked up"):
        run(conn)
    assert conn.log == ["begin", "commit"]  # never sent again by itself


def test_work_that_left_its_transaction_is_never_told_as_done() -> None:
    """It swallowed a database error, ended the transaction, began another or closed all of it."""
    conn = ScriptedConnection(None, None)

    def aborted() -> None:
        conn.info.transaction_status = psycopg.pq.TransactionStatus.INERROR

    def another() -> None:
        conn.commit()
        conn.execute(b"BEGIN")

    def closed() -> None:
        conn.closed = True

    for left in (aborted, conn.commit, another, closed):
        conn.log.clear()
        assert code_of(lambda work=left: run(conn, work)) == "transaction_left"
        assert conn.log.count("commit") == (left in (conn.commit, another))
        conn.closed = False
        conn.info.transaction_status = psycopg.pq.TransactionStatus.IDLE


def test_a_refused_step_is_rolled_back_and_a_busy_connection_is_left_alone() -> None:
    def refuse() -> None:
        raise CommitRefusal("no", "conflict")

    conn = ScriptedConnection()
    assert code_of(lambda: run(conn, refuse)) == "no" and conn.log == ["begin", "rollback"]
    conn.info.transaction_status = psycopg.pq.TransactionStatus.INTRANS
    assert code_of(lambda: run(conn)) == "connection_busy" and conn.log == ["begin", "rollback"]
