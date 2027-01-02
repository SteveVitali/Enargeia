"""What is asked now before anything is planned, sealed or read, of owners that may refuse, fail or
say nothing (ADR-335). The job with its fence is the execution kernel's, and is asked for on
PostgreSQL in the database tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, CurrentGates, parts_of
from engine.canonical_segments import current
from engine.canonical_segments.accepted import Retention
from engine.control import CONTROL_UNAVAILABLE
from tests.support.canonical_commits import FixtureUse, available_witness, gates
from tests.support.canonical_segments import RETAINED, narrowed, store_use
from tests.support.execution import RaisingWitness

NOW = datetime(2026, 1, 1, tzinfo=UTC)
OPEN = (3, True, False)


class Connection:
    """It answers the control row, the clock and the isolation, and keeps what it was asked."""

    def __init__(self, row: Any = OPEN, isolation: str = "read committed") -> None:
        self.row, self.isolation = row, isolation
        self.asked: list[str] = []

    def execute(self, query: bytes, params: Any = ()) -> Any:
        self.asked.append(query.decode())
        row = (NOW,) if b"clock_timestamp" in query else self.row
        if query.startswith(b"SHOW"):
            row = (self.isolation,)
        return SimpleNamespace(fetchone=lambda: row)


def refusal(act: Any) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code, caught.value.disposition


def opened(conn: Any, given: CurrentGates, **options: Any) -> int:
    return current.require_open(conn, given, "t1", "A", **options)[0]


def test_an_open_scope_has_its_epoch_and_only_a_writer_locks_it() -> None:
    conn = Connection()
    assert opened(conn, gates()) == 3
    assert opened(conn, gates(), lock=True) == 3
    asked = [query for query in conn.asked if "control_scope" in query]
    assert [query.endswith(" FOR SHARE") for query in asked] == [False, True]


@pytest.mark.parametrize(
    ("row", "code"),
    [(None, "control_unavailable"), ((3, False, False), "control_unavailable"),
     ((3, None, False), "control_unavailable"), ((3, True, True), "scope_barrier"),
     ((3, True, None), "scope_barrier")],
)  # fmt: skip
def test_a_scope_that_is_not_plainly_open_is_closed(row: Any, code: str) -> None:
    assert refusal(lambda: opened(Connection(row), gates()))[0] == code


@pytest.mark.parametrize("isolation", ["repeatable read", "serializable"])
def test_with_one_snapshot_for_everything_nothing_is_current(isolation: str) -> None:
    found = refusal(lambda: opened(Connection(isolation=isolation), gates()))
    assert found == ("read_committed_required", "invalid")


def _raises(*_: object) -> Any:
    raise RuntimeError("the control service failed")


@pytest.mark.parametrize(
    "witness",
    [lambda *_: CONTROL_UNAVAILABLE, lambda *_: RaisingWitness(), lambda *_: None, _raises],
)
def test_a_witness_that_does_not_say_yes_closes_the_scope(witness: Any) -> None:
    given = CurrentGates(witness, FixtureUse())
    expected = ("control_unavailable", "unavailable")
    assert refusal(lambda: opened(Connection(), given)) == expected


class Says:
    def __init__(self, answer: Any) -> None:
        self.answer = answer

    def judge(self, binding: Any, scope_id: str, tenant_id: str, now: datetime) -> Any:
        if isinstance(self.answer, BaseException):
            raise self.answer
        binding["f1_evaluation"]["request_scope"].clear()  # its copy, so nobody else's
        binding.clear()
        return self.answer


LEFT = timedelta(seconds=60)


def writable(
    monkeypatch: pytest.MonkeyPatch, *uses: Any, epoch: int = 3, gate: Any = None,
    retention: Retention | None = RETAINED, kernel: list[Any] | None = None, job: Any = ...,
    given: CurrentGates | None = None, without: bool = False,
) -> current.Permitted:  # fmt: skip
    """``store_use`` alone if no use is given, or none ``without`` it, asked for everything that the
    fixture's use is of."""
    asked = [] if kernel is None else kernel
    if job is ...:
        job = SimpleNamespace(
            lease=SimpleNamespace(lease_until=NOW + LEFT), deadline=NOW + 2 * LEFT
        )
    monkeypatch.setattr(current, "require_effect_authority", lambda *given: asked.append(given))
    monkeypatch.setattr(current, "read_job", lambda *_: job)
    given = given or CurrentGates(available_witness, gate or FixtureUse())
    named = uses if uses or without else (store_use(),)
    authority = current.Authority("job-A", 1, epoch, named)
    conn: Any = Connection()
    parts = parts_of(store_use())
    return current.require_writable(conn, given, "t1", "A", authority, retention, parts)


def test_who_may_write_was_asked_for_everything_at_that_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kernel: list[Any] = []
    use = store_use()
    found = writable(monkeypatch, use, kernel=kernel, gate=Says(True))
    assert found == current.Permitted(NOW, 60.0)
    assert use == store_use()
    (_, job, fence, context), = kernel  # fmt: skip
    assert (job, fence, context.scope_id, context.policy_epoch) == ("job-A", 1, "A", 3)


@pytest.mark.parametrize(
    ("lease", "deadline", "seconds"),
    [(LEFT, LEFT / 2, 30.0), (LEFT, 2 * LEFT, 60.0), (-LEFT, LEFT, 0.0)],
    ids=["the deadline", "the lease", "over"],
)
def test_the_time_left_is_that_of_the_lease_or_of_the_deadline(
    monkeypatch: pytest.MonkeyPatch, lease: timedelta, deadline: timedelta, seconds: float
) -> None:
    job = SimpleNamespace(lease=SimpleNamespace(lease_until=NOW + lease), deadline=NOW + deadline)
    assert writable(monkeypatch, job=job).seconds == seconds


@pytest.mark.parametrize("job", [None, SimpleNamespace(lease=SimpleNamespace(lease_until=None))])
def test_a_job_without_an_end_is_unknown(monkeypatch: pytest.MonkeyPatch, job: Any) -> None:
    found = refusal(lambda: writable(monkeypatch, job=job))
    assert found == ("segment_job_unknown", "unavailable")


@pytest.mark.parametrize("member", ["resource_versions", "field_policy_versions"])
def test_a_use_of_something_else_stores_nothing(
    monkeypatch: pytest.MonkeyPatch, member: str
) -> None:
    found = refusal(lambda: writable(monkeypatch, narrowed(member)))
    assert found == ("use_not_covering", "forbidden")


def test_several_uses_cover_together_what_none_does_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = narrowed("resource_versions", 0, 1), narrowed("resource_versions", 2, 3)
    assert writable(monkeypatch, first, second).at == NOW
    for one in (first, second):
        assert refusal(lambda one=one: writable(monkeypatch, one))[0] == "use_not_covering"


def test_every_use_is_judged_and_one_denial_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    second = store_use()
    second["f1_evaluation"]["id"] = "second"
    gate = FixtureUse(denied={"second"})
    assert refusal(lambda: writable(monkeypatch, store_use(), second, gate=gate))[0] == "use_denied"


def test_a_caller_without_a_use_stores_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    found = refusal(lambda: writable(monkeypatch, without=True))
    assert found == ("use_binding_invalid", "invalid")


def test_a_caller_of_another_epoch_is_out_of_date(monkeypatch: pytest.MonkeyPatch) -> None:
    found = refusal(lambda: writable(monkeypatch, epoch=2))
    assert found == ("policy_epoch_changed", "stale")
    found = refusal(lambda: writable(monkeypatch, store_use(), store_use(2)))
    assert found == ("policy_epoch_changed", "stale")


def _serving() -> Any:
    use = store_use()
    use["f1_evaluation"]["request_scope"]["act"] = "serve"
    return use


@pytest.mark.parametrize(
    ("use", "code"),
    [
        ({}, "use_binding_invalid"),
        (store_use(more="x"), "use_binding_invalid"),
        (store_use(gate_act="serve"), "use_act_mismatch"),
        (_serving(), "use_act_mismatch"),
        (store_use(retention_ref={"id": "scenario-retention", "version": "2"}),
         "use_retention_differs"),
        (store_use(retention_ref={"id": "another", "version": "1"}), "use_retention_differs"),
    ],
)  # fmt: skip
def test_a_use_that_is_not_to_store_these_records_is_refused(
    monkeypatch: pytest.MonkeyPatch, use: Any, code: str
) -> None:
    assert refusal(lambda: writable(monkeypatch, use))[0] == code


def test_records_without_a_policy_are_never_stored_again(monkeypatch: pytest.MonkeyPatch) -> None:
    found = refusal(lambda: writable(monkeypatch, retention=None))
    assert found[0] == "use_retention_differs"


@pytest.mark.parametrize(
    ("answer", "code"),
    [(False, "use_denied"), (None, "current_use_unknown"), (1, "current_use_unknown"),
     ("yes", "current_use_unknown"), (RuntimeError(), "current_use_unknown"),
     (TimeoutError(), "current_use_unknown")],
)  # fmt: skip
def test_only_a_plain_yes_permits(monkeypatch: pytest.MonkeyPatch, answer: Any, code: str) -> None:
    assert refusal(lambda: writable(monkeypatch, gate=Says(answer)))[0] == code


@pytest.mark.parametrize("epochs", [(2, 3), (3, 2)], ids=["of the caller", "of the use"])
def test_an_epoch_is_told_last(monkeypatch: pytest.MonkeyPatch, epochs: tuple[int, int]) -> None:
    """Neither a caller that is denied nor one whose uses are of something else learns it."""
    caller, used = epochs
    found = refusal(lambda: writable(monkeypatch, store_use(used), epoch=caller, gate=Says(False)))
    assert found[0] == "use_denied"
    other = narrowed("resource_versions")
    other["current_policy_epoch_at_gate"] = used
    assert refusal(lambda: writable(monkeypatch, other, epoch=caller))[0] == "use_not_covering"


def test_without_a_gate_nothing_is_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    found = refusal(lambda: writable(monkeypatch, given=CurrentGates(available_witness, None)))
    assert found == ("current_use_unavailable", "unavailable")
