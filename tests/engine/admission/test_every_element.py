"""Every multi-element check covers every element, not only the first (ADR-141 §4): field
policies, cited decisions, use-review resources, triage citations and bound versions, binding
conflicts and the other resources of a scope; and the whole guards (control at activation,
repeated resources) hold."""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import (
    DECISION_KIND,
    DECISION_SCHEMA,
    FIELD_POLICY_KIND,
    FIELD_POLICY_SCHEMA,
    AdmissionRefusal,
    Cited,
    ProposalBody,
)
from engine.control import CONTROL_UNAVAILABLE
from engine.use_policy import RecordVersion, body_sha256
from tests.support.admission import (
    OTHER,
    REALM,
    TENANT,
    AdmissionWorld,
    qualified_world,
    use_scope,
)
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import FP_ID, FP_R2, FP_R3, R1, R2, R3, T0, ref

FORGED = "f" * 64


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


def policy(world: AdmissionWorld, version: RecordVersion, digest: str | None = None) -> Cited:
    snapshot = world.registry.snapshot()
    assert snapshot is not None
    raw = snapshot.field_policies[version].raw
    return Cited(FIELD_POLICY_SCHEMA, FIELD_POLICY_KIND, version.id, version.version,
                 digest or body_sha256(raw))  # fmt: skip


def test_every_field_policy_of_a_proposal_is_exact_and_in_scope() -> None:
    world = qualified_world()
    for policies, code in (
        ((policy(world, FP_ID), policy(world, FP_R2)), "field_policy_outside_scope"),
        ((policy(world, FP_ID), policy(world, FP_ID, FORGED)), "field_policy_unresolved"),
    ):
        body = ProposalBody("p", "v", None, world.cite_resource(), use_scope(), (), policies, (),
                            "admit", "operator")  # fmt: skip
        with refused("invalid", code):
            world.desk.propose(REALM, body, "assessor", "c", world.tick(), tenant_id=TENANT)


def test_every_cited_decision_is_exact_and_of_the_proposals_scope() -> None:
    world = qualified_world({"reference-sync": "general", "other": "general"})
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    forged = Cited(DECISION_SCHEMA, DECISION_KIND, decision.id, decision.version, FORGED)
    with refused("invalid", "decision_unresolved"):
        world.activate(proposal, decisions=(decision, forged), evaluation=review.ref)
    broader = world.decide(use_scope(purpose="other"), "D-other")
    review = world.review()
    with refused("invalid", "decision_scope_differs"):
        world.activate(proposal, decisions=(decision, broader), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_every_resource_of_a_use_review_is_bound_to_the_callers_candidate() -> None:
    world = qualified_world()
    other = world.catalog.create_object(REALM, catalog_object(), "x", "c", T0, tenant_id=OTHER)
    own = world.candidate_id
    world.candidate_id = other.ref.id
    world.bind((R2,))  # another tenant's candidate holds R2
    world.candidate_id = own
    with refused("invalid", "resource_unbound"):
        world.review(use_scope(resources=(R1, R2), field_policies=(FP_ID, FP_R2)))


def test_every_triage_citation_is_bound_and_every_bound_version_reviewed() -> None:
    world = AdmissionWorld()
    world.walk("provenance_checked")
    world.bind()
    with refused("forbidden", "platform_scope_required"):  # R2 is cited but unbound
        world.triage(resources=(R1, R2))
    world.bind((R2,))  # R2 bound, still discovered: the readiness waits for it
    with refused("conflict", "resource_review_pending"):
        world.triage(resources=(R1, R2))
    assert world.readiness() == "discovered"


def test_no_resource_of_a_binding_is_bound_to_another_candidate() -> None:
    world = AdmissionWorld()
    world.bind()
    second = world.catalog.create_object(
        REALM, catalog_object(), "author", "cmd-second", T0, tenant_id=TENANT
    )
    citations = (world.cite_resource(R2), world.cite_resource(R1))
    with refused("conflict", "resource_bound_elsewhere"):
        world.desk.bind(REALM, second.ref.id, citations, "assessor", "cmd-b", world.tick())
    assert world.desk.state(REALM, second.ref.id) is None


@pytest.mark.parametrize("behind", [R2, R3])
def test_every_other_resource_of_the_scope_is_active(behind: RecordVersion) -> None:
    world = qualified_world()
    scope = use_scope(resources=(R1, R2, R3), field_policies=(FP_ID, FP_R2, FP_R3))
    decision = world.decide(scope)
    for resource in (R2, R3):
        world.walk("active" if resource != behind else "qualified", resource, "D-use")
    proposal = world.propose(scope)
    with refused("conflict", "scope_resource_not_active"):
        world.activate(proposal, decisions=(decision,), evaluation=None)
    assert world.lifecycle() == "qualified"


def test_activation_needs_current_control() -> None:
    world = qualified_world()
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    world.desk.control = CONTROL_UNAVAILABLE
    with refused("unavailable", "current_epoch_unavailable"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_a_use_review_names_each_resource_once() -> None:
    world = qualified_world()
    scope = use_scope()
    scope["resource_versions"] = [R1.to_json(), R1.to_json()]
    with refused("invalid", "resource_repeated"):
        world.review(scope, lineage=(ref("LM-R1"), ref("LM-R1b")))
