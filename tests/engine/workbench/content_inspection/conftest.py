"""Stored content route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.content_inspection.support import ContentRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted content owner that
    accepted the oracle's inline content and its two partitions."""
    return ContentRouteWorld(workbench_mount, workbench_client)
