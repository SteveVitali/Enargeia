"""The answer F6 propagation asks for, through the port it has (ADR-294 §5)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.causal_lineage import F6_MANIFEST, TenantSemanticImpact
from engine.control import CONTROL_UNAVAILABLE
from engine.provenance import ProvenanceAuthority, SemanticImpactReport
from engine.use_policy import UNAVAILABLE_POLICY, RecordVersion
from tests.support.causal_lineage import LineageWorld, every_domain
from tests.support.reconciliation import proposal
from tests.support.semantic_eligibility import TENANT


def under(*manifests: str) -> dict[str, Any]:
    """The member of a body accepted under these F6 manifests."""
    binding = copy.deepcopy(proposal()["current_policy_binding"])
    refs = [{"id": m, "version": "1"} for m in manifests]
    binding["f1_evaluation"]["input_lineage_refs"] = refs
    return {"current_policy_binding": binding}


@pytest.fixture
def world(lineage: LineageWorld) -> LineageWorld:
    a = lineage.records.accept("a", **under("m1"))
    lineage.records.accept("b", a, **under("m2"))
    lineage.records.accept("c", **under("m3"))
    lineage.records.accept("theirs", tenant="t2", **under("m1"))
    return lineage


def port(world: LineageWorld, **options: Any) -> TenantSemanticImpact:
    return TenantSemanticImpact(world.graph(**options), world.connect, TENANT)


def test_the_assertions_below_the_manifests_are_named(world: LineageWorld) -> None:
    whole = port(world, domains=every_domain())
    found = whole.affected((RecordVersion("m1", "1"),))
    assert found == SemanticImpactReport(True, (RecordVersion("a", "1"), RecordVersion("b", "1")))
    world.records.attach("support", "a", "seen")  # rests on it too, and is no assertion
    assert whole.affected((RecordVersion("m1", "1"),)) == found
    assert whole.affected((RecordVersion("m1", "2"),)) == SemanticImpactReport(True, ())
    assert F6_MANIFEST == "F6.LineageManifest"


def test_an_impact_is_complete_for_f6_only_with_every_domain(world: LineageWorld) -> None:
    node = (RecordVersion("m3", "1"),)
    assert not port(world).affected(node).complete
    authority = ProvenanceAuthority(
        policy=UNAVAILABLE_POLICY, control=CONTROL_UNAVAILABLE, semantic_impact=port(world)
    )
    found = authority.impact([], "outbound", 1, 1, 1)
    assert "semantic_impact_incomplete" in found.omissions
    assert "semantic_impact_unavailable" not in found.omissions
    authority.semantic_impact = port(world, domains=every_domain())
    assert "semantic_impact_incomplete" not in authority.impact([], "outbound", 1, 1, 1).omissions


def test_a_store_that_cannot_be_read_completes_nothing(world: LineageWorld) -> None:
    world.records.fails.add("listed")
    authority = ProvenanceAuthority(
        policy=UNAVAILABLE_POLICY, control=CONTROL_UNAVAILABLE,
        semantic_impact=port(world, domains=every_domain()),
    )  # fmt: skip
    found = authority.impact([], "outbound", 1, 1, 1)
    assert found.semantic is None and "semantic_impact_incomplete" in found.omissions
