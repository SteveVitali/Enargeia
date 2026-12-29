"""The authored NYC H3 type module goes through the existing ONT-REG create route and reads back
exactly; the template as it stands and an unclosed dependency are refused by the same handler
(PROOF01A AC3 direct-HTTP leg; the mounted panel and staging legs are D-PROOF01A-1/-2)."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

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


def _rejected(response):
    assert response.status_code == 422, response.content
    return {e["code"] for e in json.loads(response.content).get("field_errors", [])} | {
        json.loads(response.content).get("reason_code")
    }


def test_a_raw_nyc_module_with_changed_meanings_is_refused_over_http(ontology_world):
    """Audit probe H3: the ONT-REG write path runs the NYC module-family check (ADR-235 §4): a
    changed definition, a text issued date and a redeclared ``Building`` are 422."""
    nyc = _world(ontology_world)
    document = author_module(nyc.h3, nyc.h3_bindings)
    changed = json.loads(json.dumps(document))
    changed["type_signatures"][0]["definition"] = "a completed construction project"
    issued = next(s for s in changed["predicate_signatures"]
                  if s["predicate_id"] == "nyc:permit_issued_date")  # fmt: skip
    issued["literal_type"] = "text"
    building = json.loads(json.dumps(changed["type_signatures"][0]))
    building["type_id"] = "Building"
    changed["type_signatures"].append(building)
    codes = _rejected(ontology_world.command("ont_reg_4", changed)[0])
    assert {
        "type_definition_differs",
        "literal_type_differs_from_registry",
        "entity_type_redeclared",
    } <= codes
    assert ontology_world.registry.module(REALM, "nyc-first-h3") is None


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda d: d["type_signatures"][0].update(definition="A permit."),
         "type_definition_differs"),
        (lambda d: next(s for s in d["predicate_signatures"]
                        if s["predicate_id"] == "nyc:permit_issued_date").update(
            literal_type="text"), "literal_type_differs_from_registry"),
        (lambda d: d["type_signatures"][0]["identity_policy_ref"].update(
            id="real_world_candidate"), "identity_grain_differs_from_row"),
    ],
    ids=["definition", "text-issued-date", "entity-grain"],
)  # fmt: skip
def test_each_changed_meaning_is_refused_over_http(ontology_world, change, code):
    nyc = _world(ontology_world)
    document = json.loads(json.dumps(author_module(nyc.h3, nyc.h3_bindings)))
    change(document)
    assert code in _rejected(ontology_world.command("ont_reg_4", document)[0])


def test_a_revision_with_a_changed_meaning_is_refused_over_http(ontology_world):
    nyc = _world(ontology_world)
    document = author_module(nyc.h3, nyc.h3_bindings)
    assert ontology_world.command("ont_reg_4", document)[0].status_code == 202
    head = ontology_world.registry.module(REALM, "nyc-first-h3").head
    revision = json.loads(json.dumps(document)) | {"version": "2",
                                                   "parent_ref": head.ref.to_json()}  # fmt: skip
    revision["type_signatures"][0]["definition"] = "a completed construction project"
    codes = _rejected(ontology_world.command("ont_reg_5", revision, "nyc-first-h3")[0])
    assert "type_definition_differs" in codes
    assert len(ontology_world.registry.module(REALM, "nyc-first-h3").versions) == 1
