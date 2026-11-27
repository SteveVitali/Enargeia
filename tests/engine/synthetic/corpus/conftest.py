"""Corpus fixtures: the decoded planning companion, the built corpus, the committed source bytes,
and builders of a corpus or of binding bytes from one changed source, its pin bypassed in the test
only (so the per-record checks are reached). The decoder is ``support.decode_corpus_companion``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

import pytest

from engine.synthetic import review_journey
from engine.synthetic.corpus import factory, generation_inputs, sources
from engine.synthetic.corpus.factory import FixtureCorpus, build_corpus
from engine.synthetic.corpus.sources import FixtureDocument
from tests.engine.synthetic.support import BINDING, Rebuild, decode_corpus_companion
from tests.support.paths import REPO_ROOT


@pytest.fixture(scope="session")
def corpus_companion() -> dict[str, Any]:
    return decode_corpus_companion()[0]


@pytest.fixture(scope="session")
def fixture_corpus(journey_fixture: review_journey.PopulatedFixture) -> FixtureCorpus:
    return build_corpus(journey_fixture)


@pytest.fixture(scope="session")
def corpus_source_bytes() -> dict[str, bytes]:
    return {d.path: (REPO_ROOT / d.path).read_bytes() for d in sources.SOURCE_DOCUMENTS}


@pytest.fixture
def rebuild_corpus(
    monkeypatch: pytest.MonkeyPatch,
    journey_fixture: review_journey.PopulatedFixture,
    corpus_source_bytes: dict[str, bytes],
) -> Rebuild:
    """Build a corpus from one changed source document, its file pin bypassed in this test only
    (so the per-record checks are reached), JSON-serialized after ``change(document)``."""

    def run(path: str, change: Callable[[Any], None], **kwargs: Any) -> FixtureCorpus:
        document = json.loads(corpus_source_bytes[path])
        change(document)
        data = json.dumps(document, indent=2).encode() + b"\n"
        bypass = tuple(
            FixtureDocument(d.path, hashlib.sha256(data).hexdigest()) if d.path == path else d
            for d in sources.SOURCE_DOCUMENTS
        )
        monkeypatch.setattr(factory, "SOURCE_DOCUMENTS", bypass)
        return build_corpus(journey_fixture, sources={**corpus_source_bytes, path: data}, **kwargs)

    return run


@pytest.fixture
def altered_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[Callable[[Any], None]], bytes]:
    """Binding bytes after ``change``, with the binding pin bypassed in this test only."""

    def run(change: Callable[[Any], None]) -> bytes:
        binding = json.loads(BINDING.read_bytes())
        change(binding)
        data = json.dumps(binding, indent=2).encode()
        monkeypatch.setattr(
            generation_inputs,
            "A3_BINDING",
            FixtureDocument(generation_inputs.A3_BINDING.path, hashlib.sha256(data).hexdigest()),
        )
        return data

    return run
