"""The commands of a repair as members of a bulk plan: the same checks, each with its own answer
(``engine.workbench.bulk`` names ``res_c09_5``, ``_6`` and ``_7``)."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.workbench.bulk import BULK_PURPOSE, BulkOwner, membership_digest, selection_ref
from engine.workbench.bulk.owner import Member
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import Ref
from engine.workbench.repairs import COMMANDS, READS
from engine.workbench.routes import BULK_ROUTES
from tests.engine.workbench.support import T0
from tests.support.canonical_commits import ROOT
from tests.support.repair_routes import (
    BARRIER_REF,
    PROTOCOL,
    RUNS,
    RepairsProvider,
    command_target,
    context_body,
)
from tests.support.semantic_knowledge import REALM

BULK = tuple(operation for _, _, operation in BULK_ROUTES)
POSTS = {operation: path for path, method, operation in BULK_ROUTES if method == "POST"}
PLAN, EXECUTE = "e201_bulk_1", "e201_bulk_2"


class _Provider(RepairsProvider):
    """The repair provider whose grant has the bulk operations too, each under its own purpose."""

    bulk: BulkOwner

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if operation_id in BULK:
            return self.bulk.target_head(operation_id, path_parameters, scope)
        return super().target_head(operation_id, path_parameters, scope)


def _mounted(routes: Any) -> BulkOwner:
    mount = routes.mount
    bulk = mount.bulk = BulkOwner(catalog(), mount.commands)
    provider = mount.command_provider = _Provider(
        None, operations=frozenset((*READS, *COMMANDS, *PROTOCOL, *BULK)), repairs=routes.owner
    )
    provider.bulk = bulk
    mount.command_registry = bulk.install(mount.command_registry)
    return bulk


def _send(routes: Any, operation: str, body: Any, identifier: str | None = None) -> Any:
    routes.keys += 1
    moment = T0 + timedelta(seconds=routes.keys)
    routes.mount.now = lambda: moment
    session, _ = routes.sessions["author"]
    target = command_target(operation, routes.tenant, identifier) | {"purpose": BULK_PURPOSE}
    admitted = session.precondition(target)
    assert admitted.status_code == 200, admitted.content
    context = context_body(routes.tenant)
    context["guard"]["scope"]["purpose"] = BULK_PURPOSE
    response = session.post(
        POSTS[operation].replace("{id}", identifier or ""), {"context": context, "input": body},
        HTTP_IDEMPOTENCY_KEY=f"bulk-{routes.keys}",
        HTTP_IF_MATCH=json.loads(admitted.content)["admission_etag"],
    )  # fmt: skip
    assert response.status_code == 202, response.content
    return json.loads(response.content)


def _plan(routes: Any, members: list[tuple[str, str, Any]]) -> Any:
    """A frozen plan of ``(operation, run, input)`` at the present heads."""
    frozen = []
    for operation, run_id, asked in members:
        state = routes.json(f"{RUNS}/{run_id}")["state"]
        frozen.append(Member(operation, Ref(**asked["target_ref"]), state["etag"], asked))
    digest = membership_digest(tuple(frozen))
    items = [{"operation_id": m.operation_id, "target_ref": m.target_ref.wire(),
              "expected_etag": m.expected_etag, "input": dict(m.input)}
             for m in frozen]  # fmt: skip
    return _send(routes, PLAN, {
        "items": items, "budget_root_id": ROOT, "maximum_new_work": len(items),
        "selection_manifest_ref": selection_ref(digest).wire(), "membership_digest": digest,
    })["target_ref"]  # fmt: skip


def _executed(routes: Any, bulk: BulkOwner, plan: Any) -> list[tuple[str, str | None]]:
    """What became of each member, and the code of its refusal."""
    asked = {"target_ref": plan, "checkpoint_ref": None, "basis_refs": []}
    done = _send(routes, EXECUTE, asked, plan["id"])["target_ref"]
    head = bulk.plans.head(REALM, routes.tenant, done["id"])
    assert head is not None
    return [(o.state, None if o.problem is None else o.problem["code"]) for o in head.outcomes]


def test_each_member_meets_the_checks_of_its_own_command(routes) -> None:
    """One is taken up, one cannot be paused, one still owes too much to be dropped, and one has
    moved since it was chosen. Only the first has a step more."""
    for n in (2, 3, 4):
        routes.mounted.begin(f"plan-{n}", f"repair-{n}")
    bulk, asked = _mounted(routes), routes.mounted.control_input
    plan = _plan(routes, [
        ("res_c09_6", "repair-1", asked("repair-1", BARRIER_REF)),
        ("res_c09_5", "repair-2", asked("repair-2")),
        ("res_c09_7", "repair-3", asked("repair-3")),
        ("res_c09_6", "repair-4", asked("repair-4", BARRIER_REF)),
    ])  # fmt: skip
    seen = bulk.plans.head(REALM, routes.tenant, plan["id"])  # the preview runs nothing
    assert seen is not None
    assert [o.state for o in seen.outcomes] == ["skipped", "blocked", "skipped", "skipped"]
    routes.world.go(routes.mounted.run("repair-4"), "contained")
    assert _executed(routes, bulk, plan) == [
        ("succeeded", None), ("blocked", "invalid_semantics"), ("blocked", "conflict"),
        ("blocked", "stale_version"),
    ]  # fmt: skip
    found = [routes.mounted.run(f"repair-{n}") for n in (1, 2, 3, 4)]
    assert [(r.state, r.revision) for r in found] == [
        ("contained", 1), ("requested", 0), ("requested", 0), ("contained", 1),
    ]  # fmt: skip
    evidence = [e["kind"] for e in found[0].last.evidence]
    assert evidence == ["ServingBarrier", "RepairCommand", "BulkPlan"]
