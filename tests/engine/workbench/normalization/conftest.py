"""Normalization route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.normalization.support import NormalizationRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted normalization owner
    whose fixture job is admitted for the review journey's execution."""
    return NormalizationRouteWorld(workbench_mount, workbench_client)
