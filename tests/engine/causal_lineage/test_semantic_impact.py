"""The answer F6 propagation asks for, through the port it has (ADR-294 §5)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.causal_lineage import F6_MANIFEST, Edge, TenantSemanticImpact
from engine.control import CONTROL_UNAVAILABLE
from engine.provenance import ProvenanceAuthority, SemanticImpactReport
from engine.use_policy import UNAVAILABLE_POLICY, RecordVersion
from tests.support.causal_lineage import LineageWorld, assertion, every_domain
from tests.support.containment import seed_world
from tests.support.provenance import T0, Available, rv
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
    found = whole.affected((RecordVersion("m1", "1"),), TENANT)
    named = (RecordVersion("a", "1"), RecordVersion("b", "1"))
    assert found == SemanticImpactReport(True, named)
    assert whole.affected((RecordVersion("m1", "2"),), TENANT) == SemanticImpactReport(True, ())
    assert F6_MANIFEST == "F6.LineageManifest"


def test_what_the_report_has_no_name_for_makes_it_incomplete(world: LineageWorld) -> None:
    world.records.attach("support", "a", "seen")  # rests on m1 too, and is no assertion
    named = (RecordVersion("a", "1"), RecordVersion("b", "1"))
    found = port(world, domains=every_domain()).affected((RecordVersion("m1", "1"),), TENANT)
    assert found == SemanticImpactReport(False, named)
    export = Edge(("Export", "e", "1"), assertion("c"), "membership", "projection", "/rows")
    other = port(world, domains=every_domain(exports=[export]))
    found = other.affected((RecordVersion("m3", "1"),), TENANT)
    assert found == SemanticImpactReport(False, (RecordVersion("c", "1"),))


@pytest.mark.parametrize("asked", [None, "t2", ""])
def test_one_tenants_answer_is_not_another_ones(world: LineageWorld, asked: str | None) -> None:
    whole = port(world, domains=every_domain())
    world.records.asked.clear()
    assert whole.affected((RecordVersion("m1", "1"),), asked) == SemanticImpactReport(False, ())
    assert not world.records.asked


def test_f6_asks_for_the_tenant_of_the_reader_and_of_the_barrier() -> None:
    asked: list[str | None] = []

    class Owner:
        def affected(
            self, nodes: tuple[RecordVersion, ...], tenant_id: str | None
        ) -> SemanticImpactReport:
            asked.append(tenant_id)
            return SemanticImpactReport(True, ())

    authority = ProvenanceAuthority(
        policy=UNAVAILABLE_POLICY, control=Available(), semantic_impact=Owner()
    )
    seed_world(authority, TENANT, T0)  # it starts a run behind a barrier of the tenant
    assert set(asked) == {TENANT}
    asked.clear()
    authority.impact([rv("LM-A")], "outbound", 1, 10, 10)
    authority.impact_for(TENANT, [rv("LM-A")], "outbound", 1, 10, 10)
    assert asked == [None, TENANT]
    asked.clear()
    authority.advance("RUN-1", 1, T0)
    assert set(asked) == {TENANT}


def test_an_impact_is_complete_for_f6_only_with_every_domain(world: LineageWorld) -> None:
    node = (RecordVersion("m3", "1"),)
    assert not port(world).affected(node, TENANT).complete
    authority = ProvenanceAuthority(
        policy=UNAVAILABLE_POLICY, control=CONTROL_UNAVAILABLE, semantic_impact=port(world)
    )
    found = authority.impact_for(TENANT, [], "outbound", 1, 1, 1)
    assert "semantic_impact_incomplete" in found.omissions
    assert "semantic_impact_unavailable" not in found.omissions
    authority.semantic_impact = port(world, domains=every_domain())
    assert (
        "semantic_impact_incomplete"
        not in authority.impact_for(TENANT, [], "outbound", 1, 1, 1).omissions
    )


def test_a_store_that_cannot_be_read_completes_nothing(world: LineageWorld) -> None:
    world.records.fails.add("listed")
    authority = ProvenanceAuthority(
        policy=UNAVAILABLE_POLICY, control=CONTROL_UNAVAILABLE,
        semantic_impact=port(world, domains=every_domain()),
    )  # fmt: skip
    found = authority.impact_for(TENANT, [], "outbound", 1, 1, 1)
    assert found.semantic is None and "semantic_impact_incomplete" in found.omissions
