"""What is asked of a release at every gate, and what each answer does (ADR-325 §§3-4)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.control import CONTROL_UNAVAILABLE
from engine.generation_releases import may_be_told
from engine.generation_releases.gates import (
    held_cuts,
    require_free,
    require_served,
    scope_epochs,
)
from tests.support.canonical_commits import EPOCH, TENANT, FixtureUse
from tests.support.generation_releases import HOME, example, release_gates, serve_binding
from tests.support.release_holds import NO_HOLDS, FixtureHolds

NOW = datetime(2026, 11, 12, 13, tzinfo=UTC)
EPOCHS = {"A": EPOCH, "B": EPOCH, HOME: EPOCH}
SERVE = "correction-fixture-use-serve"


class Rows:
    """Answers the questions of ``gates``. ``scopes``: epoch, availability and barrier of each;
    ``accepted``: assertion, version, scope and commit."""

    def __init__(self, **scopes: Any) -> None:
        self.scopes: dict[str, Any] = {s: (EPOCH, True, False) for s in EPOCHS} | scopes
        self.accepted = [("one", "1", "A", 2), ("two", "1", "B", 2)]
        self.locked: list[str] = []

    def execute(self, query: bytes, params: Any = ()) -> Any:
        rows: list[Any] = [(NOW,)]
        if b"control_scope" in query:
            if b" FOR " in query:
                self.locked.append(f"{params[0]}:{query.split(b' FOR ')[-1].decode()}")
            found = self.scopes.get(params[0])
            rows = [] if found is None else [found]
        elif b"assertion_version" in query:
            rows = self.accepted[: params["most"]]
        return SimpleNamespace(fetchone=lambda: next(iter(rows), None), fetchall=lambda: rows)


def code(act: Any) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code, caught.value.disposition


def raising(error: BaseException) -> Any:
    def ask(*_: Any) -> Any:
        raise error

    return ask


def test_the_scopes_are_locked_in_one_order_and_only_the_own_one_to_write() -> None:
    rows: Any = Rows()
    found = scope_epochs(rows, release_gates(), TENANT, ["publication", "B", "A", "B"], NOW,
                         owned=HOME)  # fmt: skip
    assert found == EPOCHS and rows.locked == ["A:SHARE", "B:SHARE", "publication:UPDATE"]


def test_a_reader_locks_nothing_for_its_snapshot_is_read_only() -> None:
    rows: Any = Rows()
    assert scope_epochs(rows, release_gates(), TENANT, EPOCHS, NOW) == EPOCHS
    assert rows.locked == []


def test_every_scope_needs_current_control_and_no_barrier() -> None:
    def asked(rows: Any, witness: Any = None) -> Any:
        return lambda: scope_epochs(rows, release_gates(witness=witness), TENANT, EPOCHS, NOW)

    assert code(asked(Rows(B=None))) == ("control_unavailable", "unavailable")
    assert code(asked(Rows(B=(EPOCH, False, False)))) == ("control_unavailable", "unavailable")
    assert code(asked(Rows(B=(EPOCH, True, True)))) == ("scope_barrier", "forbidden")
    for witness in (lambda *_: CONTROL_UNAVAILABLE, raising(KeyError("x"))):
        assert code(asked(Rows(), witness)) == ("control_unavailable", "unavailable")
    with pytest.raises(psycopg.OperationalError):  # the transaction is over, and says so
        asked(Rows(), raising(psycopg.OperationalError("x")))()


def test_every_use_is_judged_in_every_scope_at_its_epoch() -> None:
    use = FixtureUse()
    require_served(release_gates(use), TENANT, [serve_binding()], EPOCHS, NOW)
    assert use.judged == [(SERVE, "A"), (SERVE, "B"), (SERVE, HOME)]

    def asked(bindings: Any, epochs: Any = None, **gate: Any) -> Any:
        gates = release_gates(FixtureUse(**gate))
        return lambda: require_served(gates, TENANT, bindings, epochs or EPOCHS, NOW)

    one = [serve_binding()]
    assert code(asked(one, denied_in={(SERVE, "B")})) == ("use_denied", "forbidden")
    assert code(asked(one, unknown={SERVE})) == ("current_use_unknown", "unavailable")
    assert code(asked(one, raising={SERVE: KeyError("x")})) == (
        "current_use_unknown", "unavailable",
    )  # fmt: skip
    assert code(asked([])) == ("current_use_unavailable", "unavailable")
    assert code(asked([serve_binding(EPOCH + 1)])) == ("policy_epoch_changed", "stale")
    assert code(asked(one, {**EPOCHS, "B": EPOCH + 1})) == ("policy_epoch_changed", "stale")
    derive = [serve_binding() | {"gate_act": "derive"}]
    assert code(asked(derive)) == ("use_act_mismatch", "forbidden")


@pytest.mark.parametrize("said", [1, "yes", object()])
def test_an_answer_that_is_no_truth_value_says_nothing(said: Any) -> None:
    gates = release_gates(SimpleNamespace(judge=lambda *_: said))
    asked = code(lambda: require_served(gates, TENANT, [serve_binding()], EPOCHS, NOW))
    assert asked == ("current_use_unknown", "unavailable")
    rows: Any = Rows()
    held = release_gates(holds=FixtureHolds(lambda node: said))
    assert code(lambda: held_cuts(rows, held, TENANT)) == ("repairs_unknown", "unavailable")


def test_a_gate_cannot_change_what_it_is_shown() -> None:
    def harm(binding: Any, *_: Any) -> bool:
        binding["f1_evaluation"]["request_scope"].clear()
        return True

    bindings = [serve_binding()]
    require_served(release_gates(SimpleNamespace(judge=harm)), TENANT, bindings, EPOCHS, NOW)
    assert bindings == [serve_binding()]


def test_a_repair_withholds_a_release_that_has_what_it_holds() -> None:
    rows: Any = Rows()
    held = held_cuts(rows, release_gates(holds=FixtureHolds(lambda n: n[1] == "two")), TENANT)
    assert held == (("B", 2),)
    assert code(lambda: require_free(held, (("A", 2), ("B", 2)))) == (
        "release_content_held", "forbidden",
    )  # fmt: skip
    require_free(held, (("A", 2), ("B", 1)))  # what is held was accepted later
    require_free(held, (("A", 9),))
    for silent in (None, SimpleNamespace(held=lambda *_: None),
                   SimpleNamespace(held=raising(KeyError("x")))):  # fmt: skip
        gates = release_gates(holds=silent)
        assert code(lambda g=gates: held_cuts(rows, g, TENANT))[0] == "repairs_unknown"
    assert code(lambda: held_cuts(rows, release_gates(), TENANT, 1))[0] == (
        "release_exceeds_bound"
    )  # fmt: skip


def test_what_may_not_be_told_is_left_out_and_what_nobody_knows_is_unavailable() -> None:
    def told(rows: Any = None, use: Any = None, holds: Any = NO_HOLDS) -> Any:
        found: Any = rows or Rows()
        return may_be_told(found, release_gates(use, holds), TENANT, HOME, [example()])

    assert told() == (True,)
    assert told(Rows(B=(EPOCH, True, True))) == (False,)
    assert told(Rows(B=(EPOCH + 1, True, False))) == (False,)
    assert told(use=FixtureUse(denied={SERVE})) == (False,)
    assert told(holds=FixtureHolds(lambda node: True)) == (False,)
    for unknown in (
        lambda: told(Rows(B=(EPOCH, False, False))),
        lambda: told(use=FixtureUse(unknown={SERVE})),
        lambda: told(holds=None),
    ):
        assert code(unknown)[1] == "unavailable"
    nobody: Any = None
    assert may_be_told(nobody, release_gates(holds=None), TENANT, HOME, []) == ()
