"""DATA00F1 fixtures: the decoded planning companion, the produced corpus, SEM00F's loaded C202
fixture, and helpers that build mutated parsed documents for adverse cases.

The companion (``docs/build/planning/v09/packets/DATA00F1/companion.json``) is decoded with its
own ``decode_rule`` by a test-only decoder independent of the library, so the library is checked
against the planning contract, not against itself.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from engine.data import data00f1
from engine.data.data00f1 import FIXTURE_DOCUMENTS, FixtureCorpus, ParsedDocument
from engine.foundation.fund02 import cjson
from engine.foundation.fund02.producers import fixture_python_json_ascii_sha256
from engine.semantics import sem00f

ROOT = Path(__file__).resolve().parents[4]
PACKET = ROOT / "docs/build/planning/v09/packets/DATA00F1"
COMPANION = PACKET / "companion.json"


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
            if "$packet_object" in node:
                if not set(node) <= {"$packet_object", "delete", "set"}:
                    raise DecodeError(f"malformed packet object {sorted(node)}")
                used.add(node["$packet_object"])
                base = expand(dictionary[node["$packet_object"]])
                deleted = node.get("delete", [])
                if not isinstance(base, dict) or not set(deleted) <= set(base):
                    raise DecodeError(f"deleted keys {deleted} are not in the base")
                kept = {k: v for k, v in base.items() if k not in deleted}
                return kept | {k: expand(v) for k, v in node.get("set", {}).items()}
            if "$packet_value" in node:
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
def corpus() -> FixtureCorpus:
    return data00f1.load_corpus(realm=data00f1.SYNTHETIC_REALM)


@pytest.fixture(scope="session")
def fixture() -> sem00f.PopulatedFixture:
    return sem00f.load_fixture(realm=sem00f.REALM)


def file_bytes(path: str) -> bytes:
    return (ROOT / path).read_bytes()


def plain_documents() -> dict[str, Any]:
    """Fresh stdlib views of the four pinned documents (to mutate)."""
    return {d.path: json.loads(file_bytes(d.path)) for d in FIXTURE_DOCUMENTS}


def parsed(plains: dict[str, Any]) -> dict[str, ParsedDocument]:
    """Parsed documents built from (possibly mutated) plain views, bypassing the byte pin so
    the checks after it are exercised; both views come from the same value."""
    return {
        d.path: ParsedDocument(d, cjson.parse(json.dumps(plains[d.path]).encode()), plains[d.path])
        for d in FIXTURE_DOCUMENTS
    }


def mutated(change: Callable[[dict[str, Any]], None]) -> dict[str, ParsedDocument]:
    plains = copy.deepcopy(_PLAINS)
    change(plains)
    return parsed(plains)


def rehash(record: dict[str, Any]) -> None:
    """Recompute an E201 wrapper's whole-body digest after its body was changed."""
    record["body_sha256"] = fixture_python_json_ascii_sha256(record["body"])


def exact(value: Any) -> Any:
    return cjson.parse(json.dumps(value).encode())


_PLAINS = plain_documents()
E201 = data00f1.E201_STATE.path
D201 = data00f1.D201_FIXTURES.path
D202 = data00f1.D202_FIXTURES.path
