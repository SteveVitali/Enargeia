"""Every selection is exact and complete, and the registry equals the original sources.

The ordered inventory and every body are compared with the two decoded planning companions
(DATA00J0: the 114 ``DATA00J0`` rows; DATA00F0: 176 selections, 110 ``DATA00J0`` and 66
``DATA00F0`` rows) and with the committed original files. The companions are frozen planning
artifacts, so their counts are facts of those contracts, not living-record pins.
"""

from __future__ import annotations

import collections
import hashlib
import json
from collections import Counter
from typing import Any

from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer, value_problems
from engine.schemas import (
    C201,
    C202,
    D202,
    KEY_ORDER_RELAXED,
    SELECTION_INVENTORY,
    SELECTIONS,
    SchemaRegistry,
    schema_registry,
    selection_inventory_problems,
    selection_problems,
)
from engine.synthetic import contract_cases
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS
from engine.synthetic.review_journey.source import resolve_pointer as journey_resolve_pointer
from tests.engine.schemas.support import (
    SHARED_FIXTURES_COMPANION,
    decode_shared_fixtures_companion,
    file_bytes,
)
from tests.support.paths import REPO_ROOT, packet
from tests.support.schemas import (
    CLOSURE,
    CLOSURE_SELECTIONS,
    INVENTORY_CLOSURE_SELECTIONS,
    SHARED_FIXTURE_SELECTIONS,
    SHARED_FIXTURES,
    closure_registry,
)


def test_the_companion_names_data00j0_as_sole_schema_owner(
    closure_companion: dict[str, Any],
) -> None:
    assert closure_companion["ticket"] == "DATA00J0"
    assert closure_companion["producer_interface"]["schema_owner"] == CLOSURE


def test_inventory_equals_the_companion_in_order(
    closure_companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    expected = [(s["path"], s["selector"]) for s in closure_companion["selections"]]
    assert [(d.path, s) for d, s in CLOSURE_SELECTIONS] == expected
    assert list(closure_only_registry.inventory()) == expected
    assert len(set(expected)) == len(expected) == 114
    assert closure_only_registry.provenances == (CLOSURE,)


def test_every_registered_body_equals_the_companion_and_the_original_file(
    closure_companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    assert (
        selection_problems(
            closure_only_registry, closure_companion["selections"], provenance=CLOSURE
        )
        == []
    )
    # The one registry's DATA00J0 entries pass the same complete oracle.
    one = schema_registry()
    assert selection_problems(one, closure_companion["selections"], provenance=CLOSURE) == []
    documents: dict[str, Any] = {}
    for selection, entry in zip(
        closure_companion["selections"], closure_only_registry, strict=True
    ):
        if entry.path not in documents:
            documents[entry.path] = json.loads((REPO_ROOT / entry.path).read_bytes())
        original = journey_resolve_pointer(documents[entry.path], entry.selector)
        assert entry.problems_against(original) == []
        assert entry.problems_against(selection["body"]) == []


def test_per_file_split_matches_the_root_clarification(closure_companion: dict[str, Any]) -> None:
    files = Counter(s["path"].rsplit("/", 1)[1] for s in closure_companion["selections"])
    # 110 shared with DATA00F0 (C202 68, C201 24, D201 12, F2 6) + 4 J0-only (C201 3, D201 1).
    assert files == {
        "C202-contracts.json": 68,
        "C201-contracts.json": 27,
        "D201-contracts.json": 13,
        "P01_contract.json": 6,
    }


def test_the_110_shared_selections_are_deep_equal_in_the_data00f0_companion(
    closure_companion: dict[str, Any],
    shared_fixtures_companion_by_closure_decoder: dict[str, Any],
    closure_only_registry: SchemaRegistry,
) -> None:
    mine = {(s["path"], s["selector"]): s["body"] for s in closure_companion["selections"]}
    theirs = {
        (s["path"], s["selector"]): s["body"]
        for s in shared_fixtures_companion_by_closure_decoder["selections"]
    }
    shared = set(mine) & set(theirs)
    assert len(shared) == 110
    order_only = set()
    for key in shared:
        entry = closure_only_registry.lookup_file(*key)
        assert entry.problems_against(mine[key]) == []
        assert theirs[key] == mine[key]  # deep (JSON object) equality, per the root clarification
        if entry.problems_against(theirs[key]):
            order_only.add(key[1])
    # The F0 companion's delete/set factoring moves overridden keys to the end of two objects;
    # values are equal, only key order differs. The registry keeps the original order, so F0
    # compares against these exact bodies (finding recorded in runs/DATA00J0.md).
    assert order_only == {"/$defs/EmissionRule", "/$defs/IRExpression"}
    owned_by_f0 = Counter(p.rsplit("/", 1)[1] for p, _ in set(theirs) - shared)
    assert owned_by_f0 == {
        "D202-contracts.json": 37,
        "D201-contracts.json": 23,
        "C202-contracts.json": 5,
        "C201-contracts.json": 1,
    }


def test_closure_record_agrees_except_the_recorded_c202_effective_hash(
    closure_only_registry: SchemaRegistry,
) -> None:
    closure = json.loads((packet("DATA00J0") / "closure.json").read_bytes())
    assert closure["schema_closure_unresolved"] == []
    assert closure["schema_owner"] == CLOSURE
    assert [(s["path"], s["selector"]) for s in closure["selections"]] == list(
        closure_only_registry.inventory()
    )
    for record, entry in zip(closure["selections"], closure_only_registry, strict=True):
        if entry.path.endswith("C202-contracts.json"):
            # F-021: the planning record lists a re-serialization hash, not the committed bytes.
            assert record["effective_sha256"].startswith("6ae3e371")
            assert entry.digest.startswith("b6b6855f")
        else:
            assert record["effective_sha256"] == entry.digest


# --- the DATA00F0 companion: both provenance slices against the one table ----------------


def test_every_dictionary_entry_is_read_by_the_decode() -> None:
    """Every dictionary value is a mandatory normative read: none is left unexpanded."""
    packet = json.loads(SHARED_FIXTURES_COMPANION.read_bytes())
    _, used = decode_shared_fixtures_companion()
    assert used == set(packet["dictionary"])
    assert packet["proof"]["typed_value_equal"] is True


def test_the_inventory_is_the_companion_selection_list_in_order(
    shared_fixtures_companion: dict[str, Any],
) -> None:
    selections = shared_fixtures_companion["selections"]
    assert [(d.path, s) for d, s, _ in SELECTION_INVENTORY] == [
        (x["path"], x["selector"]) for x in selections
    ]
    assert len(SELECTION_INVENTORY) == 176 and len(set(SELECTION_INVENTORY)) == 176


def test_the_split_is_110_shared_and_66_own() -> None:
    by = collections.Counter
    own = by(d.path.rsplit("/", 1)[1] for d, _ in SHARED_FIXTURE_SELECTIONS)
    shared = by(d.path.rsplit("/", 1)[1] for d, _ in INVENTORY_CLOSURE_SELECTIONS)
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
    j0 = set(closure_registry().inventory())
    inventory = {(d.path, s) for d, s, _ in SELECTION_INVENTORY}
    assert {(d.path, s) for d, s in INVENTORY_CLOSURE_SELECTIONS} == j0 & inventory
    assert not {(d.path, s) for d, s in SHARED_FIXTURE_SELECTIONS} & j0
    assert len(j0 - inventory) == 4  # J0-only selections (C201 3, D201 1) are not DATA00F0's
    # The one table is the DATA00J0 slice then the DATA00F0 slice, which is exactly the
    # companion's DATA00F0 rows in companion order.
    assert (
        tuple(
            (r.document, r.selector) for r in SELECTION_INVENTORY if r.provenance == SHARED_FIXTURES
        )
        == SHARED_FIXTURE_SELECTIONS
    )
    assert [(r.document, r.selector) for r in SELECTIONS] == [
        *CLOSURE_SELECTIONS,
        *SHARED_FIXTURE_SELECTIONS,
    ]
    assert len(SELECTIONS) == 180


def test_every_companion_body_equals_the_registered_original(
    shared_fixtures_companion: dict[str, Any], composed_registry: SchemaRegistry
) -> None:
    """The complete cross-registrar oracle: order, registrar and typed body equality."""
    assert (
        selection_inventory_problems(composed_registry, shared_fixtures_companion["selections"])
        == []
    )


def test_key_order_is_relaxed_for_exactly_the_four_reordered_bodies(
    shared_fixtures_companion: dict[str, Any],
) -> None:
    """F-023: only these four companion bodies reorder members (values equal); the other 172
    match the original strictly."""
    parsed: dict[str, Any] = {}
    needs = set()
    for item in shared_fixtures_companion["selections"]:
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
    shared_fixtures_companion: dict[str, Any], composed_registry: SchemaRegistry
) -> None:
    """The registry digest is the committed-bytes SHA-256, never the planning re-serialization
    (``effective_file_sha256`` of C202, F-021)."""
    identities = {
        v["path"]: v for v in shared_fixtures_companion["c202_schema_source_identities"].values()
    }
    for document in (C201, C202):
        assert identities[document.path]["original_sha256"] == document.sha256
        assert composed_registry.document(path=document.path).sha256 == document.sha256
    assert identities[C202.path]["effective_file_sha256"] != C202.sha256
    assert shared_fixtures_companion["c202_fixture_schema_adapter"]["source_sha256"] == C202.sha256


def test_uri_bindings_and_local_bases_reach_only_registered_documents(
    shared_fixtures_companion: dict[str, Any], composed_registry: SchemaRegistry
) -> None:
    """The C202 binding is the registered document; the adapter targets' transitive closure
    stays inside registered C202/C201 bodies, so the E201 binding and the F1/E201 local bases
    are never reached and nothing from those files is (partially) registered."""
    bindings = {b["uri"]: b for b in shared_fixtures_companion["c202_schema_uri_bindings"]}
    assert composed_registry.document(uri=C202.uri).path == bindings[C202.uri]["source_path"]
    assert bindings[C202.uri]["base_selector"] == C202.root == ""
    registered_paths = {d.path for d in composed_registry.documents}
    for binding in bindings.values():
        if binding["uri"] != C202.uri:
            assert binding["source_path"] not in registered_paths
    for path in shared_fixtures_companion["c202_local_schema_bases"]:
        if path not in (C202.path, C201.path):
            assert path not in registered_paths

    reached: set[str] = set()
    todo = [composed_registry.lookup_file(C202.path, a.schema_selector) for a in CASE_ASSIGNMENTS]
    seen: set[str] = set()
    while todo:
        entry = todo.pop()
        if entry.uri in seen:
            continue
        seen.add(entry.uri)
        reached.add(entry.path)
        todo.extend(composed_registry.resolve_ref(entry, ref).entry for _, ref in entry.refs())
    assert reached == {C202.path, C201.path}


def test_the_83_assignments_equal_the_companion(shared_fixtures_companion: dict[str, Any]) -> None:
    adapter = shared_fixtures_companion["c202_fixture_schema_adapter"]
    expected = adapter["assignments"]
    assert len(CASE_ASSIGNMENTS) == len(expected) == 83
    for pinned, item in zip(CASE_ASSIGNMENTS, expected, strict=True):
        assert item["source_path"] == C202.path
        assert item["fixture_body_owner"] == contract_cases.assignments.FIXTURE_BODY_PROVENANCE
        assert (pinned.case_selector, pinned.body_selector, pinned.schema_target) == (
            item["case_selector"],
            item["body_selector"],
            item["schema_target"],
        )
        metadata = pinned.metadata()
        assert list(metadata) == list(item["case_metadata"])
        assert all(type(metadata[k]) is type(v) for k, v in item["case_metadata"].items())
        assert metadata == item["case_metadata"]
    groups = collections.Counter(a.group for a in CASE_ASSIGNMENTS)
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
    order = [g for g in dict.fromkeys(a.group for a in CASE_ASSIGNMENTS)]
    assert order == [f"{top}{inner}" for top, inner in contract_cases.GROUPS]
    for group in order:
        indices = [a.index for a in CASE_ASSIGNMENTS if a.group == group]
        assert indices == list(range(len(indices)))


def test_the_adapter_has_25_schema_targets_20_of_them_from_data00j0(
    composed_registry: SchemaRegistry,
) -> None:
    targets = {a.schema_selector for a in CASE_ASSIGNMENTS}
    registrars = collections.Counter(
        composed_registry.lookup_file(C202.path, t).provenance for t in targets
    )
    assert len(targets) == 25 and registrars == {"DATA00J0": 20, "DATA00F0": 5}


def test_record150_and_old_fixture_content_are_not_registered(
    composed_registry: SchemaRegistry,
) -> None:
    """Root note 1 (A3 boundary): DATA00F0 registers no schema for E201 record150, validates
    neither its scope_vector nor release_candidate, and claims nothing about the D201-fixtures
    canonical_manifest references."""
    paths = {d.path for d in composed_registry.documents}
    assert not any("fixture" in p.lower() for p in paths)
    assert not any("E201" in p for p in paths)
    for entry in composed_registry:
        assert "fixture-content" not in json.dumps(entry.body(), default=str)


def test_each_pinned_row_digest_is_the_original_case_row() -> None:
    """Recomputed independently (stdlib json, sorted keys, ASCII; the declared fixture codec)."""
    source = json.loads(file_bytes(C202.path))
    for assignment in CASE_ASSIGNMENTS:
        row = resolve_pointer(source, assignment.case_selector)
        text = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        assert hashlib.sha256(text.encode("ascii")).hexdigest() == assignment.row_sha256
