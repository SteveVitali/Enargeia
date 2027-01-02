"""AC1/AC2 on PostgreSQL: the check and the real assertion handler inside the one canonical
transaction (TX-A) over the D201 two-scope world, judged at the database's own clock. Synthetic
fixture state only: the journey's chain with later expiries, its owners fixtures."""

from __future__ import annotations

import copy
import threading
from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal, accept_change
from engine.canonical_content import ContentHandlers
from engine.semantic_eligibility import EligibilityRefusal
from tests.support.canonical_commits import (
    D202_SCHEMA_ID,
    RETENTION,
    TENANT,
    CommitWorld,
    decoded,
    gates,
)
from tests.support.canonical_content import (
    content_validator,
    content_validators,
    sealed,
    staged_manifest,
    with_manifest,
)
from tests.support.semantic_eligibility import (
    ACTIVATION,
    RELATION,
    STATUS,
    AssertionWorld,
    Doc,
    standing_chain,
)

pytestmark = pytest.mark.pg

UNTIL = "2099-01-01T00:00:00Z"


def standing_world() -> AssertionWorld:
    chain = standing_chain(UNTIL)
    chain.tenant = TENANT
    return AssertionWorld(chain)


@pytest.fixture
def assertions() -> AssertionWorld:
    return standing_world()


def change(world: CommitWorld, assertions: AssertionWorld) -> Doc:
    """The two-scope proposal over the journey's assertions citing the standing activation."""
    body = {k: v for k, v in staged_manifest(world).items() if k != "artifact"}
    body["assertion_effects"] = [
        assertions.standing_assertion(b, UNTIL) for b in (STATUS, RELATION)
    ]
    record = sealed("ContentManifest", "eligibility-content", copy.deepcopy(body))
    world.stage(record, "A", D202_SCHEMA_ID)
    return with_manifest(record["artifact"])


def accept(world: CommitWorld, proposal: Doc, assertions: AssertionWorld) -> Any:
    handlers = ContentHandlers().with_handler(assertions.handler())
    return accept_change(
        world.conn, decoded(proposal), tenant_id=TENANT, gates=gates(), retention_ref=RETENTION,
        validators=content_validators(content_validator(handlers)),
    )  # fmt: skip


def require(world: CommitWorld, assertions: AssertionWorld, **scopes: Any) -> Any:
    """The one check a caller runs first, on every path, in its own open transaction."""
    chain = assertions.chain
    act = chain.act(tenant_id=TENANT, now=world.now(), **scopes)
    return chain.check().require_current(world.conn, chain.ref(ACTIVATION), act)


def test_eligible_assertions_are_committed_to_their_owning_scopes(
    eligibility_world: CommitWorld, assertions: AssertionWorld
) -> None:
    acceptance = accept(eligibility_world, change(eligibility_world, assertions), assertions)
    assert acceptance.members == (("A", 2), ("B", 2)) and not acceptance.replayed


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ({"may_promote": False}, ("forbidden", "authority_denied")),
        ({"active": None}, ("unavailable", "active_head_unknown")),
        ({"generation": 4}, ("stale", "control_generation_changed")),
        ({"clock": None}, ("unavailable", "observation_clock_unknown")),
    ],
)
def test_a_refusal_reaches_the_caller_unchanged_and_writes_nothing(
    eligibility_world: CommitWorld, assertions: AssertionWorld, answers: Doc,
    expected: tuple[str, str],
) -> None:  # fmt: skip
    proposal = change(eligibility_world, assertions)
    before = eligibility_world.written()
    assertions.chain.answers = answers
    with pytest.raises(CommitRefusal) as caught:
        accept(eligibility_world, proposal, assertions)
    assert (caught.value.disposition, caught.value.code) == expected
    assert eligibility_world.written() == before
    assertions.chain.answers = {}  # the same transaction still accepts once it is eligible
    assert accept(eligibility_world, proposal, assertions).members == (("A", 2), ("B", 2))


def test_a_replayed_effect_is_judged_by_the_callers_own_call_not_by_the_kernel(
    eligibility_world: CommitWorld, assertions: AssertionWorld
) -> None:
    """The kernel answers a completed effect with its original receipt and never dispatches the
    handler again: a caller that relied on that receipt alone would rely on an earlier answer.
    The one check refuses on that path as on the first (DATA02D runs it first, D-SEM04E-3)."""
    proposal = change(eligibility_world, assertions)
    require(eligibility_world, assertions)
    first = accept(eligibility_world, proposal, assertions)
    assertions.chain.answers = {"may_promote": False}
    asked = len(assertions.chain.asked)
    again = accept(eligibility_world, proposal, assertions)
    assert again.replayed and again.receipt_ref == first.receipt_ref
    assert len(assertions.chain.asked) == asked
    with pytest.raises(EligibilityRefusal) as caught:
        require(eligibility_world, assertions)
    assert caught.value.code == "authority_denied"


def test_no_other_writer_changes_a_scope_between_the_check_and_the_callers_commit(
    committed_scopes: Callable[[], Any], assertions: AssertionWorld
) -> None:
    caller, writer = CommitWorld(committed_scopes()), committed_scopes()
    writer.execute("SET lock_timeout = '300ms'")
    writer.commit()
    advance = "UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'"
    require(caller, assertions)
    with pytest.raises(psycopg.errors.LockNotAvailable):
        writer.execute(advance)
    writer.rollback()
    caller.conn.commit()
    writer.execute(advance)
    writer.commit()
    with pytest.raises(EligibilityRefusal) as caught:
        require(caller, assertions)
    assert caught.value.code == "policy_epoch_changed"


def at_once(*callers: tuple[CommitWorld, Callable[[], Any]]) -> list[Any]:
    """Every caller's result, each in its own thread and connection, started together. A caller
    whose transaction the database asks to run again runs the whole of it again, as
    ``commit_change`` does; anything else it raises is its result."""
    start, found = threading.Barrier(len(callers)), [None] * len(callers)

    def run(i: int, world: CommitWorld, act: Callable[[], Any]) -> None:
        start.wait(30)
        for _ in range(3):
            try:
                found[i] = act()
                world.conn.commit()
                return
            except psycopg.errors.SerializationFailure as again:
                found[i] = again  # type: ignore[call-overload]
                world.conn.rollback()
            except BaseException as failed:  # a deadlock is a failure of the protocol
                found[i] = failed  # type: ignore[call-overload]
                world.conn.rollback()
                return

    threads = [threading.Thread(target=run, args=(i, *c)) for i, c in enumerate(callers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(90)
    assert not any(t.is_alive() for t in threads)
    return found


def caller_of(
    connect: Callable[[], psycopg.Connection], isolation: psycopg.IsolationLevel
) -> CommitWorld:
    conn = connect()
    conn.execute("SET lock_timeout = '30s'")
    conn.commit()
    conn.isolation_level = isolation
    return CommitWorld(conn)


@pytest.mark.parametrize("checks_first", [True, False])
@pytest.mark.parametrize(
    "isolation", [psycopg.IsolationLevel.READ_COMMITTED, psycopg.IsolationLevel.SERIALIZABLE]
)
def test_two_callers_that_check_then_accept_both_finish(
    committed_scopes: Callable[[], Any], assertions: AssertionWorld, checks_first: bool,
    isolation: psycopg.IsolationLevel,
) -> None:  # fmt: skip
    """The caller's protocol (D-SEM04E-3): its own check, then the kernel's transaction, which
    takes the same scope rows ``FOR UPDATE``. A check that shared those rows would leave each
    caller waiting for the other. ``checks_first=False`` is the kernel alone, the control."""
    staging = CommitWorld(committed_scopes())
    proposal = change(staging, assertions)
    staging.conn.commit()

    def caller() -> tuple[CommitWorld, Callable[[], Any]]:
        world, own = caller_of(committed_scopes, isolation), standing_world()

        def act() -> Any:
            world.conn.execute("SELECT 1")  # the kernel runs only inside an open transaction
            if checks_first:
                require(world, own)
            return accept(world, proposal, own)

        return world, act

    found = at_once(caller(), caller())
    assert [type(f).__name__ for f in found] == ["Acceptance", "Acceptance"], found
    assert sorted(f.replayed for f in found) == [False, True]
    assert len({f.receipt_ref for f in found}) == 1


def test_callers_that_own_and_read_each_others_scopes_never_wait_in_a_circle(
    committed_scopes: Callable[[], Any],
) -> None:
    def caller(owns: str, reads: str) -> tuple[CommitWorld, Callable[[], Any]]:
        world = caller_of(committed_scopes, psycopg.IsolationLevel.READ_COMMITTED)
        own = standing_world()
        return world, lambda: require(world, own, scope_ids=(owns,), read_scope_ids=(reads,))

    found = at_once(caller("A", "B"), caller("B", "A"), caller("A", "B"), caller("B", "A"))
    assert [type(f).__name__ for f in found] == ["Eligible"] * 4, found


def test_a_judgement_is_good_only_in_the_transaction_it_was_made_in(
    committed_scopes: Callable[[], Any], assertions: AssertionWorld
) -> None:
    world, check = CommitWorld(committed_scopes()), assertions.chain.check()
    held = require(world, assertions)
    with world.conn.transaction():  # a savepoint is inside the same transaction
        check.confirm(world.conn, held, world.now())
    world.conn.rollback()
    with pytest.raises(EligibilityRefusal) as caught:
        check.confirm(world.conn, held, world.now())
    assert caught.value.code == "transaction_changed"


@pytest.mark.parametrize("changed", [False, True])
def test_a_rolled_back_savepoint_releases_the_locks_and_confirm_takes_them_again(
    committed_scopes: Callable[[], Any], assertions: AssertionWorld, changed: bool
) -> None:
    """PostgreSQL releases a savepoint's row locks when it is rolled back, and the transaction is
    still the one the ``Eligible`` was judged in. Only ``confirm`` makes it good again."""
    caller, writer = CommitWorld(committed_scopes()), committed_scopes()
    writer.execute("SET lock_timeout = '300ms'")
    writer.commit()
    advance = "UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'"
    check = assertions.chain.check()
    caller.conn.execute("SELECT 1")
    with caller.conn.transaction(force_rollback=True):
        held = require(caller, assertions)
        with pytest.raises(psycopg.errors.LockNotAvailable):
            writer.execute(advance)
        writer.rollback()
    writer.execute(advance)  # nothing holds the row any more
    if changed:
        writer.commit()
        with pytest.raises(EligibilityRefusal) as caught:
            check.confirm(caller.conn, held, caller.now())
        assert caught.value.code == "policy_epoch_changed"
        return
    writer.rollback()
    check.confirm(caller.conn, held, caller.now())
    with pytest.raises(psycopg.errors.LockNotAvailable):
        writer.execute(advance)
    writer.rollback()


@pytest.mark.parametrize(
    ("column", "value", "code"),
    [
        ("policy_epoch", 4, "policy_epoch_changed"),
        ("barrier_installed", True, "control_unavailable"),
        ("control_available", False, "control_unavailable"),
    ],
)
def test_one_changed_control_row_refuses(
    eligibility_world: CommitWorld, assertions: AssertionWorld, column: str, value: Any, code: str
) -> None:
    require(eligibility_world, assertions)
    eligibility_world.x(
        f"UPDATE g2_contract.control_scope SET {column} = %s WHERE scope_id = 'B'", value
    )
    with pytest.raises(EligibilityRefusal) as caught:
        require(eligibility_world, assertions)
    assert caught.value.code == code


def test_outside_a_transaction_nothing_is_judged(
    eligibility_world: CommitWorld, assertions: AssertionWorld
) -> None:
    now = eligibility_world.now()
    eligibility_world.conn.rollback()
    chain = assertions.chain
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(
            eligibility_world.conn, chain.ref(ACTIVATION), chain.act(tenant_id=TENANT, now=now)
        )
    assert caught.value.code == "transaction_required" and chain.asked == []
