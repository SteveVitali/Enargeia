"""SEM-C02 and SEM-C03 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.semantic_knowledge.support import KnowledgeRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every knowledge route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def knowledge_routes(workbench_mount: Any, workbench_client: Any) -> KnowledgeRouteWorld:
    """The owner, an independent reviewer of its tenant and a principal of another tenant over
    one mounted semantic knowledge owner."""
    return KnowledgeRouteWorld(workbench_mount, workbench_client)
