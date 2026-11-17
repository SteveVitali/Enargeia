"""DATA00J0 fixtures: the pinned original bytes, the J0 registry, and the decoded planning packet.

The companion (``docs/build/planning/v09/packets/DATA00J0/companion.json``) is decoded here with
its own ``decode_rule`` (``$packet_value`` expands a dictionary entry; ``$packet_object`` expands
a base object and replaces exactly the named keys, same key set, no implicit deletion). The
decoder is test-only and independent of the library, so the library's inventory and bodies are
checked against the planning contract, never against themselves.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from engine.data import data00j0
from engine.data.data00j0 import J0_DOCUMENTS, SchemaRegistry

ROOT = Path(__file__).resolve().parents[4]
PACKETS = ROOT / "docs/build/planning/v09/packets"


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


@pytest.fixture(scope="session")
def companion() -> dict[str, Any]:
    return decode_companion(PACKETS / "DATA00J0/companion.json")


@pytest.fixture(scope="session")
def f0_companion() -> dict[str, Any]:
    return decode_companion(PACKETS / "DATA00F0/companion.json")


@pytest.fixture(scope="session")
def registry() -> SchemaRegistry:
    return data00j0.j0_registry()


@pytest.fixture(scope="session")
def originals() -> dict[str, bytes]:
    """The committed bytes of the four J0 documents, by repository path."""
    return {d.path: (ROOT / d.path).read_bytes() for d in J0_DOCUMENTS}
