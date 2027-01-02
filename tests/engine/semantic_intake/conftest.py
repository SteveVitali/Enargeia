"""Semantic intake fixtures: the network-free harness and the in-process intake world. Fixtures
only; the builders are ``tests/support/semantic_intake.py``."""

from __future__ import annotations

import pytest

from tests.support.network_guard import forbid_network
from tests.support.semantic_intake import IntakeWorld, intake_world


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every semantic intake test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def world() -> IntakeWorld:
    """The intake and views over the contract world's admission desk and the fakes."""
    return intake_world()
