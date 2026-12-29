"""Fixtures of the evaluation charter, run and readout tests."""

from __future__ import annotations

import pytest

from tests.support.evaluation_runs import RunWorld, run_world


@pytest.fixture
def world() -> RunWorld:
    """Study A's frozen frame and protocol, the real evaluation design registry, and the fixture
    artifact, observation and job seams."""
    return run_world("A")
