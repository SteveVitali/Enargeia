"""Fixtures of the causal lineage tests. Builders are ``tests.support.causal_lineage``."""

from __future__ import annotations

import pytest

from tests.support.causal_lineage import LineageWorld


@pytest.fixture
def lineage() -> LineageWorld:
    return LineageWorld()
