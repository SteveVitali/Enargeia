"""Fixtures of the workload-profile tests. This file declares fixtures only."""

from __future__ import annotations

import pytest

from engine.workload_profiles import Workload, load_workload, workload_members
from tests.support.workload_profiles import NycModules


@pytest.fixture
def workload() -> Workload:
    """The pinned D203 first-workload contract, decoded."""
    return load_workload()


@pytest.fixture
def members() -> dict[str, object]:
    """Fresh copies of the owned D203 members (a test may change them)."""
    return workload_members()


@pytest.fixture
def nyc_modules() -> NycModules:
    """A registry holding the synthetic B201 module and the authored NYC H2 module (draft)."""
    return NycModules()
