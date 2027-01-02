"""The ARCH-C03 routes over the shared protocol: first use, the atomic commit, its inspection,
history and dependencies, current refusals and unknown-outcome recovery (E201 §3, D201 TX-A)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.canonical_commits import CurrentGates
from engine.control import CONTROL_UNAVAILABLE
from engine.repair_runs import StoredHolds, accepted_by
from tests.engine.workbench.commits.support import COMMITS, CommitRouteWorld
from tests.support.canonical_commits import (
    ACCEPTED_HEAD,
    FixtureUse,
    accepted_proposal,
    d201_registry,
    refingerprint,
)
from tests.support.release_holds import FixtureHolds

pytestmark = pytest.mark.pg


def problem(response: Any) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(response.content)
    return body


def reasons(response: Any) -> set[str]:
    """The field-error codes a refusal names (the client's actionable reasons)."""
    return {e["code"] for e in problem(response)["field_errors"]}


def test_first_use_lists_an_empty_collection_and_admits_the_first_commit(
    commit_routes: CommitRouteWorld,
) -> None:
    """Before any commit the list is an empty complete page, and the collection admission works
    with no record; the commit is then 202 with the receipt as its result."""
    empty = commit_routes.json(COMMITS)
    assert (empty["items"], empty["completeness"], empty["next_cursor"]) == (
        [],
        "complete_in_frame",
        None,
    )
    response, _, _ = commit_routes.command(accepted_proposal())
    assert response.status_code == 202, response.content
    operation = problem(response)
    assert operation["state"] == operation["producer_state"] == "succeeded"
    (result,) = operation["result_refs"]
    assert (result["kind"], result["id"]) == ("CommitGroupReceipt", "receipt:G2")
    assert operation["progress"] == {
        "completed": 2, "total": 2, "unit": "commit group member", "basis_ref": None
    }  # fmt: skip


def test_the_receipt_is_listed_inspected_and_its_history_and_dependencies_read(
    commit_routes: CommitRouteWorld,
) -> None:
    commit_routes.command(accepted_proposal())
    listed = commit_routes.json(COMMITS)
    (receipt,) = listed["items"]
    assert receipt["members"] == d201_registry(6)["members"]
    item = commit_routes.json(f"{COMMITS}/G2")
    assert item["document"] == receipt
    state = item["state"]
    assert (state["lifecycle"], state["availability"]) == ("accepted", "available")
    assert state["omissions"] == ["publication_owed"]
    assert state["ref"]["id"] == "receipt:G2" and state["etag"] == receipt["artifact"]["digest"]
    history = commit_routes.json(f"{COMMITS}/G2/history")
    (entry,) = history["items"]
    assert entry["action"] == "canonical change accepted"
    assert [r["id"] for r in entry["outstanding_obligation_refs"]] == ["outbox-G2-A", "outbox-G2-B"]
    assert [r["kind"] for r in entry["evidence_refs"]] == ["CanonicalChangeEffect", "ChangeAttempt"]
    first = commit_routes.json(f"{COMMITS}/G2/dependencies?limit=10")
    assert first["items"] == d201_registry(8)["edges"][:10] and first["next_cursor"] == "10"
    rest = commit_routes.json(f"{COMMITS}/G2/dependencies?limit=10&cursor=10")
    assert rest["items"] == d201_registry(8)["edges"][10:] and rest["next_cursor"] is None
    world = commit_routes.world()
    assert world.head("A") == world.head("B") == (ACCEPTED_HEAD, 2)
    world.conn.close()


def test_another_tenant_sees_neither_the_group_nor_its_count(
    commit_routes: CommitRouteWorld,
) -> None:
    commit_routes.command(accepted_proposal())
    assert commit_routes.json(COMMITS, who="other")["items"] == []
    for path in (f"{COMMITS}/G2", f"{COMMITS}/G2/history", f"{COMMITS}/G2/dependencies"):
        response = commit_routes.get(path, who="other")
        assert (response.status_code, problem(response)["code"]) == (404, "absent")


def test_without_an_installed_subtype_the_inspectors_mount_and_the_commit_is_uninstalled(
    commit_routes_factory: Any,
) -> None:
    """The commit action is usable only with an installed subtype validator: without one the
    command is a typed 503 and the runtime reports it uninstalled, while the reads serve."""
    world = commit_routes_factory(installed=False)
    assert world.json(COMMITS)["items"] == []
    assert not world.mount.installed("e201_canonical_commit")
    assert world.mount.installed("arch_c03_1")
    from tests.support.commit_routes import command_target

    session, context = world.sessions["author"]
    response = session.precondition(command_target(context.tenant_id))
    assert (response.status_code, problem(response)["code"]) == (503, "dependency_unavailable")


def test_the_shipped_runtime_serves_every_route_as_a_typed_503(
    workbench_mount: Any, workbench_client: Any
) -> None:
    """Nothing connected (review NIT-4): every ARCH-C03 route answers a typed 503 over HTTP,
    the commit POST included, and none is reported installed."""
    from engine.workbench.routes import COMMIT_ROUTES
    from tests.engine.workbench.commands.support import Session
    from tests.engine.workbench.support import ORIGIN, Fields, active
    from tests.support.commit_routes import context_body

    assert workbench_mount.commits is None
    active(workbench_mount, workbench_client)
    token = Fields(workbench_client.get("/workbench").content).csrf
    session = Session(workbench_client, token, ORIGIN)
    workbench_mount.command_provider = None
    seen = {}
    for path, method, operation in COMMIT_ROUTES:
        target = path.replace("{id}", "G2")
        if method == "GET":
            response = session.get(target)
        else:
            sent = {"context": context_body(None), "input": accepted_proposal()}
            response = session.post(target, sent, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m")
        seen[operation] = (response.status_code, problem(response)["code"])
        assert not workbench_mount.installed(operation)
    assert {status for status, _ in seen.values()} == {503}, seen
    assert set(seen) == {"arch_c03_1", "arch_c03_2", "arch_c03_3", "arch_c03_4",
                         "e201_canonical_commit"}  # fmt: skip


def test_a_missing_or_stale_precondition_is_428_or_412(commit_routes: CommitRouteWorld) -> None:
    session, context = commit_routes.sessions["author"]
    from tests.support.commit_routes import context_body

    sent = {"context": context_body(context.tenant_id), "input": accepted_proposal()}
    missing = session.post(COMMITS, sent, HTTP_IDEMPOTENCY_KEY="k-missing")
    assert (missing.status_code, problem(missing)["code"]) == (428, "precondition_required")
    stale = session.post(COMMITS, sent, HTTP_IDEMPOTENCY_KEY="k-stale", HTTP_IF_MATCH='"stale"')
    assert stale.status_code == 412


def test_the_same_key_replays_and_a_changed_body_under_it_conflicts(
    commit_routes: CommitRouteWorld,
) -> None:
    first, if_match, key = commit_routes.command(accepted_proposal())
    again, _, _ = commit_routes.command(accepted_proposal(), key=key, if_match=if_match)
    assert again.status_code == 202
    assert problem(again)["command_id"] == problem(first)["command_id"]
    changed = accepted_proposal()
    changed["attempt"]["attempt_id"] = "attempt-other"
    conflict, _, _ = commit_routes.command(changed, key=key, if_match=if_match)
    assert (conflict.status_code, problem(conflict)["code"]) == (409, "conflict")


def test_a_changed_effect_under_the_owner_key_conflicts(commit_routes: CommitRouteWorld) -> None:
    """A fresh transport key cannot change the owner effect: same effect key, changed effect."""
    commit_routes.command(accepted_proposal())
    changed = accepted_proposal()
    changed["effect"]["impact_manifest"]["digest"] = "f" * 64
    response, _, _ = commit_routes.command(refingerprint(changed))
    assert response.status_code == 409
    assert reasons(response) == {"effect_conflict"}


@pytest.mark.parametrize(
    ("change", "status", "code", "detail"),
    [
        pytest.param(lambda b: b["effect"].update(impact_complete=False), 400, "invalid_request",
                     "proposal_shape", id="schema-invalid"),
        pytest.param(lambda b: b["attempt"]["participants"].pop(), 422, "invalid_semantics",
                     "participant_set", id="missing-participant"),
        pytest.param(lambda b: b["effect"].update(root_budget_id="another-root"), 422,
                     "invalid_semantics", "budget_root_differs", id="another-root"),
    ],
)  # fmt: skip
def test_a_refused_proposal_is_a_closed_problem(
    commit_routes: CommitRouteWorld, change: Any, status: int, code: str, detail: str
) -> None:
    body = accepted_proposal()
    change(body)
    if detail == "budget_root_differs":
        refingerprint(body)
    response, _, _ = commit_routes.command(body)
    found = problem(response)
    assert (response.status_code, found["code"]) == (status, code)
    assert reasons(response) == {detail}
    if detail == "proposal_shape":
        assert {"pointer": "/input/effect/impact_complete", "code": "proposal_shape"} in found[
            "field_errors"
        ]


def test_a_stale_head_is_a_conflict_with_nothing_accepted(commit_routes: CommitRouteWorld) -> None:
    world = commit_routes.world()
    world.x("UPDATE engine_p2.canonical_head SET revision = 2 WHERE scope_id = 'B'")
    world.conn.commit()
    world.conn.close()
    response, _, _ = commit_routes.command(accepted_proposal())
    assert (response.status_code, reasons(response)) == (409, {"stale_head"})
    assert commit_routes.json(COMMITS)["items"] == []


def test_current_control_unavailable_is_503(commit_routes_factory: Any) -> None:
    unavailable = CurrentGates(lambda conn, scope: CONTROL_UNAVAILABLE, FixtureUse())
    world = commit_routes_factory(current=unavailable)
    response, _, _ = world.command(accepted_proposal())
    assert (response.status_code, problem(response)["code"]) == (503, "current_authority_unknown")
    assert reasons(response) == {"control_unavailable"}
    assert world.json(COMMITS)["items"] == []


def test_a_denied_use_is_403_with_nothing_accepted(commit_routes_factory: Any) -> None:
    world = commit_routes_factory(use=FixtureUse(denied={"correction-fixture-use-store"}))
    response, _, _ = world.command(accepted_proposal())
    assert (response.status_code, reasons(response)) == (403, {"use_denied"})
    assert world.json(COMMITS)["items"] == []


def test_a_grant_without_a_tenant_is_never_served(commit_routes: CommitRouteWorld) -> None:
    """A grant naming no tenant would read platform-wide: the shared scope check refuses it, and
    the owner itself refuses it too (403 ``platform_scope_required``, D-OPS03-10)."""
    from engine.workbench.commands import CommandRefusal
    from tests.engine.workbench.support import T0
    from tests.support.commit_routes import commit_grant

    commit_routes.provider.platform = True
    assert commit_routes.get(COMMITS).status_code in (403, 404)
    grant = commit_grant("principal", None, "scope", T0)
    with pytest.raises(CommandRefusal) as caught:
        commit_routes.owner.read("arch_c03_1", grant, "", {}, T0)
    assert (caught.value.status, caught.value.guard) == (403, "platform_scope_required")


def test_a_lost_acknowledgement_is_outcome_unknown_and_the_same_proposal_reconciles(
    commit_routes: CommitRouteWorld,
) -> None:
    """The commit lands but its acknowledgement is lost: the command is outcome unknown (never a
    failure to retry under a fresh effect); the same proposal then resolves the original receipt
    without a second group."""
    commit_routes.store.armed = True
    lost, _, _ = commit_routes.command(accepted_proposal())
    assert (lost.status_code, problem(lost)["code"]) == (503, "outcome_unknown")
    again, _, _ = commit_routes.command(accepted_proposal())
    assert again.status_code == 202
    assert problem(again)["producer_state"] == "succeeded"
    assert [r["id"] for r in problem(again)["result_refs"]] == ["receipt:G2"]
    assert len(commit_routes.json(COMMITS)["items"]) == 1


def test_a_list_cursor_that_is_not_a_visible_group_is_400(commit_routes: CommitRouteWorld) -> None:
    """Review mutant R12: a cursor naming no group, or another tenant's group, is refused (it
    would otherwise key the page on a group the caller cannot see)."""
    commit_routes.command(accepted_proposal())
    for who, cursor in (("author", "no-such-group"), ("other", "G2")):
        response = commit_routes.get(f"{COMMITS}?cursor={cursor}", who=who)
        assert (response.status_code, problem(response)["code"]) == (400, "invalid_request")
    assert commit_routes.json(f"{COMMITS}?cursor=G2")["items"] == []


def test_a_receipt_identity_beyond_an_e201_ref_is_422(commit_routes: CommitRouteWorld) -> None:
    """Review mutant R16: ``receipt:<group>`` must fit an E201 ``Ref`` id (256 octets)."""
    body = accepted_proposal()
    body["effect"]["group_id"] = "g" * 250
    response, _, _ = commit_routes.command(refingerprint(body))
    assert (response.status_code, reasons(response)) == (422, {"identifier_too_long"})
    assert problem(response)["field_errors"][0]["pointer"] == "/input/effect/group_id"


def test_a_done_outbox_is_no_longer_owed(commit_routes: CommitRouteWorld) -> None:
    """Review mutant R17: only member outboxes not done are outstanding."""
    commit_routes.command(accepted_proposal())
    world = commit_routes.world()
    world.x("UPDATE g2_contract.outbox SET state = 'done' WHERE outbox_id = 'outbox-G2-A'")
    world.conn.commit()
    world.conn.close()
    (entry,) = commit_routes.json(f"{COMMITS}/G2/history")["items"]
    assert [r["id"] for r in entry["outstanding_obligation_refs"]] == ["outbox-G2-B"]
    world = commit_routes.world()
    world.x("UPDATE g2_contract.outbox SET state = 'done'")
    world.conn.commit()
    world.conn.close()
    assert commit_routes.json(f"{COMMITS}/G2")["state"]["omissions"] == []


def test_a_lineage_body_with_an_invalid_edge_is_an_unknown_page(
    commit_routes: CommitRouteWorld,
) -> None:
    """Review mutant R19: every edge is a validated D201 ``LineageEdge``, or the page is unknown."""
    commit_routes.command(accepted_proposal())
    world = commit_routes.world()
    world.x(
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{edges,0}', '{}'::jsonb)"
        " WHERE kind = 'DependencyManifest'"
    )
    world.conn.commit()
    world.conn.close()
    page = commit_routes.json(f"{COMMITS}/G2/dependencies")
    assert (page["items"], page["completeness"]) == ([], "unknown")
    assert page["omission_codes"] == ["lineage_unavailable"]


@pytest.mark.parametrize(
    ("path", "answer"),
    [
        pytest.param(f"{COMMITS}?cursor=G%002", (400, "invalid_request"), id="cursor"),
        pytest.param(f"{COMMITS}?filter_ref=A%00", (400, "invalid_request"), id="filter"),
        pytest.param(f"{COMMITS}/G2/history?cursor=%00", (400, "invalid_request"),
                     id="history-cursor"),
        # The route table never matches a path segment holding a NUL (no owner is reached).
        pytest.param(f"{COMMITS}/G%002", (404, "not_found"), id="identifier"),
    ],
)  # fmt: skip
def test_a_read_naming_a_nul_is_refused_before_the_database(
    commit_routes: CommitRouteWorld, path: str, answer: tuple[int, str]
) -> None:
    """Audit F11: a NUL reached the database driver, a 503 ``dependency_unavailable``."""
    response = commit_routes.get(path)
    assert (response.status_code, problem(response)["code"]) == answer


def test_a_proposal_holding_a_nul_is_400_with_its_pointer(commit_routes: CommitRouteWorld) -> None:
    body = accepted_proposal()
    body["attempt"]["attempt_id"] = "attempt\x00"
    response, _, _ = commit_routes.command(body)
    assert (response.status_code, problem(response)["code"]) == (400, "invalid_request")
    assert problem(response)["field_errors"] == [
        {"pointer": "/input/attempt/attempt_id", "code": "nul_character"}
    ]


def test_a_missing_requirement_points_into_the_input_vector(
    commit_routes: CommitRouteWorld,
) -> None:
    """Review NIT-4: the field error is a JSON pointer to the vector entry (index, not scope)."""
    world = commit_routes.world()
    world.base_commit("B", 2)
    world.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'B', 2)")
    world.conn.commit()
    world.conn.close()
    response, _, _ = commit_routes.command(accepted_proposal())
    assert response.status_code == 422
    assert problem(response)["field_errors"] == [
        {"pointer": "/input/effect/input_vector/1/sequence", "code": "requires:2"}
    ]


def test_a_group_that_an_open_repair_names_is_absent_in_every_read(
    commit_routes: CommitRouteWorld,
) -> None:
    """By what it accepted, by its effect, by its receipt or by one of its scopes: nothing says
    that there is such a group, nor that a repair is why. The receipt of the command stays."""
    commit_routes.command(accepted_proposal())
    receipt = commit_routes.json(f"{COMMITS}/G2")["document"]
    world = commit_routes.world()
    accepted = accepted_by(world.conn, "G2")
    world.conn.close()
    assert len(accepted) > 1
    effect = receipt["effect_ref"]
    nodes = [
        *accepted,
        *((r["kind"], r["id"], r["version"]) for r in (effect, receipt["artifact"])),
    ]
    # A Problem names its own request, which differs between two of the same reason.
    unsaid = {"operation_id": "", "request_id": ""}
    unknown = problem(commit_routes.get(f"{COMMITS}/never")) | unsaid
    rules: list[Any] = [lambda node, scope, one=one: node == one for one in nodes]
    for rule in (*rules, lambda node, scope: scope == "B"):
        commit_routes.store.holds = FixtureHolds(lambda node: False, rule)
        listed = commit_routes.json(COMMITS)
        assert (listed["items"], listed["omission_codes"]) == ([], [])
        for path in ("", "/history", "/dependencies"):
            response = commit_routes.get(f"{COMMITS}/G2{path}")
            assert response.status_code == 404
            assert problem(response) | unsaid == unknown
        assert commit_routes.get(f"{COMMITS}?cursor=G2").status_code == 400
    edge = d201_registry(8)["edges"][0]["parent"]
    parent = edge["kind"], edge["id"], edge.get("version") or ""
    commit_routes.store.holds = FixtureHolds(lambda node: False, lambda node, scope: node == parent)
    lineage = commit_routes.json(f"{COMMITS}/G2/dependencies")
    assert (lineage["items"], lineage["omission_codes"]) == ([], ["lineage_unavailable"])
    commit_routes.store.holds = None
    assert commit_routes.get(COMMITS).status_code == 503
    commit_routes.store.holds = StoredHolds()
    assert commit_routes.json(f"{COMMITS}/G2")["document"] == receipt
