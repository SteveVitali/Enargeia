"""The E201 freeze protocol: an independent appointed freezer, exact inputs, every opportunity in
the denominator, disjoint dependence groups, adopted thresholds, and an immutable frozen version
that is never frozen again (AC1, AC2)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_design import FRAME_KIND, MANIFEST_KIND, METRIC_KIND, same
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    AUTHOR,
    FREEZER,
    REALM,
    DesignWorld,
    ext_ref,
    manifest_body,
    metric,
    metric_policy_body,
    opportunity,
    rules_body,
    split_body,
)


def _code(world: DesignWorld, **overrides: Any) -> tuple[str, str]:
    world.appoint(FREEZER, "freezer")
    frame = world.build(**overrides)
    found = refusal(lambda: world.freeze(frame))
    return found.kind, found.code


def test_an_approved_freeze_appends_an_immutable_frozen_version(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    draft = world.build()
    frozen, decision = world.freeze(draft)
    assert frozen.lifecycle == "frozen"
    assert [v.version for v in frozen.versions] == ["1", "frozen"]
    assert same(frozen.versions[0].ref, draft.head.ref)
    assert frozen.versions[0].body() == draft.head.body()
    assert decision["decision"] == "approve" and decision["actor_id"] == FREEZER
    content = frozen.frozen_document() or {}
    assert content["denominator"] == {
        "opportunities": 4,
        "enumerated": 4,
        "included": 4,
        "excluded": 0,
        "omitted": 0,
        "frame_complete": True,
        "completeness": "complete_in_frame",
    }
    assert content["partitions"] == {"training": 1, "development": 1, "heldout": 2}
    assert content["strata"][0]["state"] == "sufficient"
    assert same(content["rubric_ref"], world.refs["rubric"])
    assert same(content["metric_policy_ref"], world.refs["metric"])
    assert [e["opportunity_id"] for e in content["opportunities"]] == ["o1", "o2", "o3", "o4"]
    assert frozen.events[-1].action == "frozen"


def test_a_frozen_frame_is_never_frozen_again(world: DesignWorld) -> None:
    frozen = world.frozen()
    again = refusal(lambda: world.freeze(frozen))
    assert (again.kind, again.code) == ("conflict", "frame_frozen")


def test_the_author_never_freezes_their_own_frame(world: DesignWorld) -> None:
    world.appoint(AUTHOR, "freezer")
    frame = world.build()
    own = refusal(lambda: world.freeze(frame, actor=AUTHOR))
    assert (own.kind, own.code) == ("forbidden", "independent_freezer_required")


def test_the_freezer_must_be_appointed_and_unknown_authority_refuses(world: DesignWorld) -> None:
    frame = world.build()
    unappointed = refusal(lambda: world.freeze(frame))
    assert (unappointed.kind, unappointed.code) == ("forbidden", "freezer_not_appointed")
    world.authorities.unknown = True
    world.appoint(FREEZER, "freezer")
    unknown = refusal(lambda: world.freeze(frame))
    assert (unknown.kind, unknown.code) == ("unavailable", "freezer_authority_unknown")


def test_a_draft_metric_policy_refuses_the_freeze(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build()
    authored = {
        "MinimumSamplePolicy": world.refs["minimum"],
        "ConfidenceMethod": world.refs["confidence"],
        "PromotionPredicate": world.refs["promotion"],
    }
    draft = world.create(
        METRIC_KIND, metric_policy_body(authored, metrics=[metric(direction="at_most")])
    )
    readouts = [world.ref_of(draft), world.refs["split"]]
    undefined = refusal(lambda: world.freeze(frame, readout_refs=readouts))
    assert (undefined.code, undefined.pointer) == ("thresholds_undefined", "/metrics/0/threshold")
    assert world.designs.record(REALM, frame.record_id, tenant_id=world.tenant) == frame


def test_a_failed_contamination_check_is_an_overlap(world: DesignWorld) -> None:
    body = split_body()
    body["assignments"][2]["group_key"] = "g-o1"
    assert _code(world, split=body) == ("invalid", "overlap")


def test_a_dependence_group_across_partitions_is_an_overlap(world: DesignWorld) -> None:
    shared = manifest_body()
    shared["opportunities"][1]["entity_cluster"] = "cluster-o1"
    assert _code(world, manifest=shared) == ("invalid", "overlap")


def test_a_dependence_group_within_one_partition_freezes(world: DesignWorld) -> None:
    within = manifest_body()
    within["opportunities"][3]["entity_cluster"] = "cluster-o3"  # o3 and o4 are both heldout
    world.appoint(FREEZER, "freezer")
    frozen, _ = world.freeze(world.build(manifest=within))
    assert frozen.lifecycle == "frozen"


def test_a_dimension_the_manifest_does_not_carry_cannot_be_verified(world: DesignWorld) -> None:
    by_publisher = split_body(grouping_dimensions=["publisher"])
    assert _code(world, split=by_publisher) == ("invalid", "dependence_unverifiable:publisher")


def test_an_included_opportunity_without_an_assignment_is_unaccounted(world: DesignWorld) -> None:
    extra = manifest_body()
    extra["opportunities"].append(opportunity("o5"))
    assert _code(world, manifest=extra) == ("invalid", "unaccounted_opportunities")


def test_an_assignment_of_no_opportunity_is_unaccounted(world: DesignWorld) -> None:
    body = split_body()
    body["assignments"].append({"opportunity_id": "o9", "partition": "heldout", "group_key": "g9"})
    assert _code(world, split=body) == ("invalid", "unaccounted_opportunities")


def test_every_exclusion_is_counted_with_its_reason(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    rule = {"field": "opportunity_id", "operator": "eq", "values": ["o4"], "reason": "duplicate"}
    inclusion = rules_body("all", rules=[{"field": "jurisdiction", "operator": "in",
                                          "values": ["US-NY"], "reason": "in scope"}])  # fmt: skip
    manifest = manifest_body()
    manifest["opportunities"][2]["jurisdiction"] = "US-CA"
    frame = world.build(
        exclusion=rules_body("any", name="x", rules=[rule]), inclusion=inclusion, manifest=manifest
    )
    frozen, _ = world.freeze(frame)  # excluded o3 and o4 may stay assigned
    content = frozen.frozen_document() or {}
    assert content["denominator"]["opportunities"] == 4
    assert content["denominator"]["included"] == 2
    assert content["denominator"]["excluded"] == 2
    reasons = {e["opportunity_id"]: e["exclusion_reasons"] for e in content["opportunities"]}
    assert reasons == {"o1": [], "o2": [], "o3": ["inclusion_rules_not_met"], "o4": ["duplicate"]}
    assert content["partitions"] == {"training": 1, "development": 1, "heldout": 0}


def test_a_rule_over_an_unknown_member_or_an_undecidable_time_refuses(world: DesignWorld) -> None:
    unknown = rules_body("all", rules=[{"field": "publisher", "operator": "known", "values": [],
                                        "reason": "r"}])  # fmt: skip
    assert _code(world, inclusion=unknown) == ("invalid", "rule_field_unknown")
    undecidable = rules_body("any", rules=[{"field": "jurisdiction", "operator": "before",
                                            "values": ["2026-01-01"], "reason": "r"}])  # fmt: skip
    # A second builder over the same registry: its command ids must not reuse the first's.
    other = DesignWorld(world.designs, world.authorities, world.evidence, commands=1000)
    assert _code(other, exclusion=undecidable) == ("invalid", "eligibility_undetermined")


def test_an_incomplete_manifest_is_partial_and_a_short_stratum_inconclusive(
    world: DesignWorld,
) -> None:
    world.appoint(FREEZER, "freezer")
    manifest = manifest_body(
        frame_complete=False, omitted_opportunity_refs=[ext_ref("Opportunity", "missing")]
    )
    for entry in manifest["opportunities"][1:]:
        entry["jurisdiction"] = "US-CA"
    frame = world.build(manifest=manifest)
    frozen, _ = world.freeze(frame)
    content = frozen.frozen_document() or {}
    assert content["denominator"]["opportunities"] == 5
    assert content["denominator"]["completeness"] == "partial"
    assert content["strata"][0].pop("ref")["kind"] == "EvaluationStratum"
    assert content["strata"][0] == {
        "cell_id": "ny",
        "count": 1,
        "minimum_count": 2,
        "required": True,
        "state": "inconclusive",
    }
    assert content["unstratified"] == 3


@pytest.mark.parametrize(
    ("member", "code"),
    [
        ("rubric_ref", "reference_not_exact"),
        ("impact_ref", "impact_not_contamination_check"),
        ("readout_refs", "readouts_not_exact"),
        ("candidate_ref", "candidate_not_head"),
    ],
)
def test_the_review_must_name_exactly_the_frames_inputs(
    world: DesignWorld, member: str, code: str
) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build()
    wrong: dict[str, Any] = {
        "rubric_ref": world.refs["metric"],
        "impact_ref": world.refs["split"],
        "readout_refs": [world.refs["metric"]],
        "candidate_ref": world.refs["manifest"],
    }
    found = refusal(lambda: world.freeze(frame, **{member: wrong[member]}))
    assert found.code == code


def test_an_input_revised_after_the_draft_must_be_redrafted(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build()
    world.author(
        MANIFEST_KIND, manifest_body(version="2", expected_previous=world.refs["manifest"])
    )
    assert world.designs.freeze_blockers(REALM, frame) == ["reference_not_current"]
    stale = refusal(lambda: world.freeze(frame))
    assert (stale.kind, stale.code, stale.pointer) == (
        "conflict",
        "reference_not_current",
        "/opportunity_manifest_ref",
    )


def test_a_frame_cites_its_splits_own_contamination_check(world: DesignWorld) -> None:
    world.build()
    forged = world.frame_body(contamination_check_ref=world.refs["split"])
    found = refusal(lambda: world.create(FRAME_KIND, forged))
    assert found.code == "contamination_check_differs"


def test_other_decisions_are_recorded_and_reject_ends_the_draft(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build()
    changes, decision = world.freeze(frame, decision="request_changes")
    assert changes.lifecycle == "draft" and decision["decision"] == "request_changes"
    assert len(changes.versions) == 1 and len(changes.decisions) == 1
    rejected, _ = world.freeze(changes, decision="reject")
    assert rejected.lifecycle == "rejected"
    ended = refusal(lambda: world.freeze(rejected))
    assert ended.code == "frame_rejected"
