"""SEM00F fixtures: the pinned adopted C202 source, the loaded fixture, fresh journey copies,
the original recipe as a differential oracle, and the decoded SEM00F planning packet.

The recipe text is executed from the SHA-256-pinned source bytes (test-only oracle, never
library code): the library must agree with it on the positive fixture and on every mutation it
rejects. Nothing here edits, normalizes or re-hashes the adopted fixture.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from engine.semantics import sem00f
from engine.semantics.sem00f import source

ROOT = Path(__file__).resolve().parents[4]
PACKET = ROOT / "docs/build/planning/v09/packets/SEM00F"


@pytest.fixture(scope="session")
def raw() -> bytes:
    return source.read_source(sem00f.C202_SOURCE)


@pytest.fixture(scope="session")
def document(raw: bytes) -> Any:
    return json.loads(raw)


@pytest.fixture(scope="session")
def loaded() -> sem00f.PopulatedFixture:
    return sem00f.load_fixture(realm=sem00f.REALM)


@pytest.fixture
def journey(document: Any) -> Any:
    """A fresh, mutable deep copy of /x_review_journey for one test."""
    return copy.deepcopy(document["x_review_journey"])


@pytest.fixture(scope="session")
def recipe(document: Any) -> Callable[[Any], dict[str, Any]]:
    """The adopted recipe's ``validate_journey`` exactly as written in the pinned source."""
    namespace: dict[str, Any] = {}
    exec(document["x_journey_consistency_recipe"]["function_source"], namespace)
    return namespace["validate_journey"]  # type: ignore[no-any-return]


def _decode_rows(value: Any, layouts: list[list[str]], nodes: list[Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$pack"}:
            return _decode_rows(nodes[value["$pack"]], layouts, nodes)
        if set(value) == {"$row"}:
            row = value["$row"]
            header = layouts[row[0]]
            assert len(header) == len(row) - 1
            pairs = zip(header, row[1:], strict=True)
            return {k: _decode_rows(v, layouts, nodes) for k, v in pairs}
        return {k: _decode_rows(v, layouts, nodes) for k, v in value.items()}
    if isinstance(value, list):
        return [_decode_rows(v, layouts, nodes) for v in value]
    return value


@pytest.fixture(scope="session")
def packet_root() -> Any:
    """contract.factored.json decoded by its declared field-table/$pack rule."""
    data = json.loads((PACKET / "contract.factored.json").read_bytes())
    document = data["document"]
    roots = _decode_rows(document["roots"], data["record_layouts"], document["nodes"])
    assert len(roots) == 1
    return roots[0]


def _decode_objects(value: Any, dictionary: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$packet_value"}:
            return _decode_objects(dictionary[value["$packet_value"]], dictionary)
        if "$packet_object" in value:
            base = copy.deepcopy(_decode_objects(dictionary[value["$packet_object"]], dictionary))
            for key in value.get("delete", []):
                del base[key]
            for key, item in value.get("set", {}).items():
                base[key] = _decode_objects(item, dictionary)
            return base
        return {k: _decode_objects(v, dictionary) for k, v in value.items()}
    if isinstance(value, list):
        return [_decode_objects(v, dictionary) for v in value]
    return value


@pytest.fixture(scope="session")
def interface_audit() -> Any:
    """interface-contracts.json decoded by its declared $packet_value/$packet_object rule."""
    data = json.loads((PACKET / "interface-contracts.json").read_bytes())
    return _decode_objects(data["roots"][0], data["dictionary"])
