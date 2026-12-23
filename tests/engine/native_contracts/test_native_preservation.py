"""Native-preservation authoring permits unresolved source meaning and never installs canonical
semantics (AC2).

A native schema revision is recorded exactly as the source states it: a field with no declared
type, no units, no codebook, a candidate key or ``unknown`` drift is kept, never filled in or
coerced. Recording it changes nothing else: its stream keeps its own head until the stream itself
binds the revision, and no ontology, mapping or semantic registry is reachable from the package
(its declared layer edges). A revision that changes the fields cannot claim ``none`` drift. Only
the tenant's own live stream is described. ADR-150 §5.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import engine.native_contracts as package
from engine.native_contracts import ContractRefusal
from tests.support.native_contracts import OTHER, REALM, TENANT, ContractWorld, schema_field


def _record(world: ContractWorld, stream_id: str, **changes: object):  # type: ignore[no-untyped-def]
    return world.contracts.create_native_schema(
        REALM, world.native_schema(stream_id, **changes), "engineer", "c", world.now,
        tenant_id=TENANT,
    )  # fmt: skip


def test_unresolved_source_meaning_is_recorded_as_stated(contracts_world: ContractWorld) -> None:
    world = contracts_world
    stream = world.create_stream()
    fields = [
        schema_field("PERMIT_NUM", key_role="candidate"),
        schema_field("STATUS", observed_types=["string", "null"]),
        schema_field("ISSUED", declared_type=None, missingness_states=["explicit_null"]),
    ]
    version = _record(world, stream.ref.id, fields=fields, drift_class="unknown")
    recorded = version.body()
    assert recorded["fields"] == fields and recorded["drift_class"] == "unknown"
    assert all(f["declared_type"] is None and f["units_claim"] is None for f in recorded["fields"])


def test_recording_a_schema_never_changes_its_stream(contracts_world: ContractWorld) -> None:
    world = contracts_world
    stream = world.create_stream()
    _record(world, stream.ref.id)
    after = world.contracts.record(REALM, stream.ref.id, tenant_id=TENANT)
    assert after is not None and after.head == stream and dict(after.head.bindings) == {}


def test_a_stream_binds_only_a_schema_of_its_own(contracts_world: ContractWorld) -> None:
    world = contracts_world
    first, second = world.create_stream(), world.create_stream()
    schema = _record(world, first.ref.id)
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(REALM, second.ref.id, second.body() | {"schema_ref":
                                      schema.ref.document()}, "e", "c", world.now,
                                      tenant_id=TENANT)  # fmt: skip
    assert ("/schema_ref", "schema_of_another_stream") in {
        (p.pointer, p.code) for p in raised.value.problems
    }
    bound = world.contracts.revise_stream(
        REALM, first.ref.id,
        first.body() | {"schema_ref": schema.ref.document(), "key_selectors": ["PERMIT_NUM"]},
        "e", "c", world.now, tenant_id=TENANT,
    )  # fmt: skip
    assert bound.bindings["schema"] == schema.ref
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_stream(REALM, first.ref.id, bound.body() | {"key_selectors":
                                      ["NOT_A_FIELD"]}, "e", "c", world.now,
                                      tenant_id=TENANT)  # fmt: skip
    assert ("/key_selectors/0", "key_selector_not_in_schema") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_a_revision_with_changed_fields_cannot_claim_no_drift(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    stream = world.create_stream()
    schema = _record(world, stream.ref.id)
    changed = schema.body() | {"fields": [schema_field("PERMIT_NUM")], "drift_class": "none"}
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_native_schema(REALM, schema.ref.id, changed, "e", "c", world.now,
                                             tenant_id=TENANT)  # fmt: skip
    assert ("/drift_class", "drift_class_none_with_changes") in {
        (p.pointer, p.code) for p in raised.value.problems
    }
    unchanged = schema.body() | {"drift_class": "none"}
    revised = world.contracts.revise_native_schema(REALM, schema.ref.id, unchanged, "e", "c",
                                                   world.now, tenant_id=TENANT)  # fmt: skip
    assert revised.ref.version == "2" and revised.previous == schema.ref
    with pytest.raises(ContractRefusal, match="expected_prior_stale"):
        world.contracts.revise_native_schema(REALM, schema.ref.id, unchanged, "e", "c",
                                             world.now, tenant_id=TENANT)  # fmt: skip


def test_a_revision_with_a_new_source_epoch_cannot_claim_no_drift(
    contracts_world: ContractWorld,
) -> None:
    """Audit D1: a new source epoch is a change of what the schema describes, so ``none`` drift is
    refused; ``unknown`` drift records the same revision as the source states it."""
    world = contracts_world
    stream = world.create_stream()
    schema = _record(world, stream.ref.id)
    moved = schema.body() | {"source_epoch": "2031-portal-v3", "drift_class": "none"}
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.revise_native_schema(REALM, schema.ref.id, moved, "e", "c", world.now,
                                             tenant_id=TENANT)  # fmt: skip
    assert {(p.pointer, p.code) for p in raised.value.problems} == {
        ("/drift_class", "drift_class_none_with_changes")
    }
    revised = world.contracts.revise_native_schema(
        REALM, schema.ref.id, moved | {"drift_class": "unknown"}, "e", "c", world.now,
        tenant_id=TENANT,
    )  # fmt: skip
    assert revised.body()["source_epoch"] == "2031-portal-v3"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param({"stream_id": "no-such-stream"}, "stream_unresolved", id="unknown-stream"),
        pytest.param(
            {"fields": [schema_field("A"), schema_field("A")]},
            "field_selector_duplicate", id="duplicate-selector",
        ),
    ],
)  # fmt: skip
def test_a_schema_describes_a_known_stream_with_distinct_fields(
    contracts_world: ContractWorld, change: dict[str, object], code: str
) -> None:
    world = contracts_world
    stream = world.create_stream()
    given = dict(change)
    stream_id = str(given.pop("stream_id", stream.ref.id))
    with pytest.raises(ContractRefusal) as raised:
        _record(world, stream_id, **given)
    assert code in {p.code for p in raised.value.problems}


def test_another_tenants_or_a_retired_stream_is_not_described(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    stream = world.create_stream()
    with pytest.raises(ContractRefusal) as raised:
        world.contracts.create_native_schema(REALM, world.native_schema(stream.ref.id), "e", "c",
                                             world.now, tenant_id=OTHER)  # fmt: skip
    assert "stream_unresolved" in {p.code for p in raised.value.problems}
    world.contracts.retire_stream(REALM, stream.ref.id, stream.ref, ({"id": "d"},), "e", "r",
                                  world.now, tenant_id=TENANT)  # fmt: skip
    with pytest.raises(ContractRefusal) as raised:
        _record(world, stream.ref.id)
    assert "stream_retired" in {p.code for p in raised.value.problems}


def test_affected_contracts_name_exact_stream_versions(contracts_world: ContractWorld) -> None:
    world = contracts_world
    stream = world.create_stream()
    inexact = stream.ref.document() | {"version": "9"}
    with pytest.raises(ContractRefusal) as raised:
        _record(world, stream.ref.id, affected_contract_refs=[inexact])
    assert "affected_contract_not_exact" in {p.code for p in raised.value.problems}
    assert _record(world, stream.ref.id, affected_contract_refs=[stream.ref.document()])


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
    return found


def test_no_semantic_registry_is_reachable_from_native_preservation() -> None:
    """The package imports no ontology, mapping, review or semantic owner: recording native
    contracts cannot install canonical semantics (seeded control: the scan sees its own
    imports)."""
    files = sorted(Path(package.__file__).parent.glob("*.py"))
    assert len(files) >= 6
    imported = set().union(*(_imports(f) for f in files))
    assert "engine.egress" in imported and "engine.admission" in imported
    semantic = {"engine.ontology", "engine.review_decisions", "engine.synthetic"}
    assert not {m for m in imported if m.split(".")[:2] and ".".join(m.split(".")[:2]) in semantic}
