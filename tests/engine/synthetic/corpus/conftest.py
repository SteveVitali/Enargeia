"""Corpus fixtures: the decoded planning companion, the loaded review journey, the built corpus
and helpers to build a corpus from changed source bytes with a pin bypassed (tests only).

The companion (``docs/build/planning/v09/packets/DATA00F1/companion.json``) is decoded here with
its own ``decode_rule`` (``{$packet_value: id}`` expands ``dictionary[id]``; ``{$packet_object:
id, delete, set}`` expands the base, deletes exactly the listed keys, then adds/replaces each
``set`` key). The decoder is test-only and independent of the library.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from engine.synthetic import REALM, review_journey
from engine.synthetic.corpus import factory, sources
from engine.synthetic.corpus.factory import FixtureCorpus, build_corpus
from engine.synthetic.corpus.sources import FixtureDocument
from tests.support.paths import REPO_ROOT, packet

PACKET = packet("DATA00F1")


def decode(path: Path = PACKET / "companion.json") -> tuple[dict[str, Any], set[str]]:
    packet = json.loads(path.read_bytes())
    dictionary = packet["dictionary"]
    used: set[str] = set()

    def expand(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node) == {"$packet_value"}:
                used.add(node["$packet_value"])
                return expand(dictionary[node["$packet_value"]])
            if "$packet_object" in node:
                assert set(node) <= {"$packet_object", "delete", "set"}, sorted(node)
                used.add(node["$packet_object"])
                base = expand(dictionary[node["$packet_object"]])
                assert isinstance(base, dict) and set(node.get("delete", [])) <= set(base)
                kept = {k: v for k, v in base.items() if k not in node.get("delete", [])}
                return kept | {k: expand(v) for k, v in node.get("set", {}).items()}
            assert "$packet_value" not in node, sorted(node)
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
def c202_fixture() -> review_journey.PopulatedFixture:
    return review_journey.load_journey(realm=REALM)


@pytest.fixture(scope="session")
def corpus(c202_fixture: review_journey.PopulatedFixture) -> FixtureCorpus:
    return build_corpus(c202_fixture)


@pytest.fixture(scope="session")
def source_bytes() -> dict[str, bytes]:
    return {d.path: (REPO_ROOT / d.path).read_bytes() for d in sources.SOURCE_DOCUMENTS}


def plain(path: str) -> Any:
    return json.loads((REPO_ROOT / path).read_bytes())


Rebuild = Callable[..., FixtureCorpus]


@pytest.fixture
def rebuild(
    monkeypatch: pytest.MonkeyPatch,
    c202_fixture: review_journey.PopulatedFixture,
    source_bytes: dict[str, bytes],
) -> Rebuild:
    """Build a corpus from one changed source document, its file pin bypassed in this test only
    (so the per-record checks are reached), JSON-serialized after ``change(document)``."""

    def run(path: str, change: Callable[[Any], None], **kwargs: Any) -> FixtureCorpus:
        document = json.loads(source_bytes[path])
        change(document)
        data = json.dumps(document, indent=2).encode() + b"\n"
        bypass = tuple(
            FixtureDocument(d.path, hashlib.sha256(data).hexdigest()) if d.path == path else d
            for d in sources.SOURCE_DOCUMENTS
        )
        monkeypatch.setattr(factory, "SOURCE_DOCUMENTS", bypass)
        return build_corpus(c202_fixture, sources={**source_bytes, path: data}, **kwargs)

    return run
