"""Schema fixtures: the pinned original bytes, the one registry and validator, the registry of
the DATA00J0 slice alone, and the two decoded planning packets.

The DATA00J0 companion (``docs/build/planning/v09/packets/DATA00J0/companion.json``) is decoded
here with its own ``decode_rule`` (``$packet_value`` expands a dictionary entry;
``$packet_object`` expands a base object and replaces exactly the named keys, same key set, no
implicit deletion) by ``decode_companion``. The DATA00F0 companion is decoded by ``decode``, its
own independent decoder (``{$packet_object: id, delete: [...], set: {...}}`` expands the base
object, deletes exactly the listed keys, then adds/replaces each ``set`` key; malformed packet
nodes are refused). Both decoders are test-only and independent of the library, so the library's
inventory and bodies are checked against the planning contracts, never against themselves.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from engine.schemas import SchemaRegistry, SchemaValidator, schema_registry, schema_validator
from engine.synthetic import REALM, review_journey
from tests.support.paths import PACKETS, REPO_ROOT, packet
from tests.support.schemas import CLOSURE_DOCUMENTS, closure_registry

COMPANION = packet("DATA00F0") / "companion.json"


class DecodeError(ValueError):
    pass


def decode_companion(path: Path) -> dict[str, Any]:
    """The losslessly decoded ``roots`` of a dictionary-encoded companion."""
    packet = json.loads(path.read_bytes())
    dictionary = packet["dictionary"]

    def decode(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node) == {"$packet_value"}:
                return decode(dictionary[node["$packet_value"]])
            if set(node) == {"$packet_object", "set"}:
                # DATA00J0 rule: replace exactly the named keys; same key set as the base.
                base = decode(dictionary[node["$packet_object"]])
                explicit = {k: decode(v) for k, v in node["set"].items()}
                if not isinstance(base, dict) or not set(explicit) <= set(base):
                    raise DecodeError(f"override keys {sorted(explicit)} not in the base object")
                return {k: explicit.get(k, v) for k, v in base.items()}
            if set(node) == {"$packet_object", "delete", "set"}:
                # DATA00F0 rule: delete exactly the listed keys, then add/replace each set key.
                base = decode(dictionary[node["$packet_object"]])
                if not isinstance(base, dict) or not set(node["delete"]) <= set(base):
                    raise DecodeError(f"deleted keys {node['delete']} not in the base object")
                kept = {k: v for k, v in base.items() if k not in node["delete"]}
                return kept | {k: decode(v) for k, v in node["set"].items()}
            return {k: decode(v) for k, v in node.items()}
        if isinstance(node, list):
            return [decode(item) for item in node]
        return node

    roots = decode(packet["roots"])
    assert isinstance(roots, dict)
    return roots


def decode(path: Path = COMPANION) -> tuple[dict[str, Any], set[str]]:
    """The DATA00F0 decoder: the decoded ``roots`` and the set of dictionary ids it used."""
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


def file_bytes(path: str) -> bytes:
    return (REPO_ROOT / path).read_bytes()


@pytest.fixture(scope="session")
def companion() -> dict[str, Any]:
    return decode_companion(PACKETS / "DATA00J0/companion.json")


@pytest.fixture(scope="session")
def f0_companion() -> dict[str, Any]:
    return decode_companion(PACKETS / "DATA00F0/companion.json")


@pytest.fixture(scope="session")
def shared_fixtures_companion() -> dict[str, Any]:
    """The DATA00F0 companion decoded by its own decoder (``decode``)."""
    return decode()[0]


@pytest.fixture(scope="session")
def registry() -> SchemaRegistry:
    """The one registry (all 180 entries)."""
    return schema_registry()


@pytest.fixture(scope="session")
def closure_only_registry() -> SchemaRegistry:
    """A registry of the DATA00J0 slice alone (114 entries), separate from the one registry."""
    return closure_registry()


@pytest.fixture(scope="session")
def validator() -> SchemaValidator:
    return schema_validator()


@pytest.fixture(scope="session")
def fixture() -> review_journey.PopulatedFixture:
    return review_journey.load_journey(realm=REALM)


@pytest.fixture(scope="session")
def originals() -> dict[str, bytes]:
    """The committed bytes of the four DATA00J0 documents, by repository path."""
    return {d.path: (REPO_ROOT / d.path).read_bytes() for d in CLOSURE_DOCUMENTS}
