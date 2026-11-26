"""The library's pinned tables equal the decoded DATA00F0 companion and the original sources.

Assertions here are over frozen planning and design artifacts (the adopted packet and the
SHA-256-pinned design files), not living records.
"""

from __future__ import annotations

import collections
import hashlib
import json
from typing import Any

from engine.data import data00f0
from engine.data.data00f0 import (
    C202_ASSIGNMENTS,
    D202,
    F0_INVENTORY,
    F0_SELECTIONS,
    KEY_ORDER_RELAXED,
    SHARED_SELECTIONS,
    inventory_problems,
)
from engine.data.data00j0 import C201, C202, SchemaRegistry, j0_registry
from engine.data.data00j0.pointer import resolve_pointer, value_problems
from engine.foundation.fund02 import cjson
from tests.support.paths import REPO_ROOT, packet

from .conftest import COMPANION, decode, file_bytes


def test_every_dictionary_entry_is_read_by_the_decode() -> None:
    """Every dictionary value is a mandatory normative read: none is left unexpanded."""
    packet = json.loads(COMPANION.read_bytes())
    _, used = decode()
    assert used == set(packet["dictionary"])
    assert packet["proof"]["typed_value_equal"] is True


def test_the_inventory_is_the_companion_selection_list_in_order(companion: dict[str, Any]) -> None:
    selections = companion["selections"]
    assert [(d.path, s) for d, s, _ in F0_INVENTORY] == [
        (x["path"], x["selector"]) for x in selections
    ]
    assert len(F0_INVENTORY) == 176 and len(set(F0_INVENTORY)) == 176


def test_the_split_is_110_shared_and_66_own() -> None:
    by = collections.Counter
    own = by(d.path.rsplit("/", 1)[1] for d, _ in F0_SELECTIONS)
    shared = by(d.path.rsplit("/", 1)[1] for d, _ in SHARED_SELECTIONS)
    assert own == {
        "D202-contracts.json": 37,
        "D201-contracts.json": 23,
        "C202-contracts.json": 5,
        "C201-contracts.json": 1,
    }
    assert shared == {
        "C202-contracts.json": 68,
        "C201-contracts.json": 24,
        "D201-contracts.json": 12,
        "P01_contract.json": 6,
    }
    j0 = set(j0_registry().inventory())
    inventory = {(d.path, s) for d, s, _ in F0_INVENTORY}
    assert {(d.path, s) for d, s in SHARED_SELECTIONS} == j0 & inventory
    assert not {(d.path, s) for d, s in F0_SELECTIONS} & j0
    assert len(j0 - inventory) == 4  # J0-only selections (C201 3, D201 1) are not DATA00F0's


def test_every_companion_body_equals_the_registered_original(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    """The complete cross-registrar oracle: order, registrar and typed body equality."""
    assert inventory_problems(registry, companion["selections"]) == []


def test_key_order_is_relaxed_for_exactly_the_four_reordered_bodies(
    companion: dict[str, Any],
) -> None:
    """F-023: only these four companion bodies reorder members (values equal); the other 172
    match the original strictly."""
    parsed: dict[str, Any] = {}
    needs = set()
    for item in companion["selections"]:
        if item["path"] not in parsed:
            parsed[item["path"]] = cjson.parse(file_bytes(item["path"]))
        exact = resolve_pointer(parsed[item["path"]], item["selector"])
        assert value_problems(exact, item["body"], key_order=False) == []
        if value_problems(exact, item["body"]):
            needs.add((item["path"], item["selector"]))
    assert needs == KEY_ORDER_RELAXED


def test_d202_identity_is_its_own_id_and_committed_bytes() -> None:
    data = file_bytes(D202.path)
    assert hashlib.sha256(data).hexdigest() == D202.sha256
    assert json.loads(data)["$id"] == D202.uri
    effective = json.loads(
        (REPO_ROOT / "docs/build/planning/v09/effective-index.json").read_bytes()
    )
    row = next(f for f in effective["files"] if f["path"] == D202.path)
    assert row["original_sha256"] == row["effective_file_sha256"] == D202.sha256
    closure = json.loads((packet("DATA00F0") / "closure.json").read_bytes())
    assert {s["sha256"] for s in closure["selections"] if s["path"] == D202.path} == {D202.sha256}


def test_c202_source_identities_use_the_original_bytes(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    """The registry digest is the committed-bytes SHA-256, never the planning re-serialization
    (``effective_file_sha256`` of C202, F-021)."""
    identities = {v["path"]: v for v in companion["c202_schema_source_identities"].values()}
    for document in (C201, C202):
        assert identities[document.path]["original_sha256"] == document.sha256
        assert registry.document(path=document.path).sha256 == document.sha256
    assert identities[C202.path]["effective_file_sha256"] != C202.sha256
    assert companion["c202_fixture_schema_adapter"]["source_sha256"] == C202.sha256


def test_uri_bindings_and_local_bases_reach_only_registered_documents(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    """The C202 binding is the registered document; the adapter targets' transitive closure
    stays inside registered C202/C201 bodies, so the E201 binding and the F1/E201 local bases
    are never reached and nothing from those files is (partially) registered."""
    bindings = {b["uri"]: b for b in companion["c202_schema_uri_bindings"]}
    assert registry.document(uri=C202.uri).path == bindings[C202.uri]["source_path"]
    assert bindings[C202.uri]["base_selector"] == C202.root == ""
    registered_paths = {d.path for d in registry.documents}
    for binding in bindings.values():
        if binding["uri"] != C202.uri:
            assert binding["source_path"] not in registered_paths
    for path in companion["c202_local_schema_bases"]:
        if path not in (C202.path, C201.path):
            assert path not in registered_paths

    reached: set[str] = set()
    todo = [registry.lookup_file(C202.path, a.schema_selector) for a in C202_ASSIGNMENTS]
    seen: set[str] = set()
    while todo:
        entry = todo.pop()
        if entry.uri in seen:
            continue
        seen.add(entry.uri)
        reached.add(entry.path)
        todo.extend(registry.resolve_ref(entry, ref).entry for _, ref in entry.refs())
    assert reached == {C202.path, C201.path}


def test_the_83_assignments_equal_the_companion(companion: dict[str, Any]) -> None:
    adapter = companion["c202_fixture_schema_adapter"]
    expected = adapter["assignments"]
    assert len(C202_ASSIGNMENTS) == len(expected) == 83
    for pinned, item in zip(C202_ASSIGNMENTS, expected, strict=True):
        assert item["source_path"] == C202.path
        assert item["fixture_body_owner"] == data00f0.assignments.FIXTURE_BODY_OWNER
        assert (pinned.case_selector, pinned.body_selector, pinned.schema_target) == (
            item["case_selector"],
            item["body_selector"],
            item["schema_target"],
        )
        metadata = pinned.metadata()
        assert list(metadata) == list(item["case_metadata"])
        assert all(type(metadata[k]) is type(v) for k, v in item["case_metadata"].items())
        assert metadata == item["case_metadata"]
    groups = collections.Counter(a.group for a in C202_ASSIGNMENTS)
    # The assignments list governs over the prose ("6 schema_instance_checks, 7 correction
    # instances and 10 review correction instances"): 66 + 10 + 7, as the source has.
    assert groups == {
        "/x_review_journey/artifacts": 66,
        "/schema_instance_checks": 10,
        "/x_review_correction_instances": 7,
    }
    source = json.loads(file_bytes(C202.path))
    assert len(source["x_review_journey"]["artifacts"]) == 66
    assert len(source["schema_instance_checks"]) == 10
    assert len(source["x_review_correction_instances"]) == 7


def test_assignment_order_is_group_then_index() -> None:
    order = [g for g in dict.fromkeys(a.group for a in C202_ASSIGNMENTS)]
    assert order == [f"{top}{inner}" for top, inner in data00f0.GROUPS]
    for group in order:
        indices = [a.index for a in C202_ASSIGNMENTS if a.group == group]
        assert indices == list(range(len(indices)))


def test_the_adapter_has_25_schema_targets_20_of_them_from_data00j0(
    registry: SchemaRegistry,
) -> None:
    targets = {a.schema_selector for a in C202_ASSIGNMENTS}
    registrars = collections.Counter(registry.lookup_file(C202.path, t).registrar for t in targets)
    assert len(targets) == 25 and registrars == {"DATA00J0": 20, "DATA00F0": 5}


def test_record150_and_old_fixture_content_are_not_registered(registry: SchemaRegistry) -> None:
    """Root note 1 (A3 boundary): DATA00F0 registers no schema for E201 record150, validates
    neither its scope_vector nor release_candidate, and claims nothing about the D201-fixtures
    canonical_manifest references."""
    paths = {d.path for d in registry.documents}
    assert not any("fixture" in p.lower() for p in paths)
    assert not any("E201" in p for p in paths)
    for entry in registry:
        assert "fixture-content" not in json.dumps(entry.body(), default=str)


def test_each_pinned_row_digest_is_the_original_case_row() -> None:
    """Recomputed independently (stdlib json, sorted keys, ASCII; the declared fixture codec)."""
    source = json.loads(file_bytes(C202.path))
    for assignment in C202_ASSIGNMENTS:
        row = resolve_pointer(source, assignment.case_selector)
        text = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        assert hashlib.sha256(text.encode("ascii")).hexdigest() == assignment.row_sha256
