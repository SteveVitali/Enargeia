"""The state of an index, from what is recorded (ADR-318 §4, ADR-321 §§7-8)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    BUILT,
    INDEXES,
    OPERATIONS_MAX,
    STATES,
    UNBUILT,
    GenerationCoverage,
    Standing,
    coverage_at,
    index_state,
    inspection,
)
from tests.support.canonical_projections import TENANT, generation, inspection_schema, operation

NOW = (("A", 1),)
DIGESTS = {kind: str(n) * 64 for n, kind in enumerate(BUILT)}
HELD = generation(DIGESTS)


def test_the_states_are_those_of_the_contract() -> None:
    assert set(STATES) == set(inspection_schema()["state"]["enum"])


@pytest.mark.parametrize("index", sorted(k for k, c in INDEXES.items() if c in UNBUILT))
def test_an_index_that_nobody_can_build_is_disabled_whatever_was_done(index: str) -> None:
    found = index_state(index, Standing(NOW, HELD, (operation(),)))
    assert (found.state, found.generation, found.rebuild) == ("disabled", None, None)
    assert found.reason == UNBUILT[INDEXES[index]].reason


BEHIND = "behind_the_last_commit"


@pytest.mark.parametrize(
    ("held", "done", "state", "reason"),
    [
        (HELD, (), "valid", None),
        (HELD, (operation(),), "valid", None),
        (None, (), "stale", "never_built"),
        (generation(DIGESTS, [("A", 0)]), (), "stale", BEHIND),
        (generation(DIGESTS, [("A", 1), ("B", 1)]), (), "stale", BEHIND),
        (generation(DIGESTS, version="assertion-index/1"), (), "stale", BEHIND),
        (generation({"canonical_manifest": "0" * 64}), (), "stale", BEHIND),
        (HELD, (operation(state="planned", job="ready"),), "staging", None),
        (None, (operation(state="planned", job="retry_wait"),), "staging", None),
        (HELD, (operation(state="planned", job="reconciliation_hold"),), "staging", None),
        (HELD, (operation(state="failed", code="x"),), "failed", "x"),
        (None, (operation(state="failed", code="x"),), "failed", "x"),
        (HELD, (operation(), operation(state="failed", code="x", after=0)), "valid", None),
        # a failure that a later generation answered
        (HELD, (operation(state="failed", code="x", after=-1),), "valid", None),
        # nobody will run it any more, and nothing was recorded
        (HELD, (operation(state="planned", job="dead_letter"),), "failed", "job_dead_letter"),
        (HELD, (operation(state="planned", job="cancelled"),), "valid", None),
        (HELD, (operation(state="planned", job="cancelled"),
                operation(state="failed", code="x")), "failed", "x"),
    ],
)  # fmt: skip
def test_a_built_index_says_what_its_records_say(
    held: Any, done: Any, state: str, reason: str | None
) -> None:
    found = index_state("key", Standing(NOW, held, done, any(one.open for one in done)))
    assert (found.state, found.reason) == (state, reason)


def test_an_open_operation_counts_wherever_it_stands() -> None:
    """A clock that went back put one that ended before it (ADR-321 §7)."""
    done = (operation(name="second"), operation(state="planned", job="ready", name="first"))
    assert index_state("key", Standing(NOW, HELD, done, True)).state == "staging"
    assert index_state("key", Standing(NOW, HELD, done[:1], True)).state == "staging"


@pytest.mark.parametrize(
    ("last", "first"),
    [(0, None), (1, 1), (199, 1), (200, 1), (201, 101), (202, 101), (300, 101), (301, 201)],
)
def test_a_history_moves_on_only_once_in_a_hundred_operations(last: int, first: int | None) -> None:
    """Exactly 200 are all of them, and another one leaves an open cursor its first entry."""
    places = range(last, max(0, last - OPERATIONS_MAX), -1)
    at = Standing(NOW, HELD, tuple(operation(place=place) for place in places))
    shown = [one.position for one in at.history]
    assert shown == ([] if first is None else list(range(last, first - 1, -1)))


def test_the_last_rebuild_is_named_and_no_validation() -> None:
    done = (operation("validate", name="v"), operation(name="second"), operation(name="first"))
    found = index_state("lineage", Standing(NOW, HELD, done))
    assert found.rebuild is not None and found.rebuild.operation_id == "second"
    assert found.component is not None and found.component["kind"] == "lineage_index"


def test_the_lineage_component_is_the_coverage_of_the_reverse_index(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-RES04A-1: nothing is covered where no generation or none with the component is."""
    kept: list[Any] = [HELD]
    monkeypatch.setattr(inspection, "latest_vector", lambda conn, tenant: NOW)
    monkeypatch.setattr(
        inspection, "current_generation",
        lambda conn, tenant, vector: kept[0] if vector == NOW else None,
    )  # fmt: skip
    conn: Any = SimpleNamespace()
    found = GenerationCoverage().current(conn, TENANT)
    assert found is not None and found.checksum == DIGESTS["lineage_index"]
    assert (found.parent_scopes, found.knowledge, found.complete) == (
        frozenset({"A"}),
        {"A": 1},
        True,
    )
    kept[0] = generation({"key_index": "0" * 64})
    assert GenerationCoverage().current(conn, TENANT) is None
    kept[0] = None
    assert GenerationCoverage().current(conn, TENANT) is None


def test_the_coverage_at_a_recorded_cut_asks_for_no_later_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It is unknown where the rows cannot be read, and says why."""
    asked: list[Any] = []
    monkeypatch.setattr(inspection, "require_vector", lambda *given: asked.append(given))
    monkeypatch.setattr(inspection, "read_rows", lambda *_: ())
    conn: Any = SimpleNamespace(execute=lambda *_: pytest.fail("no scope of the tenant is asked"))
    assert coverage_at(conn, TENANT, NOW).unknown is None
    assert [given[1] for given in asked] == [NOW]

    def refuse(*_: Any) -> Any:
        raise CommitRefusal("accepted_rows_moved", "unavailable")

    monkeypatch.setattr(inspection, "read_rows", refuse)
    assert coverage_at(conn, TENANT, NOW).unknown == "accepted_rows_moved"
