"""Review-decision route fixtures (fixtures only; the builders are the catalog support module)."""

from __future__ import annotations

import pytest

from tests.engine.workbench.source_catalog.support import CatalogWorld


@pytest.fixture
def review_world(workbench_mount, workbench_client):
    """An author and an independent reviewer (separate tenants) over the mounted review owner
    with the fixture ``FixtureProfile`` kind registered (and the catalog owner beside it)."""
    return CatalogWorld(workbench_mount, workbench_client)
