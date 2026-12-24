"""ARCH-C03 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.commits.support import CommitRouteWorld


@pytest.fixture
def commit_routes(workbench_mount, workbench_client, pg_cluster, storage_factory):
    """The owner (and a principal of another tenant) over one mounted commit owner whose store
    is a fresh committed storage database seeded with the two-scope starting state."""
    return CommitRouteWorld(
        workbench_mount, workbench_client, pg_cluster, storage_factory("commit_routes")
    )


@pytest.fixture
def commit_routes_factory(workbench_mount, workbench_client, pg_cluster, storage_factory):
    """``factory(**options)``: the same world built with options (``installed``, ``use``,
    ``current``)."""

    def build(**options):
        return CommitRouteWorld(
            workbench_mount, workbench_client, pg_cluster, storage_factory("commit_routes"),
            **options,
        )  # fmt: skip

    return build
