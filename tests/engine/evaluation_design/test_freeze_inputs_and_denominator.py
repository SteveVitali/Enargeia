"""The freeze's repaired guards (ADR-226): a freezer independent of every input it freezes, each
input judged on its own; every evidence item of the manifest read by the freezer; exclusions with
their reasons and rules; an undefined denominator, required strata and dependence values; the
promotion predicate bound to the metric and strata policies; the metric policy's own inputs still
current; and the boundaries a removed guard would move (AC2)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_design import MINIMUM_SAMPLE_KIND
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    FREEZER,
    REALM,
    DesignWorld,
    ext_ref,
    manifest_body,
    metric,
    metric_policy_body,
    minimum_sample_body,
    opportunity,
    promotion_body,
    rules_body,
    split_body,
    strata_body,
)


def _refused(world: DesignWorld, **overrides: Any) -> tuple[str, str, str | None]:
    world.appoint(FREEZER, "freezer")
    frame = world.build(**overrides)
    found = refusal(lambda: world.freeze(frame))
    return found.kind, found.code, found.pointer


def _frozen(world: DesignWorld, **overrides: Any) -> dict[str, Any]:
    world.appoint(FREEZER, "freezer")
    frozen, _ = world.freeze(world.build(**overrides))
    return frozen.frozen_document() or {}


# --- independence: each input on its own ------------------------------------------------------


@pytest.mark.parametrize(
    ("authored", "code"),
    [
        ("manifest", "independent_freezer_required:opportunity_manifest_ref"),
        ("strata", "independent_freezer_required:strata_policy_ref"),
        ("split", "independent_freezer_required:split_policy_ref"),
        ("inclusion", "independent_freezer_required:inclusion_rules_ref"),
        ("exclusion", "independent_freezer_required:exclusion_rules_ref"),
        ("rubric", "independent_freezer_required:rubric"),
        ("metric", "independent_freezer_required:metric_policy"),
        ("minimum", "independent_freezer_required:minimum_sample_policy_ref"),
        ("confidence", "independent_freezer_required:confidence_method_ref"),
        ("promotion", "independent_freezer_required:promotion_predicate_ref"),
        ("frame", "independent_freezer_required"),
    ],
)
def test_the_freezer_authored_no_input_it_freezes(
    world: DesignWorld, authored: str, code: str
) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build(by={authored: FREEZER})
    found = refusal(lambda: world.freeze(frame))
    assert (found.kind, found.code) == ("forbidden", code)
    for decision in ("reject", "abstain"):  # every decision, not only an approval
        assert refusal(lambda d=decision: world.freeze(frame, decision=d)).code == code
    assert world.designs.record("synthetic-fixture", frame.record_id, tenant_id=world.tenant)
    assert frame.lifecycle == "draft"


def test_an_earlier_version_by_the_freezer_also_counts(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    first = world.author(MINIMUM_SAMPLE_KIND, minimum_sample_body(), actor=FREEZER)
    revised = world.author(
        MINIMUM_SAMPLE_KIND,
        minimum_sample_body(version="2", expected_previous=world.ref_of(first)),
    )
    world.build(minimum=minimum_sample_body())
    authored = {
        "MinimumSamplePolicy": world.ref_of(revised),
        "ConfidenceMethod": world.refs["confidence"],
        "PromotionPredicate": world.refs["promotion"],
    }
    world.refs["metric"] = world.ref_of(world.create("EvaluationMetricPolicy",
                                                     metric_policy_body(authored)))  # fmt: skip
    frame = world.create("FrameDraft", world.frame_body())
    found = refusal(lambda: world.freeze(frame))
    assert found.code == "independent_freezer_required:minimum_sample_policy_ref"


# --- the manifest's evidence ------------------------------------------------------------------


def test_manifest_evidence_the_freezer_cannot_read_refuses_the_freeze(world: DesignWorld) -> None:
    manifest = manifest_body()
    manifest["opportunities"][1]["evidence_refs"] = [ext_ref("EvidenceSpan", "hidden")]
    world.evidence.inaccessible.add("hidden")
    assert _refused(world, manifest=manifest) == (
        "invalid",
        "evidence_inaccessible",
        "/opportunity_manifest_ref/opportunities/1/evidence_refs/0",
    )


@pytest.mark.parametrize(
    ("position", "changes"), [(1, {"task_kind": "extraction"}), (3, {"opportunity_id": "o4"})]
)
def test_evidence_of_an_excluded_opportunity_is_read_by_the_freezer_too(
    world: DesignWorld, position: int, changes: dict[str, Any]
) -> None:
    """Every evidence item (ADR-226 §4): an opportunity excluded by the inclusion rules or by an
    exclusion rule is kept in the frozen record, so its evidence must be readable too."""
    manifest = manifest_body()
    manifest["opportunities"][position] |= changes
    manifest["opportunities"][position]["evidence_refs"] = [ext_ref("EvidenceSpan", "hidden")]
    world.evidence.inaccessible.add("hidden")
    rule = {"field": "opportunity_id", "operator": "eq", "values": ["o4"], "reason": "duplicate"}
    exclusion = rules_body("any", name="x", rules=[rule])
    assert _refused(world, manifest=manifest, exclusion=exclusion) == (
        "invalid",
        "evidence_inaccessible",
        f"/opportunity_manifest_ref/opportunities/{position}/evidence_refs/0",
    )
    world.evidence.inaccessible.clear()  # control: the same frame freezes and excludes it
    frame = world.designs.records(REALM, "FrameDraft", tenant_id=world.tenant)[-1]
    content = (world.freeze(frame)[0].frozen_document() or {})["opportunities"][position]
    assert content["disposition"] == "excluded"


def test_unknown_access_to_manifest_evidence_is_unavailable(world: DesignWorld) -> None:
    manifest = manifest_body()
    manifest["opportunities"][0]["evidence_refs"] = [ext_ref("EvidenceSpan", "span")]
    world.appoint(FREEZER, "freezer")
    frame = world.build(manifest=manifest)
    world.evidence.unknown = True
    found = refusal(lambda: world.freeze(frame))
    assert (found.kind, found.code) == ("unavailable", "evidence_access_unknown")


def test_manifest_evidence_is_kept_in_the_frozen_record(world: DesignWorld) -> None:
    manifest = manifest_body()
    manifest["opportunities"][0]["evidence_refs"] = [ext_ref("EvidenceSpan", "span")]
    content = _frozen(world, manifest=manifest)
    first = content["opportunities"][0]
    assert first["evidence_refs"] == [ext_ref("EvidenceSpan", "span")]
    assert first["source_refs"] == manifest["opportunities"][0]["source_refs"]


# --- exclusions and the denominator -----------------------------------------------------------


@pytest.mark.parametrize("member", ["inclusion", "exclusion"])
def test_all_over_no_rules_is_refused(world: DesignWorld, member: str) -> None:
    empty = rules_body("all", rules=[])
    assert _refused(world, **{member: empty}) == (
        "invalid",
        "rules_empty",
        f"/{member}_rules_ref/rules",
    )


def test_an_exclusion_carries_each_reason_and_rule(world: DesignWorld) -> None:
    rules = [
        {"field": "opportunity_id", "operator": "eq", "values": ["o4"], "reason": "duplicate"},
        {"field": "family_id", "operator": "eq", "values": ["H1"], "reason": "family"},
    ]
    content = _frozen(world, exclusion=rules_body("all", name="x", rules=rules))
    entry = content["opportunities"][3]
    assert entry["exclusion_reasons"] == ["duplicate", "family"]
    assert entry["exclusion_rules"] == [
        "/exclusion_rules_ref/rules/0",
        "/exclusion_rules_ref/rules/1",
    ]
    other = DesignWorld(world.designs, world.authorities, world.evidence, commands=1000)
    manifest = manifest_body()
    manifest["opportunities"][2]["task_kind"] = "extraction"
    content = _frozen(other, manifest=manifest)
    assert content["opportunities"][2]["exclusion_reasons"] == ["inclusion_rules_not_met"]
    assert content["opportunities"][2]["exclusion_rules"] == ["/inclusion_rules_ref/rules/0"]


def test_a_frame_including_no_opportunity_is_refused(world: DesignWorld) -> None:
    exclude_all = rules_body(
        "any", name="x", rules=[{"field": "family_id", "operator": "eq", "values": ["H1"],
                                 "reason": "everything"}],
    )  # fmt: skip
    assert _refused(world, exclusion=exclude_all)[:2] == ("invalid", "denominator_undefined")


def test_a_manifest_naming_omitted_refs_is_partial_though_it_says_complete(
    world: DesignWorld,
) -> None:
    manifest = manifest_body(omitted_opportunity_refs=[ext_ref("Opportunity", "missing")])
    content = _frozen(world, manifest=manifest)
    assert content["denominator"]["frame_complete"] is True
    assert content["denominator"]["completeness"] == "partial"
    assert content["omitted_opportunity_refs"] == [ext_ref("Opportunity", "missing")]


def test_a_complete_manifest_without_omissions_is_complete(world: DesignWorld) -> None:
    assert _frozen(world)["denominator"]["completeness"] == "complete_in_frame"


# --- strata ------------------------------------------------------------------------------------


def test_a_required_stratum_with_no_opportunity_is_inconclusive(world: DesignWorld) -> None:
    strata = strata_body()
    california = [{"dimension": "jurisdiction", "value": "US-CA"}]
    strata["cells"].append(
        {"cell_id": "ca", "minimum_count": 0, "required": True, "dimension_values": california}
    )
    content = _frozen(world, strata=strata)
    ca = content["strata"][1]
    assert (ca["count"], ca["minimum_count"], ca["state"]) == (0, 0, "inconclusive")


def test_the_minimum_sample_policy_raises_a_cells_floor(world: DesignWorld) -> None:
    strata = strata_body()
    strata["cells"][0]["minimum_count"] = 0
    minimum = minimum_sample_body(
        per_stratum=[{"stratum_id": "ny", "minimum_count": 5, "on_shortfall": "inconclusive"}]
    )
    cell = _frozen(world, strata=strata, minimum=minimum)["strata"][0]
    assert (cell["count"], cell["minimum_count"], cell["state"]) == (4, 5, "inconclusive")


def test_a_stratum_exactly_at_its_floor_is_sufficient(world: DesignWorld) -> None:
    strata = strata_body()
    strata["cells"][0]["minimum_count"] = 4
    cell = _frozen(world, strata=strata)["strata"][0]
    assert (cell["count"], cell["state"]) == (4, "sufficient")


# --- dependence -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dimension", "unknown"),
    [
        ("entity_cluster", {"entity_cluster": None}),
        ("document_family", {}),  # every fixture opportunity has a null document family
        ("source", {"source_refs": []}),
    ],
)
def test_an_unknown_dependence_value_cannot_be_verified(
    world: DesignWorld, dimension: str, unknown: dict[str, Any]
) -> None:
    manifest = manifest_body()
    manifest["opportunities"][0] |= unknown
    split = split_body(grouping_dimensions=[dimension])
    assert _refused(world, manifest=manifest, split=split)[:2] == (
        "invalid",
        f"dependence_unverifiable:{dimension}",
    )


def test_two_revisions_of_one_source_stay_in_one_partition(world: DesignWorld) -> None:
    manifest = manifest_body()
    manifest["opportunities"][0]["source_refs"] = [ext_ref("SourceVersion", "shared", "1")]
    manifest["opportunities"][1]["source_refs"] = [ext_ref("SourceVersion", "shared", "2")]
    split = split_body(grouping_dimensions=["source"])
    assert _refused(world, manifest=manifest, split=split)[:2] == ("invalid", "overlap")


def test_the_domain_dimension_is_judged_by_the_record_family(world: DesignWorld) -> None:
    manifest = manifest_body()
    for index, entry in enumerate(manifest["opportunities"]):
        entry["family_id"] = f"H{index + 1}"
    assert _frozen(world, manifest=manifest, split=split_body(grouping_dimensions=["domain"]))
    other = DesignWorld(world.designs, world.authorities, world.evidence, commands=1000)
    shared = split_body(grouping_dimensions=["domain"])  # every fixture family is H1
    assert _refused(other, split=shared)[:2] == ("invalid", "overlap")


# --- the promotion predicate and the metric policy's inputs ----------------------------------


@pytest.mark.parametrize(
    ("promotion", "metrics", "code", "pointer"),
    [
        ({"required_metric_ids": ["recall"]}, None, "promotion_metric_undefined",
         "/promotion_predicate_ref/required_metric_ids/0"),
        ({}, [metric("precision")], "promotion_metric_undefined",
         "/promotion_predicate_ref/required_metric_ids/0"),
        ({"required_strata_ids": ["ghost"]}, None, "promotion_stratum_unknown",
         "/promotion_predicate_ref/required_strata_ids/0"),
    ],
)  # fmt: skip
def test_the_promotion_predicate_names_only_adopted_metrics_and_declared_strata(
    world: DesignWorld,
    promotion: dict[str, Any],
    metrics: list[Any] | None,
    code: str,
    pointer: str,
) -> None:
    world.appoint(FREEZER, "freezer")
    world.build(promotion=promotion_body(**promotion))
    authored = {
        "MinimumSamplePolicy": world.refs["minimum"],
        "ConfidenceMethod": world.refs["confidence"],
        "PromotionPredicate": world.refs["promotion"],
    }
    body = metric_policy_body(authored, **({} if metrics is None else {"metrics": metrics}))
    world.refs["metric"] = world.ref_of(world.create("EvaluationMetricPolicy", body))
    frame = world.create("FrameDraft", world.frame_body())
    found = refusal(lambda: world.freeze(frame))
    assert (found.kind, found.code, found.pointer) == ("invalid", code, pointer)


def test_the_metric_policys_own_inputs_must_still_be_current(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build()
    world.author(
        MINIMUM_SAMPLE_KIND,
        minimum_sample_body(version="2", expected_previous=world.refs["minimum"]),
    )
    found = refusal(lambda: world.freeze(frame))
    assert (found.kind, found.code) == ("conflict", "reference_not_current")


def test_more_than_the_metric_and_split_readouts_is_refused(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    frame = world.build()
    readouts = [world.refs["metric"], world.refs["split"], world.refs["rubric"]]
    found = refusal(lambda: world.freeze(frame, readout_refs=readouts))
    assert found.code == "readouts_not_exact"


def test_undefined_values_a_later_act_needs_are_kept_null_and_named(world: DesignWorld) -> None:
    from tests.support.evaluation_design import confidence_body

    confidence = confidence_body(method="bootstrap_grouped")
    content = _frozen(world, confidence=confidence)
    assert content["undefined"] == [
        "/confidence_method_ref/resamples",
        "/confidence_method_ref/seed",
        "/promotion_predicate_ref/expires_after_seconds",
    ]
    other = DesignWorld(world.designs, world.authorities, world.evidence, commands=1000)
    defined = confidence_body(method="bootstrap_grouped", resamples=200, seed="s")
    content = _frozen(other, confidence=defined, promotion=promotion_body(expires_after_seconds=60))
    assert content["undefined"] == []


# --- eligibility boundaries -------------------------------------------------------------------


def _with_window(world: DesignWorld, operator: str, value: str, window: str) -> dict[str, Any]:
    manifest = manifest_body(
        opportunities=[opportunity(f"o{n}", time_window=window) for n in range(1, 5)]
    )
    rule = {"field": "time_window", "operator": operator, "values": [value], "reason": "window"}
    return _frozen(world, manifest=manifest, exclusion=rules_body("any", name="x", rules=[rule]))


def test_before_and_after_are_strict(world: DesignWorld) -> None:
    content = _with_window(world, "before", "2026-01-01", "2026-01-01")
    assert content["denominator"]["excluded"] == 0
    other = DesignWorld(world.designs, world.authorities, world.evidence, commands=1000)
    content = _with_window(other, "after", "2026-01-01", "2026-01-01")
    assert content["denominator"]["excluded"] == 0


def test_a_moment_without_a_timezone_cannot_be_compared(world: DesignWorld) -> None:
    manifest = manifest_body(
        opportunities=[opportunity(f"o{n}", time_window="2026-01-02T00:00:00") for n in range(1, 5)]
    )
    rule = {"field": "time_window", "operator": "after", "values": ["2026-01-01T00:00:00Z"],
            "reason": "window"}  # fmt: skip
    found = _refused(world, manifest=manifest, exclusion=rules_body("any", name="x", rules=[rule]))
    assert found[:2] == ("invalid", "eligibility_undetermined")
