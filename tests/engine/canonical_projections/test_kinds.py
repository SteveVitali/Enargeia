"""What each index is part of, what a query capability needs, and what nobody can build."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    BUILT,
    CAPABILITIES,
    COMPONENTS,
    INDEXES,
    ROW_QUERY,
    UNBUILT,
    require_buildable,
    require_index,
)
from engine.schemas import D201, schema_registry
from tests.support.canonical_commits import d201_example
from tests.support.canonical_projections import inspection_schema


def test_every_kind_of_the_contracts_is_built_or_stated_as_unbuilt() -> None:
    component: Any = schema_registry().lookup_uri(D201.uri, "/$defs/Component").body()
    assert set(component["properties"]["kind"]["enum"]) == set(COMPONENTS)
    assert set(BUILT) | set(UNBUILT) == COMPONENTS and not set(BUILT) & set(UNBUILT)
    assert set(INDEXES) == set(inspection_schema()["kind"]["enum"])
    assert all(why.reason and why.owner for why in UNBUILT.values())


def test_the_required_components_are_those_of_the_accepted_example() -> None:
    """``schema_examples/13``: four components of one relational generation, all required."""
    example = d201_example(13)["instance"]["components"]
    assert all(c["required"] for c in example)
    assert require_buildable(ROW_QUERY) == tuple(sorted(c["kind"] for c in example)) == BUILT


def test_several_capabilities_need_all_of_their_components() -> None:
    assert require_buildable(["lineage-read/1"]) == ("canonical_manifest", "lineage_index")
    assert require_buildable(["lineage-read/1", *ROW_QUERY]) == BUILT
    assert all(needed <= COMPONENTS for needed in CAPABILITIES.values())


@pytest.mark.parametrize(
    ("asked", "code"),
    [([], "capability_unregistered"), (["another/1"], "capability_unregistered"),
     ([*ROW_QUERY, "another/1"], "capability_unregistered"),
     (["text-search/1"], "component_unbuilt"), (["spatial-query/1"], "component_unbuilt"),
     (["semantic-assistance/1"], "component_unbuilt"), (["growth-scan/1"], "component_unbuilt"),
     ([*ROW_QUERY, "analytical-scan/1"], "component_unbuilt")],
)  # fmt: skip
def test_nothing_is_built_for_a_capability_it_cannot_serve(asked: list[str], code: str) -> None:
    with pytest.raises(CommitRefusal) as caught:
        require_buildable(asked)
    assert caught.value.code == code


@pytest.mark.parametrize("index", sorted(INDEXES))
def test_only_an_index_that_can_be_built_is_operated_on(index: str) -> None:
    if INDEXES[index] in BUILT:
        return require_index(index)
    with pytest.raises(CommitRefusal) as caught:
        require_index(index)
    assert caught.value.code == "index_disabled"
    assert UNBUILT[INDEXES[index]].owner in str(caught.value)


def test_an_index_that_nobody_knows_is_absent() -> None:
    with pytest.raises(CommitRefusal) as caught:
        require_index("equality")
    assert (caught.value.disposition, caught.value.code) == ("absent", "index_absent")
