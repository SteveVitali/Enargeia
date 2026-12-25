"""AC1 (operator registry): a registry version binds each operator of the closed IR vocabulary once
to exact, reviewed contract and implementation artifacts and exact input and output schemas;
there is no SQL, Python, shell or network operator, no model operator claims determinism, and no
reference resolves by ID alone or to another version (no latest fallback). Nothing is executed."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_rules import MODEL_OPERATORS, OPERATORS, REGISTRY_KIND, RuleRefusal
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    OTHER,
    TENANT,
    RulesWorld,
    artifact_ref,
    registry_body,
    transform_entry,
)


def _with(entry: dict[str, Any]) -> dict[str, Any]:
    body = registry_body()
    body["operators"].append(entry)
    return body


def test_the_journey_registry_records_under_server_identity(rules: RulesWorld) -> None:
    recorded = rules.registry()
    assert recorded.kind == REGISTRY_KIND and recorded.ref["id"].startswith("operator-registry-")
    assert recorded.document()["operators"] == registry_body()["operators"]


@pytest.mark.parametrize("op", ["sql", "python", "shell", "http_fetch", "eval", "latest"])
def test_an_operator_outside_the_closed_vocabulary_is_refused(rules: RulesWorld, op: str) -> None:
    entry = transform_entry("normalize_text") | {"op": op}
    rules.artifacts.pin(TENANT, entry["contract_ref"])
    assert refused(lambda: rules.create(REGISTRY_KIND, _with(entry))) == (
        "invalid",
        "operator_unknown",
        f"/operators/{len(registry_body()['operators'])}/op",
    )


def test_every_ir_condition_and_emission_operator_is_in_the_vocabulary() -> None:
    assert {"read", "eq", "emit_assertion", "model_classify", "compose_key"} <= set(OPERATORS)
    assert len(OPERATORS) == len(set(OPERATORS)) == 23


def test_network_access_is_a_schema_refusal(rules: RulesWorld) -> None:
    body = registry_body()
    body["operators"][0]["network_allowed"] = True
    assert refused(lambda: rules.create(REGISTRY_KIND, body)) == (
        "invalid",
        "registry_schema_invalid",
        "/operators/0/network_allowed",
    )


def test_an_operator_listed_twice_is_refused(rules: RulesWorld) -> None:
    body = registry_body()
    body["operators"].append(copy.deepcopy(body["operators"][0]))
    assert refused(lambda: rules.create(REGISTRY_KIND, body))[1] == "operator_repeated"


@pytest.mark.parametrize(
    ("op", "deterministic", "ok"),
    [
        pytest.param("model_extract", True, False, id="model-claims-determinism"),
        pytest.param("model_classify", False, True, id="model-not-deterministic"),
        pytest.param("normalize_text", False, False, id="pure-operator-claims-nondeterminism"),
    ],
)
def test_determinism_follows_the_operator(
    rules: RulesWorld, op: str, deterministic: bool, ok: bool
) -> None:
    entry = transform_entry(op) | {"deterministic": deterministic}
    for member in ("contract_ref", "implementation_ref"):
        rules.artifacts.pin(TENANT, entry[member])
    body = _with(entry)
    if ok:
        assert rules.create(REGISTRY_KIND, body).document()["operators"][-1]["op"] == op
    else:
        assert refused(lambda: rules.create(REGISTRY_KIND, body))[1] == (
            "operator_determinism_mismatch"
        )
    assert set(MODEL_OPERATORS) == {"model_extract", "model_classify"}


@pytest.mark.parametrize("member", ["contract_ref", "implementation_ref"])
def test_contract_and_implementation_must_be_reviewed(rules: RulesWorld, member: str) -> None:
    body = registry_body()
    rules.artifacts.pin(TENANT, body["operators"][0][member], "recorded")
    assert refused(lambda: rules.create(REGISTRY_KIND, body)) == (
        "invalid",
        "reference_not_reviewed",
        f"/operators/0/{member}",
    )


@pytest.mark.parametrize("member", ["input_schema_ref", "output_schema_ref"])
def test_a_recorded_schema_suffices(rules: RulesWorld, member: str) -> None:
    body = registry_body()
    rules.artifacts.pin(TENANT, body["operators"][0][member], "recorded")
    assert rules.create(REGISTRY_KIND, body).kind == REGISTRY_KIND


@pytest.mark.parametrize(
    ("member", "change"),
    [
        pytest.param("contract_ref", {"version": "2"}, id="newer-version"),
        pytest.param("implementation_ref", {"digest": "f" * 64}, id="other-digest"),
        pytest.param("input_schema_ref", {"schema_version": "2"}, id="other-schema-version"),
        pytest.param("output_schema_ref", {"kind": "SchemaDocument"}, id="other-kind"),
        pytest.param("contract_ref", {"id": "contract-unknown"}, id="unknown-id"),
    ],
)
def test_no_reference_resolves_by_id_alone_or_to_another_version(
    rules: RulesWorld, member: str, change: dict[str, str]
) -> None:
    body = registry_body()
    body["operators"][0][member] |= change
    assert refused(lambda: rules.create(REGISTRY_KIND, body)) == (
        "invalid",
        "reference_unresolved",
        f"/operators/0/{member}",
    )


def test_an_artifact_pinned_for_another_tenant_is_not_pinned(rules: RulesWorld) -> None:
    body = registry_body()
    rules.artifacts.unpin(TENANT, body["operators"][0]["contract_ref"])
    assert refused(lambda: rules.create(REGISTRY_KIND, body))[1] == "reference_unresolved"
    assert rules.create(REGISTRY_KIND, body, OTHER).tenant_id == OTHER


def test_a_record_of_this_owner_is_never_an_operator_artifact(rules: RulesWorld) -> None:
    first = rules.registry()
    body = registry_body()
    body["operators"][0]["implementation_ref"] = dict(first.ref)
    assert refused(lambda: rules.create(REGISTRY_KIND, body))[1] == "reference_kind_not_allowed"


def test_unknown_authority_refuses_as_unavailable(rules: RulesWorld) -> None:
    rules.artifacts.unknown = True
    assert refused(lambda: rules.registry())[0] == "unavailable"
    assert rules.rules.records("synthetic", REGISTRY_KIND, tenant_id=TENANT) == ()


def test_the_cited_body_is_never_read_only_its_identity_is_asked(rules: RulesWorld) -> None:
    """The seam is asked about each exact ref; no operator is looked up, loaded or run."""
    rules.registry()
    members = {member for member, _ in rules.artifacts.asked}
    assert members == {
        "contract_ref",
        "implementation_ref",
        "input_schema_ref",
        "output_schema_ref",
    }


def test_a_refusal_records_nothing(rules: RulesWorld) -> None:
    body = registry_body()
    body["operators"][0]["contract_ref"] = artifact_ref("ArtifactDescriptor", "absent")
    with pytest.raises(RuleRefusal):
        rules.create(REGISTRY_KIND, body)
    assert rules.rules.records("synthetic", REGISTRY_KIND, tenant_id=TENANT) == ()
