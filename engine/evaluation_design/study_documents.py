"""The closed decoder of the E201 ``StudyProtocolV1`` (EVAL01B, ADR-230).

``decode_study_protocol`` accepts exactly the pinned members of ``StudyProtocolV1`` and of the
definitions it names (``StudyProtocolRef``, ``StudySamplingDesign``, ``StudyOpportunity``,
``StudyExposure``, ``StudyEstimand``, ``StudyIntervalPlan``, ``StudyMultiplicityPlan``,
``StudyStoppingPlan``, ``StudyPowerPlan`` and the shared ``Ref``), as the other closed decoders of
this package do (``documents``): a private plain copy, or ``DesignRefusal("invalid", <code>,
<pointer>)`` at the first offending member. Numbers are kept as their exact value
(``exact_number``: an ``int``, or the ``Decimal`` a decimal literal or a binary float exactly is),
never rounded, because the protocol's weights, alphas and power sums are compared exactly. A
``date-time`` is an RFC 3339 instant with an offset (the one validator treats ``format`` as an
annotation; this decoder asserts it, as FUND04's record validator does, ADR-226 §3). The tests
check the decoder against the one schema validator over a registry extended with these
definitions. The relational rules (``x-study-protocol``) are ``study_methods`` and
``study_frame``; nothing here is a default of any weight, alpha, budget or cap: a null stays null.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from typing import Any, Final

from engine.codec import CodecError, encode

from .documents import _Reader, exact_number
from .vocabulary import (
    ANALYTIC_ROLES,
    CLAIM_SCOPES,
    E201,
    ESTIMATORS,
    EXPOSURE_KINDS,
    EXPOSURE_STATES,
    HARM_STOP_RESULT,
    INSUFFICIENT_GROUPS_ACTION,
    INTERVAL_METHODS,
    LIST_MAX,
    LONG,
    LOOK_PURPOSES,
    MULTIPLICITY_METHODS,
    OUTCOME_CODINGS,
    PARTITIONS,
    POWER_CLAIMS,
    PROTOCOL_KIND,
    SAMPLING_DESIGNS,
    SELECTION_METHODS,
    STOPPING_MODES,
    STUDY_GROUPING_DIMENSIONS,
    TAILS,
    TEMPORAL_CLAIMS,
    UNKNOWN_HANDLING,
    UNKNOWN_POLICY,
    VARIANCE_BASES,
    WEIGHT_RULES,
)

_R: Final = _Reader()
_DATE_TIME: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})"
)
_DIGEST: Final = re.compile(r"[a-f0-9]{64}")
_CURRENCY: Final = re.compile(r"[A-Z]{3}")
Number = Decimal | int


_EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)


def instant_of(moment: datetime) -> Fraction:
    """The exact POSIX seconds of an offset-aware ``datetime`` (its microseconds included)."""
    elapsed = moment - _EPOCH
    return Fraction(elapsed.days * 86400 + elapsed.seconds) + Fraction(elapsed.microseconds, 10**6)


def parse_instant(text: str) -> Fraction:
    """The exact POSIX seconds a decoded ``date-time`` names, at its full written precision
    (``datetime`` keeps only microseconds: the fraction is read from the text, never truncated,
    so ``...00.0000009Z`` is after ``...00Z``; ADR-231 §4)."""
    found = _DATE_TIME.fullmatch(text)
    if found is None:
        raise ValueError(f"not an RFC 3339 instant: {text!r}")
    fraction = found.group(1) or ""
    whole = text[: found.start(1)] + text[found.end(1) :] if fraction else text
    moment = datetime.fromisoformat(
        whole.replace("z", "Z").replace("t", "T").replace("Z", "+00:00")
    )
    digits = fraction[1:]
    return instant_of(moment) + (Fraction(int(digits), 10 ** len(digits)) if digits else 0)


def _instant(value: Any, pointer: str) -> str:
    if type(value) is not str or len(value) > 64 or not _DATE_TIME.fullmatch(value):
        raise _R.fail(pointer, "format")
    try:
        parse_instant(value)
    except ValueError:
        raise _R.fail(pointer, "format") from None
    return value


# The decimal scale bound (ADR-232 §1). Every decimal the packet admits is a probability (a
# rate, ``pi``, an alpha, a confidence level, a power or a type I error), a weight (an inverse
# probability) or a difference of two rates. The exact expansion of every finite binary64, which
# is what the one transport carries (D-SEM03A-5), has its last digit at 10^-1074 or coarser and
# its first at 10^308 or finer, so these bounds admit every such value. A decimal outside them is
# refused before any fraction is built: an exponent-form token is short while the fraction it
# names grows with its exponent (``1E-10000000`` is 11 characters and a 33-million-bit integer).
DECIMAL_FINEST_PLACE: Final = -1074
DECIMAL_LARGEST_PLACE: Final = 308


def _scaled(number: Number, pointer: str) -> Number:
    """``number`` if it is an ``int`` or a decimal within the scale bound (its last written
    digit's place at least ``DECIMAL_FINEST_PLACE``, its first at most
    ``DECIMAL_LARGEST_PLACE``), else the closed refusal ``number_exponent_out_of_range``. Only the
    decimal's written exponent and digit count are read, never its value."""
    if isinstance(number, Decimal):
        exponent = number.as_tuple().exponent
        assert isinstance(exponent, int)  # a finite decimal (``exact_number``)
        if exponent < DECIMAL_FINEST_PLACE or number.adjusted() > DECIMAL_LARGEST_PLACE:
            raise _R.fail(pointer, "number_exponent_out_of_range")
    return number


def _kept(number: Number, pointer: str) -> Number:
    """``number`` if the sole codec keeps it exactly (its canonical token is within the codec's
    bound), else the closed refusal ``number_not_kept``: a protocol is recorded only as the codec
    can hash and serve it, never as a 500 at its digest (ADR-231 §4)."""
    try:
        encode(number)
    except CodecError:
        raise _R.fail(pointer, "number_not_kept") from None
    return number


def _maybe_instant(value: Any, pointer: str) -> str | None:
    return None if value is None else _instant(value, pointer)


def _number(
    value: Any,
    pointer: str,
    *,
    above: int | None = None,
    at_least: int | None = None,
    at_most: int | None = None,
) -> Number:
    """A JSON number as its exact value within the declared bounds (``above``: exclusive)."""
    number = exact_number(value)
    if number is None:
        raise _R.fail(pointer, "type")
    _kept(number, pointer)
    _scaled(number, pointer)
    if above is not None and not number > above:
        raise _R.fail(pointer, "exclusive_minimum")
    if at_least is not None and number < at_least:
        raise _R.fail(pointer, "minimum")
    if at_most is not None and number > at_most:
        raise _R.fail(pointer, "maximum")
    return number


def _maybe(decode: Callable[..., Any], value: Any, pointer: str, **bounds: Any) -> Any:
    return None if value is None else decode(value, pointer, **bounds)


def _protocol_ref(value: Any, pointer: str) -> dict[str, str]:
    got = _R.obj(value, pointer, ("schema_uri", "kind", "id", "version", "digest"))
    _R.const(got["schema_uri"], f"{pointer}/schema_uri", E201)
    _R.const(got["kind"], f"{pointer}/kind", PROTOCOL_KIND)
    out = {
        "schema_uri": E201,
        "kind": PROTOCOL_KIND,
        "id": _R.text(got["id"], f"{pointer}/id"),
        "version": _R.text(got["version"], f"{pointer}/version"),
        "digest": _R.text(got["digest"], f"{pointer}/digest"),
    }
    if not _DIGEST.fullmatch(out["digest"]):
        raise _R.fail(f"{pointer}/digest", "pattern")
    return out


def _texts(value: Any, pointer: str, *, minimum: int, maximum: int) -> list[str]:
    return _R.array(
        value, pointer, lambda v, p: _R.text(v, p, LONG), minimum=minimum, maximum=maximum
    )


def _refs(value: Any, pointer: str, *, minimum: int = 0) -> list[dict[str, str]]:
    return _R.array(value, pointer, _R.ref, minimum=minimum, maximum=LIST_MAX)


_DESIGN: Final = (
    "design_id",
    "design",
    "analytic_roles",
    "frame_ref",
    "target_population",
    "population_unit",
    "sampling_unit",
    "selection_method",
    "random_seed",
    "weight_rule",
    "joint_inclusion_manifest_ref",
    "known_population_size",
    "claim_scope",
)


def _design(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _DESIGN)
    out = {
        "design_id": _R.text(got["design_id"], f"{pointer}/design_id"),
        "design": _R.enum(got["design"], f"{pointer}/design", SAMPLING_DESIGNS),
        "analytic_roles": _R.array(
            got["analytic_roles"],
            f"{pointer}/analytic_roles",
            lambda v, p: _R.enum(v, p, ANALYTIC_ROLES),
            minimum=1,
            maximum=4,
        ),
        "frame_ref": _R.ref(got["frame_ref"], f"{pointer}/frame_ref"),
        "target_population": _R.text(
            got["target_population"], f"{pointer}/target_population", LONG
        ),
        "population_unit": _R.text(got["population_unit"], f"{pointer}/population_unit"),
        "sampling_unit": _R.text(got["sampling_unit"], f"{pointer}/sampling_unit"),
        "selection_method": _R.enum(
            got["selection_method"], f"{pointer}/selection_method", SELECTION_METHODS
        ),
        "random_seed": _maybe(_R.integer, got["random_seed"], f"{pointer}/random_seed", minimum=0),
        "weight_rule": _R.enum(got["weight_rule"], f"{pointer}/weight_rule", WEIGHT_RULES),
        "joint_inclusion_manifest_ref": _R.maybe_ref(
            got["joint_inclusion_manifest_ref"], f"{pointer}/joint_inclusion_manifest_ref"
        ),
        "known_population_size": _maybe(
            _R.integer, got["known_population_size"], f"{pointer}/known_population_size", minimum=0
        ),
        "claim_scope": _R.enum(got["claim_scope"], f"{pointer}/claim_scope", CLAIM_SCOPES),
    }
    return {name: out[name] for name in _DESIGN}


_EXPOSURE: Final = (
    "state",
    "first_exposed_at",
    "exposure_cutoff",
    "provenance_refs",
    "exposure_kind",
)


def _exposure(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _EXPOSURE)
    out = {
        "state": _R.enum(got["state"], f"{pointer}/state", EXPOSURE_STATES),
        "first_exposed_at": _maybe_instant(got["first_exposed_at"], f"{pointer}/first_exposed_at"),
        "exposure_cutoff": _instant(got["exposure_cutoff"], f"{pointer}/exposure_cutoff"),
        "provenance_refs": _refs(got["provenance_refs"], f"{pointer}/provenance_refs"),
        "exposure_kind": _R.enum(got["exposure_kind"], f"{pointer}/exposure_kind", EXPOSURE_KINDS),
    }
    return {name: out[name] for name in _EXPOSURE}


_OPPORTUNITY: Final = (
    "opportunity_id",
    "analytic_role",
    "physical_partition",
    "stratum_id",
    "sampling_design_id",
    "sampling_unit_id",
    "dependence_group_id",
    "publisher_lineage_id",
    "copy_cluster_id",
    "entity_cluster_id",
    "revision_family_id",
    "correction_family_id",
    "inclusion_probability",
    "analysis_weight",
    "exposure",
    "evidence_refs",
)
_REQUIRED_IDS: Final = (
    "opportunity_id",
    "stratum_id",
    "sampling_design_id",
    "sampling_unit_id",
    "dependence_group_id",
)
_OPTIONAL_IDS: Final = (
    "publisher_lineage_id",
    "copy_cluster_id",
    "entity_cluster_id",
    "revision_family_id",
    "correction_family_id",
)


def _opportunity(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _OPPORTUNITY)
    out: dict[str, Any] = {name: _R.text(got[name], f"{pointer}/{name}") for name in _REQUIRED_IDS}
    out |= {name: _R.maybe_text(got[name], f"{pointer}/{name}") for name in _OPTIONAL_IDS}
    out |= {
        "analytic_role": _R.enum(got["analytic_role"], f"{pointer}/analytic_role", ANALYTIC_ROLES),
        "physical_partition": _R.enum(
            got["physical_partition"], f"{pointer}/physical_partition", PARTITIONS
        ),
        "inclusion_probability": _maybe(
            _number, got["inclusion_probability"], f"{pointer}/inclusion_probability",
            above=0, at_most=1,
        ),
        "analysis_weight": _maybe(
            _number, got["analysis_weight"], f"{pointer}/analysis_weight", above=0
        ),
        "exposure": _exposure(got["exposure"], f"{pointer}/exposure"),
        "evidence_refs": _refs(got["evidence_refs"], f"{pointer}/evidence_refs"),
    }  # fmt: skip
    return {name: out[name] for name in _OPPORTUNITY}


_ESTIMAND: Final = (
    "estimand_id",
    "target_population",
    "frame_ref",
    "metric_id",
    "unit",
    "analytic_role",
    "sampling_design_id",
    "estimator",
    "outcome_coding",
    "unknown_handling",
    "excluded_eligibility_rule_ref",
)


def _estimand(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _ESTIMAND)
    out = {
        "estimand_id": _R.text(got["estimand_id"], f"{pointer}/estimand_id"),
        "target_population": _R.text(
            got["target_population"], f"{pointer}/target_population", LONG
        ),
        "frame_ref": _R.ref(got["frame_ref"], f"{pointer}/frame_ref"),
        "metric_id": _R.text(got["metric_id"], f"{pointer}/metric_id"),
        "unit": _R.text(got["unit"], f"{pointer}/unit"),
        "analytic_role": _R.enum(got["analytic_role"], f"{pointer}/analytic_role", ANALYTIC_ROLES),
        "sampling_design_id": _R.text(got["sampling_design_id"], f"{pointer}/sampling_design_id"),
        "estimator": _R.enum(got["estimator"], f"{pointer}/estimator", ESTIMATORS),
        "outcome_coding": _R.enum(
            got["outcome_coding"], f"{pointer}/outcome_coding", OUTCOME_CODINGS
        ),
        "unknown_handling": _R.const(
            got["unknown_handling"], f"{pointer}/unknown_handling", UNKNOWN_HANDLING
        ),
        "excluded_eligibility_rule_ref": _R.maybe_ref(
            got["excluded_eligibility_rule_ref"], f"{pointer}/excluded_eligibility_rule_ref"
        ),
    }
    return {name: out[name] for name in _ESTIMAND}


_INTERVAL: Final = (
    "estimand_id",
    "method",
    "confidence_level",
    "alpha",
    "tail",
    "dependence_unit",
    "grouping_dimensions",
    "minimum_independent_groups",
    "bootstrap_resamples",
    "bootstrap_seed",
    "independence_evidence_refs",
    "variance_basis",
    "insufficient_groups_action",
)


def _interval(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _INTERVAL)
    out = {
        "estimand_id": _R.text(got["estimand_id"], f"{pointer}/estimand_id"),
        "method": _R.enum(got["method"], f"{pointer}/method", INTERVAL_METHODS),
        "confidence_level": _maybe(
            _number, got["confidence_level"], f"{pointer}/confidence_level", above=0, at_most=1
        ),
        "alpha": _maybe(_number, got["alpha"], f"{pointer}/alpha", above=0, at_most=1),
        "tail": _R.enum(got["tail"], f"{pointer}/tail", TAILS),
        "dependence_unit": _R.text(got["dependence_unit"], f"{pointer}/dependence_unit"),
        "grouping_dimensions": _R.array(
            got["grouping_dimensions"],
            f"{pointer}/grouping_dimensions",
            lambda v, p: _R.enum(v, p, STUDY_GROUPING_DIMENSIONS),
            minimum=1,
            maximum=7,
        ),
        "minimum_independent_groups": _R.integer(
            got["minimum_independent_groups"], f"{pointer}/minimum_independent_groups", 1
        ),
        "bootstrap_resamples": _maybe(
            _R.integer, got["bootstrap_resamples"], f"{pointer}/bootstrap_resamples", minimum=1
        ),
        "bootstrap_seed": _maybe(
            _R.integer, got["bootstrap_seed"], f"{pointer}/bootstrap_seed", minimum=0
        ),
        "independence_evidence_refs": _refs(
            got["independence_evidence_refs"], f"{pointer}/independence_evidence_refs"
        ),
        "variance_basis": _R.enum(
            got["variance_basis"], f"{pointer}/variance_basis", VARIANCE_BASES
        ),
        "insufficient_groups_action": _R.const(
            got["insufficient_groups_action"],
            f"{pointer}/insufficient_groups_action",
            INSUFFICIENT_GROUPS_ACTION,
        ),
    }
    return {name: out[name] for name in _INTERVAL}


def _allocation(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, ("estimand_id", "look_id", "alpha"))
    return {
        "estimand_id": _R.text(got["estimand_id"], f"{pointer}/estimand_id"),
        "look_id": _R.text(got["look_id"], f"{pointer}/look_id"),
        "alpha": _number(got["alpha"], f"{pointer}/alpha", above=0, at_most=1),
    }


def _multiplicity(value: Any, pointer: str) -> dict[str, Any]:
    names = ("family_id", "method", "family_alpha", "allocations", "selection_before_outcomes")
    got = _R.obj(value, pointer, names)
    return {
        "family_id": _R.text(got["family_id"], f"{pointer}/family_id"),
        "method": _R.enum(got["method"], f"{pointer}/method", MULTIPLICITY_METHODS),
        "family_alpha": _maybe(
            _number, got["family_alpha"], f"{pointer}/family_alpha", above=0, at_most=1
        ),
        "allocations": _R.array(
            got["allocations"], f"{pointer}/allocations", _allocation, maximum=LIST_MAX
        ),
        "selection_before_outcomes": _R.const(
            got["selection_before_outcomes"], f"{pointer}/selection_before_outcomes", True
        ),
    }


def _look(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, ("look_id", "after_units", "at", "purpose"))
    return {
        "look_id": _R.text(got["look_id"], f"{pointer}/look_id"),
        "after_units": _maybe(_R.integer, got["after_units"], f"{pointer}/after_units", minimum=0),
        "at": _maybe_instant(got["at"], f"{pointer}/at"),
        "purpose": _R.enum(got["purpose"], f"{pointer}/purpose", LOOK_PURPOSES),
    }


_STOPPING: Final = (
    "mode",
    "planned_units",
    "end_at",
    "maximum_cash_minor",
    "currency",
    "maximum_active_work_seconds",
    "looks",
    "optional_peeking",
    "harm_stop_result",
)


def _currency(value: Any, pointer: str) -> str:
    if type(value) is not str or not _CURRENCY.fullmatch(value):
        raise _R.fail(pointer, "pattern")
    return value


def _stopping(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _STOPPING)
    out = {
        "mode": _R.enum(got["mode"], f"{pointer}/mode", STOPPING_MODES),
        "planned_units": _maybe(
            _R.integer, got["planned_units"], f"{pointer}/planned_units", minimum=1
        ),
        "end_at": _maybe_instant(got["end_at"], f"{pointer}/end_at"),
        "maximum_cash_minor": _maybe(
            _R.integer, got["maximum_cash_minor"], f"{pointer}/maximum_cash_minor", minimum=0
        ),
        "currency": _maybe(_currency, got["currency"], f"{pointer}/currency"),
        "maximum_active_work_seconds": _maybe(
            _R.integer,
            got["maximum_active_work_seconds"],
            f"{pointer}/maximum_active_work_seconds",
            minimum=0,
        ),
        "looks": _R.array(got["looks"], f"{pointer}/looks", _look, minimum=1, maximum=100),
        "optional_peeking": _R.const(got["optional_peeking"], f"{pointer}/optional_peeking", False),
        "harm_stop_result": _R.const(
            got["harm_stop_result"], f"{pointer}/harm_stop_result", HARM_STOP_RESULT
        ),
    }
    return {name: out[name] for name in _STOPPING}


_EXACT_POWER: Final = (
    "method",
    "estimand_id",
    "null_rate",
    "alternative_rate",
    "meaningful_difference",
    "alpha",
    "target_power",
    "planned_independent_n",
    "rejection_counts",
    "achieved_power",
    "achieved_type_i_error",
    "development_basis_refs",
    "independence_evidence_refs",
    "claim",
)


def _power(value: Any, pointer: str) -> dict[str, Any]:
    """One branch of the ``oneOf``: the ``method`` const chooses it (a body matching neither
    branch is refused at the member that differs from the chosen one)."""
    if type(value) is not dict:
        raise _R.fail(pointer, "type")
    if value.get("method") == "descriptive_no_power_claim":
        got = _R.obj(value, pointer, ("method", "reason"))
        return {
            "method": "descriptive_no_power_claim",
            "reason": _R.text(got["reason"], f"{pointer}/reason", LONG),
        }
    got = _R.obj(value, pointer, _EXACT_POWER)
    _R.const(got["method"], f"{pointer}/method", "exact_binomial_rejection_region")
    out = {
        "method": "exact_binomial_rejection_region",
        "estimand_id": _R.text(got["estimand_id"], f"{pointer}/estimand_id"),
        "null_rate": _number(got["null_rate"], f"{pointer}/null_rate", at_least=0, at_most=1),
        "alternative_rate": _number(
            got["alternative_rate"], f"{pointer}/alternative_rate", at_least=0, at_most=1
        ),
        "meaningful_difference": _number(
            got["meaningful_difference"], f"{pointer}/meaningful_difference", above=0
        ),
        "alpha": _number(got["alpha"], f"{pointer}/alpha", above=0, at_most=1),
        "target_power": _number(got["target_power"], f"{pointer}/target_power", above=0, at_most=1),
        "planned_independent_n": _R.integer(
            got["planned_independent_n"], f"{pointer}/planned_independent_n", 1
        ),
        "rejection_counts": _R.array(
            got["rejection_counts"],
            f"{pointer}/rejection_counts",
            lambda v, p: _R.integer(v, p, 0),
            minimum=1,
            maximum=LIST_MAX,
        ),
        "achieved_power": _number(
            got["achieved_power"], f"{pointer}/achieved_power", above=0, at_most=1
        ),
        "achieved_type_i_error": _number(
            got["achieved_type_i_error"], f"{pointer}/achieved_type_i_error", above=0, at_most=1
        ),
        "development_basis_refs": _refs(
            got["development_basis_refs"], f"{pointer}/development_basis_refs", minimum=1
        ),
        "independence_evidence_refs": _refs(
            got["independence_evidence_refs"], f"{pointer}/independence_evidence_refs", minimum=1
        ),
        "claim": _R.enum(got["claim"], f"{pointer}/claim", POWER_CLAIMS),
    }
    return {name: out[name] for name in _EXACT_POWER}


PROTOCOL_MEMBERS: Final = (
    "name",
    "version",
    "expected_previous",
    "question",
    "prospective_claims",
    "frame_ref",
    "split_manifest_ref",
    "opportunity_manifest_ref",
    "candidate_artifact_refs",
    "truth_rubric_ref",
    "owner_id",
    "frozen_at",
    "evidence_cutoff",
    "feature_cutoff",
    "label_cutoff",
    "candidate_selection_at",
    "first_outcome_exposure_at",
    "temporal_claim",
    "sampling_designs",
    "opportunities",
    "estimands",
    "interval_plans",
    "multiplicity",
    "stopping",
    "power",
    "required_group_disjointness",
    "exposed_challenge_in_untouched_estimate",
    "unknown_policy",
    "expires_at",
)
_INSTANTS: Final = (
    "frozen_at",
    "evidence_cutoff",
    "feature_cutoff",
    "label_cutoff",
    "candidate_selection_at",
)


def decode_study_protocol(value: Any, pointer: str = "") -> dict[str, Any]:
    """A private plain copy of a ``StudyProtocolV1`` body (module docstring)."""
    got = _R.obj(value, pointer, PROTOCOL_MEMBERS)

    def items(name: str, decode: Callable[[Any, str], Any]) -> list[Any]:
        return _R.array(got[name], f"{pointer}/{name}", decode, minimum=1, maximum=LIST_MAX)

    out: dict[str, Any] = {
        "name": _R.text(got["name"], f"{pointer}/name"),
        "version": _R.text(got["version"], f"{pointer}/version"),
        "expected_previous": _maybe(
            _protocol_ref, got["expected_previous"], f"{pointer}/expected_previous"
        ),
        "question": _R.text(got["question"], f"{pointer}/question", LONG),
        "prospective_claims": _texts(
            got["prospective_claims"], f"{pointer}/prospective_claims", minimum=1, maximum=LIST_MAX
        ),
        "candidate_artifact_refs": _R.array(
            got["candidate_artifact_refs"],
            f"{pointer}/candidate_artifact_refs",
            _R.ref,
            minimum=2,
            maximum=LIST_MAX,
        ),
        "owner_id": _R.text(got["owner_id"], f"{pointer}/owner_id"),
        "first_outcome_exposure_at": _maybe_instant(
            got["first_outcome_exposure_at"], f"{pointer}/first_outcome_exposure_at"
        ),
        "temporal_claim": _R.enum(
            got["temporal_claim"], f"{pointer}/temporal_claim", TEMPORAL_CLAIMS
        ),
        "sampling_designs": items("sampling_designs", _design),
        "opportunities": items("opportunities", _opportunity),
        "estimands": items("estimands", _estimand),
        "interval_plans": items("interval_plans", _interval),
        "multiplicity": _multiplicity(got["multiplicity"], f"{pointer}/multiplicity"),
        "stopping": _stopping(got["stopping"], f"{pointer}/stopping"),
        "power": items("power", _power),
        "required_group_disjointness": _R.const(
            got["required_group_disjointness"], f"{pointer}/required_group_disjointness", True
        ),
        "exposed_challenge_in_untouched_estimate": _R.const(
            got["exposed_challenge_in_untouched_estimate"],
            f"{pointer}/exposed_challenge_in_untouched_estimate",
            False,
        ),
        "unknown_policy": _R.const(
            got["unknown_policy"], f"{pointer}/unknown_policy", UNKNOWN_POLICY
        ),
        "expires_at": _maybe_instant(got["expires_at"], f"{pointer}/expires_at"),
    }
    for name in ("frame_ref", "split_manifest_ref", "opportunity_manifest_ref", "truth_rubric_ref"):
        out[name] = _R.ref(got[name], f"{pointer}/{name}")
    for name in _INSTANTS:
        out[name] = _instant(got[name], f"{pointer}/{name}")
    return {name: out[name] for name in PROTOCOL_MEMBERS}
