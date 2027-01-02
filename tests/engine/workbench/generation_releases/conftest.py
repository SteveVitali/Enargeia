"""Release route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.generation_releases.support import ReleaseRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted release owner whose
    tenant has one generation that nobody validated yet."""
    return ReleaseRouteWorld(workbench_mount, workbench_client)
