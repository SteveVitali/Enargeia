"""Relation plan route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.relation_planning.support import PlanRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted owner, with the
    approved contract of a permit and a site and the facts of R05's first edge."""
    return PlanRouteWorld(workbench_mount, workbench_client)
