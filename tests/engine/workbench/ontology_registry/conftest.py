"""ONT-REG route fixtures. This file declares fixtures only; the builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.ontology_registry.support import OntologyWorld


@pytest.fixture
def ontology_world(workbench_mount, workbench_client):
    """The author and an independent reviewer over one mounted registry owner."""
    return OntologyWorld(workbench_mount, workbench_client)
