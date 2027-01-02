"""Fixtures of the native normalization tests. Fixtures only; builders are
``tests.support.normalization``."""

from __future__ import annotations

import pytest

from tests.support.network_guard import forbid_network
from tests.support.normalization import NormalizationWorld


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> NormalizationWorld:
    """The pinned journey, its native records and the D202 request; no network."""
    forbid_network(monkeypatch)
    return NormalizationWorld()
