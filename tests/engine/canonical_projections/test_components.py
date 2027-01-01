"""The exact content of the four components (11.2, ADR-318)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_projections.components import contents
from engine.causal_lineage import edges_checksum
from tests.support.canonical_projections import body, edge_of, read_row
from tests.support.change_cases import identifier

ROWS = [read_row("a", body()), read_row("b", body("source_link")),
        read_row("c", body("identifier", identifier(issuer="city")))]  # fmt: skip
EDGES = [edge_of(row) for row in ROWS]


def digests(rows: Any = ROWS, edges: Any = EDGES) -> dict[str, str]:
    return {kind: content.digest for kind, content in contents(rows, edges).items()}


def changed(rows: Any = ROWS, edges: Any = EDGES) -> set[str]:
    now, was = digests(rows, edges), digests()
    return {kind for kind in was if now[kind] != was[kind]}


def test_the_same_rows_give_the_same_components_in_any_order() -> None:
    assert changed(ROWS[::-1], EDGES[::-1]) == set()
    assert {k: c.rows for k, c in contents(ROWS, EDGES).items()} == {
        "canonical_manifest": 3, "key_index": 5, "lineage_index": 3, "pg_serving": 3,
    }  # fmt: skip


def test_the_lineage_component_is_the_checksum_that_proves_a_reverse_index() -> None:
    assert digests()["lineage_index"] == edges_checksum(EDGES)


NARROWER = body("identifier", identifier(issuer="city", program="p"))
CLOSED = {"canonical_manifest"}
OTHERS = {"canonical_manifest", "key_index", "pg_serving"}


@pytest.mark.parametrize(
    ("rows", "edges", "kinds"),
    [
        (ROWS[:2], EDGES, OTHERS),
        ([*ROWS, read_row("d", body())], EDGES, OTHERS),
        ([replace(ROWS[0], known_to=2, cause="superseded"), *ROWS[1:]], EDGES, CLOSED),
        ([replace(ROWS[0], digest="0" * 64), *ROWS[1:]], EDGES, {"canonical_manifest"}),
        (ROWS, EDGES[:2], {"lineage_index"}),
        (ROWS, [edge_of(ROWS[0], "another"), *EDGES[1:]], {"lineage_index"}),
        # the row does not hold the value any more: its key and its serving row are gone
        ([ROWS[0], read_row("b", body("source_link"), linked=None), ROWS[2]], EDGES,
         {"key_index", "pg_serving"}),
        ([*ROWS[:2], read_row("c", NARROWER)], EDGES, OTHERS),
    ],
)  # fmt: skip
def test_each_component_changes_with_its_own_rows(rows: Any, edges: Any, kinds: set[str]) -> None:
    assert changed(rows, edges) == kinds


def test_a_subject_is_a_key_whatever_its_assertion_holds() -> None:
    old = read_row("a", body(), projection_version="assertion-index/1")
    assert contents([old], [])["key_index"].rows == 1
