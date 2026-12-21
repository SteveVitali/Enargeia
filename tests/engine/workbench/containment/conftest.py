"""C201-UI17 route fixtures. This file declares fixtures only; the builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.containment.support import ContainmentWorld


@pytest.fixture
def containment_world(workbench_mount, workbench_client):
    """The signed-in owner over one mounted containment owner and a seeded F6 authority."""
    return ContainmentWorld(workbench_mount, workbench_client)
