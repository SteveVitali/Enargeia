"""The labelers and the adjudicator stay separate over HTTP, in both orders (ADR-227): a member who
read a label as its adjudicator, or adjudicated the claim, is refused a label of it; a labeler is
refused its adjudication and its other labels (AC1, AC2)."""

from __future__ import annotations

from typing import Any

from engine.evaluation_design import LABEL_KIND
from tests.engine.workbench.evaluation_design.support import (
    LABELS,
    DesignRouteWorld,
    body_of,
    command_target,
)
from tests.support import evaluation_design as s
from tests.support.source_catalog import REALM

DISAGREE = {"verdict": "unsupported", "original_truth_verdict": "contradicted"}
UNVERSIONED = s.ext_ref("RelationClaim", "claim-1", None)


def _closed(world: DesignRouteWorld) -> tuple[dict[str, Any], dict[str, Any]]:
    """A frozen frame whose two appointed labelers disagree, and an appointed adjudicator."""
    world.frozen()
    first = body_of(world.label())["target_ref"]
    second = body_of(world.label("validator", **DISAGREE))["target_ref"]
    world.appoint("adjudicator", "adjudicator")
    return first, second


def _labels(world: DesignRouteWorld) -> int:
    return len(world.designs.records(REALM, LABEL_KIND, tenant_id=world.tenant))


def _review(world: DesignRouteWorld, candidate: dict[str, Any], labels: list[Any]) -> Any:
    return {
        "candidate_ref": candidate, "decision": "approve", "rubric_ref": world.refs["rubric"],
        "readout_refs": labels, "impact_ref": world.opportunity_ref(),
        "remaining_obligation_refs": [],
    }  # fmt: skip


def test_a_member_who_read_a_label_as_adjudicator_is_refused_a_label(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    first, _ = _closed(world)
    read = world.get(f"{LABELS}/{first['id']}", who="adjudicator")
    assert read.status_code == 200, read.content
    for changes in ({}, {"claim_ref": UNVERSIONED}):
        refused = world.label("adjudicator", **changes)
        assert refused.status_code == 403, refused.content
        assert body_of(refused)["code"] == "forbidden"
    assert _labels(world) == 2


def test_a_member_who_adjudicated_without_reading_is_refused_a_label(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    first, second = _closed(world)
    world.ok(
        "e201_evaluation_labels_decide", _review(world, first, [first, second]), first["id"],
        who="adjudicator",
    )  # fmt: skip
    for changes in ({}, {"claim_ref": UNVERSIONED}):
        refused = world.label("adjudicator", **changes)
        assert refused.status_code == 403, refused.content
    assert _labels(world) == 2
    other = world.label("adjudicator", claim_ref=s.ext_ref("RelationClaim", "claim-2"))
    assert other.status_code == 202, other.content  # another claim is another set


def test_a_member_who_read_nothing_labels_as_an_independent_labeler(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    _closed(world)
    third = world.label("adjudicator")  # appointed adjudicator, but never read nor decided
    assert third.status_code == 202, third.content


def test_a_labeler_of_the_claim_is_refused_its_adjudication_and_the_other_verdict(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    first, second = _closed(world)
    world.appoint("validator", "adjudicator")
    assert world.get(f"{LABELS}/{first['id']}", who="validator").status_code == 404
    # The other verdict's head is never handed to its labeler: the precondition is the safe
    # absent 404 (ADR-228), so the adjudication cannot even be sent.
    target = command_target(world.tenant, "e201_evaluation_labels_decide", first["id"])
    hidden = world.sessions["validator"][0].precondition(target)
    assert hidden.status_code == 404, hidden.content
    assert first["digest"][:32] not in hidden.content.decode()
    # Its own label's head is handed to it, and its adjudication is refused (the library's
    # adjudicator_not_independent).
    refused = world.command(
        "e201_evaluation_labels_decide", _review(world, second, [first, second]), second["id"],
        who="validator",
    )[0]  # fmt: skip
    assert refused.status_code == 403, refused.content
    for label in (first, second):
        state = world.designs.record(REALM, label["id"], tenant_id=world.tenant)
        assert state is not None and state.decisions == ()
