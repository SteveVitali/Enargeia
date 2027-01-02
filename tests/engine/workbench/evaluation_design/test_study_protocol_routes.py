"""The ``StudyProtocolV1`` authoring create and read over HTTP (EVAL01B, ADR-230).

The protocol is authored through the generic E201 authoring create (``e201_authoring_create``)
and read through its authoring read, on a study frame frozen over HTTP. The sent and read bodies are
schema-valid ``StudyProtocolV1`` (the authoring wire definitions close over kinds outside the
test oracle's registry); the SP-AUTHOR refusals are 422 at their body pointer; undecided values
and exposed untouched rows are recorded as a draft and named; evidence the reader cannot read is
named, never dropped. Bodies here use numbers that are exactly binary floats: the shared transport
refuses any other non-integer (D-SEM03A-5), which the last test pins for the fixture's own 0.1.
"""

from __future__ import annotations

import json
from typing import Any

from engine.evaluation_design import PROTOCOL_KIND
from tests.engine.evaluation_design.support import oracle_valid
from tests.engine.workbench.evaluation_design.support import AUTHORING, DesignRouteWorld, body_of
from tests.support import evaluation_design as s
from tests.support.paths import REPO_ROOT
from tests.support.source_catalog import REALM

U1 = 2


def _problem(response: Any) -> tuple[int, str, list[tuple[str, str]]]:
    body = body_of(response)
    errors = [(e["pointer"], e["code"]) for e in body["field_errors"]]
    return response.status_code, body["code"], errors


def _post(world: DesignRouteWorld, body: Any) -> Any:
    return world.command("e201_authoring_create", {"kind": PROTOCOL_KIND, "body": body})


def test_a_protocol_is_authored_and_read_in_its_contract_shapes(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    refs = world.study()
    body = s.http_protocol(refs)
    response, _, _, sent = _post(world, body)
    assert response.status_code == 202, response.content
    assert oracle_valid(sent["input"]["body"], PROTOCOL_KIND)
    target = body_of(response)["target_ref"]
    assert (target["kind"], target["version"]) == (PROTOCOL_KIND, "1")
    read = world.json(f"{AUTHORING}/{target['id']}")
    assert oracle_valid(read["document"]["body"], PROTOCOL_KIND)
    assert read["document"]["kind"] == PROTOCOL_KIND
    assert read["document"]["body"] == json.loads(json.dumps(body))
    assert read["state"]["lifecycle"] == "proposed"
    assert read["state"]["omissions"] == []
    assert read["state"]["ref"] == target
    # the validator for the protocol's own consumers: it resolves only the exact ref
    found = world.designs.runnable_protocol(
        REALM, target, tenant_id=world.tenant, now=world.mount.now()
    )
    assert found.ref == target


def test_an_sp_author_refusal_is_422_at_its_body_pointer(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    refs = world.study()
    wrong = s.http_protocol(refs)
    wrong["opportunities"][U1]["analysis_weight"] = 10
    assert _problem(_post(world, wrong)[0]) == (
        422,
        "invalid_semantics",
        [(f"/input/body/opportunities/{U1}/analysis_weight", "weight_not_inverse_probability")],
    )
    cross = s.http_protocol(refs)
    cross["opportunities"][U1]["dependence_group_id"] = "g-dev"
    assert _problem(_post(world, cross)[0])[2] == [
        (f"/input/body/opportunities/{U1}/dependence_group_id", "group_crosses_roles")
    ]
    shape = s.http_protocol(refs, opaque_method={"anything": 1})
    assert _problem(_post(world, shape)[0])[:2] == (422, "invalid_semantics")
    assert world.designs.records(REALM, PROTOCOL_KIND, tenant_id=world.tenant) == ()


def test_an_undecided_or_exposed_protocol_is_a_named_draft(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    refs = world.study()
    body = s.http_protocol(refs)
    body["stopping"]["maximum_cash_minor"] = None
    body["opportunities"][U1]["exposure"]["state"] = "exposed"
    response = _post(world, body)[0]
    assert response.status_code == 202, response.content
    read = world.json(f"{AUTHORING}/{body_of(response)['target_ref']['id']}")
    assert read["state"]["lifecycle"] == "draft"
    assert read["state"]["omissions"] == [
        "undefined:/stopping/maximum_cash_minor",
        f"untouched_exposed:/opportunities/{U1}/exposure",
    ]
    assert read["document"]["body"]["stopping"]["maximum_cash_minor"] is None


def test_evidence_the_reader_cannot_read_is_named_never_dropped(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    refs = world.study()
    body = s.binomial_protocol(s.http_protocol(refs))
    target = body_of(_post(world, body)[0])["target_ref"]
    world.evidence.inaccessible.add("independent-units")
    read = world.json(f"{AUTHORING}/{target['id']}")
    assert read["state"]["omissions"] == [
        "evidence_inaccessible:/interval_plans/0/independence_evidence_refs/0",
        "evidence_inaccessible:/power/0/independence_evidence_refs/0",
    ]
    assert read["document"]["body"]["power"][0]["independence_evidence_refs"] == [
        s.ext_ref("IndependenceEvidence", "independent-units")
    ]
    refused = _post(world, s.binomial_protocol(s.http_protocol(refs)))[0]
    assert _problem(refused)[2] == [
        ("/input/body/interval_plans/0/independence_evidence_refs/0", "evidence_inaccessible")
    ]
    world.evidence.unknown = True
    unknown = _post(world, s.binomial_protocol(s.http_protocol(refs)))[0]
    assert _problem(unknown)[:2] == (503, "current_authority_unknown")


def test_frame_revision_and_tenancy(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    refs = world.study()
    absent = s.rebind(
        s.http_protocol(refs), {**refs, "frame": dict(refs["frame"], digest="0" * 64)}
    )
    assert _problem(_post(world, absent)[0]) == (
        404,
        "absent",
        [("/input/body/frame_ref", "frame_unresolved")],
    )
    first = body_of(_post(world, s.http_protocol(refs))[0])["target_ref"]
    second = _post(world, s.http_protocol(refs, version="2", expected_previous=first))[0]
    assert second.status_code == 202, second.content
    stale = _post(world, s.http_protocol(refs, version="3", expected_previous=first))[0]
    assert _problem(stale)[:2] == (409, "conflict")
    assert world.get(f"{AUTHORING}/{first['id']}", who="other").status_code == 404
    old = world.json(f"{AUTHORING}/{first['id']}?version=1")
    assert old["document"]["body"]["version"] == "1"  # the exact old version stays readable


def test_the_fixtures_exact_tenth_cannot_travel_the_shared_transport(
    design_routes: DesignRouteWorld,
) -> None:
    """D-SEM03A-5: the request decoder refuses a non-integer that is not exactly a binary float,
    so the fixture's pi 0.1 and alpha 0.05 are authored through the library (exact decimals,
    ``test_study_protocol_authoring``), never this route, until that limit is lifted."""
    world = design_routes
    refs = world.study()
    document = json.loads((REPO_ROOT / s.STUDY_FIXTURES).read_bytes())
    body = s.rebind(document["studies"][0]["author"]["input"]["body"], refs)
    response = _post(world, body)[0]
    assert response.status_code == 400, response.content
    assert world.designs.records(REALM, PROTOCOL_KIND, tenant_id=world.tenant) == ()


def test_a_library_recorded_exact_tenth_is_not_served_as_a_float(
    design_routes: DesignRouteWorld,
) -> None:
    """The read half of D-SEM03A-5: an exact 0.1 is never rounded into a JSON float; the read is
    the shared typed 503 until the transport carries exact decimals."""
    world = design_routes
    refs = world.study()
    state = world.designs.author(
        REALM, PROTOCOL_KIND, s.fixture_protocol("A", refs), tenant_id=world.tenant,
        actor=world.principal("author"), command_id="library", operation_id="fixture",
        now=world.mount.now(),
    )  # fmt: skip
    response = world.get(f"{AUTHORING}/{state.record_id}")
    assert response.status_code == 503, response.content
    assert body_of(response)["code"] == "dependency_unavailable"  # guard exact_number_unservable


def test_an_unreadable_joint_inclusion_manifest_is_refused_and_named(
    design_routes: DesignRouteWorld,
) -> None:
    """ADR-231 §2: the joint-inclusion manifest is cited evidence: unreadable on save is 422,
    unknown is 503, and once recorded it is named on read when the reader cannot read it."""
    world = design_routes
    refs = world.study()
    body = s.http_protocol(refs)
    body["sampling_designs"][1]["joint_inclusion_manifest_ref"] = s.ext_ref(
        "JointInclusionManifest", "joint-manifest"
    )
    pointer = "/sampling_designs/1/joint_inclusion_manifest_ref"
    world.evidence.inaccessible.add("joint-manifest")
    assert _problem(_post(world, body)[0])[2] == [
        (f"/input/body{pointer}", "evidence_inaccessible")
    ]
    world.evidence.inaccessible.clear()
    world.evidence.unknown = True
    assert _problem(_post(world, body)[0])[:2] == (503, "current_authority_unknown")
    world.evidence.unknown = False
    assert world.designs.records(REALM, PROTOCOL_KIND, tenant_id=world.tenant) == ()
    target = body_of(_post(world, body)[0])["target_ref"]
    world.evidence.inaccessible.add("joint-manifest")
    read = world.json(f"{AUTHORING}/{target['id']}")
    assert read["state"]["omissions"] == [f"evidence_inaccessible:{pointer}"]


def test_unknown_evidence_access_on_read_is_named_per_item(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    refs = world.study()
    target = body_of(_post(world, s.binomial_protocol(s.http_protocol(refs)))[0])["target_ref"]
    world.evidence.unknown = True
    read = world.json(f"{AUTHORING}/{target['id']}")
    assert read["state"]["omissions"] == [
        "evidence_access_unknown:/interval_plans/0/independence_evidence_refs/0",
        "evidence_access_unknown:/power/0/development_basis_refs/0",
        "evidence_access_unknown:/power/0/independence_evidence_refs/0",
    ]
