"""A copy of the accepted state for each database test, with a job of its own to write under."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.canonical_segments import SegmentWorld
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.semantic_acceptance import connections


@pytest.fixture
def segment_world(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[SegmentWorld]:
    owner = observed_again.migrator
    name = pg_cluster.database("segments", owner=owner, copy_of=observed_again.name)
    for opened in connections(pg_cluster, name, owner):
        yield SegmentWorld(opened)
