"""The inferential elements of a study protocol agree with its scope, its power plan and its rows
(ADR-231 §3, §5, §6).

A descriptive-only scope makes no inferential claim on any branch; an exact-binomial interval is
one-sided and reports the bound that decides its power region's test (``tail`` names the bound,
ADR-232 §2: an error rate's upper bound for a lower region), and no final look comes before the
power ``n``; a
grouped bootstrap resamples only groups every row carries; declared power and type I error agree
at their exact written precision while the target is judged on the recomputed power; the total
exact-power work of one body is bounded before anything else runs; and each estimand reads
exactly its own role in its own design.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest

from tests.engine.evaluation_design.support import refusal
from tests.support import evaluation_design as s
from tests.support.evaluation_design import DesignWorld

Doc = dict[str, Any]
DEV, CAL, U1, U2 = 0, 1, 2, 3


def _a(refs: Doc, change: Callable[[Doc], None] | None = None) -> Doc:
    body = s.fixture_protocol("A", refs)
    if change is not None:
        change(body)
    return body


def _binomial(refs: Doc, change: Callable[[Doc], None] | None = None) -> Doc:
    body = s.binomial_protocol(_a(refs))
    if change is not None:
        change(body)
    return body


def _invalid(world: DesignWorld, body: Doc) -> tuple[str, str | None]:
    found = refusal(lambda: world.protocol(body))
    assert found.kind == "invalid", (found.kind, found.code, found.pointer)
    return found.code, found.pointer


def _descriptive_interval(body: Doc) -> None:
    body["interval_plans"][0].update(
        method="none_descriptive", confidence_level=None, alpha=None, tail="none",
        variance_basis="not_applicable", independence_evidence_refs=[],
    )  # fmt: skip


# --- a descriptive-only scope (M4) -------------------------------------------------------------


def _descriptive_scope(body: Doc) -> None:
    body["sampling_designs"][1]["claim_scope"] = "descriptive_only"


def test_a_descriptive_scope_refuses_a_bootstrap_interval(
    world: DesignWorld, study_refs: Doc
) -> None:
    assert _invalid(world, _a(study_refs, _descriptive_scope)) == (
        "inference_on_descriptive_scope",
        "/interval_plans/0/method",
    )


def test_a_descriptive_scope_refuses_an_exact_binomial_interval(
    world: DesignWorld, study_refs: Doc
) -> None:
    assert _invalid(world, _binomial(study_refs, _descriptive_scope)) == (
        "inference_on_descriptive_scope",
        "/interval_plans/0/method",
    )


def test_a_descriptive_scope_refuses_a_power_claim(world: DesignWorld, study_refs: Doc) -> None:
    def power_only(body: Doc) -> None:
        _descriptive_scope(body)
        _descriptive_interval(body)
        body["multiplicity"]["allocations"] = []  # a family with nothing inferential to spend

    assert _invalid(world, _binomial(study_refs, power_only)) == (
        "inference_on_descriptive_scope",
        "/power/0/estimand_id",
    )


def test_a_descriptive_scope_keeps_descriptive_plans(world: DesignWorld, study_refs: Doc) -> None:
    def descriptive(body: Doc) -> None:
        _descriptive_scope(body)
        _descriptive_interval(body)
        body["multiplicity"].update(method="no_inferential_claim", family_alpha=None,
                                    allocations=[])  # fmt: skip

    assert world.protocol(_a(study_refs, descriptive)).lifecycle == "proposed"


def test_a_descriptive_plan_carries_no_tail(world: DesignWorld, study_refs: Doc) -> None:
    def tailed(body: Doc) -> None:
        _descriptive_interval(body)
        body["interval_plans"][0]["tail"] = "upper"
        body["multiplicity"].update(method="no_inferential_claim", family_alpha=None,
                                    allocations=[])  # fmt: skip

    assert _invalid(world, _a(study_refs, tailed)) == (
        "descriptive_has_tail",
        "/interval_plans/0/tail",
    )


def test_a_retrospective_protocol_makes_no_inferential_claim(
    world: DesignWorld, study_refs: Doc
) -> None:
    retrospective = _a(study_refs, lambda b: b.update(temporal_claim="retrospective_descriptive"))
    assert _invalid(world, retrospective) == ("retrospective_inference", "/multiplicity/method")


# --- the exact-binomial interval, its power region and its looks (M5) --------------------------


@pytest.mark.parametrize(
    ("tail", "code"),
    [("two_sided", "binomial_tail_not_one_sided"), ("upper", "binomial_tail_not_power_direction")],
)
def test_a_binomial_interval_is_one_sided_and_reports_its_regions_bound(
    world: DesignWorld, study_refs: Doc, tail: str, code: str
) -> None:
    body = _binomial(study_refs, lambda b: b["interval_plans"][0].update(tail=tail))
    assert _invalid(world, body) == (code, "/interval_plans/0/tail")


def _lower(body: Doc) -> None:
    # reject on 0 events of 2: type I 0.25 under rate 0.5, power 0.765625 under rate 0.125
    body["power"][0].update(alternative_rate=0.125, rejection_counts=[0])


def test_an_error_rate_upper_bound_decides_a_lower_region(
    world: DesignWorld, study_refs: Doc
) -> None:
    """The packet's headline case (prose 11 §3: "With zero errors, upper bound is
    1-alpha^(1/n)"): an error rate shown below its null by a one-sided upper bound is a lower
    rejection region, written ``tail: upper``; a lower bound cannot decide it."""

    def upper(body: Doc) -> None:
        _lower(body)
        body["interval_plans"][0]["tail"] = "upper"

    assert world.protocol(_binomial(study_refs, upper)).lifecycle == "proposed"
    assert _invalid(world, _binomial(study_refs, _lower)) == (
        "binomial_tail_not_power_direction",
        "/interval_plans/0/tail",
    )


def test_a_useful_yield_lower_bound_decides_an_upper_region(
    world: DesignWorld, study_refs: Doc
) -> None:
    """Prose 11 §3's "useful-yield lower bound": many events reject a low null (the fixture's
    upper region, reject on 2 of 2), written ``tail: lower``."""
    body = _binomial(study_refs)
    assert (body["power"][0]["rejection_counts"], body["interval_plans"][0]["tail"]) == (
        [2],
        "lower",
    )
    assert world.protocol(body).lifecycle == "proposed"


def test_no_final_look_comes_before_the_power_n(world: DesignWorld, study_refs: Doc) -> None:
    early = _binomial(study_refs, lambda b: b["stopping"]["looks"][0].update(after_units=1))
    assert _invalid(world, early) == ("final_look_before_power_n", "/stopping/looks/0/after_units")

    def harm_first(body: Doc) -> None:
        final = body["stopping"]["looks"][0]
        body["stopping"]["looks"].insert(
            0, dict(final, look_id="harm", after_units=1, purpose="harm_only")
        )

    assert world.protocol(_binomial(study_refs, harm_first)).lifecycle == "proposed"


def test_a_look_carries_only_its_modes_basis(world: DesignWorld, study_refs: Doc) -> None:
    body = _a(study_refs, lambda b: b["stopping"]["looks"][0].update(at="1999-01-01T00:00:00Z"))
    assert _invalid(world, body) == ("look_basis_not_mode", "/stopping/looks/0/at")


def test_exact_binomial_needs_independent_bernoulli_units(
    world: DesignWorld, study_refs: Doc
) -> None:
    def clustered(body: Doc) -> None:
        body["sampling_designs"][1]["selection_method"] = "stratified_cluster_probability"

    assert _invalid(world, _binomial(study_refs, clustered)) == (
        "binomial_units_not_independent",
        "/interval_plans/0/method",
    )


# --- a grouped bootstrap's groups (review MINOR-4 (v)) -----------------------------------------


@pytest.mark.parametrize(
    ("dimension", "change"),
    [
        ("copy_cluster", None),  # every copy_cluster_id is null
        ("source_cycle", None),  # no opportunity member carries it
        ("publisher_lineage", lambda b: b["opportunities"][U2].update(publisher_lineage_id=None)),
    ],
)
def test_a_grouped_bootstrap_resamples_only_carried_groups(
    world: DesignWorld,
    study_refs: Doc,
    dimension: str,
    change: Callable[[Doc], Any] | None,
) -> None:
    def grouped(body: Doc) -> None:
        body["interval_plans"][0]["grouping_dimensions"] = [dimension]
        if change is not None:
            change(body)

    assert _invalid(world, _a(study_refs, grouped)) == (
        "grouping_dimension_not_carried",
        "/interval_plans/0/grouping_dimensions/0",
    )


@pytest.mark.parametrize(
    ("dimension", "change"),
    [
        ("copy_cluster", None),
        ("source_cycle", None),
        ("publisher_lineage", lambda b: b["opportunities"][U2].update(publisher_lineage_id=None)),
    ],
)
def test_an_exact_binomial_plan_groups_only_by_what_every_row_states(
    world: DesignWorld,
    study_refs: Doc,
    dimension: str,
    change: Callable[[Doc], Any] | None,
) -> None:
    """Stated by no row, carried by no member, or missing on one row only: no actual evidence of
    independent units under that plan (ADR-264 §4)."""

    def grouped(body: Doc) -> None:
        body["interval_plans"][0]["grouping_dimensions"] = ["sampling_unit", dimension]
        if change is not None:
            change(body)

    assert _invalid(world, _binomial(study_refs, grouped)) == (
        "grouping_dimension_not_carried",
        "/interval_plans/0/grouping_dimensions/1",
    )


def test_a_row_the_estimand_does_not_read_may_leave_its_dimension_out(
    world: DesignWorld, study_refs: Doc
) -> None:
    body = _binomial(
        study_refs, lambda b: b["opportunities"][DEV].update(publisher_lineage_id=None)
    )
    assert world.protocol(body).lifecycle == "proposed"


def test_a_grouped_bootstrap_on_carried_groups_is_kept(world: DesignWorld, study_refs: Doc) -> None:
    def grouped(body: Doc) -> None:
        body["interval_plans"][0]["grouping_dimensions"] = ["publisher_lineage", "sampling_unit"]

    assert world.protocol(_a(study_refs, grouped)).lifecycle == "proposed"


# --- declared precision and the recomputed target (L3, review MINOR-5) -------------------------


def _declared(refs: Doc, **changes: Any) -> Doc:
    return _binomial(refs, lambda b: b["power"][0].update(changes))


def test_declared_power_written_to_six_places_agrees_only_at_six(
    world: DesignWorld, study_refs: Doc
) -> None:
    # recomputed power 0.984375 ** 2 = 0.968994140625; 1.000000 is written to six places
    body = _declared(
        study_refs, alternative_rate=0.984375, meaningful_difference=0.484375,
        achieved_power=Decimal("1.000000"),
    )  # fmt: skip
    assert _invalid(world, body) == ("power_not_recomputed", "/power/0/achieved_power")


@pytest.mark.parametrize(
    ("declared", "kept"),
    [(Decimal("0.3"), True), (Decimal("0.30"), False), (Decimal("0.2500"), True)],
)
def test_trailing_zeros_are_written_precision(
    world: DesignWorld, study_refs: Doc, declared: Decimal, kept: bool
) -> None:
    # recomputed type I error 0.25: within half a unit of 0.3, never of 0.30
    body = _declared(study_refs, achieved_type_i_error=declared)
    if kept:
        assert world.protocol(body).lifecycle == "proposed"
    else:
        assert _invalid(world, body) == (
            "type_i_error_not_recomputed",
            "/power/0/achieved_type_i_error",
        )


def test_the_target_is_judged_on_the_recomputed_power(world: DesignWorld, study_refs: Doc) -> None:
    """Reading (d): a declared 0.8 agrees with the recomputed 0.765625 (within 0.05, half a unit
    in its one written place), but the 0.78 target is judged on 0.765625, so it is not met."""
    agreed = _declared(study_refs, achieved_power=Decimal("0.8"), target_power=0.75)
    assert world.protocol(agreed).lifecycle == "proposed"
    missed = _declared(study_refs, achieved_power=Decimal("0.8"), target_power=Decimal("0.78"))
    assert _invalid(world, missed) == ("power_below_target", "/power/0/target_power")
    beyond = _declared(study_refs, achieved_power=Decimal("0.82"))
    assert _invalid(world, beyond) == ("power_not_recomputed", "/power/0/achieved_power")


# --- a power n counts the frame's independent groups (ADR-262 §3) -------------------------------


@pytest.mark.parametrize(
    "sources",
    [
        {"u1": ("s-1",), "u2": ("s-1",)},
        {"u1": ("s-1",), "u2": ("s-2",), "challenge": ("s-1", "s-2")},
    ],
    ids=["shared", "through a row of another role"],
)
def test_rows_that_share_a_source_are_no_two_power_units(
    world: DesignWorld, sources: dict[str, tuple[str, ...]]
) -> None:
    """u1 and u2 keep two split group keys, but the frame's own grouping makes them one group."""
    refs = world.study(**s.over_sources(**sources))
    assert _invalid(world, _binomial(refs)) == (
        "power_n_exceeds_independent_groups",
        "/power/0/planned_independent_n",
    )
    # The same rows with no power claim are accepted: only the claimed n is wrong.
    assert world.protocol(_a(refs)).lifecycle == "proposed"


def test_exactly_the_groups_the_rows_are_can_be_planned(world: DesignWorld) -> None:
    refs = world.study(**s.over_sources(u1=("s-1",), u2=("s-2",), challenge=("s-3", "s-4")))
    assert world.protocol(_binomial(refs)).lifecycle == "proposed"


# --- the exact-power work bound (L5) -----------------------------------------------------------


def test_the_power_work_bound_is_judged_first(world: DesignWorld, study_refs: Doc) -> None:
    def costly(body: Doc) -> None:
        body["power"][0]["planned_independent_n"] = 10**6  # 4 bits of denominator each
        body["opportunities"][U1]["analysis_weight"] = 10  # a body error the bound precedes
        # a later plan: the refusal names the plan that crosses the bound (ADR-231 §6)
        body["power"].append({"method": "descriptive_no_power_claim", "reason": "a later plan"})

    body = s.rebind(
        _binomial(study_refs, costly),
        {**study_refs, "frame": dict(study_refs["frame"], digest="0" * 64)},  # an unknown frame
    )
    assert _invalid(world, body) == (
        "power_recomputation_unbounded",
        "/power/0/planned_independent_n",
    )


def test_the_power_work_bound_is_a_total_across_plans(world: DesignWorld, study_refs: Doc) -> None:
    n = 20_000  # 80 000 bits: within the 131 072-bit bound alone, beyond it twice
    one = _binomial(study_refs, lambda b: b["power"][0].update(planned_independent_n=n))
    assert _invalid(world, one)[0] == "power_n_exceeds_independent_groups"

    def twice(body: Doc) -> None:
        body["power"][0]["planned_independent_n"] = n
        body["power"].append(dict(body["power"][0]))

    assert _invalid(world, _binomial(study_refs, twice)) == (
        "power_recomputation_unbounded",
        "/power/1/planned_independent_n",
    )


# --- each estimand reads exactly its role in its design (review M23, M24, M25) -----------------


def test_an_estimand_ignores_another_roles_rows_in_its_design(
    world: DesignWorld, study_refs: Doc
) -> None:
    def calibration_in_sample(body: Doc) -> None:
        body["sampling_designs"][1]["analytic_roles"] = ["calibration", "untouched_representative"]
        body["opportunities"][CAL].update(
            sampling_design_id="sample", inclusion_probability=Decimal("0.5"), analysis_weight=2
        )

    # the calibration row's weight 2 is not one of the untouched estimand's equal weights
    assert world.protocol(_binomial(study_refs, calibration_in_sample)).lifecycle == "proposed"


def test_an_estimand_ignores_its_roles_rows_in_another_design(
    world: DesignWorld, study_refs: Doc
) -> None:
    def second_sample(body: Doc) -> None:
        body["sampling_designs"].append(dict(body["sampling_designs"][1], design_id="sample-2"))
        body["opportunities"][U2]["sampling_design_id"] = "sample-2"

    # only u1 is in the estimand's design: one independent group, never two
    assert _invalid(world, _binomial(study_refs, second_sample)) == (
        "power_n_exceeds_independent_groups",
        "/power/0/planned_independent_n",
    )


def test_a_protected_group_never_crosses_partitions_within_a_role(
    world: DesignWorld, study_refs: Doc
) -> None:
    def shared(body: Doc) -> None:
        body["opportunities"][CAL]["analytic_role"] = "development"
        for row in (DEV, CAL):  # training and development partitions
            body["opportunities"][row]["copy_cluster_id"] = "shared"

    assert _invalid(world, _a(study_refs, shared)) == (
        "group_crosses_partitions",
        f"/opportunities/{CAL}/copy_cluster_id",
    )
