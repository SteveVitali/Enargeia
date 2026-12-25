"""SEM-C04, join and SEM-C12 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.semantic_proposals.support import ProposalRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every proposal route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def proposal_routes(workbench_mount: Any, workbench_client: Any) -> ProposalRouteWorld:
    """The owner, an independent reviewer and ontology owner of its tenant and a principal of
    another tenant over one mounted semantic proposals owner."""
    return ProposalRouteWorld(workbench_mount, workbench_client)
