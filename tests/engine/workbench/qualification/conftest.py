"""ARCH-C17/C18 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.qualification.support import QualificationWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    forbid_network(monkeypatch)


@pytest.fixture
def qualification(workbench_mount: Any, workbench_client: Any) -> QualificationWorld:
    """The owner, its fixture case results and operational sources on one mounted runtime."""
    return QualificationWorld(workbench_mount, workbench_client)


@pytest.fixture
def unconnected(workbench_mount: Any, workbench_client: Any) -> QualificationWorld:
    """The same principals with no owner connected (the shipped runtime)."""
    return QualificationWorld(workbench_mount, workbench_client, connect=False)
