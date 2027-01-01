"""What names a generation, and what a repeat and a comparison of it say (ADR-318 §3)."""

from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import BUILT, ROW_QUERY, build, compare, generations
from engine.canonical_projections.generations import generation_id_of
from tests.support.canonical_projections import (
    AT,
    BUILDER,
    TENANT,
    body,
    edge_of,
    generation,
    read_row,
)

CUT = (("A", 1),)
ROWS = (read_row("a", body()), read_row("b", body("source_link")))
CONN: Any = SimpleNamespace(transaction=nullcontext)


@pytest.fixture
def stored(monkeypatch: pytest.MonkeyPatch) -> Any:
    """What the database has: change ``rows``, ``edges`` or ``held`` before asking."""
    kept = SimpleNamespace(rows=list(ROWS), edges=[edge_of(r) for r in ROWS], held=None,
                           projected=[], refuses=None, wrote=[])  # fmt: skip

    def project(conn: Any, at: Any, found: Any) -> str | None:
        name = at.identity.assertion_id
        if kept.refuses is None:
            kept.projected.append(name)
            kept.rows = [next(r for r in ROWS if r.accepted == one.accepted) for one in kept.rows]
        return None if kept.refuses is None else str(kept.refuses)

    def record(conn: Any, tenant: str, vector: Any, builder: Any, found: Any, *rest: Any) -> Any:
        kept.wrote.append({kind: content.digest for kind, content in found.items()})
        return generation(kept.wrote[-1], vector)

    for name, answer in {
        "lock_tenant": lambda *_: None, "require_vector": lambda *_: None,
        "require_schema_revision": lambda *_: None, "read_rows": lambda *_: tuple(kept.rows),
        "_edges": lambda *_: tuple(kept.edges), "project_again": project,
        "read_generation": lambda *_: kept.held, "_record": record,
    }.items():  # fmt: skip
        monkeypatch.setattr(generations, name, answer)
    return kept


def made(**options: Any) -> Any:
    return build(CONN, TENANT, CUT, BUILDER, capabilities=ROW_QUERY, now=AT, **options)


def test_the_name_is_of_the_work() -> None:
    name = generation_id_of(TENANT, CUT, BUILT)
    assert name == generation_id_of(TENANT, CUT, BUILT)
    others = {generation_id_of("t2", CUT, BUILT), generation_id_of(TENANT, (("A", 2),), BUILT),
              generation_id_of(TENANT, (*CUT, ("B", 1)), BUILT),
              generation_id_of(TENANT, CUT, BUILT[:2])}  # fmt: skip
    assert len(others) == 4 and name not in others


def test_another_projection_version_is_another_generation(monkeypatch: pytest.MonkeyPatch) -> None:
    name = generation_id_of(TENANT, CUT, BUILT)
    monkeypatch.setattr(generations, "VERSION", "assertion-index/3")
    assert generation_id_of(TENANT, CUT, BUILT) != name


def test_a_repeat_that_would_differ_is_refused(stored: Any) -> None:
    first = made()
    stored.held = first.generation
    assert made().resumed and len(stored.wrote) == 1
    stored.edges = stored.edges[:1]
    with pytest.raises(CommitRefusal) as caught:
        made()
    assert (caught.value.disposition, caught.value.code) == ("conflict", "generation_differs")
    assert "lineage_index" in str(caught.value) and len(stored.wrote) == 1


def test_only_rows_that_are_not_projected_are_written_again(stored: Any) -> None:
    sound = made()
    assert (sound.rewritten, stored.projected) == (0, [])
    stored.rows[1] = read_row("b", body("source_link"), linked=None)
    again = made()
    assert (again.rewritten, stored.projected) == (1, ["b"]) and again.coverage.projected
    assert stored.wrote[0] == stored.wrote[1]


@pytest.mark.parametrize("refuses", ["predicate_unregistered", "index_row_refused"])
def test_a_body_that_cannot_be_projected_stops_the_build(stored: Any, refuses: str) -> None:
    stored.rows[1] = read_row("b", body("source_link"), linked=None)
    stored.refuses = refuses
    with pytest.raises(CommitRefusal, match="projection_incomplete") as caught:
        made()
    assert refuses in str(caught.value) and not stored.wrote


def test_a_caller_that_may_not_go_on_stops_between_the_steps(stored: Any) -> None:
    stored.rows[1] = read_row("b", body("source_link"), linked=None)

    def beat() -> None:
        raise TimeoutError

    with pytest.raises(TimeoutError):
        made(beat=beat)
    assert not stored.projected and not stored.wrote


def test_a_comparison_names_what_differs_and_repairs_nothing(stored: Any) -> None:
    held = made().generation
    assert compare(CONN, TENANT, held).differing == ()
    stored.rows[1] = read_row("b", body("source_link"), linked=None)
    assert compare(CONN, TENANT, held).differing == ("key_index", "pg_serving")
    assert not stored.projected
    stored.rows[:] = ROWS
    stored.edges = []
    assert compare(CONN, TENANT, held).differing == ("lineage_index",)


def test_a_group_that_cannot_be_read_proves_no_component(
    stored: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    held, codes = made().generation, ["accepted_rows_differ", "projection_exceeds_bound"]

    def refuse(*_: Any) -> Any:
        raise CommitRefusal(codes.pop(0), "unavailable")

    monkeypatch.setattr(generations, "_edges", refuse)
    assert compare(CONN, TENANT, held).differing == BUILT
    with pytest.raises(CommitRefusal, match="projection_exceeds_bound"):  # no finding at all
        compare(CONN, TENANT, held)
