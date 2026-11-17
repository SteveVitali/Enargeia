"""The library's pinned tables equal the decoded DATA00F1 companion and the sources.

Assertions here are over frozen planning and design artifacts (the adopted packet and the
SHA-256-pinned design files), not living records.
"""

from __future__ import annotations

import hashlib
import json

from engine.data.data00f1 import (
    A3_SELECTOR,
    D201F,
    D202F,
    E201,
    F1_DOCUMENTS,
    F1_SELECTIONS,
)
from engine.foundation.fund02 import cjson

from .conftest import COMPANION, ROOT, decode


def test_every_dictionary_entry_is_read_by_the_decode() -> None:
    """Every dictionary value is a mandatory normative read: none is left unexpanded."""
    packet = json.loads(COMPANION.read_bytes())
    _, used = decode()
    assert used == set(packet["dictionary"])


def test_the_selections_are_the_companion_selection_list_in_order(
    companion: dict,
) -> None:
    """Exactly 30 selections, companion order, with owner and consumer metadata."""
    selections = companion["selections"]
    assert len(selections) == 30
    assert len(F1_SELECTIONS) == 30
    for selection, row in zip(F1_SELECTIONS, selections, strict=False):
        assert selection.document.path == row["path"]
        assert selection.selector == row["selector"]
        assert selection.semantic_owner == row["current_semantic_owner"]
        assert list(selection.consumers) == list(row["consumers"])


def test_the_companion_bodies_equal_the_recorded_entries(corpus, companion: dict) -> None:
    """Every materialized entry is canonically identical to the companion's body."""
    selections = companion["selections"]
    for record, row in zip(corpus, selections, strict=False):
        assert cjson.encode(record.entry()) == cjson.encode(row["body"]), row["selector"]


def test_the_document_pins_are_the_committed_bytes() -> None:
    """Each pinned hash equals the SHA-256 of the committed file."""
    for document in F1_DOCUMENTS:
        assert hashlib.sha256((ROOT / document.path).read_bytes()).hexdigest() == (document.sha256)


def test_d201f_pin_matches_the_packet_provenance() -> None:
    """D201-fixtures.json is pinned identically by packet and committed bytes."""
    json.loads(COMPANION.read_bytes())
    closure = json.loads(
        (ROOT / "docs/build/planning/v09/packets/DATA00F1/closure.json").read_bytes()
    )
    by_path = {s["path"]: s["sha256"] for s in closure["selections"]}
    assert by_path[D201F.path] == D201F.sha256


def test_the_packet_stale_provenance_hashes_are_a_recorded_deviation() -> None:
    """closure.json pins stale hashes for E201 and D202F: the committed bytes (whose
    selected entries match every companion body exactly) are the pinned contract — the
    discrepancy is a recorded packet defect, never silently rewritten."""
    closure = json.loads(
        (ROOT / "docs/build/planning/v09/packets/DATA00F1/closure.json").read_bytes()
    )
    by_path = {s["path"]: s["sha256"] for s in closure["selections"]}
    assert by_path[E201.path] != E201.sha256
    assert by_path[E201.path] == (
        "1fed11a3220b9638192e9303ba08b436f1adab0b1d3cb399342e1117b8dfd5e3"
    )
    assert by_path[D202F.path] != D202F.sha256


def test_only_records_150_is_the_a3_selection(companion: dict) -> None:
    assert A3_SELECTOR == "/records/150"
    assert sum(1 for s in F1_SELECTIONS if s.selector == A3_SELECTOR) == 1


def test_the_companions_normative_roots_are_present(companion: dict) -> None:
    """currentness and the old-generation scope boundary are normative reads."""
    assert "currentness" in companion
    assert "old_generation_scope_boundary" in companion
    assert "scope" in companion
    currentness = companion["currentness"]
    assert "Static fixture body validity never provides eligibility" in str(currentness)
    boundary = companion["old_generation_scope_boundary"]
    assert "historical fixture-content/1 remains unavailable" in str(boundary).lower() or (
        "fixture-content/1" in str(boundary)
    )
