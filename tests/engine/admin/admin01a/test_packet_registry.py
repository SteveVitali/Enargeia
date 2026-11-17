"""The pinned packet and the closed fixed-denominator registry (AC1, packet root 6-9)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from engine.admin.admin01a import (
    OperationProvider,
    PacketError,
    RegistryError,
    load_normative_packet,
    load_registry,
)
from engine.admin.admin01a.capabilities import (
    CAPABILITIES_PATH,
    OWNERS_PATH,
    CapabilityRegistry,
)
from engine.admin.admin01a.packet import REPO_ROOT


def test_normative_packet_is_pinned_and_decodes() -> None:
    packet = load_normative_packet()
    assert len(packet.roots) == 11
    assert packet.dictionary_ids == set(packet.raw["dictionary"])
    raw = (REPO_ROOT / "docs/build/planning/v09/packets/ADMIN01A/normative.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "b037b965c946f4a1c7c2fcb110d253b697da4604f81fd49e69fe9e9752d58359"
    )


def test_packet_refuses_changed_bytes(tmp_path: Path) -> None:
    source = REPO_ROOT / "docs/build/planning/v09/packets/ADMIN01A/normative.json"
    mutated = tmp_path / "normative.json"
    mutated.write_bytes(source.read_bytes() + b" ")
    with pytest.raises(PacketError):
        load_normative_packet(path="normative.json", root=tmp_path)


def test_registry_denominator_is_fixed() -> None:
    registry = load_registry()
    assert len(registry.capabilities) == 84
    assert len(registry.operations) == 478
    canonical = {(o.method, o.route) for o in registry.operations.values()}
    assert len(canonical) == 478
    assert len(registry.route_aliases) == 17
    assert len(registry.pruned_operations) == 9
    assert len(registry.owners) == 478
    assert registry.producer_denominator == 79
    assert len(registry.inherited_duties) == 28
    assert registry.fixed_denominator_rule.startswith("Freeze accepted producer")
    modules = registry.shell_modules()
    assert len(modules) == 6
    for _module, route in modules:
        assert route.startswith("/workbench/")


def test_owner_index_covers_every_operation() -> None:
    registry = load_registry()
    doc = json.loads((REPO_ROOT / OWNERS_PATH).read_bytes())
    assert len(doc) == 478
    for op_id in registry.operations:
        owner = registry.owners[op_id]
        assert owner == doc[op_id], op_id
        # The shell registers other tickets' work; it never names itself the owner.
        assert owner != "ADMIN01A-1", op_id


def test_registry_refuses_missing_owner() -> None:
    cap_doc = json.loads((REPO_ROOT / CAPABILITIES_PATH).read_bytes())
    owners = json.loads((REPO_ROOT / OWNERS_PATH).read_bytes())
    owners.pop(next(iter(owners)))
    with pytest.raises(RegistryError):
        CapabilityRegistry.from_documents(cap_doc, owners, providers={})


def test_registry_refuses_unpinned_capability_bytes(tmp_path: Path) -> None:
    changed = tmp_path / CAPABILITIES_PATH
    changed.parent.mkdir(parents=True)
    changed.write_bytes((REPO_ROOT / CAPABILITIES_PATH).read_bytes() + b" ")
    owners = tmp_path / OWNERS_PATH
    owners.parent.mkdir(parents=True)
    owners.write_bytes((REPO_ROOT / OWNERS_PATH).read_bytes())
    with pytest.raises(RegistryError):
        CapabilityRegistry.load(root=tmp_path)


def test_registry_refuses_unpinned_owner_bytes(tmp_path: Path) -> None:
    caps = tmp_path / CAPABILITIES_PATH
    caps.parent.mkdir(parents=True)
    caps.write_bytes((REPO_ROOT / CAPABILITIES_PATH).read_bytes())
    owners = tmp_path / OWNERS_PATH
    owners.parent.mkdir(parents=True)
    owners.write_bytes((REPO_ROOT / OWNERS_PATH).read_bytes() + b" ")
    with pytest.raises(RegistryError):
        CapabilityRegistry.load(root=tmp_path)


def test_aliases_resolve_to_the_canonical_operation() -> None:
    registry = load_registry()
    for alias in registry.route_aliases:
        canonical = registry.operations[alias.operation_id]
        method = alias.method or canonical.method
        binding = registry.resolve(method, alias.route)
        assert binding is not None
        assert binding.operation.operation_id == canonical.operation_id
        assert binding.via_alias == alias.route
        direct = registry.resolve(canonical.method, canonical.route)
        assert direct is not None and direct.operation.operation_id == (
            binding.operation.operation_id
        )


def test_every_route_resolves_and_unregistered_absent() -> None:
    registry = load_registry()
    for method, route, op_id in registry.routes():
        assert registry.resolve(method, route) is not None, (method, route)
        assert registry.resolve(method, route).operation.operation_id == op_id  # type: ignore[union-attr]
    assert registry.resolve("GET", "/v1/engine/definitely-not-a-route") is None


def test_unavailable_states_name_the_owning_ticket() -> None:
    registry = load_registry()
    seen = {"ADMIN01B": 0, "ADMIN02": 0}
    for op_id, owner in registry.owners.items():
        availability = registry.availability(op_id)
        assert availability.state == "blocked"
        assert owner in (availability.reason_code or "")
        if owner in seen:
            producer = registry._producer_of[op_id]
            assert producer in (availability.reason_code or "")
            seen[owner] += 1
    assert seen["ADMIN01B"] and seen["ADMIN02"]


def test_only_injected_providers_make_available() -> None:
    class Stub(OperationProvider):
        def dispatch(self, binding: object, context: object, request: object) -> dict:
            return {"status": 200, "body": {"ok": True}}

    registry = load_registry(providers={"e201_result_read": Stub()})
    assert registry.availability("e201_result_read").state == "available"
    assert registry.availability("e201_delivery_read").state == "blocked"
    with pytest.raises(RegistryError):
        load_registry(providers={"not_an_operation": Stub()})


def test_pruned_operations_are_unsupported_not_dropped() -> None:
    registry = load_registry()
    for op_id, reason in registry.pruned_operations.items():
        availability = registry.availability(op_id)
        assert availability.state == "unsupported"
        assert reason in (availability.reason_code or "")
        assert registry.resolve("GET", f"/v1/engine/{op_id}") is None


def test_capability_view_preserves_every_declared_member() -> None:
    registry = load_registry()
    view = registry.capabilities_view()
    assert view["denominator"]["operations"] == 478
    assert len(view["capabilities"]) == 84
    for entry in view["capabilities"]:
        declared = registry.require_capability(entry["capability_id"])
        assert [o["operation_id"] for o in entry["operations"]] == list(declared.operation_ids)


def test_normative_packet_has_no_stray_packet_object_siblings() -> None:
    """The decode hardening is provable: no $packet_object node carries keys beyond
    {$packet_object, set} today (the loader still refuses them if they appear)."""
    document = load_normative_packet().raw

    def walk(node: object) -> int:
        if isinstance(node, dict):
            if "$packet_object" in node:
                assert set(node) <= {"$packet_object", "set"}
                return 1 + sum(walk(v) for v in node.values())
            return sum(walk(v) for v in node.values())
        if isinstance(node, list):
            return sum(walk(v) for v in node)
        return 0

    assert walk(document) > 0  # packet_object nodes exist and were checked
