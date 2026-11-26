"""Declared-object inventories: restricting to database schemas and naming a difference."""

from __future__ import annotations

from engine.database.catalog_inventory import SchemaObjects, object_difference, objects_within

OBJECTS = SchemaObjects(
    schemas=frozenset({"a", "b"}),
    tables=frozenset({"a.t", "b.t", "c.t"}),
    policies=frozenset({"a.t.p", "c.t.p"}),
)


def test_objects_within_keeps_only_the_named_schemas() -> None:
    assert objects_within(OBJECTS, ("a", "b")) == SchemaObjects(
        schemas=frozenset({"a", "b"}),
        tables=frozenset({"a.t", "b.t"}),
        policies=frozenset({"a.t.p"}),
    )
    assert objects_within(OBJECTS, ()) == SchemaObjects()


def test_the_difference_names_each_kind_with_missing_and_extra_objects() -> None:
    declared = SchemaObjects(schemas=frozenset({"a"}), tables=frozenset({"a.t", "a.u"}))
    found = SchemaObjects(schemas=frozenset({"a"}), tables=frozenset({"a.t", "a.x"}))
    assert object_difference(declared, found, subject="storage catalog objects") == (
        "storage catalog objects differ from the declared SQL: tables missing=['a.u'] extra=['a.x']"
    )
