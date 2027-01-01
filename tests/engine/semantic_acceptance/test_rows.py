"""The rows one accepted assertion is written as, over a scripted registry (ADR-285 §§4-5, ADR-286
§§4-6), and what no body with a fraction can get past."""

from __future__ import annotations

import copy
import json
import re
from datetime import datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, seal_artifact
from engine.canonical_content import decode_manifest
from engine.codec import JsonNumber
from engine.schemas import C202, D201, SchemaDocument
from engine.semantic_acceptance import AssertionIdentity
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from engine.semantic_acceptance.activation_row import require_stored_activation
from engine.semantic_acceptance.index_rows import semantic_digest
from engine.semantic_acceptance.projection import VALUE_COLUMNS, extent_columns, stated
from tests.support.accepted_group import Answer
from tests.support.canonical_commits import TENANT, _staged
from tests.support.change_cases import VALUES, decimal, geometry, literal, pointed, proposal
from tests.support.scripted_registry import ScriptedRegistry
from tests.support.semantic_eligibility import ACTIVATION, STATUS, AssertionWorld

ONE = AssertionIdentity("assertion-1", "1")
PROVENANCE = Provenance("a" * 64, "scenario-retention", "lineage-1")
ENTITY = {"kind": "entity", "id": "e", "identity_scope": "s",
          "type": {"id": "Permit", "version": "1"}}  # fmt: skip


@pytest.fixture
def registry() -> ScriptedRegistry:
    return ScriptedRegistry()


def write(registry: Any, body: Any) -> dict[str, Any]:
    """The index row of ``body``."""
    write_assertion(registry, ONE, body, ("A", 1), PROVENANCE)
    row: dict[str, Any] = registry.inserted["assertion_index"]
    return row


def refused(registry: Any, body: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        write(registry, body)
    assert not registry.inserted
    return caught.value.code


@pytest.mark.parametrize(("kind", "value", "column", "expected"), VALUES)
def test_the_index_holds_a_value_exactly_or_says_it_does_not(
    assertions: AssertionWorld, registry: ScriptedRegistry, kind: str, value: Any, column: str,
    expected: tuple[Any, ...],
) -> None:  # fmt: skip
    body = proposal(assertions, kind, value)
    row = write(registry, body)
    name = column.partition("::")[0]
    assert (row["projection_status"], row["value_state"], pointed(row.get(name))) == expected
    assert (row["unknown_reason"] is None) == (expected[0] == "lossless")
    held = {c: row.get(c) for c in VALUE_COLUMNS if row.get(c) is not None}
    if expected[0] == "lossless":  # what a later reading compares it with
        most = stated(body)
        pointer = {} if most.table is None else {name: f"{expected[2]}:{row['semantic_digest']}"}
        assert held == {c: v for c, v in most.columns.items() if v is not None} | pointer
    else:
        assert held == {}
    assert row["projection_version"] == "assertion-index/2"
    assert re.fullmatch(r"projection-receipt:assertion-index/2:[0-9a-f]{64}",
                        row["projection_receipt_ref"])  # fmt: skip


def test_an_unregistered_unit_is_not_indexed_whatever_the_predicate_asks(
    assertions: AssertionWorld, registry: ScriptedRegistry
) -> None:
    kind, rule, _, role = registry.predicates["predicate.area"]
    registry.predicates["predicate.area"] = (kind, rule, None, role)
    unregistered = ("acre", "native_only", "the unit is not registered")
    for unit, status, reason in (("m2", "lossless", None), unregistered):
        row = write(registry, proposal(assertions, "area", decimal("12", unit=unit)))
        assert (row["projection_status"], row["unknown_reason"]) == (status, reason)


def test_an_accepted_entity_is_its_registered_one(
    assertions: AssertionWorld, registry: ScriptedRegistry
) -> None:
    body = proposal(assertions, "object", None, object=ENTITY, subject=ENTITY)
    row = write(registry, body)
    assert (row["subject_id"], row["source_record_id"]) == ("e", None)
    assert (row["subject_type"], row["object_id"], row["object_type"]) == ("Permit", "e", "Permit")
    assert row["projection_status"] == "lossless"
    version = registry.inserted["assertion_version"]
    assert (version["entity_id"], version["subject_kind"]) == ("e", "entity")


@pytest.mark.parametrize("role", ["subject", "object"])
@pytest.mark.parametrize(
    "stated_as", [{"identity_scope": "another"}, {"type": {"id": "Permit", "version": "2"}},
                  {"type": {"id": "Licence", "version": "1"}}],
)  # fmt: skip
def test_an_entity_stated_as_another_type_is_refused(
    assertions: AssertionWorld, registry: ScriptedRegistry, role: str, stated_as: Any
) -> None:
    ends = {"subject": ENTITY, "object": ENTITY} | {role: ENTITY | stated_as}
    assert refused(registry, proposal(assertions, "object", None, **ends)) == f"{role}_type_differs"


def test_a_predicate_takes_only_its_registered_ends_and_kind(
    assertions: AssertionWorld, registry: ScriptedRegistry
) -> None:
    linked = proposal(assertions, "object", None, object=ENTITY)
    text = proposal(assertions, "text", literal("text", value="Issued"))
    for table, body in (("predicate_range", linked), ("predicate_domain", text)):
        types, registry.endpoints[table] = registry.endpoints[table], set()
        assert refused(registry, body) == "predicate_endpoint_differs"
        registry.endpoints[table] = types
    for body in (proposal(assertions, "text", None, object=ENTITY),
                 proposal(assertions, "text", geometry(-79, 43)),
                 proposal(assertions, "text", literal("boolean", value=True))):  # fmt: skip
        with pytest.raises(CommitRefusal, match="value_kind_differs"):
            write(registry, body)


def test_a_native_value_is_not_compared_with_the_predicates_kind(
    assertions: AssertionWorld, registry: ScriptedRegistry
) -> None:
    """No contract relates a source's own kind to a predicate's (ADR-286 §5)."""
    for kind in ("boolean", "concept", "geometry", "native"):
        row = write(registry, proposal(assertions, kind, STATUS["value"]))
        assert row["projection_status"] == "native_only"


def test_an_identity_in_use_is_not_taken_whoever_holds_it(
    assertions: AssertionWorld, registry: ScriptedRegistry
) -> None:
    registry.held.add(ONE.assertion_id)
    body = proposal(assertions, "text", literal("text", value="Issued"))
    assert refused(registry, body) == "identifier_conflict"


def test_an_extent_the_index_does_not_hold_has_a_true_reason(
    assertions: AssertionWorld, registry: ScriptedRegistry
) -> None:
    day = {"domain": "date", "literal": "2026-11-01", "precision": "day", "timezone_basis": None}
    unknown = dict(STATUS["valid_extent"])
    silent = unknown | {"uncertainty_reason": None}
    known = unknown | {"shape": "state_interval", "lower": day, "lower_state": "known",
                       "bounds": "[)"}  # fmt: skip
    value = literal("text", value="Issued")
    for extent, reason in (
        (silent, "the index does not hold a valid extent stated this way"),
        (unknown | {"lower": day}, "the index does not hold a valid extent stated this way"),
        (known, "a known valid extent is not read into the index"),
    ):
        assert extent_columns(extent) is None
        row = write(registry, proposal(assertions, "text", value, valid_extent=extent))
        assert (row["projection_status"], row["unknown_reason"]) == ("native_only", reason)
        assert row.get("valid_extent_id") is None and row.get("text_value") is None


NATIVE = {"native_type": "number", "native_value": 12.5, "representation_value": 12.5}


def cell(value: Any) -> dict[str, Any]:
    found: dict[str, Any] = copy.deepcopy(STATUS["value"])
    found["value"]["cell"] |= NATIVE | {"native_value": value, "representation_value": value}
    return found


@pytest.mark.parametrize("value", [geometry(-79.38, 43.65), cell(12.5)])
def test_no_content_with_a_fraction_can_be_staged(assertions: AssertionWorld, value: Any) -> None:
    """D-DATA02D-7. The one staging path seals a body as plain JSON, and the codec takes no binary
    float. The exact number the codec does take is no plain JSON to the one validator."""
    manifest = _staged()["proposed_content_manifest"][0]

    def staged(value: Any) -> dict[str, Any]:
        effects = [proposal(assertions, "geometry", value)]
        return {k: v for k, v in manifest.items() if k != "artifact"} | {
            "assertion_effects": effects
        }

    whole = json.loads(json.dumps(staged(value), default=str), parse_float=int_of)
    decode_manifest(seal_artifact(whole, "ContentManifest", "whole"))  # the same, no fraction
    with pytest.raises(CommitRefusal, match=r"artifact_shape: .*reject_binary_float"):
        seal_artifact(staged(value), "ContentManifest", "binary")
    exact = json.loads(json.dumps(staged(value)), parse_float=exact_of)
    sealed = seal_artifact(exact, "ContentManifest", "exact")
    with pytest.raises(CommitRefusal, match="content_shape"):
        decode_manifest(sealed)
    read_back = json.loads(json.dumps(value))  # as PostgreSQL's jsonb is read
    with pytest.raises(CommitRefusal, match="assertion_not_exact"):
        semantic_digest(ONE, proposal(assertions, "geometry", read_back))


def int_of(text: str) -> int:
    return int(float(text))


def exact_of(text: str) -> JsonNumber:
    return JsonNumber.from_token(text)


# --- the stored activation ------------------------------------------------------------------
def activation_row(binding: Any, document: SchemaDocument) -> dict[str, Any]:
    program, manifest = binding["program_ref"], binding["dependency_manifest_ref"]
    row = {"scope": "A", "body": binding, "digest": binding["artifact"]["digest"],
           "schema_uri": document.uri, "schema_version": document.version}  # fmt: skip
    for end, ref in (("program", program), ("manifest", manifest)):
        row |= {f"{end}_{m}": ref[m] for m in ("kind", "id", "version", "digest")}
    return row | {
        "effect_key": binding["effect_key"], "fingerprint": binding["effect_fingerprint"],
        "effective": instant(binding["effective_at"]), "expires": instant(binding["expires_at"]),
        "outbox": binding["outbox_ref"], "outbox_scope": "A", "tenant": TENANT,
        "program_scope": "A", "manifest_scope": "B", "headed": True,
    }  # fmt: skip


def instant(text: str) -> datetime:
    return datetime.fromisoformat(text)


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({}, None),
        ({"digest": "0" * 64}, "activation_reference_differs"),
        ({"schema_uri": D201.uri}, "activation_schema_differs"),
        ({"schema_version": "2"}, "activation_schema_differs"),
        ({"body": None}, "activation_body_differs"),
        ({"program_digest": "0" * 64}, "activation_sidecar_differs"),
        ({"manifest_version": "9"}, "activation_sidecar_differs"),
        ({"effect_key": "x"}, "activation_sidecar_differs"),
        ({"fingerprint": "0" * 64}, "activation_sidecar_differs"),
        ({"effective": instant("2020-01-01T00:00:00Z")}, "activation_sidecar_differs"),
        ({"expires": instant("2020-01-01T00:00:00Z")}, "activation_sidecar_differs"),
        ({"outbox": "x"}, "activation_sidecar_differs"),
        ({"outbox_scope": "B"}, "activation_sidecar_differs"),
        ({"program_scope": "C"}, "activation_sidecar_differs"),
        ({"manifest_scope": "C"}, "activation_sidecar_differs"),
        ({"tenant": "t2"}, "activation_unregistered"),
        ({"headed": False}, "activation_not_head"),
    ],
)
def test_a_stored_activation_agrees_member_by_member(
    assertions: AssertionWorld, changes: Any, code: str | None
) -> None:
    binding = copy.deepcopy(dict(assertions.chain.held(ACTIVATION).body))
    row = activation_row(binding, C202) | changes

    class Conn:
        def execute(self, *_: Any) -> Answer:
            return Answer([tuple(row.values())])

    connection: Any = Conn()
    if code is None:
        require_stored_activation(connection, binding, ("A", "B"), TENANT)
        return
    with pytest.raises(CommitRefusal) as caught:
        require_stored_activation(connection, binding, ("A", "B"), TENANT)
    assert caught.value.code == code
