"""The corpus is built only from the exact pinned source bytes: a changed, re-serialized, missing,
mistyped or ``bytes``-subclass source refuses the build, and parsed views that disagree are
reported. ADR-031, ADR-033."""

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from engine.synthetic.corpus.factory import build_corpus
from engine.synthetic.corpus.sources import D201_FIXTURES, CorpusSourceError
from tests.engine.synthetic.support import D201, E201, Rebuild


class _Decoding(bytes):
    """Hashes as the pinned bytes; hands stdlib ``json`` another text."""

    def decode(self, *args: Any, **kwargs: Any) -> str:
        return bytes(self).decode(*args, **kwargs).replace('"attempt-1"', '"FORGED-ATTEMPT"')


def test_a_changed_source_byte_refuses_the_build(
    journey_fixture: Any, corpus_source_bytes: dict[str, bytes]
) -> None:
    changed = {
        **corpus_source_bytes,
        E201: corpus_source_bytes[E201].replace(
            b'"fixture-generation-1"', b'"fixture-generation-2"', 1
        ),
    }
    with pytest.raises(CorpusSourceError, match="source-hash"):
        build_corpus(journey_fixture, sources=changed)


def test_a_reserialized_but_equal_source_is_refused(
    journey_fixture: Any, corpus_source_bytes: dict[str, bytes]
) -> None:
    changed = {**corpus_source_bytes, D201: corpus_source_bytes[D201] + b"\n"}
    with pytest.raises(CorpusSourceError, match="source-hash"):
        build_corpus(journey_fixture, sources=changed)


def test_views_that_disagree_are_reported(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][208]["body"]["parts"] = 1.0  # stdlib float vs the exact number

    corpus = rebuild_corpus(E201, change)
    assert any("exact and plain views differ" in p.detail for p in corpus.problems)


def test_a_bytes_subclass_source_is_refused(
    journey_fixture: Any, corpus_source_bytes: dict[str, bytes]
) -> None:
    forged = _Decoding(corpus_source_bytes[D201])
    assert hashlib.sha256(forged).hexdigest() == D201_FIXTURES.sha256
    with pytest.raises(CorpusSourceError, match="source-type"):
        build_corpus(journey_fixture, sources={**corpus_source_bytes, D201: forged})


def test_missing_and_mistyped_sources_are_source_errors(
    journey_fixture: Any, corpus_source_bytes: dict[str, bytes]
) -> None:
    with pytest.raises(CorpusSourceError, match="source-missing"):
        build_corpus(journey_fixture, sources={})
    with pytest.raises(CorpusSourceError, match="source-type"):
        build_corpus(
            journey_fixture,
            sources={**corpus_source_bytes, D201: corpus_source_bytes[D201].decode()},
        )  # type: ignore[dict-item]
    with pytest.raises(CorpusSourceError, match="source-type"):
        build_corpus(journey_fixture, sources=list(corpus_source_bytes.values()))  # type: ignore[arg-type]
