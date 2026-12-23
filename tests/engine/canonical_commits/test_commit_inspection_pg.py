"""Commit-group snapshots are one tenant's: a group with any member job of another tenant is
absent to everyone (no existence or count oracle; shared records need the platform scope)."""

from __future__ import annotations

import pytest

from engine.canonical_commits import (
    accept_change,
    group_dependencies,
    list_groups,
    read_group,
)
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    accepted_proposal,
    d201_registry,
    decoded,
    gates,
    validators,
)

pytestmark = pytest.mark.pg


def accepted(world: CommitWorld) -> None:
    accept_change(
        world.conn, decoded(accepted_proposal()), tenant_id=TENANT, validators=validators(),
        gates=gates(), retention_ref=RETENTION,
    )  # fmt: skip


def test_the_tenants_group_is_read_listed_and_filtered(commit_world: CommitWorld) -> None:
    accepted(commit_world)
    view = read_group(commit_world.conn, TENANT, "G2")
    assert view is not None and view.members == (("A", 2), ("B", 2))
    assert view.outboxes == (("outbox-G2-A", "pending"), ("outbox-G2-B", "pending"))
    assert [o for o, _, _ in view.outcomes] == ["accepted"]
    groups, more = list_groups(commit_world.conn, TENANT)
    assert [g.group_id for g in groups] == ["G2"] and not more
    assert [g.group_id for g in list_groups(commit_world.conn, TENANT, scope_id="B")[0]] == ["G2"]
    assert list_groups(commit_world.conn, TENANT, scope_id="C")[0] == []
    assert list_groups(commit_world.conn, TENANT, after="G2")[0] == []


def test_another_tenant_sees_no_group(commit_world: CommitWorld) -> None:
    accepted(commit_world)
    assert read_group(commit_world.conn, "t2", "G2") is None
    assert list_groups(commit_world.conn, "t2")[0] == []


def test_a_group_spanning_tenants_is_absent_to_every_tenant(commit_world: CommitWorld) -> None:
    accepted(commit_world)
    commit_world.x("INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
    commit_world.x("UPDATE j1_contract.job SET tenant_id = 't2' WHERE job_id = 'job-B'")
    assert read_group(commit_world.conn, TENANT, "G2") is None
    assert read_group(commit_world.conn, "t2", "G2") is None


def test_dependencies_are_the_accepted_lineage_manifests_edges(commit_world: CommitWorld) -> None:
    accepted(commit_world)
    view = read_group(commit_world.conn, TENANT, "G2")
    assert view is not None
    assert group_dependencies(commit_world.conn, view) == d201_registry(8)["edges"]


def test_an_unretained_lineage_body_is_unknown_not_empty(commit_world: CommitWorld) -> None:
    accepted(commit_world)
    commit_world.x(
        "UPDATE engine_p2.artifact_version SET body = '{\"artifact\": {}}'::jsonb"
        " WHERE kind = 'DependencyManifest'"
    )
    view = read_group(commit_world.conn, TENANT, "G2")
    assert view is not None and group_dependencies(commit_world.conn, view) is None
