"""Authoring a prospective study protocol: the SP-AUTHOR gate (ADR-230).

Over the two-study, four-role fixture (E201-study-fixtures.json) on a real frozen frame: the
two protocols are recorded exactly, and every relational rule the gate owns refuses at its
pointer: weights against designs and inclusion probabilities, roles against designs and the
physical split, protected groups across roles and partitions, the frame's own rows, strata,
split and rubric, estimators against designs, intervals and their alphas against confidence and
the multiplicity allocation, looks and stopping, exact-binomial power by exact recomputation,
the freeze order and cited evidence. Undecided caps and exposed untouched rows keep the
protocol a draft and refuse the run's protocol check (409), never the save.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from itertools import product
from math import comb
from typing import Any

import pytest

from engine.evaluation_design import PROTOCOL_KIND, tail_probability
from tests.engine.evaluation_design.support import refusal
from tests.support import evaluation_design as s
from tests.support.evaluation_design import DesignWorld

Doc = dict[str, Any]
U1, U2, CHALLENGE, DEV = 2, 3, 4, 0  # the fixture rows' positions


def _a(refs: Doc, change: Callable[[Doc], None] | None = None) -> Doc:
    body = s.fixture_protocol("A", refs)
    if change is not None:
        change(body)
    return body


def _invalid(world: DesignWorld, body: Doc) -> tuple[str, str | None]:
    found = refusal(lambda: world.protocol(body))
    assert found.kind == "invalid", (found.kind, found.code, found.pointer)
    return found.code, found.pointer


# --- the fixture studies ---------------------------------------------------------------------


def test_both_fixture_studies_are_recorded_exactly(world: DesignWorld, study_refs: Doc) -> None:
    a = world.protocol(s.fixture_protocol("A", study_refs))
    b = world.protocol(s.fixture_protocol("B", study_refs))
    assert (a.kind, a.lifecycle, b.lifecycle) == (PROTOCOL_KIND, "proposed", "proposed")
    assert a.head.ref["digest"] != b.head.ref["digest"]
    body = a.head.body()
    rows = {r["opportunity_id"]: r for r in body["opportunities"]}
    assert [rows[o]["analytic_role"] for o in s.STUDY_IDS] == [
        "development", "calibration", "untouched_representative", "untouched_representative",
        "purposive_challenge",
    ]  # fmt: skip
    # the challenge row stays in the held-out partition, outside every untouched estimate
    assert rows["challenge"]["physical_partition"] == "heldout"
    assert (rows["u2"]["inclusion_probability"], rows["u2"]["analysis_weight"]) == (
        Decimal("0.1"),
        Decimal("10.0"),
    )
    swapped = {r["opportunity_id"]: r for r in b.head.body()["opportunities"]}
    assert swapped["u1"]["analysis_weight"] == Decimal("10.0")
    for state in (a, b):
        found = world.designs.runnable_protocol(
            s.REALM, state.head.ref, tenant_id=world.tenant, now=world.clock
        )
        assert found is state.head


def test_a_protocol_is_resolved_only_by_its_exact_ref(world: DesignWorld, study_refs: Doc) -> None:
    a = world.protocol(s.fixture_protocol("A", study_refs))
    wrong = dict(a.head.ref, digest="0" * 64)
    for cited in (wrong, dict(a.head.ref, version="2"), dict(a.head.ref, id="elsewhere")):
        assert world.designs.study_protocol(s.REALM, cited, tenant_id=world.tenant) is None
        found = refusal(
            lambda c=cited: world.designs.runnable_protocol(
                s.REALM, c, tenant_id=world.tenant, now=world.clock
            )
        )
        assert (found.kind, found.code) == ("absent", "study_protocol_unresolved")
    assert world.designs.study_protocol(s.REALM, a.head.ref, tenant_id=s.OTHER) is None


# --- the fixture's relational negative cases -------------------------------------------------


def test_wrong_weight_is_refused(world: DesignWorld, study_refs: Doc) -> None:
    def wrong(body: Doc) -> None:
        body["opportunities"][U1]["analysis_weight"] = 10

    assert _invalid(world, _a(study_refs, wrong)) == (
        "weight_not_inverse_probability",
        f"/opportunities/{U1}/analysis_weight",
    )


def test_a_group_crossing_roles_is_refused(world: DesignWorld, study_refs: Doc) -> None:
    def cross(body: Doc) -> None:
        body["opportunities"][U1]["dependence_group_id"] = "g-dev"

    assert _invalid(world, _a(study_refs, cross)) == (
        "group_crosses_roles",
        f"/opportunities/{U1}/dependence_group_id",
    )


@pytest.mark.parametrize("member", ["copy_cluster_id", "entity_cluster_id", "revision_family_id"])
def test_every_protected_group_is_disjoint_across_roles(
    world: DesignWorld, study_refs: Doc, member: str
) -> None:
    def cross(body: Doc) -> None:
        body["opportunities"][DEV][member] = "shared"
        body["opportunities"][U2][member] = "shared"

    code, pointer = _invalid(world, _a(study_refs, cross))
    assert (code, pointer) == ("group_crosses_roles", f"/opportunities/{U2}/{member}")


def test_an_exposed_untouched_row_keeps_the_protocol_a_draft_and_blocks_its_run(
    world: DesignWorld, study_refs: Doc
) -> None:
    def exposed(body: Doc) -> None:
        body["opportunities"][U1]["exposure"]["state"] = "exposed"

    state = world.protocol(_a(study_refs, exposed))
    assert state.lifecycle == "draft"
    row = state.head.body()["opportunities"][U1]
    assert (row["analytic_role"], row["exposure"]["state"]) == (
        "untouched_representative",
        "exposed",
    )  # never relabeled
    found = refusal(
        lambda: world.designs.runnable_protocol(
            s.REALM, state.head.ref, tenant_id=world.tenant, now=world.clock
        )
    )
    assert (found.kind, found.code, found.pointer) == (
        "conflict",
        "protocol_blocked:untouched_exposed",
        f"/opportunities/{U1}/exposure",
    )


@pytest.mark.parametrize(
    ("change", "blocker"),
    [
        (("exposure", "state"), "unknown"),
        (("exposure", "exposure_kind"), "candidate_training"),
        (("exposure", "first_exposed_at"), "2026-01-01T00:00:00Z"),
    ],
)
def test_untouched_exposure_evidence_of_any_kind_blocks(
    world: DesignWorld, study_refs: Doc, change: tuple[str, str], blocker: str
) -> None:
    def mark(body: Doc) -> None:
        body["opportunities"][U2][change[0]][change[1]] = blocker

    state = world.protocol(_a(study_refs, mark))
    assert state.lifecycle == "draft"


@pytest.mark.parametrize(
    "member", ["planned_units", "maximum_cash_minor", "maximum_active_work_seconds"]
)
def test_an_undecided_stopping_value_is_kept_null_and_blocks_the_run(
    world: DesignWorld, study_refs: Doc, member: str
) -> None:
    def undecided(body: Doc) -> None:
        body["stopping"][member] = None
        if member == "planned_units":
            body["stopping"]["looks"][0]["after_units"] = 5

    state = world.protocol(_a(study_refs, undecided))
    assert state.lifecycle == "draft"
    assert state.head.body()["stopping"][member] is None
    found = refusal(
        lambda: world.designs.runnable_protocol(
            s.REALM, state.head.ref, tenant_id=world.tenant, now=world.clock
        )
    )
    assert (found.code, found.pointer) == ("protocol_blocked:undefined", f"/stopping/{member}")


def test_an_undecided_bootstrap_seed_blocks_the_run(world: DesignWorld, study_refs: Doc) -> None:
    def undecided(body: Doc) -> None:
        body["interval_plans"][0]["bootstrap_seed"] = None

    assert world.protocol(_a(study_refs, undecided)).lifecycle == "draft"


# --- designs, weights and roles --------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda b: b["opportunities"][DEV].update(inclusion_probability=Decimal("0.5"),
                                                  analysis_weight=2),
         ("census_probability_not_one", f"/opportunities/{DEV}/inclusion_probability")),
        (lambda b: b["opportunities"][CHALLENGE].update(inclusion_probability=1),
         ("challenge_has_probability", f"/opportunities/{CHALLENGE}/inclusion_probability")),
        (lambda b: b["opportunities"][CHALLENGE].update(analysis_weight=1),
         ("challenge_has_weight", f"/opportunities/{CHALLENGE}/analysis_weight")),
        (lambda b: b["opportunities"][U2].update(analysis_weight=None),
         ("analysis_weight_missing", f"/opportunities/{U2}/analysis_weight")),
        (lambda b: b["opportunities"][U2].update(analysis_weight=Decimal("10.000001")),
         ("weight_not_inverse_probability", f"/opportunities/{U2}/analysis_weight")),
        (lambda b: b["opportunities"][U2].update(sampling_design_id="census"),
         ("role_not_in_design", f"/opportunities/{U2}/analytic_role")),
        (lambda b: b["opportunities"][U2].update(sampling_design_id="nowhere"),
         ("sampling_design_unknown", f"/opportunities/{U2}/sampling_design_id")),
        (lambda b: b["opportunities"][CHALLENGE].update(analytic_role="untouched_representative"),
         ("role_not_in_design", f"/opportunities/{CHALLENGE}/analytic_role")),
        (lambda b: b["sampling_designs"][1]["analytic_roles"].append("purposive_challenge"),
         ("challenge_design_not_separate", "/sampling_designs/1/analytic_roles")),
        (lambda b: b["sampling_designs"][0].update(claim_scope="sampled_population"),
         ("claim_scope_not_design", "/sampling_designs/0/claim_scope")),
        (lambda b: b["sampling_designs"][1].update(weight_rule="unit_census"),
         ("weight_rule_not_design", "/sampling_designs/1/weight_rule")),
        (lambda b: b["sampling_designs"][2].update(selection_method="independent_bernoulli"),
         ("selection_method_not_design", "/sampling_designs/2/selection_method")),
        (lambda b: b["sampling_designs"].append(dict(b["sampling_designs"][2])),
         ("design_duplicate", "/sampling_designs/3/design_id")),
        (lambda b: b["opportunities"].append(dict(b["opportunities"][U2])),
         ("opportunity_duplicate", "/opportunities/5/opportunity_id")),
    ],
)  # fmt: skip
def test_weights_designs_and_roles_agree(
    world: DesignWorld, study_refs: Doc, change: Callable[[Doc], Any], expected: tuple[str, str]
) -> None:
    assert _invalid(world, _a(study_refs, change)) == expected


def test_a_weight_is_exactly_the_reciprocal_of_its_probability(
    world: DesignWorld, study_refs: Doc
) -> None:
    def thirds(body: Doc) -> None:
        body["opportunities"][U2].update(
            inclusion_probability=Decimal("0.4"), analysis_weight=Decimal("2.5")
        )

    assert world.protocol(_a(study_refs, thirds)).lifecycle == "proposed"


# --- the frozen frame ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda b: b["opportunities"].pop(U2),
         ("opportunity_unaccounted", "/opportunities")),
        (lambda b: b["opportunities"][U2].update(opportunity_id="u9"),
         ("opportunity_not_in_frame", f"/opportunities/{U2}/opportunity_id")),
        (lambda b: b["opportunities"][U2].update(physical_partition="development"),
         ("partition_not_split_assignment", f"/opportunities/{U2}/physical_partition")),
        (lambda b: b["opportunities"][U2].update(dependence_group_id="g-elsewhere"),
         ("group_not_split_group", f"/opportunities/{U2}/dependence_group_id")),
        (lambda b: b["opportunities"][U2].update(stratum_id="T"),
         ("stratum_not_frame_stratum", f"/opportunities/{U2}/stratum_id")),
        (lambda b: b.update(truth_rubric_ref=s.ext_ref("EvaluationRubric", "other")),
         ("rubric_not_frozen_with_frame", "/truth_rubric_ref")),
        (lambda b: b["estimands"][0].update(
            excluded_eligibility_rule_ref=s.ext_ref("EvaluationRuleSet", "later")),
         ("exclusion_rule_not_frame_rule", "/estimands/0/excluded_eligibility_rule_ref")),
    ],
)  # fmt: skip
def test_rows_are_exactly_the_frozen_frame_and_its_split(
    world: DesignWorld, study_refs: Doc, change: Callable[[Doc], Any], expected: tuple[str, str]
) -> None:
    assert _invalid(world, _a(study_refs, change)) == expected


def test_the_frame_split_and_manifest_are_the_frozen_frames_own(
    world: DesignWorld, study_refs: Doc
) -> None:
    other_split = world.create(s.SPLIT_KIND, s.split_body())
    body = _a(study_refs)
    body["split_manifest_ref"] = world.ref_of(other_split)
    assert _invalid(world, body) == ("split_not_frame_split", "/split_manifest_ref")
    other_manifest = world.author(s.MANIFEST_KIND, s.manifest_body(name="another manifest"))
    body = _a(study_refs)
    body["opportunity_manifest_ref"] = world.ref_of(other_manifest)
    assert _invalid(world, body) == ("manifest_not_frame_manifest", "/opportunity_manifest_ref")


def test_a_draft_or_unknown_frame_is_not_joined(world: DesignWorld, study_refs: Doc) -> None:
    draft = world.build(**s.study_bodies())
    unfrozen = s.rebind(_a(study_refs), {**study_refs, "frame": world.ref_of(draft)})
    found = refusal(lambda: world.protocol(unfrozen))
    assert (found.kind, found.code) == ("invalid", "frame_not_frozen")
    absent = dict(study_refs["frame"], digest="0" * 64)
    unknown = s.rebind(_a(study_refs), {**study_refs, "frame": absent})
    found = refusal(lambda: world.protocol(unknown))
    assert (found.kind, found.code, found.pointer) == ("absent", "frame_unresolved", "/frame_ref")


def test_another_tenant_cannot_join_the_frame(world: DesignWorld, study_refs: Doc) -> None:
    world.tenant = s.OTHER
    found = refusal(lambda: world.protocol(_a(study_refs)))
    assert (found.kind, found.code) == ("absent", "frame_unresolved")


# --- estimands, intervals and alphas ---------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda b: b["estimands"][0].update(estimator="census_ratio"),
         ("estimator_not_design", "/estimands/0/estimator")),
        (lambda b: b["estimands"][0].update(analytic_role="purposive_challenge"),
         ("role_not_in_design", "/estimands/0/analytic_role")),
        (lambda b: b["estimands"][0].update(frame_ref=s.ext_ref("frame", "other")),
         ("frame_differs", "/estimands/0/frame_ref")),
        (lambda b: b["interval_plans"][0].update(alpha=Decimal("0.04")),
         ("alpha_not_confidence_complement", "/interval_plans/0/alpha")),
        (lambda b: b["interval_plans"][0].update(confidence_level=None),
         ("inference_without_confidence", "/interval_plans/0/confidence_level")),
        (lambda b: b["interval_plans"][0].update(tail="none"),
         ("inference_without_tail", "/interval_plans/0/tail")),
        (lambda b: b["interval_plans"][0].update(variance_basis="independent_units"),
         ("variance_basis_not_method", "/interval_plans/0/variance_basis")),
        (lambda b: b["interval_plans"][0].update(method="exact_binomial_independent",
                                                 variance_basis="independent_units"),
         ("binomial_weights_unequal", "/interval_plans/0/method")),
        (lambda b: b["interval_plans"][0].update(method="finite_census_bounds",
                                                 variance_basis="not_applicable"),
         ("descriptive_has_confidence", "/interval_plans/0/confidence_level")),
        (lambda b: b["estimands"].append(dict(b["estimands"][0], estimand_id="second")),
         ("estimand_without_interval_plan", "/estimands/1")),
        (lambda b: b["interval_plans"][0].update(estimand_id="nothing"),
         ("estimand_unknown", "/interval_plans/0/estimand_id")),
    ],
)  # fmt: skip
def test_estimands_and_intervals_agree_with_their_designs(
    world: DesignWorld, study_refs: Doc, change: Callable[[Doc], Any], expected: tuple[str, str]
) -> None:
    assert _invalid(world, _a(study_refs, change)) == expected


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda b: b["multiplicity"]["allocations"][0].update(alpha=Decimal("0.025")),
         ("alpha_not_allocated_alpha", "/interval_plans/0/alpha")),
        (lambda b: b["multiplicity"]["allocations"].clear(),
         ("inference_look_unallocated", "/estimands/0")),
        (lambda b: b["multiplicity"]["allocations"].append(
            dict(b["multiplicity"]["allocations"][0])),
         ("allocation_exceeds_bonferroni_share", "/multiplicity/allocations/0/alpha")),
        (lambda b: b["multiplicity"].update(family_alpha=Decimal("0.04")),
         ("allocation_exceeds_bonferroni_share", "/multiplicity/allocations/0/alpha")),
        (lambda b: b["multiplicity"]["allocations"][0].update(look_id="later"),
         ("allocation_look_unknown", "/multiplicity/allocations/0/look_id")),
        (lambda b: b["stopping"]["looks"][0].update(purpose="harm_only"),
         ("allocation_on_harm_look", "/multiplicity/allocations/0/look_id")),
        (lambda b: b["multiplicity"].update(method="no_inferential_claim", family_alpha=None,
                                            allocations=[]),
         ("inference_without_multiplicity", "/interval_plans/0/method")),
    ],
)  # fmt: skip
def test_each_inferential_alpha_is_its_bonferroni_allocation(
    world: DesignWorld, study_refs: Doc, change: Callable[[Doc], Any], expected: tuple[str, str]
) -> None:
    assert _invalid(world, _a(study_refs, change)) == expected


def test_a_descriptive_protocol_makes_no_inferential_claim(
    world: DesignWorld, study_refs: Doc
) -> None:
    def descriptive(body: Doc) -> None:
        body["interval_plans"][0].update(
            method="none_descriptive", confidence_level=None, alpha=None, tail="none",
            variance_basis="not_applicable",
        )  # fmt: skip
        body["multiplicity"].update(method="no_inferential_claim", family_alpha=None,
                                    allocations=[])  # fmt: skip
        body["temporal_claim"] = "retrospective_descriptive"

    assert world.protocol(_a(study_refs, descriptive)).lifecycle == "proposed"


# --- looks, stopping and time ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda b: b["stopping"]["looks"][0].update(after_units=6),
         ("look_after_planned_units", "/stopping/looks/0/after_units")),
        (lambda b: b["stopping"]["looks"].insert(0, dict(b["stopping"]["looks"][0],
                                                         look_id="early", purpose="harm_only")),
         ("looks_not_ordered", "/stopping/looks/1/after_units")),
        (lambda b: b["stopping"]["looks"][0].update(after_units=None),
         ("look_basis_missing", "/stopping/looks/0/after_units")),
        (lambda b: b["stopping"].update(currency=None),
         ("currency_required", "/stopping/currency")),
        (lambda b: b.update(candidate_selection_at="2026-01-02T00:00:01Z"),
         ("candidate_selection_after_freeze", "/candidate_selection_at")),
        (lambda b: b.update(first_outcome_exposure_at="2026-01-01T00:00:00Z"),
         ("outcome_exposed_before_freeze", "/first_outcome_exposure_at")),
        (lambda b: b.update(expires_at="2026-01-01T00:00:00Z"),
         ("expires_before_freeze", "/expires_at")),
        (lambda b: b["candidate_artifact_refs"].append(dict(b["candidate_artifact_refs"][0])),
         ("candidate_duplicate", "/candidate_artifact_refs/3")),
    ],
)  # fmt: skip
def test_looks_stopping_and_the_freeze_order_agree(
    world: DesignWorld, study_refs: Doc, change: Callable[[Doc], Any], expected: tuple[str, str]
) -> None:
    assert _invalid(world, _a(study_refs, change)) == expected


def test_a_protocol_cannot_be_frozen_in_the_future(world: DesignWorld, study_refs: Doc) -> None:
    body = _a(study_refs, lambda b: b.update(frozen_at="2999-01-01T00:00:00Z"))
    for member in ("label_cutoff", "expires_at"):
        body[member] = "2999-02-01T00:00:00Z"
    assert _invalid(world, body) == ("frozen_at_in_future", "/frozen_at")


# --- exact-binomial power --------------------------------------------------------------------


def test_an_exact_binomial_power_plan_is_recomputed_and_recorded(
    world: DesignWorld, study_refs: Doc
) -> None:
    state = world.protocol(s.binomial_protocol(_a(study_refs)))
    assert state.lifecycle == "proposed"


def _power(refs: Doc, **changes: Any) -> Doc:
    body = s.binomial_protocol(_a(refs))
    body["power"][0].update(changes)
    return body


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"achieved_power": 0.75}, "power_not_recomputed"),
        ({"achieved_type_i_error": 0.125}, "type_i_error_not_recomputed"),
        ({"target_power": 0.875}, "power_below_target"),
        ({"rejection_counts": [1, 2], "achieved_type_i_error": 0.75},
         "rejection_region_exceeds_alpha"),
        ({"rejection_counts": [0]}, "rejection_region_not_directional_tail"),
        ({"rejection_counts": [3]}, "rejection_count_out_of_range"),
        ({"rejection_counts": [2, 2]}, "rejection_counts_not_unique"),
        ({"meaningful_difference": 0.25}, "meaningful_difference_not_rates"),
        ({"alpha": 0.125}, "power_alpha_not_allocated"),
        ({"planned_independent_n": 3}, "power_n_exceeds_independent_groups"),
        ({"estimand_id": "nothing"}, "estimand_unknown"),
    ],
)  # fmt: skip
def test_a_power_plan_that_does_not_recompute_is_refused(
    world: DesignWorld, study_refs: Doc, changes: Doc, expected: str
) -> None:
    code, pointer = _invalid(world, _power(study_refs, **changes))
    assert code == expected and pointer is not None and pointer.startswith("/power/0")


def test_binomial_assumptions_are_enforced_on_power(world: DesignWorld, study_refs: Doc) -> None:
    body = s.binomial_protocol(_a(study_refs))
    body["opportunities"][U2].update(inclusion_probability=Decimal("0.5"), analysis_weight=2)
    # unequal weights: neither the exact-binomial interval nor its power applies
    assert _invalid(world, body) == ("binomial_weights_unequal", "/interval_plans/0/method")
    body = s.binomial_protocol(_a(study_refs))
    body["interval_plans"][0]["independence_evidence_refs"] = []
    assert _invalid(world, body) == (
        "independence_evidence_missing",
        "/interval_plans/0/independence_evidence_refs",
    )
    body = s.binomial_protocol(_a(study_refs))
    body["estimands"][0]["outcome_coding"] = "numeric_measure"
    assert _invalid(world, body)[0] == "binomial_outcome_not_binary"


def test_tail_probability_equals_the_enumerated_sum() -> None:
    for n, rate in product(
        range(0, 9), (Fraction(0), Fraction(1, 3), Fraction(7, 10), Fraction(1))
    ):
        for low in range(n + 1):
            upper = list(range(low, n + 1))
            enumerated = sum(
                (comb(n, k) * rate**k * (1 - rate) ** (n - k) for k in upper), Fraction(0)
            )
            assert tail_probability(n, rate, upper) == enumerated
            lower = list(range(0, low + 1))
            enumerated = sum(
                (comb(n, k) * rate**k * (1 - rate) ** (n - k) for k in lower), Fraction(0)
            )
            assert tail_probability(n, rate, lower) == enumerated


# --- evidence and revision -------------------------------------------------------------------


def test_cited_evidence_must_be_readable_by_its_author(world: DesignWorld, study_refs: Doc) -> None:
    body = s.binomial_protocol(_a(study_refs))
    world.evidence.inaccessible.add("independent-units")
    assert _invalid(world, body) == (
        "evidence_inaccessible",
        "/interval_plans/0/independence_evidence_refs/0",
    )
    world.evidence.inaccessible.clear()
    world.evidence.unknown = True
    found = refusal(lambda: world.protocol(body))
    assert (found.kind, found.code) == ("unavailable", "evidence_access_unknown")


def test_a_revision_names_the_current_head(world: DesignWorld, study_refs: Doc) -> None:
    first = world.protocol(_a(study_refs))
    revised = _a(
        study_refs, lambda b: b.update(version="2", expected_previous=s.plain_ref(first.head.ref))
    )
    second = world.protocol(revised)
    assert second.record_id == first.record_id and second.head.version == "2"
    stale = _a(
        study_refs, lambda b: b.update(version="3", expected_previous=s.plain_ref(first.head.ref))
    )
    found = refusal(lambda: world.protocol(stale))
    assert (found.kind, found.code) == ("conflict", "expected_previous_stale")
    again = _a(
        study_refs, lambda b: b.update(version="2", expected_previous=s.plain_ref(second.head.ref))
    )
    found = refusal(lambda: world.protocol(again))
    assert (found.kind, found.code) == ("conflict", "version_exists")
