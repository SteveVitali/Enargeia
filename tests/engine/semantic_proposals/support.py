"""Builders shared by the semantic proposal tests (fixtures stay in ``conftest.py``)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from engine.semantic_proposals import ProposalRefusal
from tests.support.semantic_proposals import ProposalsWorld, doc

Doc = dict[str, Any]


def refused(act: Callable[[], Any]) -> ProposalRefusal:
    with pytest.raises(ProposalRefusal) as caught:
        act()
    return caught.value


def emission(world: ProposalsWorld, identifier: str, action: Doc) -> Doc:
    """Record a fixture emission rule ``identifier`` with ``action``; its artifact ref."""
    artifact = {"id": identifier, "version": "1", "kind": "EmissionRule", "schema_version": "1",
                "digest": "e" * 64}  # fmt: skip
    return world.emissions.add({"artifact": artifact, "action": action})


def native_status(world: ProposalsWorld) -> Doc:
    """The journey's ``emit-native-status`` action (rewritten refs), a deep copy."""
    ref = world.mapping_body()["edges"][0]["emission_rule_ref"]
    found = world.emissions.rule("synthetic", "tenant-a", ref)
    assert found is not None
    return doc(found["action"])


def abstaining(world: ProposalsWorld) -> Doc:
    return emission(world, "abstain-unsupported", {"op": "abstain", "reason": "no support"})


def target_emission(world: ProposalsWorld, *, native: bool = True) -> Doc:
    """An emission of the journey edge's own target predicate."""
    action = native_status(world)
    action["predicate_ref"] = copy.deepcopy(
        world.mapping_body()["edges"][0]["target_predicate_ref"]
    )
    if not native:
        action["value_expression"] = copy.deepcopy(action["value_expression"]["input"])
    return emission(world, f"emit-target-{'native' if native else 'plain'}", action)


def edge(world: ProposalsWorld, **changes: Any) -> Doc:
    """The journey mapping with its one edge changed."""
    body = world.mapping_body()
    body["edges"][0].update(copy.deepcopy(changes))
    return body
