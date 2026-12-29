"""The methodological rules of a ``StudyProtocolV1`` that need only its own body (EVAL01B, ADR-230).

``method_problems`` is the SP-AUTHOR gate's body half (E201 ``x-study-protocol`` ``guard_order``
and ``x-study-enforcement`` ``SP-AUTHOR``: ``weight_design_consistency``,
``unique_complete_opportunity_rows`` (uniqueness; completeness against the frozen frame is
``study_frame``), ``role_partition_group_consistency`` and
``typed_estimand_interval_alpha_stopping_power_consistency``). It raises
``DesignRefusal("invalid", <code>, <pointer>)`` (422) at the first violated rule, in the order
the module lists them. Every comparison is exact (``Fraction`` of the exact decoded values): a
weight is exactly ``1/pi``, an interval's alpha is exactly ``1 - confidence_level`` and exactly its
allocated alpha, an exact-binomial power plan's rejection sums are recomputed exactly.

``protocol_blockers`` names what the protocol leaves undecided or ineligible: a null stopping cap
or count, a grouped bootstrap without its seed or resamples, an untouched-representative
opportunity that is exposed, has exposure provenance or an unknown exposure. A protocol with a
blocker is recorded and kept a ``draft``; it disables the act that depends on it (the run's
SP-RUN, a claim), never the saving of the draft (deliverable 2: nothing defaults).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from fractions import Fraction
from math import comb
from typing import Any, Final

from .documents import same
from .records import DesignRefusal
from .study_documents import parse_instant
from .vocabulary import CHALLENGE, INFERENTIAL_METHODS, PROTECTED_GROUPS, UNTOUCHED

# The exact recomputation of an exact-binomial power plan works on integers of about
# ``n * log2(denominator)`` bits; a plan beyond this many bits is refused rather than computed
# (a work bound of the recomputation, not a methodological limit or a default; ADR-230 §5).
EXACT_POWER_BITS: Final = 1 << 22

_DESIGN_RULES: Final = {
    # design: (selection methods, weight rule, permitted claim scopes)
    "finite_census": (
        frozenset({"complete_enumeration"}),
        "unit_census",
        frozenset({"finite_frame_only", "descriptive_only"}),
    ),
    "probability_sample": (
        frozenset({"independent_bernoulli", "stratified_cluster_probability"}),
        "inverse_inclusion_probability",
        frozenset({"sampled_population", "descriptive_only"}),
    ),
    "purposive_challenge": (
        frozenset({"purposive_selection"}),
        "none_descriptive",
        frozenset({"descriptive_only"}),
    ),
}
_ESTIMATOR_DESIGNS: Final = {
    "census_ratio": frozenset({"finite_census"}),
    "hajek_ipw_ratio": frozenset({"probability_sample"}),
    "horvitz_thompson_total": frozenset({"probability_sample"}),
    "descriptive_only": frozenset({"finite_census", "probability_sample", "purposive_challenge"}),
}
_VARIANCE: Final = {
    "none_descriptive": "not_applicable",
    "finite_census_bounds": "not_applicable",
    "exact_binomial_independent": "independent_units",
    "grouped_design_bootstrap": "sampling_design_clusters",
}


def _fail(code: str, pointer: str) -> DesignRefusal:
    return DesignRefusal("invalid", code, pointer)


def exact(value: Decimal | int) -> Fraction:
    """The exact rational of a decoded number."""
    return Fraction(value)


def _unique(items: Sequence[Mapping[str, Any]], member: str, pointer: str, code: str) -> None:
    seen: set[Any] = set()
    for index, item in enumerate(items):
        if item[member] in seen:
            raise _fail(code, f"{pointer}/{index}/{member}")
        seen.add(item[member])


# --- weights, designs, roles and groups ------------------------------------------------------


def _designs(body: Mapping[str, Any]) -> dict[str, tuple[int, Mapping[str, Any]]]:
    designs: dict[str, tuple[int, Mapping[str, Any]]] = {}
    for index, design in enumerate(body["sampling_designs"]):
        pointer = f"/sampling_designs/{index}"
        if design["design_id"] in designs:
            raise _fail("design_duplicate", f"{pointer}/design_id")
        selections, weight_rule, scopes = _DESIGN_RULES[design["design"]]
        if design["selection_method"] not in selections:
            raise _fail("selection_method_not_design", f"{pointer}/selection_method")
        if design["weight_rule"] != weight_rule:
            raise _fail("weight_rule_not_design", f"{pointer}/weight_rule")
        if design["claim_scope"] not in scopes:
            # A finite census never becomes a sampled-population claim; a purposive challenge
            # is descriptive only.
            raise _fail("claim_scope_not_design", f"{pointer}/claim_scope")
        roles = design["analytic_roles"]
        if len(set(roles)) != len(roles):
            raise _fail("role_duplicate", f"{pointer}/analytic_roles")
        if (design["design"] == "purposive_challenge") != (CHALLENGE in roles) or (
            CHALLENGE in roles and len(roles) != 1
        ):
            # A purposive challenge is its own design and role: it never shares a design (and
            # so an estimand) with a representative role.
            raise _fail("challenge_design_not_separate", f"{pointer}/analytic_roles")
        if design["frame_ref"] != body["frame_ref"]:
            raise _fail("frame_differs", f"{pointer}/frame_ref")
        designs[design["design_id"]] = (index, design)
    return designs


def _weights(body: Mapping[str, Any], designs: Mapping[str, tuple[int, Mapping[str, Any]]]) -> None:
    for index, row in enumerate(body["opportunities"]):
        pointer = f"/opportunities/{index}"
        found = designs.get(row["sampling_design_id"])
        if found is None:
            raise _fail("sampling_design_unknown", f"{pointer}/sampling_design_id")
        design = found[1]
        if row["analytic_role"] not in design["analytic_roles"]:
            raise _fail("role_not_in_design", f"{pointer}/analytic_role")
        pi, weight = row["inclusion_probability"], row["analysis_weight"]
        if design["design"] == "purposive_challenge":
            if pi is not None:
                raise _fail("challenge_has_probability", f"{pointer}/inclusion_probability")
            if weight is not None:
                raise _fail("challenge_has_weight", f"{pointer}/analysis_weight")
            continue
        if pi is None:
            raise _fail("inclusion_probability_missing", f"{pointer}/inclusion_probability")
        if weight is None:
            raise _fail("analysis_weight_missing", f"{pointer}/analysis_weight")
        if design["design"] == "finite_census" and exact(pi) != 1:
            raise _fail("census_probability_not_one", f"{pointer}/inclusion_probability")
        if exact(weight) * exact(pi) != 1:
            raise _fail("weight_not_inverse_probability", f"{pointer}/analysis_weight")


def _groups(body: Mapping[str, Any]) -> None:
    """No protected group spans two analytic roles or two physical partitions."""
    for member in PROTECTED_GROUPS:
        held: dict[str, tuple[str, str]] = {}
        for index, row in enumerate(body["opportunities"]):
            group = row[member]
            if group is None:
                continue
            placed = (row["analytic_role"], row["physical_partition"])
            first = held.setdefault(group, placed)
            if first[0] != placed[0]:
                raise _fail("group_crosses_roles", f"/opportunities/{index}/{member}")
            if first[1] != placed[1]:
                raise _fail("group_crosses_partitions", f"/opportunities/{index}/{member}")


# --- estimands and intervals -----------------------------------------------------------------


def _estimand_rows(body: Mapping[str, Any], estimand: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The opportunities an estimand reads: exactly its role in exactly its design (a
    challenge row never enters an untouched estimate, whatever its physical partition)."""
    return [
        row
        for row in body["opportunities"]
        if row["analytic_role"] == estimand["analytic_role"]
        and row["sampling_design_id"] == estimand["sampling_design_id"]
    ]


def _estimands(
    body: Mapping[str, Any], designs: Mapping[str, tuple[int, Mapping[str, Any]]]
) -> dict[str, tuple[int, Mapping[str, Any]]]:
    estimands: dict[str, tuple[int, Mapping[str, Any]]] = {}
    for index, estimand in enumerate(body["estimands"]):
        pointer = f"/estimands/{index}"
        if estimand["estimand_id"] in estimands:
            raise _fail("estimand_duplicate", f"{pointer}/estimand_id")
        if estimand["frame_ref"] != body["frame_ref"]:
            raise _fail("frame_differs", f"{pointer}/frame_ref")
        found = designs.get(estimand["sampling_design_id"])
        if found is None:
            raise _fail("sampling_design_unknown", f"{pointer}/sampling_design_id")
        design = found[1]
        if estimand["analytic_role"] not in design["analytic_roles"]:
            raise _fail("role_not_in_design", f"{pointer}/analytic_role")
        if design["design"] not in _ESTIMATOR_DESIGNS[estimand["estimator"]]:
            raise _fail("estimator_not_design", f"{pointer}/estimator")
        if not _estimand_rows(body, estimand):
            raise _fail("estimand_rows_empty", pointer)
        estimands[estimand["estimand_id"]] = (index, estimand)
    return estimands


def _binomial_problem(
    body: Mapping[str, Any],
    estimand: Mapping[str, Any],
    design: Mapping[str, Any],
) -> str | None:
    """Why an estimand is not of unweighted independent identically distributed binary units
    (``None``: it is), the only case an exact-binomial interval or power applies to."""
    if estimand["outcome_coding"] == "numeric_measure":
        return "binomial_outcome_not_binary"
    if design["design"] != "probability_sample" or design["claim_scope"] != "sampled_population":
        # A finite census bounds its own frame (never a wider-population confidence claim);
        # a purposive challenge is descriptive.
        return "binomial_design_not_sample"
    if design["selection_method"] != "independent_bernoulli":
        return "binomial_units_not_independent"
    if estimand["estimator"] != "hajek_ipw_ratio":
        return "binomial_estimator_not_ratio"
    weights = {exact(row["analysis_weight"]) for row in _estimand_rows(body, estimand)}
    if len(weights) != 1:
        return "binomial_weights_unequal"
    return None


def _intervals(
    body: Mapping[str, Any],
    designs: Mapping[str, tuple[int, Mapping[str, Any]]],
    estimands: Mapping[str, tuple[int, Mapping[str, Any]]],
) -> dict[str, list[int]]:
    """Each estimand's inferential plan indexes (every estimand has at least one plan)."""
    planned: dict[str, list[int]] = {e: [] for e in estimands}
    inferential: dict[str, list[int]] = {e: [] for e in estimands}
    for index, plan in enumerate(body["interval_plans"]):
        pointer = f"/interval_plans/{index}"
        found = estimands.get(plan["estimand_id"])
        if found is None:
            raise _fail("estimand_unknown", f"{pointer}/estimand_id")
        estimand = found[1]
        design = designs[estimand["sampling_design_id"]][1]
        method = plan["method"]
        planned[plan["estimand_id"]].append(index)
        if plan["variance_basis"] != _VARIANCE[method]:
            raise _fail("variance_basis_not_method", f"{pointer}/variance_basis")
        if method not in INFERENTIAL_METHODS:
            # Descriptive output and finite-census identification bounds carry no confidence.
            for member in ("confidence_level", "alpha"):
                if plan[member] is not None:
                    raise _fail("descriptive_has_confidence", f"{pointer}/{member}")
            if plan["tail"] != "none":
                raise _fail("descriptive_has_tail", f"{pointer}/tail")
            if method == "finite_census_bounds" and estimand["estimator"] != "census_ratio":
                raise _fail("census_bounds_not_census", f"{pointer}/method")
            continue
        if estimand["estimator"] == "descriptive_only":
            raise _fail("inference_on_descriptive_estimand", f"{pointer}/method")
        for member in ("confidence_level", "alpha"):
            if plan[member] is None:
                raise _fail("inference_without_confidence", f"{pointer}/{member}")
        if exact(plan["alpha"]) != 1 - exact(plan["confidence_level"]):
            raise _fail("alpha_not_confidence_complement", f"{pointer}/alpha")
        if plan["tail"] == "none":
            raise _fail("inference_without_tail", f"{pointer}/tail")
        if method == "exact_binomial_independent":
            problem = _binomial_problem(body, estimand, design)
            if problem is not None:
                raise _fail(problem, f"{pointer}/method")
            if not plan["independence_evidence_refs"]:
                raise _fail(
                    "independence_evidence_missing", f"{pointer}/independence_evidence_refs"
                )
        elif design["design"] != "probability_sample" or estimand["estimator"] == "census_ratio":
            # A grouped design bootstrap resamples the sampled groups of a probability design.
            raise _fail("bootstrap_design_not_sample", f"{pointer}/method")
        inferential[plan["estimand_id"]].append(index)
    for estimand_id, (index, _) in estimands.items():
        if not planned[estimand_id]:
            raise _fail("estimand_without_interval_plan", f"/estimands/{index}")
    return inferential


# --- multiplicity, looks and stopping --------------------------------------------------------


def _looks(body: Mapping[str, Any]) -> dict[str, tuple[int, Mapping[str, Any]]]:
    stopping = body["stopping"]
    frozen = parse_instant(body["frozen_at"])
    looks: dict[str, tuple[int, Mapping[str, Any]]] = {}
    basis = "after_units" if stopping["mode"] == "fixed_n" else "at"
    previous: Any = None
    for index, look in enumerate(stopping["looks"]):
        pointer = f"/stopping/looks/{index}"
        if look["look_id"] in looks:
            raise _fail("look_duplicate", f"{pointer}/look_id")
        value = look[basis]
        if value is None:
            raise _fail("look_basis_missing", f"{pointer}/{basis}")
        moment = value if basis == "after_units" else parse_instant(value)
        if previous is not None and not moment > previous:
            raise _fail("looks_not_ordered", f"{pointer}/{basis}")
        if basis == "at" and not moment > frozen:
            raise _fail("look_before_freeze", f"{pointer}/at")
        planned, end = stopping["planned_units"], stopping["end_at"]
        if basis == "after_units" and planned is not None and moment > planned:
            raise _fail("look_after_planned_units", f"{pointer}/after_units")
        if basis == "at" and end is not None and moment > parse_instant(end):
            raise _fail("look_after_end", f"{pointer}/at")
        previous = moment
        looks[look["look_id"]] = (index, look)
    if stopping["maximum_cash_minor"] is not None and stopping["currency"] is None:
        raise _fail("currency_required", "/stopping/currency")
    if stopping["end_at"] is not None and not parse_instant(stopping["end_at"]) > frozen:
        raise _fail("end_before_freeze", "/stopping/end_at")
    return looks


def _multiplicity(
    body: Mapping[str, Any],
    estimands: Mapping[str, tuple[int, Mapping[str, Any]]],
    inferential: Mapping[str, list[int]],
    looks: Mapping[str, tuple[int, Mapping[str, Any]]],
) -> dict[str, set[Fraction]]:
    """Each inferential estimand's allocated alphas (one per final look)."""
    plan = body["multiplicity"]
    allocations = plan["allocations"]
    finals = [name for name, (_, look) in looks.items() if look["purpose"] == "final_inference"]
    claimed = {e for e, plans in inferential.items() if plans}
    if plan["method"] == "no_inferential_claim":
        if plan["family_alpha"] is not None:
            raise _fail("family_alpha_without_inference", "/multiplicity/family_alpha")
        if allocations:
            raise _fail("allocations_without_inference", "/multiplicity/allocations")
        if claimed:
            index = inferential[sorted(claimed)[0]][0]
            raise _fail("inference_without_multiplicity", f"/interval_plans/{index}/method")
        return {}
    if plan["family_alpha"] is None:
        raise _fail("family_alpha_missing", "/multiplicity/family_alpha")
    family = exact(plan["family_alpha"])
    allocated: dict[str, set[Fraction]] = {}
    seen: set[tuple[str, str]] = set()
    total = Fraction(0)
    for index, allocation in enumerate(allocations):
        pointer = f"/multiplicity/allocations/{index}"
        if allocation["estimand_id"] not in claimed:
            raise _fail("allocation_estimand_not_inferential", f"{pointer}/estimand_id")
        look = looks.get(allocation["look_id"])
        if look is None:
            raise _fail("allocation_look_unknown", f"{pointer}/look_id")
        if look[1]["purpose"] != "final_inference":
            # Harm-only monitoring never spends alpha: it can stop for harm, never succeed.
            raise _fail("allocation_on_harm_look", f"{pointer}/look_id")
        key = (allocation["estimand_id"], allocation["look_id"])
        if key in seen:
            raise _fail("allocation_duplicate", pointer)
        seen.add(key)
        alpha = exact(allocation["alpha"])
        if alpha * len(allocations) > family:
            raise _fail("allocation_exceeds_bonferroni_share", f"{pointer}/alpha")
        total += alpha
        allocated.setdefault(allocation["estimand_id"], set()).add(alpha)
    if total > family:
        raise _fail("allocations_exceed_family_alpha", "/multiplicity/allocations")
    for estimand_id in sorted(claimed):
        for look_id in finals:
            if (estimand_id, look_id) not in seen:
                index = estimands[estimand_id][0]
                raise _fail("inference_look_unallocated", f"/estimands/{index}")
    for estimand_id, plans in inferential.items():
        for index in plans:
            alpha = exact(body["interval_plans"][index]["alpha"])
            if allocated.get(estimand_id) != {alpha}:
                raise _fail("alpha_not_allocated_alpha", f"/interval_plans/{index}/alpha")
    return allocated


# --- power -----------------------------------------------------------------------------------


def tail_probability(n: int, rate: Fraction, counts: Sequence[int]) -> Fraction:
    """The exact probability that a binomial(``n``, ``rate``) count falls in ``counts`` (a
    contiguous run of counts, which the caller guarantees)."""
    if rate == 0:
        return Fraction(1 if 0 in counts else 0)
    if rate == 1:
        return Fraction(1 if n in counts else 0)
    a, b = rate.numerator, rate.denominator
    low = min(counts)
    # term_k = C(n, k) a^k (b - a)^(n - k); the sum over the run, over b^n.
    term = comb(n, low) * a**low * (b - a) ** (n - low)
    total = 0
    for k in range(low, max(counts) + 1):
        total += term
        if k < n:
            term = term * (n - k) * a // ((k + 1) * (b - a))
    return Fraction(total, b**n)


def _declared_precision(value: Decimal | int) -> Fraction:
    """Half a unit in the last place of a declared number, as it was written: a decimal
    literal's own digits, a binary float's shortest round-trip form."""
    if type(value) is int:
        return Fraction(0)  # a JSON integer is written exactly
    number = Decimal(value)
    try:
        as_float = float(number)
        if Decimal(as_float) == number:
            number = Decimal(repr(as_float))
    except OverflowError:  # pragma: no cover - decoded values are within [0, 1]
        pass
    exponent = number.as_tuple().exponent
    assert isinstance(exponent, int)
    return Fraction(1, 2) * Fraction(10) ** exponent


def _agrees(declared: Decimal | int, computed: Fraction) -> bool:
    """Whether a declared probability is the recomputed one at the precision it was written."""
    return abs(exact(declared) - computed) <= _declared_precision(declared)


def _power(
    body: Mapping[str, Any],
    designs: Mapping[str, tuple[int, Mapping[str, Any]]],
    estimands: Mapping[str, tuple[int, Mapping[str, Any]]],
    allocated: Mapping[str, set[Fraction]],
) -> None:
    for index, plan in enumerate(body["power"]):
        pointer = f"/power/{index}"
        if plan["method"] == "descriptive_no_power_claim":
            continue
        if body["multiplicity"]["method"] != "fixed_bonferroni":
            raise _fail("power_without_multiplicity", f"{pointer}/method")
        found = estimands.get(plan["estimand_id"])
        if found is None:
            raise _fail("estimand_unknown", f"{pointer}/estimand_id")
        estimand = found[1]
        design = designs[estimand["sampling_design_id"]][1]
        problem = _binomial_problem(body, estimand, design)
        if problem is not None:
            raise _fail(problem, f"{pointer}/estimand_id")
        alpha = exact(plan["alpha"])
        if allocated.get(plan["estimand_id"]) != {alpha}:
            raise _fail("power_alpha_not_allocated", f"{pointer}/alpha")
        null, alternative = exact(plan["null_rate"]), exact(plan["alternative_rate"])
        if exact(plan["meaningful_difference"]) != abs(alternative - null):
            raise _fail("meaningful_difference_not_rates", f"{pointer}/meaningful_difference")
        n = plan["planned_independent_n"]
        rows = _estimand_rows(body, estimand)
        if n > len({row["dependence_group_id"] for row in rows}):
            # Independent units are independent groups of the estimand's own opportunities.
            raise _fail("power_n_exceeds_independent_groups", f"{pointer}/planned_independent_n")
        planned = body["stopping"]["planned_units"]
        if planned is not None and n > planned:
            raise _fail("power_n_exceeds_planned_units", f"{pointer}/planned_independent_n")
        counts = plan["rejection_counts"]
        if len(set(counts)) != len(counts):
            raise _fail("rejection_counts_not_unique", f"{pointer}/rejection_counts")
        if max(counts) > n:
            raise _fail("rejection_count_out_of_range", f"{pointer}/rejection_counts")
        ordered = sorted(counts)
        upper = alternative > null
        expected = list(range(ordered[0], n + 1)) if upper else list(range(0, ordered[-1] + 1))
        if ordered != expected:
            # The region is the tail in the alternative's direction (a one-sided single-rate
            # test: never a paired or two-arm difference).
            raise _fail("rejection_region_not_directional_tail", f"{pointer}/rejection_counts")
        bits = n * max(null.denominator.bit_length(), alternative.denominator.bit_length())
        if bits > EXACT_POWER_BITS:
            raise _fail("power_recomputation_unbounded", f"{pointer}/planned_independent_n")
        type_i = tail_probability(n, null, ordered)
        if type_i > alpha:
            raise _fail("rejection_region_exceeds_alpha", f"{pointer}/rejection_counts")
        if not _agrees(plan["achieved_type_i_error"], type_i):
            raise _fail("type_i_error_not_recomputed", f"{pointer}/achieved_type_i_error")
        achieved = tail_probability(n, alternative, ordered)
        if not _agrees(plan["achieved_power"], achieved):
            raise _fail("power_not_recomputed", f"{pointer}/achieved_power")
        if achieved < exact(plan["target_power"]):
            raise _fail("power_below_target", f"{pointer}/target_power")


# --- time ------------------------------------------------------------------------------------


def _times(body: Mapping[str, Any]) -> None:
    frozen = parse_instant(body["frozen_at"])
    if parse_instant(body["candidate_selection_at"]) > frozen:
        raise _fail("candidate_selection_after_freeze", "/candidate_selection_at")
    first = body["first_outcome_exposure_at"]
    if first is not None:
        moment = parse_instant(first)
        if not (moment > frozen and moment > parse_instant(body["candidate_selection_at"])):
            # Protocol freeze and candidate selection precede the first outcome exposure.
            raise _fail("outcome_exposed_before_freeze", "/first_outcome_exposure_at")
    if body["expires_at"] is not None and not parse_instant(body["expires_at"]) > frozen:
        raise _fail("expires_before_freeze", "/expires_at")


def _retrospective(body: Mapping[str, Any]) -> None:
    """A retrospective protocol is descriptive: it makes no confidence or power claim."""
    if body["temporal_claim"] != "retrospective_descriptive":
        return
    if body["multiplicity"]["method"] != "no_inferential_claim":
        raise _fail("retrospective_inference", "/multiplicity/method")
    for index, plan in enumerate(body["power"]):
        if plan["method"] != "descriptive_no_power_claim":
            raise _fail("retrospective_inference", f"/power/{index}/method")


def _candidates(body: Mapping[str, Any]) -> None:
    """Every candidate is an exact versioned artifact, named once (no inference or execution
    authority follows from the reference: the run owner resolves it)."""
    seen: list[Mapping[str, Any]] = []
    for index, candidate in enumerate(body["candidate_artifact_refs"]):
        pointer = f"/candidate_artifact_refs/{index}"
        if "digest" not in candidate:
            raise _fail("candidate_not_exact", pointer)
        if any(same(candidate, earlier) for earlier in seen):
            raise _fail("candidate_duplicate", pointer)
        seen.append(candidate)


def method_problems(body: Mapping[str, Any]) -> None:
    """Raise at the first violated body rule (module docstring); return when there is none."""
    _candidates(body)
    _unique(body["opportunities"], "opportunity_id", "/opportunities", "opportunity_duplicate")
    designs = _designs(body)
    _weights(body, designs)
    _groups(body)
    estimands = _estimands(body, designs)
    inferential = _intervals(body, designs, estimands)
    looks = _looks(body)
    allocated = _multiplicity(body, estimands, inferential, looks)
    _power(body, designs, estimands, allocated)
    _times(body)
    _retrospective(body)


def protocol_blockers(body: Mapping[str, Any]) -> list[str]:
    """What the protocol leaves undecided or ineligible, each ``<reason>:<pointer>`` (module
    docstring). Empty: nothing in the protocol itself blocks its run."""
    blockers: list[str] = []
    stopping = body["stopping"]
    basis = "planned_units" if stopping["mode"] == "fixed_n" else "end_at"
    for member in (basis, "maximum_cash_minor", "maximum_active_work_seconds"):
        if stopping[member] is None:
            blockers.append(f"undefined:/stopping/{member}")
    for index, plan in enumerate(body["interval_plans"]):
        if plan["method"] == "grouped_design_bootstrap":
            for member in ("bootstrap_resamples", "bootstrap_seed"):
                if plan[member] is None:
                    blockers.append(f"undefined:/interval_plans/{index}/{member}")
    for index, row in enumerate(body["opportunities"]):
        if row["analytic_role"] != UNTOUCHED:
            continue
        exposure = row["exposure"]
        if exposure["state"] == "unknown":
            blockers.append(f"untouched_exposure_unknown:/opportunities/{index}/exposure")
        elif (
            exposure["state"] != "unexposed"
            or exposure["first_exposed_at"] is not None
            or exposure["exposure_kind"] != "none"
            or exposure["provenance_refs"]
        ):
            # Never relabeled: the row keeps its role and exposure and blocks the run.
            blockers.append(f"untouched_exposed:/opportunities/{index}/exposure")
    return blockers


def cited_evidence(body: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """Every evidence item the protocol cites, by pointer, in body order."""
    cited: list[tuple[str, Mapping[str, Any]]] = []
    for index, row in enumerate(body["opportunities"]):
        for position, item in enumerate(row["evidence_refs"]):
            cited.append((f"/opportunities/{index}/evidence_refs/{position}", item))
        for position, item in enumerate(row["exposure"]["provenance_refs"]):
            cited.append((f"/opportunities/{index}/exposure/provenance_refs/{position}", item))
    for index, plan in enumerate(body["interval_plans"]):
        for position, item in enumerate(plan["independence_evidence_refs"]):
            cited.append((f"/interval_plans/{index}/independence_evidence_refs/{position}", item))
    for index, plan in enumerate(body["power"]):
        for member in ("development_basis_refs", "independence_evidence_refs"):
            for position, item in enumerate(plan.get(member, ())):
                cited.append((f"/power/{index}/{member}/{position}", item))
    return cited
