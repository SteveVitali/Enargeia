"""The type and predicate rows register by exact class and the closed D201 storage domains, never
by spelling (D203 §3; REQ-P2-NYC-0003, REQ-P2-NYC-0005): every refusal has its own case."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.workload_profiles import WorkloadShapeError, decode_registry, registry_problems
from engine.workload_profiles.source import PREDICATES_SELECTOR, TYPES_SELECTOR

Rows = tuple[list[dict[str, Any]], list[dict[str, Any]]]


def _rows(members) -> Rows:
    return members[TYPES_SELECTOR], members[PREDICATES_SELECTOR]


def _type(rows: Rows, type_id: str) -> dict[str, Any]:
    return next(t for t in rows[0] if t["id"] == type_id)


def _pred(rows: Rows, predicate_id: str) -> dict[str, Any]:
    return next(p for p in rows[1] if p["id"] == predicate_id)


def _codes(rows: Rows) -> set[tuple[str, str]]:
    return {(p.pointer, p.code) for p in registry_problems(decode_registry(*rows))}


def _index(rows: Rows, predicate_id: str) -> int:
    return next(i for i, p in enumerate(rows[1]) if p["id"] == predicate_id)


CASES: list[tuple[str, Callable[[Rows], None], str, str]] = [
    ("type_class", lambda r: _type(r, "NYCFootprintRecord").update(type_class="feature"),
     "/x_types/1/type_class", "type_class"),
    ("source_scope", lambda r: _type(r, "NYCFootprintRecord").update(
        identity_scope_kind="real_world_candidate"), "/x_types/1/identity_scope_kind",
     "source_record_scope"),
    ("entity_scope", lambda r: _type(r, "Building").update(identity_scope_kind="source_occurrence"),
     "/x_types/8/identity_scope_kind", "entity_scope"),
    # Audit P8 / review MINOR-10 (ADR-235 §1): an entity row is exactly real_world_candidate.
    ("entity_scope_reference", lambda r: _type(r, "Building").update(
        identity_scope_kind="reference"), "/x_types/8/identity_scope_kind", "entity_scope"),
    ("entity_scope_issuer", lambda r: _type(r, "Parcel").update(
        identity_scope_kind="issuer_program"), "/x_types/7/identity_scope_kind", "entity_scope"),
    ("source_scope_epoch", lambda r: _type(r, "NYCFootprintRecord").update(
        identity_scope_kind="jurisdiction_epoch"), "/x_types/1/identity_scope_kind",
     "source_record_scope"),
    ("scope_domain", lambda r: _type(r, "Building").update(identity_scope_kind="anything"),
     "/x_types/8/identity_scope_kind", "identity_scope_kind"),
    ("action", lambda r: _type(r, "Parcel").update(registration_action="add_source_record_type"),
     "/x_types/7/registration_action", "registration_action"),
    ("family", lambda r: _type(r, "Parcel").update(family="D2"), "/x_types/7/family", "family"),
    ("duplicate_type", lambda r: r[0].append(dict(_type(r, "Parcel"))), "/x_types/9/id",
     "duplicate_type"),
    ("value_kind", lambda r: _pred(r, "nyc:context_bbl").update(value_kind="float"),
     "/x_predicates/0/value_kind", "value_kind"),
    ("semantics", lambda r: _pred(r, "nyc:context_bbl").update(relation_semantics="same"),
     "/x_predicates/0/relation_semantics", "relation_semantics"),
    ("multiplicity", lambda r: _pred(r, "nyc:context_bbl").update(multiplicity="two"),
     "/x_predicates/0/multiplicity", "multiplicity"),
    ("unit_rule", lambda r: _pred(r, "nyc:context_bbl").update(unit_rule="sum"),
     "/x_predicates/0/unit_rule", "unit_rule"),
    ("subject", lambda r: _pred(r, "nyc:context_bbl").update(subject_type="Lot"),
     "/x_predicates/0/subject_type", "subject_unregistered"),
    ("relation_without_target", lambda r: _pred(r, "nyc:context_bbl").update(
        relation_semantics="association"), "/x_predicates/0/relation_semantics",
     "relation_without_target"),
    ("literal_value_kind", lambda r: _pred(r, "nyc:context_bbl").update(value_kind="object"),
     "/x_predicates/0/value_kind", "literal_value_kind"),
    ("literal_with_target", lambda r: _pred(r, "nyc:permit_references_footprint").update(
        relation_semantics="literal"), "/x_predicates/39/relation_semantics",
     "literal_with_target"),
    ("target", lambda r: _pred(r, "nyc:permit_references_footprint").update(target_type="Lot"),
     "/x_predicates/39/target_type", "target_unregistered"),
    ("source_target_object", lambda r: _pred(r, "nyc:permit_references_footprint").update(
        value_kind="object"), "/x_predicates/39/value_kind", "source_target_not_source_link"),
    ("entity_target_link", lambda r: _pred(r, "nyc:building_located_on").update(
        value_kind="source_link"), "/x_predicates/45/value_kind", "entity_target_not_object"),
    ("cross_type_identity", lambda r: _pred(r, "nyc:building_located_on").update(
        relation_semantics="identity"), "/x_predicates/45/relation_semantics",
     "cross_type_identity"),
    ("duplicate_predicate", lambda r: r[1].append(dict(_pred(r, "nyc:context_bbl"))),
     "/x_predicates/54/id", "duplicate_predicate"),
]  # fmt: skip


def test_the_case_pointers_name_the_rows_they_change(members):
    rows = _rows(members)
    assert _index(rows, "nyc:permit_references_footprint") == 39
    assert _index(rows, "nyc:building_located_on") == 45
    assert [t["id"] for t in rows[0]][7:] == ["Parcel", "Building"]


@pytest.mark.parametrize(("change", "pointer", "code"), [c[1:] for c in CASES],
                         ids=[c[0] for c in CASES])  # fmt: skip
def test_each_registration_refusal(members, change, pointer, code):
    rows = _rows(members)
    assert _codes(rows) == set()
    change(rows)
    assert (pointer, code) in _codes(rows)


@pytest.mark.parametrize(
    ("change", "pointer", "code"),
    [
        (lambda r: r[1][0].update(target_type=["NYCFootprintRecord", "Building"]),
         "/x_predicates/0/target_type", "target_not_single"),
        (lambda r: r[1][0].update(extra=1), "/x_predicates/0/extra", "additional_property"),
        (lambda r: r[0][0].pop("type_class"), "/x_types/0/type_class", "required"),
        (lambda r: r[1][0].update(definition=""), "/x_predicates/0/definition", "string"),
    ],
    ids=["mixed-target", "extension", "missing", "empty"],
)  # fmt: skip
def test_shape_refusals(members, change, pointer, code):
    rows = _rows(members)
    change(rows)
    with pytest.raises(WorkloadShapeError) as refused:
        decode_registry(*rows)
    assert (pointer, code) in {(p.pointer, p.code) for p in refused.value.problems}


def test_a_categorical_count_is_never_summable(workload):
    count = workload.rows.predicate("nyc:source_building_count")
    assert count is not None and count.value_kind == "decimal" and count.unit_rule == "none"
    assert not count.summable
    assert all(not p.summable for p in workload.rows.predicates)


def test_source_links_target_source_records_and_objects_target_entities(workload):
    rows = workload.rows
    for p in rows.predicates:
        if p.target_type is None:
            assert p.relation_semantics == "literal"
        else:
            expected = {"source_record": "source_link", "entity": "object"}
            assert p.value_kind == expected[rows.type_class(p.target_type)]
