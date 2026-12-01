"""The operational capability read reports what this runtime actually serves, under current rights.

``GET /v1/engine/capabilities`` (arch_c01_4) lists each adopted capability the caller's grant may
use with every permitted operation ``available`` only when its owner is installed now, and the
capability's feature state from that installation, never from the design catalog alone. The
storage component reads (arch_c01_1/2/3/5) serve only a connected source's schema-valid D201
components and closed G5 observations, else a typed 503. ARCH-C01; ADR-123.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.workbench.inventory import INVENTORY_PURPOSE
from tests.support.ontology import FixtureComponents, component

CAPABILITIES = "/v1/engine/capabilities"


def _body(response):
    return json.loads(response.content)


def _capabilities(world, **query):
    suffix = "?" + "&".join(f"{k}={v}" for k, v in query.items()) if query else ""
    return world.json(CAPABILITIES + suffix)


def test_installed_owners_and_grants_decide_each_capability(ontology_world):
    page = _capabilities(ontology_world)
    rows = {row["capability_id"]: row for row in page["items"]}
    assert {"ONT-REG", "ARCH-C01"} <= set(rows)
    ont = rows["ONT-REG"]
    assert ont["feature_state"] == "supported"
    assert {o["operation_id"]: o["state"] for o in ont["operations"]} == {
        f"ont_reg_{i}": "available" for i in range(1, 10)
    }
    assert ont["ui_route"] == "/workbench/meaning"
    assert ont["producer_contract_ref"]["digest"] == ont["schema_digest"]
    inventory = rows["ARCH-C01"]
    states = {o["operation_id"]: o["state"] for o in inventory["operations"]}
    assert states["arch_c01_4"] == "available"
    assert states["arch_c01_1"] == "unsupported"  # no component source connected
    assert inventory["feature_state"] == "disabled"
    assert page["policy_epoch"] == "5"


def test_a_capability_the_grant_cannot_use_is_not_listed(ontology_world):
    world = ontology_world
    world.provider.denied[world.principal("author")] = frozenset(
        {
            "engine.meaning.read",
            "engine.meaning.create",
            "engine.meaning.revisions",
            "engine.meaning.review",
            "engine.meaning.activate",
            "engine.meaning.suspend",
            "engine.meaning.retire",
        }
    )
    assert "ONT-REG" not in {r["capability_id"] for r in _capabilities(world)["items"]}


def test_without_its_owner_a_capability_is_future_unimplemented(ontology_world):
    world = ontology_world
    world.mount.ontology = None
    from engine.workbench.capability_catalog import catalog
    from engine.workbench.commands import CommandRegistry

    world.mount.command_registry = CommandRegistry(catalog())
    rows = {r["capability_id"]: r for r in _capabilities(world)["items"]}
    assert rows["ONT-REG"]["feature_state"] == "future_unimplemented"
    assert {o["state"] for o in rows["ONT-REG"]["operations"]} == {"unsupported"}
    assert {o["reason_code"] for o in rows["ONT-REG"]["operations"]} == {"handler_unavailable"}


def test_capability_pages_are_bounded_and_filtered(ontology_world):
    world = ontology_world
    first = _capabilities(world, limit=1)
    assert len(first["items"]) == 1 and first["next_cursor"] == first["items"][0]["capability_id"]
    second = _capabilities(world, limit=1, cursor=first["next_cursor"])
    assert second["items"][0]["capability_id"] != first["items"][0]["capability_id"]
    only = _capabilities(world, filter_ref="ONT-REG")
    assert [r["capability_id"] for r in only["items"]] == ["ONT-REG"]
    bad = world.get(CAPABILITIES + "?limit=201")
    assert (bad.status_code, _body(bad)["code"]) == (400, "invalid_request")
    assert world.get(CAPABILITIES + "?cursor=NOPE").status_code == 400


def test_the_component_reads_need_a_connected_source(ontology_world):
    response = ontology_world.get("/v1/engine/components")
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


@pytest.fixture
def components(ontology_world):
    from tests.engine.workbench.support import T0

    source = FixtureComponents(
        T0, {"serving": component("serving"), "lineage": component("lineage", "lineage_index")}
    )
    ontology_world.mount.components = source
    return source


def test_components_state_history_and_health_are_served_from_the_source(ontology_world, components):
    world = ontology_world
    listed = world.json("/v1/engine/components")
    assert [c["component_id"] for c in listed["items"]] == ["lineage", "serving"]
    one = world.json("/v1/engine/components/serving")
    assert one["document"] == component("serving")
    assert one["state"]["lifecycle"] == "serving"
    assert {link["operation_id"] for link in one["state"]["links"]} == {"arch_c01_3", "arch_c01_5"}
    history = world.json("/v1/engine/components/serving/history")
    assert [e["action"] for e in history["items"]] == ["validated"]
    health = world.json("/v1/engine/components/serving/health")
    assert health["document"]["status"] == "synthetic"
    assert world.get("/v1/engine/components/missing").status_code == 404
    rows = {r["capability_id"]: r for r in _capabilities(world)["items"]}
    assert rows["ARCH-C01"]["feature_state"] == "supported"


def test_an_invalid_or_unanswered_source_is_unknown_never_a_placeholder(ontology_world, components):
    world = ontology_world
    components.documents["serving"] = {**component("serving"), "kind": "spreadsheet"}
    response = world.get("/v1/engine/components/serving")
    assert (response.status_code, _body(response)["code"]) == (503, "current_authority_unknown")
    components.fail = True
    assert world.get("/v1/engine/components").status_code == 503


def test_inventory_reads_use_their_own_purpose_grant(ontology_world, components):
    world = ontology_world
    original = world.provider.current

    def narrowed(context, realm, purpose, now):
        scope = original(context, realm, purpose, now)
        if purpose == INVENTORY_PURPOSE:
            return replace(scope, operations=frozenset())
        return scope

    world.provider.current = narrowed
    assert world.get("/v1/engine/components").status_code == 403
    assert world.get(CAPABILITIES).status_code == 403


def test_installed_handlers_without_their_owner_are_not_available(ontology_world):
    """Handlers on the command registry with no connected registry owner serve nothing coherent:
    the capability read reports them unsupported."""
    ontology_world.mount.ontology = None
    rows = {r["capability_id"]: r for r in _capabilities(ontology_world)["items"]}
    assert {o["state"] for o in rows["ONT-REG"]["operations"]} == {"unsupported"}


def test_a_mistyped_health_observation_is_unknown_never_served(ontology_world, components):
    from tests.support.ontology import metric

    components.health = lambda grant, component_id: {**metric(component_id), "eligible": "10"}
    response = ontology_world.get("/v1/engine/components/serving/health")
    assert (response.status_code, _body(response)["code"]) == (503, "current_authority_unknown")
