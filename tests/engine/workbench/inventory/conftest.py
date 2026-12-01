"""ARCH-C01 inventory fixtures. This file declares fixtures only (``ontology_world`` is the
signed-in world with a connected provider; the builders are in the ONT-REG support module)."""

from __future__ import annotations

import pytest

from tests.engine.workbench.ontology_registry.support import OntologyWorld


@pytest.fixture
def ontology_world(workbench_mount, workbench_client):
    return OntologyWorld(workbench_mount, workbench_client)
