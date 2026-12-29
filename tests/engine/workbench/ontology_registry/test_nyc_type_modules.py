"""The authored NYC H3 type module goes through the existing ONT-REG create route and reads back
exactly; the template as it stands and an unclosed dependency are refused by the same handler
(PROOF01A AC3 direct-HTTP leg; the mounted panel and staging legs are D-PROOF01A-1/-2)."""

from __future__ import annotations

import json
from dataclasses import replace

from engine.workload_profiles import author_module
from tests.support.ontology import REALM
from tests.support.workload_profiles import NycModules, bindings

MODULES = "/v1/engine/ontology/modules"


def _world(ontology_world):
    return NycModules(realm=REALM, registry=ontology_world.registry)


def test_the_authored_h3_module_is_created_and_read_back_over_http(ontology_world):
    nyc = _world(ontology_world)
    document = author_module(nyc.h3, nyc.h3_bindings)
    created, _, _ = ontology_world.command("ont_reg_4", document)
    assert created.status_code == 202, created.content
    receipt = json.loads(created.content)
    assert receipt["state"] == "succeeded" and receipt["target_ref"]["id"] == "nyc-first-h3"
    assert document in ontology_world.json(MODULES)["items"]
    state = ontology_world.state("nyc-first-h3")
    # A head whose dependency serves nothing yet is readable and says so (ADR-234 §8).
    assert (state["lifecycle"], state["availability"]) == ("draft", "partial")
    head = ontology_world.registry.module(REALM, "nyc-first-h3").head
    assert head.version.document() == document
    assert list(head.version.dependency_refs) == [nyc.h2_ref]


def test_the_template_as_it_stands_is_refused_over_http(ontology_world):
    nyc = _world(ontology_world)
    refused, _, _ = ontology_world.command("ont_reg_4", nyc.h3.document())
    assert refused.status_code == 422, refused.content
    assert ontology_world.registry.module(REALM, "nyc-first-h3") is None


def test_an_unregistered_dependency_version_is_refused_over_http(ontology_world):
    nyc = _world(ontology_world)
    stale = replace(nyc.h2_ref, digest="cd" * 32)
    document = author_module(nyc.h3, bindings(nyc.h3, NYCFootprintRecord=stale))
    refused, _, _ = ontology_world.command("ont_reg_4", document)
    assert refused.status_code == 422, refused.content
    assert "dependency_unregistered" in refused.content.decode()
    assert ontology_world.registry.module(REALM, "nyc-first-h3") is None
