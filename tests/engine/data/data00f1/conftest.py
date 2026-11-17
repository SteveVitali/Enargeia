"""DATA00F1 test fixtures: the decoded planning companion, the built corpus and resolver.

The companion (``docs/build/planning/v09/packets/DATA00F1/companion.json``) is decoded
here with its own ``readable-json-object-overrides/1`` decode rule: ``{$packet_value:
id}`` expands ``dictionary[id]``; ``{$packet_object: id, delete: [...], set: {...}}``
expands the base object, deletes exactly the listed keys, then adds/replaces each
``set`` key. The decoder is test-only and independent of the library, so the library
is checked against the planning contract.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from engine.data import data00f1
from engine.data.data00f1 import FixtureFactory

ROOT = Path(__file__).resolve().parents[4]
COMPANION = ROOT / "docs/build/planning/v09/packets/DATA00F1/companion.json"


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
                key = node["$packet_value"]
                used.add(key)
                return expand(dictionary[key])
            if "$packet_object" in node:
                base = dict(expand(dictionary[node["$packet_object"]]))
                used.add(node["$packet_object"])
                for key in node.get("delete", []):
                    if key not in base:
                        raise DecodeError(f"delete {key} absent from {node['$packet_object']}")
                    del base[key]
                for key, value in node.get("set", {}).items():
                    base[key] = expand(value)
                return base
            return {k: expand(v) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(v) for v in node]
        return node

    roots = expand(packet["roots"])
    return roots, used


def file_bytes(path: Path | str) -> bytes:
    return (ROOT / path).read_bytes() if not Path(path).is_absolute() else Path(path).read_bytes()


@pytest.fixture(scope="session")
def companion() -> dict[str, Any]:
    roots, _ = decode()
    return roots


@pytest.fixture(scope="session")
def factory() -> FixtureFactory:
    return FixtureFactory.load()


@pytest.fixture(scope="session")
def corpus(factory: FixtureFactory) -> data00f1.FixtureCorpus:
    return factory.corpus()


@pytest.fixture(scope="session")
def accepted_registry() -> Any:
    """SEM00F's immutable accepted-C202 registry, injected structurally."""
    from engine.semantics import sem00f

    return sem00f.load_fixture(realm="synthetic-fixture").registry


@pytest.fixture(scope="session")
def resolver(factory: FixtureFactory, accepted_registry: Any) -> data00f1.FixtureResolver:
    return factory.resolver(accepted=accepted_registry)
