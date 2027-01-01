"""The source link, the projection receipt and how far a projection covers a body (ADR-316), on
scripted rows written by the real writer."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.semantic_acceptance import (
    AssertionIdentity,
    RegistryEntry,
    asked_entry,
    found_absent,
    index_rows,
)
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from engine.semantic_acceptance.index_rows import (
    HELD,
    NOT_PROJECTED,
    IndexedAssertion,
    index_row_operators,
    index_row_state,
    project_again,
    semantic_digest,
)
from engine.semantic_acceptance.projection import Projection
from tests.support.accepted_group import written_row
from tests.support.change_cases import (
    KNOWN_EXTENT,
    decimal,
    geometry,
    identifier,
    link,
    literal,
    proposal,
)
from tests.support.scripted_registry import ScriptedRegistry
from tests.support.semantic_eligibility import STATUS, AssertionWorld

ONE = AssertionIdentity("assertion-1", "1")
LICENCE = "source-record-licence-L001"


def row_of(body: Any, registry: ScriptedRegistry | None = None) -> dict[str, Any]:
    """The rows the writer leaves for ``body``, as a reading finds them."""
    registry = registry or ScriptedRegistry()
    connection: Any = registry
    write_assertion(connection, ONE, body, ("A", 1), Provenance("a" * 64, "keep", "lineage-1"))
    return written_row(registry.inserted, body)


def state(row: dict[str, Any], body: Any) -> str:
    return index_row_state(row, body, semantic_digest(ONE, body))


def refused(body: Any, registry: ScriptedRegistry | None = None) -> str:
    registry = registry or ScriptedRegistry()
    with pytest.raises(CommitRefusal) as caught:
        row_of(body, registry)
    assert not registry.inserted
    return caught.value.code


# --- source links ---------------------------------------------------------------------------
def test_a_native_link_is_held_in_its_own_index_and_never_as_an_entity(
    assertions: AssertionWorld,
) -> None:
    body, registry = proposal(assertions, "source_link", link()), ScriptedRegistry()
    row = row_of(body, registry)
    stored, index = registry.inserted["source_link_index"], registry.inserted["assertion_index"]
    assert (stored["target_record_id"], stored["target_type"]) == (LICENCE, "License")
    assert stored["projection_receipt_ref"] == index["projection_receipt_ref"]
    assert (index["projection_status"], index["unknown_reason"]) == (
        "native_only", "held in source_link_index",
    )  # fmt: skip
    assert index.get("object_id") is None and "entity_anchor" not in registry.inserted
    assert state(row, body) == HELD
    assert index_row_operators(row, body) == ("missing", "traverse", "valid_time")


RESOURCE = {"kind": "source_resource", "id": "resource-1", "version": "1"}


@pytest.mark.parametrize(
    "value",
    [link(RESOURCE), STATUS["value"],
     {"kind": "inherited_native", "value": {"kind": "TemporalValue"}}],
)  # fmt: skip
def test_another_target_representation_rejects_the_effect(
    assertions: AssertionWorld, value: Any
) -> None:
    body = proposal(assertions, "source_link", value)
    assert refused(body) == "source_link_target_unsupported"


def test_a_link_takes_a_registered_target_of_the_predicates_range(
    assertions: AssertionWorld,
) -> None:
    body = proposal(assertions, "source_link", link())
    registry = ScriptedRegistry()
    registry.endpoints["predicate_range"] = {("Another", "1")}
    assert refused(body, registry) == "predicate_endpoint_differs"
    registry = ScriptedRegistry()
    registry.records[LICENCE] = None
    assert refused(body, registry) == "source_link_target_unregistered"


@pytest.mark.parametrize("cell", ["explicit_null", "source_omitted", "not_in_schema"])
def test_a_cell_that_states_nothing_under_a_link_predicate_keeps_its_state(
    assertions: AssertionWorld, cell: str
) -> None:
    """It has no target that could be represented wrongly (ADR-321 §4)."""
    body, registry = missing(proposal(assertions, "source_link", None), cell), ScriptedRegistry()
    row = row_of(body, registry)
    assert (state(row, body), row["value_state"]) == ("native_only", cell)
    assert "source_link_index" not in registry.inserted


ANOTHER_TYPE = "the link states another target type than the registered one"


def test_a_link_that_states_another_type_than_the_registered_one_is_not_held(
    assertions: AssertionWorld,
) -> None:
    """Neither type stands for the other, and the row says why (ADR-321 §5)."""
    for stated_type, extent in (("Permit", {}), ("Permit", {"valid_extent": KNOWN_EXTENT})):
        body = proposal(assertions, "source_link", link(target_type=stated_type), **extent)
        registry = ScriptedRegistry()
        row = row_of(body, registry)
        assert state(row, body) == "native_only" and "traverse" not in index_row_operators(
            row, body
        )
        assert row["unknown_reason"].startswith(ANOTHER_TYPE)
        assert "source_link_index" not in registry.inserted
        beside = {"linked": True, "target_record_id": LICENCE, "target_type": "License",
                  "target_type_version": "1"}  # fmt: skip
        assert state(row | beside, body) == NOT_PROJECTED


def test_a_link_under_the_envelope_is_held_at_the_registered_type(
    assertions: AssertionWorld,
) -> None:
    """D203 §3: ``SourceRecordHandle`` "is the transport envelope, not a type erasure"."""
    body = proposal(assertions, "source_link", link(target_type="SourceRecordHandle"))
    registry = ScriptedRegistry()
    row = row_of(body, registry)
    assert state(row, body) == HELD
    assert registry.inserted["source_link_index"]["target_type"] == "License"
    assert index_rows.stated(body, "source_link").omits == ("relation_scope", "target_type")
    assert state(row | {"target_type": "Permit"}, body) == NOT_PROJECTED


def test_a_link_under_another_kind_of_predicate_stays_a_native_value(
    assertions: AssertionWorld,
) -> None:
    body, registry = proposal(assertions, "native", link()), ScriptedRegistry()
    assert state(row_of(body, registry), body) == "native_only"
    assert "source_link_index" not in registry.inserted


def test_a_link_of_an_unheld_time_is_not_held_either(assertions: AssertionWorld) -> None:
    body = proposal(assertions, "source_link", link(), valid_extent=KNOWN_EXTENT)
    registry = ScriptedRegistry()
    row = row_of(body, registry)
    assert state(row, body) == "native_only" and "source_link_index" not in registry.inserted
    assert row["unknown_reason"] == "a known valid extent is not read into the index"


@pytest.mark.parametrize(
    "changes",
    [{"linked": None}, {"linked": False}, {"target_record_id": "another"},
     {"target_type": "Another"}, {"target_type_version": "2"}, {"projection_status": "lossless"},
     {"unknown_reason": None}],
)  # fmt: skip
def test_a_link_row_that_is_not_the_bodys_is_not_a_projection(
    assertions: AssertionWorld, changes: Any
) -> None:
    body = proposal(assertions, "source_link", link())
    assert state(row_of(body) | changes, body) == NOT_PROJECTED


# --- the receipt ----------------------------------------------------------------------------
def quantity(body: Any) -> Any:
    """A native quantity in the place of the value: D201's ``native-payload-loss`` scenario."""
    body["value"] = {"kind": "inherited_native", "value": {
        "kind": "QuantityValue", "native_literal": "12", "decimal_value": "12",
        "unit_code": None, "currency_code": None, "scale_basis": "stated",
        "value_meaning": "count", "native_cell_ref": "cell-1",
    }}  # fmt: skip
    return body


def missing(body: Any, state: str = "source_omitted") -> Any:
    body["value"] = copy.deepcopy(STATUS["value"])
    body["value"]["value"]["cell"].update(state=state, native_value=None, representation_value=None)
    return body


@pytest.mark.parametrize(
    ("payload", "guess"),
    [(quantity, {"decimal_value": "12"}), (missing, {"text_value": ""}),
     (missing, {"value_state": "present"}), (missing, {"value_state": "unknown"})],
)  # fmt: skip
def test_a_guessed_scalar_beside_an_unchanged_receipt_is_no_projection(
    assertions: AssertionWorld, payload: Any, guess: Any
) -> None:
    """``native-payload-loss``: "replace inherited QuantityValue/code/native missing-state with
    guessed scalar and unchanged receipt" gives "body digest/receipt compatibility rejection; no
    complete index coverage"."""
    body = payload(proposal(assertions, "native", None))
    row = row_of(body)
    assert state(row, body) == "native_only"
    for status in ("native_only", "lossless"):
        assert state(row | guess | {"projection_status": status}, body) == NOT_PROJECTED


def test_a_guess_with_a_receipt_of_its_own_is_still_not_the_bodys(
    assertions: AssertionWorld,
) -> None:
    body = quantity(proposal(assertions, "native", None))
    row, digest = row_of(body), semantic_digest(ONE, body)
    guess = Projection("lossless", "present", None, {"decimal_value": "12"})
    extent = index_rows.extent_columns(body["valid_extent"])
    receipt = index_rows.receipt_of(digest, "native", guess, extent)
    row |= {"projection_status": "lossless", "decimal_value": "12", "unknown_reason": None,
            "projection_receipt_ref": index_rows.receipt_ref(receipt)}  # fmt: skip
    assert state(row, body) == NOT_PROJECTED


@pytest.mark.parametrize(
    "changes",
    [{"projection_receipt_ref": "unissued:assertion-index/1"},
     {"projection_version": "assertion-index/1"}, {"projection_version": "assertion-index/3"},
     {"projection_version": None}, {"value_kind": "decimal"}, {"unknown_reason": "another"},
     {"valid_extent_id": None}, {"extent_bounds": "[)"}],
)  # fmt: skip
def test_the_receipt_is_of_everything_the_row_says(
    assertions: AssertionWorld, changes: Any
) -> None:
    body = proposal(assertions, "text", literal("text", value="Issued"))
    row = row_of(body)
    assert state(row, body) == HELD
    assert state(row | changes, body) == NOT_PROJECTED


def test_the_receipt_states_what_is_held_and_what_may_be_asked(
    assertions: AssertionWorld,
) -> None:
    text = proposal(assertions, "text", literal("text", value="Issued"))
    extent = index_rows.extent_columns(text["valid_extent"])
    receipt = index_rows.receipt_of("a" * 64, "text", index_rows.stated(text), extent)
    assert receipt["columns"] == {"text_value": "Issued"} and receipt["valid_extent"] == extent
    assert receipt["operators"] == ["eq", "in", "missing", "ne", "valid_time"]
    assert receipt["not_held"] == []
    found = index_rows.stated(proposal(assertions, "source_link", link()), "source_link")
    receipt = index_rows.receipt_of("a" * 64, "source_link", found, None)
    assert (receipt["table"], receipt["columns"]) == ("source_link_index", {})
    assert receipt["held"] == {"target_record_id": LICENCE, "target_type": "License"}
    assert receipt["not_held"] == ["relation_scope"]  # no query can ask for it (D201 traverse)
    assert receipt["operators"] == ["missing", "traverse"]


@pytest.mark.parametrize("column", ["identifier_literal", "identifier_issuer",
                                    "identifier_program", "identifier_unknown_reason"])  # fmt: skip
def test_every_member_of_an_identifier_is_compared(assertions: AssertionWorld, column: str) -> None:
    body = proposal(assertions, "identifier", identifier(issuer="city"))
    row = row_of(body)
    assert state(row, body) == HELD
    assert state(row | {column: "another"}, body) == NOT_PROJECTED


def test_a_row_of_the_first_version_is_read_but_covers_nothing(
    assertions: AssertionWorld,
) -> None:
    body = proposal(assertions, "text", literal("text", value="Issued"))
    digest = semantic_digest(ONE, body)
    row = row_of(body) | {"projection_version": "assertion-index/1",
                          "projection_receipt_ref": "unissued:assertion-index/1"}  # fmt: skip
    assert index_rows.indexed(row, body, digest)
    assert index_row_state(row, body, digest) == NOT_PROJECTED


@pytest.mark.parametrize(
    ("kind", "value", "operators"),
    [
        ("text", literal("text", value="Issued"), {"eq", "ne", "in"}),
        ("decimal", decimal("7"),
         {"eq", "ne", "in", "lt", "lte", "gt", "gte", "min", "max"}),
        ("decimal", decimal("7", quantity_scope="per-unit"),
         {"eq", "ne", "in", "lt", "lte", "gt", "gte", "min", "max", "sum_declared_quantity"}),
        ("temporal", literal("temporal", value=dict(STATUS["valid_extent"])), set()),
        ("geometry", geometry(-79, 43), set()),
        ("native", STATUS["value"], set()),
    ],
)  # fmt: skip
def test_only_the_operators_that_keep_the_meaning_are_stated(
    assertions: AssertionWorld, kind: str, value: Any, operators: set[str]
) -> None:
    body = proposal(assertions, kind, value)
    assert set(index_row_operators(row_of(body), body)) == operators | {"missing", "valid_time"}


# --- again, from the exact body -------------------------------------------------------------
AT = IndexedAssertion(ONE, "A", 1, "lineage-1")


def test_a_body_is_projected_again_as_it_was_accepted(assertions: AssertionWorld) -> None:
    body, first = proposal(assertions, "source_link", link()), ScriptedRegistry()
    row_of(body, first)
    again = ScriptedRegistry()
    connection: Any = again
    assert project_again(connection, AT, body) is None
    assert again.erased == ["source_link_index", "assertion_index", "temporal_extent",
                            "identifier_value"]  # fmt: skip
    written = {t: r for t, r in first.inserted.items() if t != "assertion_version"}
    assert again.inserted == written


def test_what_refuses_a_projection_leaves_its_rows_alone(assertions: AssertionWorld) -> None:
    body, registry = proposal(assertions, "source_link", link()), ScriptedRegistry()
    registry.endpoints["predicate_domain"] = set()
    connection: Any = registry
    assert project_again(connection, AT, body) == "predicate_endpoint_differs"
    assert not registry.erased and not registry.inserted


def again(body: Any, registry: ScriptedRegistry, *absent: RegistryEntry) -> dict[str, Any]:
    """The rows that a rebuild leaves for an accepted body."""
    connection: Any = registry
    assert project_again(connection, AT, body, frozenset(absent)) is None
    digest = semantic_digest(ONE, body)
    registry.inserted["assertion_version"] = {"semantic_digest": digest}
    return written_row(registry.inserted, body)


def unregistered_target(registry: ScriptedRegistry) -> None:
    registry.records[LICENCE] = None


def target_out_of_range(registry: ScriptedRegistry) -> None:
    registry.endpoints["predicate_range"] = {("Another", "1")}


@pytest.mark.parametrize(
    ("value", "change", "reason"),
    [
        (STATUS["value"], None, "literal only; no canonical meaning asserted"),
        (link(RESOURCE), None, "EntityLinkValue: exact body only"),
        (link(), unregistered_target, "the link's target record is not registered"),
        (
            link(),
            target_out_of_range,
            "the link's target is of a type outside the predicate's range",
        ),
    ],
)
def test_a_body_of_the_first_version_never_stops_a_rebuild(
    assertions: AssertionWorld, value: Any, change: Any, reason: str
) -> None:
    """The first version took every native value under a link predicate. The act refuses these now,
    and what was accepted stays (ADR-321 §4)."""
    body, registry = proposal(assertions, "source_link", value), ScriptedRegistry()
    if change is not None:
        change(registry)
    row = again(body, registry)
    assert (state(row, body), row["unknown_reason"]) == ("native_only", reason)
    assert "source_link_index" not in registry.inserted


CONCEPT = literal("concept", id="active", version="1")
ENTRIES = [
    ("concept", CONCEPT, RegistryEntry("concept_revision", "active", "1")),
    ("decimal", decimal("7", unit="m2"), RegistryEntry("unit_definition", "m2")),
    ("source_link", link(), RegistryEntry("source_subject", LICENCE)),
]


@pytest.mark.parametrize("extent", [{}, {"valid_extent": KNOWN_EXTENT}])
@pytest.mark.parametrize(("kind", "value", "entry"), ENTRIES)
def test_what_the_registry_had_is_an_input_of_the_row(
    assertions: AssertionWorld, kind: str, value: Any, entry: RegistryEntry, extent: Any
) -> None:
    """The same body with the same answers gives the same row, whatever was registered since, and
    the row tells which answer it had (ADR-321 §2)."""
    body = proposal(assertions, kind, value, **extent)
    assert asked_entry(body, kind) == entry
    before = ScriptedRegistry()
    before.concepts, before.units, before.records = set(), {}, {LICENCE: None}
    old, pinned = again(body, before), again(body, ScriptedRegistry(), entry)
    new = again(body, ScriptedRegistry())
    assert old == pinned and old["projection_receipt_ref"] != new["projection_receipt_ref"]
    assert found_absent(entry, old["unknown_reason"]) is True
    assert found_absent(entry, new["unknown_reason"]) is False


def test_a_value_that_is_refused_before_the_registry_is_asked_says_nothing_of_it(
    assertions: AssertionWorld,
) -> None:
    body = proposal(assertions, "price", decimal("7", unit="m2"))  # it states no currency
    entry = asked_entry(body, "decimal")
    assert entry is not None and found_absent(entry, row_of(body)["unknown_reason"]) is None
    for kind, value in (
        ("text", literal("text", value="x")),
        ("decimal", decimal("-0", unit="m2")),
    ):
        assert asked_entry(proposal(assertions, kind, value), kind) is None
