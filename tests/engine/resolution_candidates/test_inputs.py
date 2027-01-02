"""What is read of an accepted assertion and its index row, and that the change of the database
fixture goes through the kernel's own checks. The rows are those that the real writer leaves on a
scripted registry; that PostgreSQL gives such rows is ``test_runs_pg.py``."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.resolution_candidates import inputs
from engine.resolution_candidates.inputs import Bounds, eligible, features, uses_of
from engine.resolution_candidates.passes import Feature
from engine.semantic_acceptance import AssertionIdentity
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from tests.support.accepted_group import written_row
from tests.support.first_change import FirstChange, Later, Reached, go_through
from tests.support.resolution_candidate_rows import (
    KEYLESS,
    LICENCE_TYPE,
    LICENCES,
    LINK_PREDICATE,
    POPULATION,
    SAID,
    UNAVAILABLE,
    UNSEEN,
    bodies,
    entity_change,
    validators,
)
from tests.support.resolution_candidates import PERMIT_TYPE
from tests.support.scripted_registry import ScriptedRegistry

NOW = datetime(2026, 12, 31, 9, tzinfo=UTC)
SIDES = {name: side for side, entities in SAID.items() for name in entities}
BODIES = bodies()
VECTOR = (("A", 3), ("B", 2))


def row_of(identity: AssertionIdentity) -> dict[str, Any]:
    """The row that ``features`` reads of one assertion of the fixture."""
    body, registry = BODIES[identity], ScriptedRegistry()
    side = SIDES[body["subject"]["id"]]
    registry.entities[body["subject"]["id"]] = (*side.type, side.identity_scope)
    registry.predicates[LINK_PREDICATE["id"]] = registry.predicates["predicate.source_link"]
    connection: Any = registry
    write_assertion(connection, identity, body, ("A", 3), Provenance("a" * 64, "keep", "line"))
    return written_row(registry.inserted, body) | {
        "entity_id": body["subject"]["id"], "type_id": side.type[0],
        "type_version": side.type[1], "identity_scope": side.identity_scope,
    }  # fmt: skip


def read(name: str, **changes: Any) -> Feature:
    return inputs._feature(row_of(AssertionIdentity(name, "1")) | changes)


def refused(act: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code


def test_the_change_of_the_fixture_reaches_the_write(monkeypatch: pytest.MonkeyPatch) -> None:
    world = Later()
    change = entity_change(world, BODIES)
    conn = FirstChange(world.staged, {})
    with pytest.raises(Reached):
        go_through(monkeypatch, conn, change, validators(BODIES), NOW)


def test_what_the_index_holds_can_be_a_key() -> None:
    found = read("e1-number")
    assert (found.entity_id, found.type, found.identity_scope) == ("e1", PERMIT_TYPE, "fixture")
    assert found.identifier == {"issuer": "city", "namespace": "permits", "program": None,
                                "epoch": None, "literal": "0007"}  # fmt: skip
    assert (found.target, found.unseen) == (None, False)
    linked = read("e1-link")
    assert (linked.identifier, linked.unseen) == (None, False)
    assert linked.target == read("e2-link").target is not None
    assert read("l1-number").type == LICENCE_TYPE


@pytest.mark.parametrize(
    ("name", "unseen"),
    [
        ("k2-number", False),  # it denies the number: there is none that it has
        ("u2-number", True),  # a number without an issuer, which the index says it does not hold
        ("q1-number", True),  # the source says that its value is unavailable
    ],
)
def test_what_makes_no_key_says_whether_there_may_be_one(name: str, unseen: bool) -> None:
    found = read(name)
    assert (found.identifier, found.target, found.unseen) == (None, None, unseen)


@pytest.mark.parametrize(
    "changes",
    [
        {"projection_version": None},  # there is no row
        {"identifier_literal": "0008"},  # a row of another value
        {"linked": False},
    ],
)
def test_a_row_that_is_missing_or_another_is_damage_and_no_absence(changes: Any) -> None:
    assert refused(lambda: read("e1-number", **changes)) == "accepted_index_differs"


def test_a_body_that_is_not_what_was_accepted_is_refused() -> None:
    assert refused(lambda: read("e1-number", semantic_digest="0" * 64)) == (
        "accepted_digest_differs"
    )


class Answers:
    """A connection that answers each statement with the next rows."""

    def __init__(self, *rows: Any) -> None:
        self.rows, self.asked = list(rows), list[Any]()

    def execute(self, query: bytes, params: Any) -> Any:
        self.asked.append(params)
        rows = self.rows.pop(0)
        return SimpleNamespace(fetchall=lambda: rows)


def under(*names: str, octets: int = 10) -> tuple[Any, ...]:
    return "A", {"use": 1}, list(names), ["1"] * len(names), octets


def test_the_two_sides_of_a_population_share_its_bounds() -> None:
    sides = [POPULATION, LICENCES]

    def asked(bounds: Bounds) -> Any:
        conn: Any = Answers([under("a", "b")], [under("c")])
        return eligible(conn, "t1", sides, VECTOR, bounds)

    found = asked(Bounds(assertions=3, octets=20))
    assert [one.names for one in found] == [(("a", "1"), ("b", "1")), (("c", "1"),)]
    for less in (Bounds(assertions=2, octets=20), Bounds(assertions=3, octets=19)):
        assert refused(lambda b=less: asked(b)) == "population_exceeds_bound"


def test_a_name_that_is_not_there_any_more_is_a_missing_row() -> None:
    lacking: Any = Answers([under("a")])
    assert refused(lambda: uses_of(lacking, "t1", [("a", "1"), ("b", "1")])) == (
        "accepted_rows_differ"
    )
    nothing: Any = Answers([])
    assert refused(lambda: features(nothing, "t1", [("a", "1")])) == "accepted_rows_differ"


def test_a_long_read_says_before_each_part_that_it_is_still_there(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = [("e1-number", "1"), ("e2-number", "1"), ("e3-number", "1")]
    rows = [row_of(AssertionIdentity(*name)) for name in names]
    rows = [tuple(row.get(c) for c in inputs._COLUMNS) for row in rows]
    monkeypatch.setattr(inputs, "CHUNK", 2)
    beats, conn = list[int](), Answers(rows[:2], rows[2:])
    connection: Any = conn
    found = features(connection, "t1", names, lambda: beats.append(len(conn.asked)))
    assert [one.entity_id for one in found] == ["e1", "e2", "e3"]
    assert beats == [0, 1] and [asked["ids"] for asked in conn.asked] == [
        ["e1-number", "e2-number"], ["e3-number"]
    ]  # fmt: skip


def test_each_side_of_the_fixture_has_the_entities_its_tests_name() -> None:
    assert {side: len(SAID[side]) for side in SAID} == {
        POPULATION: 5, LICENCES: 2, KEYLESS: 2, UNSEEN: 2, UNAVAILABLE: 2
    }  # fmt: skip
    assert len(BODIES) == sum(len(said) for of in SAID.values() for said in of.values())
    assert len({body["effect_id"] for body in BODIES.values()}) == len(BODIES)
