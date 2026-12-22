"""C201-UI06 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.admission.support import AdmissionRouteWorld


@pytest.fixture
def admission_world(workbench_mount, workbench_client):
    """The author, a review owner of the author's tenant and an outsider over one mounted
    catalog and admission desk."""
    return AdmissionRouteWorld(workbench_mount, workbench_client)
