"""The synthetic fixtures are read from the checkout through ``engine.checkout.repository_root()``
(a checkout-only capability: no standalone-wheel support). The corpus and generation-input cases
join these when the corpus moves into this package."""

from __future__ import annotations

from pathlib import Path

import pytest

import engine.checkout
from engine import synthetic
from engine.synthetic import REALM, review_journey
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


def test_no_synthetic_module_counts_parent_directories() -> None:
    """The fixtures are located through ``engine.checkout`` only (conventions rule 19): no module
    of the package walks up a fixed number of parent directories."""
    modules = sorted(p for p in Path(synthetic.__file__).parent.rglob("*.py"))
    assert len(modules) > 5
    for path in modules:
        text = path.read_text(encoding="utf-8")
        assert ".parents[" not in text and ".parent.parent" not in text, path
