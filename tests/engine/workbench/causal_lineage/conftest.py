"""Artifact lineage route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.causal_lineage.support import LineageRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted lineage owner:
    ``d`` rests on ``c``, ``c`` on ``b``, ``b`` on ``a``, and ``e`` on none of them."""
    return LineageRouteWorld(workbench_mount, workbench_client)
