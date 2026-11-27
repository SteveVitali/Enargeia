"""DATA00F0 fixtures: the decoded planning companion, the one schema registry and validator, and
SEM00F's loaded fixture.

The companion (``docs/build/planning/v09/packets/DATA00F0/companion.json``) is decoded here with
its own ``decode_rule``: ``{$packet_value: id}`` expands ``dictionary[id]``; ``{$packet_object:
id, delete: [...], set: {...}}`` expands the base object, deletes exactly the listed keys, then
adds/replaces each ``set`` key. The decoder is test-only and independent of the library (and of
DATA00J0's test decoder), so the library is checked against the planning contract.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from engine.schemas import SchemaRegistry, SchemaValidator, schema_registry, schema_validator
from engine.synthetic import REALM, contract_cases, review_journey
from tests.support.paths import REPO_ROOT, packet

COMPANION = packet("DATA00F0") / "companion.json"


class DecodeError(ValueError):
    pass


def decode(path: Path = COMPANION) -> tuple[dict[str, Any], set[str]]:
    """The decoded ``roots`` and the set of dictionary ids the decode used."""
    packet = json.loads(path.read_bytes())
    dictionary = packet["dictionary"]
    used: set[str] = set()

    def expand(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node) == {"$packet_value"}:
                used.add(node["$packet_value"])
                return expand(dictionary[node["$packet_value"]])
            if set(node) == {"$packet_object", "delete", "set"}:
                used.add(node["$packet_object"])
                base = expand(dictionary[node["$packet_object"]])
                if not isinstance(base, dict) or not set(node["delete"]) <= set(base):
                    raise DecodeError(f"deleted keys {node['delete']} are not in the base")
                kept = {k: v for k, v in base.items() if k not in node["delete"]}
                return kept | {k: expand(v) for k, v in node["set"].items()}
            if "$packet_value" in node or "$packet_object" in node:
                raise DecodeError(f"malformed packet node {sorted(node)}")
            return {k: expand(v) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(item) for item in node]
        return node

    roots = expand(packet["roots"])
    assert isinstance(roots, dict)
    return roots, used


@pytest.fixture(scope="session")
def companion() -> dict[str, Any]:
    return decode()[0]


@pytest.fixture(scope="session")
def registry() -> SchemaRegistry:
    return schema_registry()


@pytest.fixture(scope="session")
def validator() -> SchemaValidator:
    return schema_validator()


@pytest.fixture(scope="session")
def fixture() -> review_journey.PopulatedFixture:
    return review_journey.load_journey(realm=REALM)


@pytest.fixture(scope="session")
def report(fixture: review_journey.PopulatedFixture) -> contract_cases.CaseReport:
    return contract_cases.check_contract_cases(fixture)


def file_bytes(path: str) -> bytes:
    return (REPO_ROOT / path).read_bytes()
