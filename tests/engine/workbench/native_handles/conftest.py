"""ARCH-C09 native handle read fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.native_handles.support import NativeHandleRouteWorld
from tests.support.native_handles import writer_database


@pytest.fixture
def native_handle_routes(workbench_mount, workbench_client, pg_cluster, row_security_factory):
    """The owner (and a principal of another tenant) over one mounted native handle owner whose
    store is a fresh row-security database holding the registered native trace."""
    db = writer_database(pg_cluster, row_security_factory)
    return NativeHandleRouteWorld(workbench_mount, workbench_client, pg_cluster, db)
