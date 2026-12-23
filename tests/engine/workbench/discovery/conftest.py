"""C201-UI05/UI07 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.discovery.support import DiscoveryRouteWorld


@pytest.fixture
def discovery_world(workbench_mount, workbench_client):
    """The admission route world plus an admitted metadata seed object and the mounted discovery
    owner."""
    return DiscoveryRouteWorld(workbench_mount, workbench_client)
