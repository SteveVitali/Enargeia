"""AC2: a record keeps exactly what it was given and is named by the server: an opaque identity
from the command (never from content), the C202 schema version, and the ``logical-artifact/1``
digest over the whole record with only its own digest removed; the client's artifact is replaced;
references keep their exact C202 ``ArtifactRef`` or D202 ``VersionRef`` shape; an F3 extent, the
native-subject handle typing and the emission operators' names round-trip unchanged; a non-integer
literal is its exact decimal (never ``repr(float)``); text a store cannot hold is refused."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from engine.codec import owner_digest, parse
from engine.semantic_rules import (
    EMISSION_OPERATORS,
    RULE_KIND,
    artifact_digest,
    exact,
    seal,
)
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    TENANT,
    TRANSFORM_OPERATORS,
    RulesWorld,
    condition,
    journey_instance,
    read,
    transform_body,
)


def test_the_server_names_the_record_and_hashes_it_whole(rules: RulesWorld) -> None:
    body = journey_instance(9)
    recorded = rules.rule(body)
    document = recorded.document()
    assert document["artifact"] == dict(recorded.ref)
    assert document["artifact"]["id"] != body["artifact"]["id"]  # the client's is replaced
    assert document["artifact"]["schema_version"] == "1"
    assert document["body"] == body["body"]  # the F3 extent and its unknowns, exactly
    expected = owner_digest("logical-artifact/1", document).hex
    assert recorded.ref["digest"] == expected == artifact_digest(document)
    changed = dict(document, body=dict(document["body"], source_time_role="x"))
    assert artifact_digest(changed) != expected  # the whole body is the subject


def test_equal_bodies_under_two_commands_are_two_records(rules: RulesWorld) -> None:
    first, second = rules.rule(journey_instance(6)), rules.rule(journey_instance(6))
    assert first.record_id != second.record_id
    assert first.document()["body"] == second.document()["body"]


def test_the_same_command_never_records_twice(rules: RulesWorld) -> None:
    rules.rule(journey_instance(6))
    rules.commands -= 1  # the same command identity again
    assert refused(lambda: rules.rule(journey_instance(7)))[:2] == (
        "conflict",
        "identifier_exhausted",
    )


def test_references_keep_their_exact_shapes(rules: RulesWorld) -> None:
    rules.registry(*TRANSFORM_OPERATORS)
    recorded = rules.transform("compose_key")
    parameters = recorded.document()["config"]["parameters"]
    assert parameters == transform_body("compose_key")["config"]["parameters"]
    assert "schema_version" not in parameters["namespace_ref"]  # a D202 VersionRef stays one
    assert set(recorded.document()["operator_contract_ref"]) == {
        "id",
        "version",
        "kind",
        "schema_version",
        "digest",
    }


def test_the_registry_keeps_its_result_abi_and_emission_operators(rules: RulesWorld) -> None:
    document = rules.registry().document()
    assert (document["result_abi"], document["semantic_owner"], document["binding_owner"]) == (
        "D202.ValueResult",
        "D202",
        "C202",
    )
    ops = [entry["op"] for entry in document["operators"]]
    assert set(EMISSION_OPERATORS) <= set(ops)
    assert ops == [entry["op"] for entry in journey_instance(46)["operators"]]


def test_the_handle_typing_round_trips(rules: RulesWorld) -> None:
    body = condition(
        {"op": "eq", "left": read("permit:$source_record"), "right": read("licence:$source_record")}
    )
    recorded = rules.rule(body)
    assert recorded.document()["body"]["expression"] == body["body"]["expression"]


def _direct(rules: RulesWorld, body: Any) -> Any:
    """Create without the JSON copy (which cannot carry a ``Decimal`` or a codec number)."""
    return rules.rules.create(
        "synthetic",
        RULE_KIND,
        body,
        tenant_id=TENANT,
        actor="author",
        command_id="direct",
        operation_id="fixture",
        now=rules.rules.clock(),
    )


@pytest.mark.parametrize(
    ("literal", "expected"),
    [
        pytest.param(0.25, Decimal("0.25"), id="binary-float-exact"),
        pytest.param(Decimal("2.5"), Decimal("2.5"), id="decimal"),
        pytest.param(parse(b"1.75"), Decimal("1.75"), id="codec-number"),
    ],
)
def test_a_literal_is_stored_and_hashed_as_its_exact_decimal(
    rules: RulesWorld, literal: Any, expected: Decimal
) -> None:
    body = condition(
        {"op": "eq", "left": read("permit:/fields/a"), "right": {"op": "literal", "value": literal}}
    )
    recorded = _direct(rules, body)
    stored = recorded.document()["body"]["expression"]["right"]["value"]
    assert type(stored) is Decimal and stored == expected
    assert (
        recorded.ref["digest"] == owner_digest("logical-artifact/1", exact(recorded.document())).hex
    )


@pytest.mark.parametrize(
    "literal",
    [
        pytest.param(0.1, id="binary-float-own-value"),
        pytest.param(2.0**-30, id="two-to-the-minus-30"),
        pytest.param(Decimal("9.31322574615478515625E-10"), id="two-to-the-minus-30-decimal"),
    ],
)
def test_a_float_whose_shortest_form_is_another_decimal_is_refused(
    rules: RulesWorld, literal: Any
) -> None:
    """A binary float is its own exact value (never ``repr``), and a read serves the float's
    shortest form: a literal recorded as anything else would be served as another number, so it
    is refused (ADR-186 §3; ``binary-float-own-value`` was stored as its 55-digit expansion
    before)."""
    body = condition(
        {"op": "eq", "left": read("permit:/fields/a"), "right": {"op": "literal", "value": literal}}
    )
    assert refused(lambda: _direct(rules, body)) == (
        "invalid",
        "number_not_servable",
        "/body/expression/right/value",
    )


def test_a_decimal_no_float_equals_is_refused_by_the_validator_view(rules: RulesWorld) -> None:
    body = condition(
        {
            "op": "eq",
            "left": read("permit:/fields/a"),
            "right": {"op": "literal", "value": Decimal("0.7")},
        }
    )
    assert refused(lambda: _direct(rules, body))[:2] == ("invalid", "number_not_representable")


@pytest.mark.parametrize("text", ["a\x00b", "a\ud800b"])
def test_text_a_store_cannot_hold_is_refused(rules: RulesWorld, text: str) -> None:
    body = journey_instance(13)
    body["body"]["output_grain"] = text
    kind, code, pointer = refused(lambda: rules.create(RULE_KIND, body))
    assert (kind, pointer) == ("invalid", "/body/output_grain")
    assert code in ("nul_character", "lone_surrogate")


def test_seal_sets_only_the_artifact() -> None:
    body = journey_instance(6)
    sealed = seal(body, "semantic-rule-x", "1", RULE_KIND)
    assert {k: v for k, v in sealed.items() if k != "artifact"} == {
        k: v for k, v in body.items() if k != "artifact"
    }
    assert sealed["artifact"]["kind"] == RULE_KIND
