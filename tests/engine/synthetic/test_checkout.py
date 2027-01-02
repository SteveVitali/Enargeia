"""The synthetic fixtures are read from the checkout through ``engine.checkout.repository_root()``
(a checkout-only capability: no standalone-wheel support): the review journey, the fixture corpus
and the generation inputs prepared from it."""

from __future__ import annotations

from pathlib import Path

import pytest

import engine.checkout
from engine import synthetic
from engine.synthetic import REALM, corpus, review_journey
from engine.synthetic.corpus import generation_inputs, references
from engine.synthetic.corpus import sources as corpus_sources
from engine.synthetic.review_journey import source as journey_source
from tests.support.paths import REPO_ROOT


def test_the_review_journey_loads_from_this_checkout() -> None:
    """With no explicit root, the journey's pinned bytes are read under the located checkout."""
    assert engine.checkout.repository_root() == REPO_ROOT
    loaded = review_journey.load_journey(realm=REALM)
    assert loaded.parsed.source == review_journey.C202_SOURCE
    assert (
        journey_source.read_source(review_journey.C202_SOURCE)
        == (REPO_ROOT / review_journey.C202_SOURCE.path).read_bytes()
    )


def test_the_review_journey_reads_through_the_checkout_locator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the locator pointing at an empty directory, loading is a ``source-path`` refusal
    naming that directory; nothing is read from the real checkout. The patch target is the
    loader module's own binding of ``repository_root`` (a declared seam)."""
    seen: list[Path] = []

    def elsewhere() -> Path:
        seen.append(tmp_path)
        return tmp_path

    monkeypatch.setattr(journey_source, "repository_root", elsewhere)
    with pytest.raises(review_journey.FixtureSourceError) as caught:
        review_journey.load_journey(realm=REALM)
    assert caught.value.code == "source-path" and str(tmp_path) in caught.value.detail
    assert seen


def test_a_missing_checkout_is_a_source_path_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Outside a checkout the locator raises; the loader reports it as an unreadable source."""

    def no_checkout() -> Path:
        raise engine.checkout.CheckoutNotFoundError("not a checkout")

    monkeypatch.setattr(journey_source, "repository_root", no_checkout)
    with pytest.raises(review_journey.FixtureSourceError) as caught:
        review_journey.load_journey(realm=REALM)
    assert caught.value.code == "source-path" and "not a checkout" in caught.value.detail


def test_the_corpus_and_generation_inputs_load_from_this_checkout() -> None:
    """With no explicit root, the corpus sources and the A3 binding are the located checkout's
    committed bytes, the corpus passes and the generation inputs are prepared from it."""
    assert engine.checkout.repository_root() == REPO_ROOT
    for document in (*corpus.SOURCE_DOCUMENTS, generation_inputs.A3_BINDING):
        assert corpus_sources.read_bytes(document) == (REPO_ROOT / document.path).read_bytes()
    built = corpus.build_corpus(review_journey.load_journey(realm=REALM))
    assert built.passed
    inputs = corpus.prepare_generation_inputs(built)
    assert len(inputs.closure) == 71


def test_the_corpus_reads_through_the_checkout_locator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the locator pointing at an empty directory, building the corpus is a ``source-path``
    refusal naming that directory. Preparing the generation inputs is refused in their own one
    error, for their binding cannot be read there (ADR-330 §8); nothing is read from the real
    checkout. The patch target is the corpus sources module's own binding of ``repository_root``
    (a declared seam)."""
    journey = review_journey.load_journey(realm=REALM)
    built = corpus.build_corpus(journey)
    seen: list[Path] = []

    def elsewhere() -> Path:
        seen.append(tmp_path)
        return tmp_path

    monkeypatch.setattr(corpus_sources, "repository_root", elsewhere)
    with pytest.raises(corpus.CorpusSourceError) as caught:
        corpus.build_corpus(journey)
    assert caught.value.code == "source-path" and str(tmp_path) in caught.value.detail
    with pytest.raises(corpus.GenerationInputsError) as refused:
        corpus.prepare_generation_inputs(built)
    assert refused.value.code == "binding-altered" and str(tmp_path) in refused.value.detail
    assert seen


def test_a_missing_checkout_refuses_the_corpus_and_generation_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Outside a checkout the locator raises; building the corpus and preparing the generation
    inputs both report it, each in its own error (no other tree is read)."""
    journey = review_journey.load_journey(realm=REALM)
    built = corpus.build_corpus(journey)

    def no_checkout() -> Path:
        raise engine.checkout.CheckoutNotFoundError("not a checkout")

    monkeypatch.setattr(corpus_sources, "repository_root", no_checkout)
    with pytest.raises(corpus.CorpusSourceError) as caught:
        corpus.build_corpus(journey)
    assert caught.value.code == "source-path" and "not a checkout" in caught.value.detail
    with pytest.raises(corpus.GenerationInputsError) as refused:
        corpus.prepare_generation_inputs(built)
    assert refused.value.code == "binding-altered" and "not a checkout" in refused.value.detail


def test_an_unreadable_c202_document_refuses_the_generation_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The resolver of the generation inputs reads that document itself, after the others."""
    built = corpus.build_corpus(review_journey.load_journey(realm=REALM))

    def unreadable() -> None:
        raise corpus.CorpusSourceError("source-path", "the document is gone")

    monkeypatch.setattr(references, "c202_document", unreadable)
    with pytest.raises(corpus.GenerationInputsError) as refused:
        corpus.prepare_generation_inputs(built)
    assert refused.value.code == "wrapper" and "the document is gone" in refused.value.detail


def test_no_synthetic_module_counts_parent_directories() -> None:
    """The fixtures are located through ``engine.checkout`` only (conventions rule 19): no module
    of the package walks up a fixed number of parent directories."""
    modules = sorted(p for p in Path(synthetic.__file__).parent.rglob("*.py"))
    assert len(modules) > 5 and Path(corpus_sources.__file__) in modules
    for path in modules:
        text = path.read_text(encoding="utf-8")
        assert ".parents[" not in text and ".parent.parent" not in text, path
