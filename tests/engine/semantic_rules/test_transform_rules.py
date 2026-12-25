"""AC1 (transforms): a transform binds exactly the contract a recorded registry version of the
tenant binds for its operator, takes that operator's own parameter variant, and states a closed,
unambiguous configuration (each native code mapped once and ``no_supported_mapping`` exactly when
unmapped; grouping exactly with a distinct group separator; a reachable date precision and a zone
exactly when documented; a non-zero conversion factor and an error bound exactly when rounding; each
key component once); every cited artifact resolves exactly."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_rules import CONFIG_OF, TRANSFORM_KIND
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    GEOMETRY_REFS,
    OTHER,
    TENANT,
    TRANSFORM_OPERATORS,
    RulesWorld,
    artifact_ref,
    config,
    journey_instance,
    transform_body,
)


def _params(operator: str, **changes: Any) -> dict[str, Any]:
    body = transform_body(operator)
    body["config"]["parameters"] |= changes
    return body


@pytest.fixture
def registered(rules: RulesWorld) -> RulesWorld:
    rules.registry(*TRANSFORM_OPERATORS)
    return rules


@pytest.mark.parametrize("operator", TRANSFORM_OPERATORS)
def test_each_operator_records_with_its_own_variant(registered: RulesWorld, operator: str) -> None:
    recorded = registered.transform(operator)
    assert recorded.document()["config"]["kind"] == CONFIG_OF[operator]


@pytest.mark.parametrize("operator", TRANSFORM_OPERATORS)
def test_another_operators_variant_is_refused(registered: RulesWorld, operator: str) -> None:
    other = next(k for k in ("text", "date") if k != CONFIG_OF[operator])
    body = transform_body(operator, config=config(other))
    assert refused(lambda: registered.create(TRANSFORM_KIND, body)) == (
        "invalid",
        "config_kind_mismatch",
        "/config/kind",
    )


def test_a_contract_no_registry_version_binds_is_refused(rules: RulesWorld) -> None:
    rules.registry()  # binds no transform operator
    assert refused(lambda: rules.transform("normalize_text")) == (
        "invalid",
        "operator_contract_unregistered",
        "/operator_contract_ref",
    )


def test_another_tenants_registry_does_not_bind(rules: RulesWorld) -> None:
    rules.registry(*TRANSFORM_OPERATORS, tenant=OTHER)
    assert refused(lambda: rules.transform("normalize_text"))[1] == "operator_contract_unregistered"
    assert rules.transform("normalize_text", tenant=OTHER).tenant_id == OTHER


@pytest.mark.parametrize(
    "contract",
    [
        pytest.param(
            artifact_ref("ArtifactDescriptor", "contract-normalize_text", "2"), id="newer"
        ),
        pytest.param(
            artifact_ref("ArtifactDescriptor", "contract-parse_date"), id="other-operators"
        ),
    ],
)
def test_the_contract_is_the_registry_entrys_exact_contract(
    registered: RulesWorld, contract: dict[str, Any]
) -> None:
    body = transform_body("normalize_text", operator_contract_ref=contract)
    assert refused(lambda: registered.create(TRANSFORM_KIND, body))[1] == (
        "operator_contract_unregistered"
    )


def _entries(*entries: tuple[str, str | None, str]) -> dict[str, Any]:
    body = transform_body("lookup_codebook")
    body["config"]["entries"] = [
        {"native_code": n, "target_code": t, "relation": r} for n, t, r in entries
    ]
    return body


@pytest.mark.parametrize(
    ("body", "code", "pointer"),
    [
        pytest.param(
            _entries(("A", "a", "equivalent_in_scope"), ("A", "b", "approximate")),
            "native_code_repeated",
            "/config/entries/1",
            id="lookup-code-twice",
        ),
        pytest.param(
            _entries(("A", None, "equivalent_in_scope")),
            "lookup_target_mismatch",
            "/config/entries/0",
            id="lookup-null-target-claimed-equivalent",
        ),
        pytest.param(
            _entries(("A", "a", "no_supported_mapping")),
            "lookup_target_mismatch",
            "/config/entries/0",
            id="lookup-unsupported-with-target",
        ),
        pytest.param(
            _params("parse_decimal", grouping="groups_of_three"),
            "grouping_separator_mismatch",
            "/config/parameters/group_separator",
            id="decimal-grouping-without-separator",
        ),
        pytest.param(
            _params("parse_decimal", group_separator=","),
            "grouping_separator_mismatch",
            "/config/parameters/group_separator",
            id="decimal-separator-without-grouping",
        ),
        pytest.param(
            _params("parse_decimal", grouping="groups_of_three", group_separator="."),
            "separators_ambiguous",
            "/config/parameters/group_separator",
            id="decimal-same-separators",
        ),
        pytest.param(
            _params("parse_decimal", max_precision=4, max_scale=5),
            "scale_exceeds_precision",
            "/config/parameters/max_scale",
            id="decimal-scale-over-precision",
        ),
        pytest.param(
            _params("parse_date", formats=["YYYY-MM-DD", "YYYY-MM-DD"]),
            "format_repeated",
            "/config/parameters/formats/1",
            id="date-format-twice",
        ),
        pytest.param(
            _params("parse_date", timezone_basis="documented"),
            "timezone_basis_mismatch",
            "/config/parameters/timezone_id",
            id="date-documented-without-zone",
        ),
        pytest.param(
            _params("parse_date", timezone_id="America/Toronto"),
            "timezone_basis_mismatch",
            "/config/parameters/timezone_id",
            id="date-zone-without-documented-basis",
        ),
        pytest.param(
            _params("parse_date", formats=["YYYY-MM"], precision="day"),
            "precision_unreachable",
            "/config/parameters/precision",
            id="date-day-from-month-format",
        ),
        pytest.param(
            _params("parse_date", formats=["YYYY-MM-DDTHH:mm:ss"], precision="instant"),
            "precision_unreachable",
            "/config/parameters/precision",
            id="date-instant-from-local-time-without-zone",
        ),
        pytest.param(
            _params("parse_date", precision="instant"),
            "precision_unreachable",
            "/config/parameters/precision",
            id="date-instant-from-day-format",
        ),
        pytest.param(
            _params("convert_unit", factor_numerator="0"),
            "factor_zero",
            "/config/parameters/factor_numerator",
            id="unit-zero-factor",
        ),
        pytest.param(
            _params("convert_unit", factor_numerator="-0"),
            "factor_zero",
            "/config/parameters/factor_numerator",
            id="unit-negative-zero-factor",
        ),
        pytest.param(
            _params("convert_unit", rounding_mode="half_even"),
            "error_bound_mismatch",
            "/config/parameters/absolute_error_bound",
            id="unit-rounding-without-bound",
        ),
        pytest.param(
            _params("convert_unit", absolute_error_bound="0.0001"),
            "error_bound_mismatch",
            "/config/parameters/absolute_error_bound",
            id="unit-exact-with-bound",
        ),
    ],
)
def test_an_ambiguous_or_inconsistent_configuration_is_refused(
    registered: RulesWorld, body: dict[str, Any], code: str, pointer: str
) -> None:
    assert refused(lambda: registered.create(TRANSFORM_KIND, body)) == ("invalid", code, pointer)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"grouping": "groups_of_three", "group_separator": ","}, id="grouped-decimal"),
    ],
)
def test_a_consistent_decimal_grammar_records(registered: RulesWorld, changes: Any) -> None:
    assert registered.create(TRANSFORM_KIND, _params("parse_decimal", **changes)).kind


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param(
            {"formats": ["YYYY-MM-DDTHH:mm:ssZ"], "precision": "instant"}, id="instant-offset"
        ),
        pytest.param(
            {
                "formats": ["YYYY-MM-DDTHH:mm:ss"],
                "precision": "instant",
                "timezone_basis": "documented",
                "timezone_id": "America/Toronto",
                "tzdb_version": "2025b",
            },
            id="instant-documented-zone",
        ),
        pytest.param({"formats": ["YYYY-MM-DD", "YYYY"], "precision": "year"}, id="coarser"),
    ],
)
def test_a_reachable_date_precision_records(registered: RulesWorld, changes: Any) -> None:
    assert registered.create(TRANSFORM_KIND, _params("parse_date", **changes)).kind


def test_a_rounding_unit_conversion_with_its_bound_records(registered: RulesWorld) -> None:
    body = _params("convert_unit", rounding_mode="half_even", absolute_error_bound="0.00005")
    assert registered.create(TRANSFORM_KIND, body).kind


def test_a_key_component_named_twice_is_refused(registered: RulesWorld) -> None:
    body = transform_body("compose_key")
    components = body["config"]["parameters"]["components"]
    components.append(copy.deepcopy(components[0]))
    assert refused(lambda: registered.create(TRANSFORM_KIND, body)) == (
        "invalid",
        "component_repeated",
        "/config/parameters/components/1",
    )


@pytest.mark.parametrize(
    ("operator", "pointer"),
    [
        ("normalize_geometry", "/config/pipeline_ref"),
        ("normalize_geometry", "/config/uncertainty_rule_ref"),
        ("convert_unit", "/config/parameters/conversion_evidence_ref"),
        ("compose_key", "/config/parameters/namespace_ref"),
        ("compose_key", "/config/parameters/epoch_ref"),
    ],
)
def test_every_cited_artifact_resolves_exactly(
    registered: RulesWorld, operator: str, pointer: str
) -> None:
    body = transform_body(operator)
    node: Any = body
    for name in pointer.strip("/").split("/"):
        node = node[name]
    node["version"] = "2"
    assert refused(lambda: registered.create(TRANSFORM_KIND, body)) == (
        "invalid",
        "reference_unresolved",
        pointer,
    )


@pytest.mark.parametrize("index", [7, 13], ids=["evidence-selector", "multiplicity-rule"])
def test_an_uncertainty_rule_is_never_a_recorded_rule_of_this_owner(
    registered: RulesWorld, index: int
) -> None:
    """No rule body kind of this owner is an uncertainty rule: the slot takes a pinned artifact
    only (ADR-186 §4, audit F4; it took a recorded rule before), resolved exactly."""
    rule = registered.rule(journey_instance(index))
    body = transform_body("normalize_geometry")
    body["config"]["uncertainty_rule_ref"] = dict(rule.ref)
    assert refused(lambda: registered.create(TRANSFORM_KIND, body)) == (
        "invalid",
        "reference_kind_not_allowed",
        "/config/uncertainty_rule_ref",
    )
    pinned = dict(GEOMETRY_REFS)["uncertainty_rule_ref"]
    body["config"]["uncertainty_rule_ref"] = pinned
    assert registered.create(TRANSFORM_KIND, body).kind == TRANSFORM_KIND
    body["config"]["uncertainty_rule_ref"] = pinned | {"version": "2"}
    assert refused(lambda: registered.create(TRANSFORM_KIND, body))[1] == "reference_unresolved"


def test_a_registry_version_is_never_a_cited_rule(registered: RulesWorld) -> None:
    registry = registered.registry()
    body = transform_body("normalize_geometry")
    body["config"]["uncertainty_rule_ref"] = dict(registry.ref)
    assert refused(lambda: registered.create(TRANSFORM_KIND, body))[1] == (
        "reference_kind_not_allowed"
    )


def test_a_tenant_never_sees_another_tenants_transform(registered: RulesWorld) -> None:
    recorded = registered.transform("normalize_text")
    assert (
        registered.rules.record("synthetic", TRANSFORM_KIND, recorded.record_id, tenant_id=OTHER)
        is None
    )
    assert registered.rules.resolve("synthetic", recorded.ref, tenant_id=OTHER) is None
    assert registered.rules.resolve("synthetic", recorded.ref, tenant_id=TENANT) == recorded
