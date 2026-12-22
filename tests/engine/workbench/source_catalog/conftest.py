"""C201-UI01/UI04 and review-decision route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.source_catalog.support import CatalogWorld


@pytest.fixture
def catalog_world(workbench_mount, workbench_client):
    """The owner and an independent reviewer over one mounted catalog and review owner."""
    return CatalogWorld(workbench_mount, workbench_client)
