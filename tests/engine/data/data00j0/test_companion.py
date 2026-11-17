"""AC1: every owned selection is exact and complete, and the registry equals the original source.

The ordered inventory and every body are compared with the decoded planning companion (a frozen
planning artifact, so its counts are facts of that contract, not living-record pins) and with
the committed original files.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from engine.data.data00j0 import J0_SELECTIONS, REGISTRAR, SchemaRegistry
from engine.data.data00j0.registry import selection_problems
from engine.semantics.sem00f.source import resolve_pointer

from .conftest import ROOT


def test_the_companion_names_data00j0_as_sole_schema_owner(companion: dict[str, Any]) -> None:
    assert companion["ticket"] == "DATA00J0"
    assert companion["producer_interface"]["schema_owner"] == REGISTRAR


def test_inventory_equals_the_companion_in_order(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    expected = [(s["path"], s["selector"]) for s in companion["selections"]]
    assert [(d.path, s) for d, s in J0_SELECTIONS] == expected
    assert list(registry.inventory()) == expected
    assert len(set(expected)) == len(expected) == 114
    assert registry.registrars == (REGISTRAR,)


def test_every_registered_body_equals_the_companion_and_the_original_file(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    assert selection_problems(registry, companion["selections"]) == []
    documents: dict[str, Any] = {}
    for selection, entry in zip(companion["selections"], registry, strict=True):
        if entry.path not in documents:
            documents[entry.path] = json.loads((ROOT / entry.path).read_bytes())
        original = resolve_pointer(documents[entry.path], entry.selector)
        assert entry.problems_against(original) == []
        assert entry.problems_against(selection["body"]) == []


def test_per_file_split_matches_the_root_clarification(companion: dict[str, Any]) -> None:
    files = Counter(s["path"].rsplit("/", 1)[1] for s in companion["selections"])
    # 110 shared with DATA00F0 (C202 68, C201 24, D201 12, F2 6) + 4 J0-only (C201 3, D201 1).
    assert files == {
        "C202-contracts.json": 68,
        "C201-contracts.json": 27,
        "D201-contracts.json": 13,
        "P01_contract.json": 6,
    }


def test_the_110_shared_selections_are_deep_equal_in_the_data00f0_companion(
    companion: dict[str, Any], f0_companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    mine = {(s["path"], s["selector"]): s["body"] for s in companion["selections"]}
    theirs = {(s["path"], s["selector"]): s["body"] for s in f0_companion["selections"]}
    shared = set(mine) & set(theirs)
    assert len(shared) == 110
    order_only = set()
    for key in shared:
        entry = registry.lookup_file(*key)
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
    registry: SchemaRegistry,
) -> None:
    closure = json.loads(
        (ROOT / "docs/build/planning/v09/packets/DATA00J0/closure.json").read_bytes()
    )
    assert closure["schema_closure_unresolved"] == []
    assert closure["schema_owner"] == REGISTRAR
    assert [(s["path"], s["selector"]) for s in closure["selections"]] == list(registry.inventory())
    for record, entry in zip(closure["selections"], registry, strict=True):
        if entry.path.endswith("C202-contracts.json"):
            # F-021: the planning record lists a re-serialization hash, not the committed bytes.
            assert record["effective_sha256"].startswith("6ae3e371")
            assert entry.digest.startswith("b6b6855f")
        else:
            assert record["effective_sha256"] == entry.digest
