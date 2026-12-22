"""Campaign lifecycle: server-owned members, the semantic rules of a campaign, exact heads,
iterations admitted as kernel jobs before anything is recorded, pause/resume/cancel over the
frontier, immutable history and tenant scope (REQ-P2-DISC-0002, REQ-P2-ADMIN-0007)."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from engine.discovery import DiscoveryRefusal, record_digest
from engine.discovery.vocabulary import CAMPAIGN_KIND, CAMPAIGN_SCHEMA
from tests.support.admission import OTHER, REALM, TENANT
from tests.support.discovery import BUDGET_ROOT, DiscoveryWorld, cell


def refused(kind: str, code: str) -> Any:
    return pytest.raises(DiscoveryRefusal, match=f"^{kind}: {code}$")


def test_the_server_owns_identity_state_and_spend() -> None:
    world = DiscoveryWorld()
    seed = world.seed()
    body = world.document([seed.seed_id], state="running")
    body["budget"]["dimensions"][0].update(spent=999, reserved=5, unknown_expenditure=True)
    version = world.campaigns.create(REALM, body, "operator", "cmd", world.tick(),
                                     tenant_id=TENANT)  # fmt: skip
    document = version.document
    assert document["state"] == "ready"
    assert {(d["spent"], d["reserved"], d["unknown_expenditure"])
            for d in document["budget"]["dimensions"]} == {(0, 0, False)}  # fmt: skip
    # The principal is never written into the document (ADR-143 §5); it is kept for history.
    assert document["envelope"]["producer_id"] == "discovery campaigns"
    assert "operator" not in json.dumps(document) and version.recorded_by == "operator"
    assert document["envelope"]["id"] == f"{version.campaign_id}@1"
    assert document["ref"]["id"] == version.campaign_id and document["ref"]["version"] == "1"
    expected = record_digest(CAMPAIGN_KIND, version.campaign_id, "1", CAMPAIGN_SCHEMA, document)
    assert document["ref"]["digest"]["hex"] == version.digest == expected


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"exploration_share": 0}, "exploration_share_required"),
        ({"discovery_disabled": True}, "exploration_share_with_discovery_disabled"),
        ({"coverage_cell_refs": [cell("other-cell")]}, "seed_cell_outside_campaign"),
        ({"allowed_route_refs": [{**cell(), "id": "https://p.test/path"}]}, "route_not_origin"),
    ],
    ids=["no-exploration", "disabled-with-share", "seed-cell", "route"],
)
def test_a_campaign_must_satisfy_the_discovery_rules(changes: dict[str, Any], code: str) -> None:
    world = DiscoveryWorld()
    with refused("invalid", code):
        world.create(**changes)


def test_the_ranking_policy_metadata_admission_and_seeds_must_resolve() -> None:
    world = DiscoveryWorld()
    seed = world.seed()
    with refused("invalid", "ranking_policy_unknown"):
        world.create([seed.seed_id], ranking_policy_ref={**cell(), "kind": "RankingPolicy"})
    with refused("invalid", "seed_unknown"):
        world.create(["no-such-seed"])
    with refused("invalid", "seed_repeated"):
        world.create([seed.seed_id, seed.seed_id])
    body = world.document([seed.seed_id])
    body["metadata_admission"]["id"] = "no-such-review"
    with refused("invalid", "metadata_use_unknown"):
        world.campaigns.create(REALM, body, "operator", "cmd", world.tick(), tenant_id=TENANT)
    with refused("invalid", "seed_unknown"):  # another tenant's seed is not this tenant's
        world.campaigns.create(REALM, world.document([seed.seed_id]), "operator", "cmd",
                               world.tick(), tenant_id=OTHER)  # fmt: skip


def test_a_null_required_limit_blocks_execution() -> None:
    world = DiscoveryWorld()
    limits = {"requests": None, "attempts": 5, "wire_bytes": 10**6, "children": 50}
    version = world.create(limits=limits)
    assert version.document["state"] == "blocked"
    with refused("invalid", "budget_execution_disabled"):
        world.start(version)
    assert world.registered == []


def test_a_revision_names_the_exact_head_and_keeps_its_root() -> None:
    world = DiscoveryWorld()
    first = world.create()
    body = copy.deepcopy(dict(first.document))
    body["max_depth"] = 1
    revised = world.campaigns.revise(REALM, first.campaign_id, body, "operator", "c2",
                                     world.tick(), tenant_id=TENANT)  # fmt: skip
    assert revised.number == "2" and revised.document["max_depth"] == 1
    with refused("conflict", "campaign_head_stale"):
        world.campaigns.revise(REALM, first.campaign_id, body, "operator", "c3", world.tick(),
                               tenant_id=TENANT)  # fmt: skip
    moved = copy.deepcopy(dict(revised.document))
    moved["budget"]["root_id"] = "another-root"
    with refused("invalid", "budget_root_changed"):
        world.campaigns.revise(REALM, first.campaign_id, moved, "operator", "c4", world.tick(),
                               tenant_id=TENANT)  # fmt: skip
    world.start(revised)
    running = copy.deepcopy(dict(world.head(first.campaign_id).document))
    with refused("conflict", "campaign_not_revisable"):
        world.campaigns.revise(REALM, first.campaign_id, running, "operator", "c5",
                               world.tick(), tenant_id=TENANT)  # fmt: skip


def test_an_iteration_is_a_kernel_job_of_the_campaigns_root_before_it_is_recorded() -> None:
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    (start,) = world.registered
    assert (start.budget_root_id, start.iteration_id, start.start_ordinal) == (
        BUDGET_ROOT,
        iteration.iteration_id,
        1,
    )
    assert start.reservation == {"attempts": 1, "requests": 11, "input_bytes": 11 * 4096,
                                 "records": 11}  # fmt: skip
    assert iteration.job_ids == (f"job-{iteration.iteration_id}-1",)
    assert world.head(version.campaign_id).document["state"] == "running"
    with refused("conflict", "campaign_head_stale"):
        world.start(version)
    with refused("conflict", "campaign_running"):
        world.start(world.head(version.campaign_id))


def test_a_refused_or_lost_job_admission_records_nothing() -> None:
    world = DiscoveryWorld()
    version = world.create()

    def refuse(start: Any) -> str:
        raise DiscoveryRefusal("exhausted", "budget_exhausted")

    with refused("exhausted", "budget_exhausted"):
        world.campaigns.start_iteration(
            REALM, version.campaign_id, version.ref, "operator", "c", world.tick(),
            tenant_id=TENANT, register=refuse,
        )  # fmt: skip
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.iterations == () and state.head == version


def test_pause_resume_and_cancel_drive_the_frontier() -> None:
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    head = world.head(version.campaign_id)
    paused = world.campaigns.control(REALM, version.campaign_id, "pause", head.ref, "operator",
                                     "c-pause", world.tick(), tenant_id=TENANT)  # fmt: skip
    assert paused.document["state"] == "paused"
    assert {e.state for e in world.entries(iteration.iteration_id)} == {"paused"}
    assert world.run(iteration.iteration_id).stopped_reason == "paused"
    assert world.source.reads == []
    resumed = world.campaigns.control(REALM, version.campaign_id, "resume", paused.ref,
                                      "operator", "c-resume", world.tick(), tenant_id=TENANT,
                                      register=world.register)  # fmt: skip
    assert resumed.document["state"] == "running"
    assert [s.start_ordinal for s in world.registered] == [1, 2]
    world.run(iteration.iteration_id, fence=2)
    cancelled = world.campaigns.control(
        REALM, version.campaign_id, "cancel", world.head(version.campaign_id).ref, "operator",
        "c-cancel", world.tick(), tenant_id=TENANT,
    )  # fmt: skip
    assert cancelled.document["state"] == "cancelled"
    assert len(world.candidates()) == 3  # cancellation deletes no candidate or observation
    with refused("conflict", "campaign_cancelled"):
        world.campaigns.control(REALM, version.campaign_id, "cancel", cancelled.ref, "operator",
                                "c-again", world.tick(), tenant_id=TENANT)  # fmt: skip


def test_cancelling_a_running_iteration_closes_its_open_entries_with_the_reason() -> None:
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    world.campaigns.control(REALM, version.campaign_id, "cancel",
                            world.head(version.campaign_id).ref, "operator", "c", world.tick(),
                            tenant_id=TENANT)  # fmt: skip
    (entry,) = world.entries(iteration.iteration_id)
    assert (entry.state, entry.stop_reason) == ("cancelled", "campaign_cancelled")
    assert world.run(iteration.iteration_id).stopped_reason == "cancelled"
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.iterations[0].summary is not None
    assert state.iterations[0].summary.stopped_reason == "cancelled"


def test_history_is_immutable_and_ordered() -> None:
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None
    assert [e.action.split(" ")[0] for e in state.events] == [
        "create", "iteration_start", "iteration_stop",
    ]  # fmt: skip
    assert state.events[2].action.endswith(
        "frontier_exhausted; unexpanded 1; failures 0; cells visited 1; skipped cells 0"
    )
    assert [e.sequence for e in state.events] == [0, 1, 2]
    assert [v.number for v in state.versions] == ["1", "2", "3"]
    assert state.versions[0].document["state"] == "ready"
    assert state.iterations[0].summary is not None


def test_another_tenant_sees_and_changes_nothing() -> None:
    world = DiscoveryWorld()
    version = world.create()
    assert world.campaigns.campaigns(REALM, OTHER) == ()
    assert len(world.campaigns.campaigns(REALM, TENANT)) == 1
    with refused("absent", "campaign_absent"):
        world.start(version, tenant_id=OTHER)
    with refused("absent", "campaign_absent"):
        world.campaigns.control(REALM, version.campaign_id, "pause", version.ref, "x", "c",
                                world.tick(), tenant_id=OTHER)  # fmt: skip
