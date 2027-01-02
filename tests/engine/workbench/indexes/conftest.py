"""Index route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.indexes.support import IndexRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted index owner whose
    tenant accepted something and built nothing yet."""
    return IndexRouteWorld(workbench_mount, workbench_client)
