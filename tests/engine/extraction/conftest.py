"""Extraction library fixtures: the network-free harness and one ten-page document world.
Fixtures only; the builders are ``tests/support/extraction.py`` and ``support.py``."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from tests.support.acquisition import AcquisitionWorld, acquisition_world
from tests.support.extraction import ExtractionWorld, extraction_world
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every extraction test runs with real DNS and non-UNIX connects failing the test."""
    forbid_network(monkeypatch)


@pytest.fixture
def extraction() -> ExtractionWorld:
    """Retained evidence of a qualified stream that ``fixture-ocr`` is admitted to extract."""
    return extraction_world(datetime(2030, 1, 1, 12, tzinfo=UTC))


@pytest.fixture
def acquisition() -> AcquisitionWorld:
    """A stream qualified for ``bulk`` over one offset-paged admitted route."""
    return acquisition_world(datetime(2030, 1, 1, 12, tzinfo=UTC))
