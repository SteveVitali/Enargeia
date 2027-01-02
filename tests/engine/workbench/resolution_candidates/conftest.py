"""Candidate route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.resolution_candidates.support import CandidateRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted candidate owner
    whose tenant has three entities and ran nothing yet."""
    return CandidateRouteWorld(workbench_mount, workbench_client)
