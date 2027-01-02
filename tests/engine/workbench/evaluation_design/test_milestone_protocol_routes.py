"""The ``MilestoneProtocolV1`` authoring create and read over HTTP (PROOF03A, ADR-238).

The protocol is authored through the generic E201 authoring create under the trusted BR-PROOF
``author`` phase and read through its authoring read, over three role chains built over HTTP.
The read is the exact stored body under its O207 ref (the digest is the SHA-256 of the body's
engine-cjson bytes), its pending decisions and checks and the later duties it leaves; MP-AUTHOR
refusals are 422 at their body pointer and record nothing. No client field chooses the phase:
the kind owner refuses any invocation the shared protocol did not select as ``author``. Bodies
use binary-exact numbers and one current dependency ref, within the shared transport's bounds
(D-SEM03A-5, D-SEM01B-8).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from engine.codec import encode, parse
from engine.evaluation_design import MILESTONE_KIND, O207, PROTOCOL_KIND
from engine.workbench.commands import CommandRefusal, Invocation
from engine.workbench.evaluation_design import MILESTONE_DUTIES
from tests.engine.evaluation_design.support import milestone_valid
from tests.engine.workbench.evaluation_design.support import (
    AUTHORING,
    DesignRouteWorld,
    body_of,
    context_body,
    http_milestone,
    milestone_chains,
)
from tests.support import evaluation_design as s
from tests.support.milestone import FixtureReferences
from tests.support.source_catalog import REALM

BODY_LIMIT = 16_384


def _post(world: DesignRouteWorld, body: Any) -> Any:
    return world.command("e201_authoring_create", {"kind": MILESTONE_KIND, "body": body})


def _problem(response: Any) -> tuple[int, str, list[tuple[str, str]]]:
    body = body_of(response)
    errors = [(e["pointer"], e["code"]) for e in body["field_errors"]]
    return response.status_code, body["code"], errors


def _recorded(world: DesignRouteWorld) -> tuple[Any, ...]:
    return world.designs.records(REALM, MILESTONE_KIND, tenant_id=world.tenant)


def test_a_protocol_is_authored_and_read_exactly(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.designs.references = FixtureReferences()
    chains = milestone_chains(world)
    body = http_milestone(chains)
    response, _, _, sent = _post(world, body)
    assert response.status_code == 202, response.content
    wire = json.dumps({"context": context_body(world.tenant), "input": sent["input"]})
    assert len(wire.encode()) < BODY_LIMIT
    assert milestone_valid(sent["input"]["body"])
    target = body_of(response)["target_ref"]
    assert (target["schema_uri"], target["kind"]) == (O207, MILESTONE_KIND)
    read = world.json(f"{AUTHORING}/{target['id']}")
    document, state = read["document"], read["state"]
    assert document["kind"] == MILESTONE_KIND
    assert document["artifact_ref"] == target == state["ref"]
    assert milestone_valid(document["artifact_ref"], "MilestoneProtocolV1Ref")
    assert document["body"] == json.loads(json.dumps(body))
    assert milestone_valid(document["body"])
    exact = hashlib.sha256(encode(parse(json.dumps(document["body"]).encode()))).hexdigest()
    assert target["digest"] == exact
    assert state["lifecycle"] == "proposed"
    # The read reaches the BR-PROOF guard under the shared protocol's read phase: it names the
    # absent role-chain owner, then the later duties (ADR-239 §4).
    assert state["omissions"] == ["role_chain_unavailable", *MILESTONE_DUTIES]
    assert state["availability"] == "partial"
    # Each later duty names its next operation and owner, unsupported on the milestone branch.
    owners = {a["operation_id"]: (a["state"], a["reason_code"], a["owner_role"])
              for a in state["actions"]}  # fmt: skip
    assert owners == {
        "sem_c07_4": ("unsupported", "milestone_role_chain_unavailable", "EVAL02A"),
        "sem_c06_4": ("unsupported", "milestone_role_chain_unavailable", "SEM03B"),
        "sem_c07_6": ("unsupported", "milestone_role_chain_unavailable", "EVAL02C"),
        "sem_c09_5": ("unsupported", "complete_readiness_unavailable", "SEM04A"),
        "sem_c09_4": ("unsupported", "complete_readiness_unavailable", "SEM04A"),
        "arch_c04_5": ("unsupported", "complete_readiness_unavailable", "DATA03B"),
    }
    assert all(a["prerequisite_refs"] == [target] for a in state["actions"])


def test_an_unconfirmed_owner_and_an_undecided_threshold_keep_a_named_draft(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    chains = milestone_chains(world)
    body = http_milestone(chains)
    body["thresholds"][1]["value"] = None
    response = _post(world, body)[0]
    assert response.status_code == 202, response.content
    target = body_of(response)["target_ref"]
    state = world.json(f"{AUTHORING}/{target['id']}")["state"]
    assert state["lifecycle"] == "draft"
    assert state["omissions"][0] == "threshold_undefined:/thresholds/1/value"
    assert "reference_unchecked:/scope/source_refs/0" in state["omissions"]
    assert state["omissions"][-len(MILESTONE_DUTIES) :] == list(MILESTONE_DUTIES)
    # A revision is a compare-and-set at the head; the earlier version is read as superseded.
    revised = http_milestone(chains, version="3", expected_previous=target)
    again = _post(world, revised)[0]
    assert again.status_code == 202, again.content
    old = world.json(f"{AUTHORING}/{target['id']}?version=2")["state"]
    assert old["omissions"] == ["superseded"]
    assert old["actions"] == []


def test_an_mp_author_refusal_is_422_at_its_body_pointer(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.designs.references = FixtureReferences()
    chains = milestone_chains(world)
    value = http_milestone(chains)
    value["thresholds"][2]["value"] = 0.75
    assert _problem(_post(world, value)[0]) == (
        422, "invalid_semantics", [("/input/body/thresholds/2/value", "threshold_value_differs")],
    )  # fmt: skip
    study = http_milestone(chains)
    study["resolution_study_ref"] = chains["draft"]["study"]
    assert _problem(_post(world, study)[0])[2] == [
        ("/input/body/resolution_study_ref", "study_frame_differs")
    ]
    world.designs.references = FixtureReferences(refused={"/scope/source_refs/0"})
    source = http_milestone(chains)
    assert _problem(_post(world, source)[0])[2] == [
        ("/input/body/scope/source_refs/0", "reference_unresolved")
    ]
    shape = http_milestone(chains, phase="ordinary_constituent")
    assert _problem(_post(world, shape)[0])[:2] == (422, "invalid_semantics")
    assert _recorded(world) == ()


def test_only_the_trusted_author_phase_records_a_protocol(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.designs.references = FixtureReferences()
    chains = milestone_chains(world)
    author = world.mount.command_registry.kind_owner(MILESTONE_KIND).author
    grant = s.evaluation_grant(
        world.principal("author"), world.tenant, "s", world.mount.now(), "evaluation design"
    )
    for phase in (None, "run", "read", "ordinary_constituent", "complete_claim"):
        invocation = Invocation(
            "e201_authoring_create", f"cmd-{phase}", phase, world.principal("author"),
            world.tenant, REALM, "evaluation design", (), None,
            {"kind": MILESTONE_KIND, "body": http_milestone(chains)}, grant, world.mount.now(),
        )  # type: ignore[arg-type]  # fmt: skip
        try:
            author(invocation)
        except CommandRefusal as refusal:
            assert (refusal.status, refusal.guard) == (503, "milestone_phase_untrusted")
        else:
            raise AssertionError(f"a milestone protocol was recorded under phase {phase!r}")
    assert _recorded(world) == ()


def test_the_read_reports_current_state_not_the_authoring_snapshot(
    design_routes: DesignRouteWorld,
) -> None:
    """H2 (MP-READ "current unavailable/invalidated state"): a role study revised, and an
    outside reference revoked, after authoring are named by the next read, which the shared
    protocol routes through the BR-PROOF guard under its own read phase (ADR-239)."""
    world = design_routes
    references = FixtureReferences()
    world.designs.references = references
    chains = milestone_chains(world)
    target = body_of(_post(world, http_milestone(chains))[0])["target_ref"]
    path = f"{AUTHORING}/{target['id']}"
    assert world.json(path)["state"]["omissions"] == ["role_chain_unavailable", *MILESTONE_DUTIES]
    study = chains["business"]["study"]
    revised = s.http_protocol(chains["business"], expected_previous=study, version="A-2")
    response = world.command("e201_authoring_create", {"kind": PROTOCOL_KIND, "body": revised})[0]
    assert response.status_code == 202, response.content
    references.refused.add("/scope/population_ref")
    state = world.json(path)["state"]
    assert state["lifecycle"] == "proposed"  # as recorded; the read names what holds now
    assert state["omissions"] == [
        "study_superseded:/business_protocol/study_ref",
        "reference_unresolved:/scope/population_ref",
        "role_chain_unavailable",
        *MILESTONE_DUTIES,
    ]
