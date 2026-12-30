"""AC1/AC2: the scopes' current control is read under lock first, in one order, and an ``Eligible``
is only good for what it was judged on: ``confirm`` judges everything again."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.semantic_eligibility import EligibilityRefusal
from tests.support.semantic_eligibility import (
    ACTIVATION,
    NOW,
    POLICY,
    PROMOTION,
    FakeConnection,
    JourneyChain,
    Witness,
    journey_chain,
)


def code(act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(EligibilityRefusal) as caught:
        act()
    return caught.value.kind, caught.value.code


def test_every_scope_is_locked_in_ascending_order_before_any_owner_is_asked(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    asked: list[tuple[str, int]] = []
    chain.before = lambda name: asked.append((name, len(connection.locked)))
    act = chain.act(scope_ids=("B", "A", "B"))
    chain.check().require_current(connection, chain.ref(ACTIVATION), act)
    assert connection.locked == ["A", "B"]
    assert all(s.endswith("FOR UPDATE") for s in connection.statements)  # as the kernel's
    assert min(locked for _, locked in asked) == 2  # the generation's owner too


@pytest.mark.parametrize(
    "row", [None, (3, False, False), (3, None, False), (3, True, True), (3, True, None)]
)
def test_an_unavailable_or_barriered_scope_refuses(
    chain: JourneyChain, connection: FakeConnection, row: tuple[Any, ...] | None
) -> None:
    connection.rows = {"A": (3, True, False)} | ({} if row is None else {"B": row})
    found = code(lambda: chain.check().require_current(
        connection, chain.ref(ACTIVATION), chain.act()))  # fmt: skip
    assert found == ("unavailable", "control_unavailable")
    assert "binding" not in chain.asked


def test_a_control_row_that_cannot_be_read_is_unavailable(
    chain: JourneyChain, connection: FakeConnection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(query: bytes, params: Any) -> Any:
        raise psycopg.errors.LockNotAvailable

    monkeypatch.setattr(connection, "execute", locked)
    found = code(lambda: chain.check().require_current(
        connection, chain.ref(ACTIVATION), chain.act()))  # fmt: skip
    assert found == ("unavailable", "control_unavailable")


def test_a_witness_must_answer_for_this_connection_and_scope(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    def unreachable(conn: Any, scope: str) -> Any:
        raise TimeoutError

    for witness in (
        lambda conn, scope: Witness(object(), scope),
        lambda conn, scope: Witness(conn, "another"),
        lambda conn, scope: Witness(conn, scope, answer=1),
        unreachable,
    ):
        found = code(lambda w=witness: chain.check(w).require_current(
            connection, chain.ref(ACTIVATION), chain.act()))  # fmt: skip
        assert found == ("unavailable", "control_unavailable")


@pytest.mark.parametrize("status", [s for s in psycopg.pq.TransactionStatus if s.name != "INTRANS"])
def test_the_check_runs_only_inside_an_open_transaction(
    chain: JourneyChain, connection: FakeConnection, status: Any
) -> None:
    connection.info = SimpleNamespace(transaction_status=status)
    act = lambda: chain.check().require_current(  # noqa: E731
        connection, chain.ref(ACTIVATION), chain.act()
    )
    assert code(act) == ("invalid", "transaction_required")
    connection.info = SimpleNamespace(transaction_status=psycopg.pq.TransactionStatus.INTRANS)
    connection.closed = True
    assert code(act) == ("invalid", "transaction_required")


def test_confirming_an_unchanged_chain_judges_it_all_again(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    check = chain.check()
    held = check.require_current(connection, chain.ref(ACTIVATION), chain.act())
    first = list(chain.asked)
    again = check.confirm(connection, held, NOW + timedelta(seconds=1))
    assert chain.asked == first * 2 and again.basis == held.basis


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda c: c.answers.update(may_promote=False), "authority_denied"),
        (lambda c: setattr(c, "head", None), "activation_head_changed"),
        (lambda c: c.change(PROMOTION, lambda b: b.update(decision="deny")), "record_not_exact"),
        # still eligible, but not what was judged
        (lambda c: setattr(c, "run_environment", "synthetic"), "eligibility_changed"),
    ],
)
def test_a_change_between_the_check_and_the_effect_refuses(
    chain: JourneyChain, connection: FakeConnection, change: Any, expected: str
) -> None:
    check = chain.check()
    held = check.require_current(connection, chain.ref(ACTIVATION), chain.act())
    change(chain)
    assert code(lambda: check.confirm(connection, held, NOW))[1] == expected


def test_a_candidate_is_confirmed_as_a_candidate(connection: FakeConnection) -> None:
    chain = journey_chain(active=False)
    check = chain.check()
    held = check.require_activatable(connection, chain.held(ACTIVATION), chain.act())
    check.confirm(connection, held, NOW)
    chain.head = chain.ref(ACTIVATION)  # another writer activated it meanwhile
    assert code(lambda: check.confirm(connection, held, NOW))[1] == "activation_head_changed"


def test_confirmation_never_runs_before_the_judgement_or_past_expiry(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    check = chain.check()
    held = check.require_current(connection, chain.ref(ACTIVATION), chain.act())
    early = code(lambda: check.confirm(connection, held, NOW - timedelta(microseconds=1)))
    assert early == ("unavailable", "clock_behind_records")
    late = code(lambda: check.confirm(connection, held, NOW + timedelta(days=1)))
    assert late[1] == "activation_expired"
    naive = code(lambda: check.confirm(connection, held, NOW.replace(tzinfo=None)))
    assert naive == ("invalid", "instant_invalid")


def test_what_was_judged_cannot_be_edited(chain: JourneyChain, connection: FakeConnection) -> None:
    held = chain.check().require_current(connection, chain.ref(ACTIVATION), chain.act())
    for view in (held.binding, held.program, held.binding_ref, held.joins[0]):
        with pytest.raises(TypeError):
            view["state"] = "active"  # type: ignore[index]
    chain.reseal(POLICY, lambda b: b.update(method="human_authored"))  # a new policy, new chain
    assert code(lambda: chain.check().confirm(connection, held, NOW))[1] != ""
