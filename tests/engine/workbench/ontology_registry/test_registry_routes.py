"""The ONT-REG routes are the catalog's bindings, fail closed, and run every operation through the
one shared command protocol with the registry's own guards.

Shipped runtime: every route is a typed 503. Connected (fixture provider, in-process registry):
empty first use, create, inspect, history, independent review and activation, suspension,
retirement, current rights, stale/conflict/blocked/invalid/unknown outcomes and safe replay, each
through the same handler an API client uses. AC-UI (handler leg), D-FUND02-1 (mounted ONT-REG
parity/history/negative); ADR-123.
"""

from __future__ import annotations

import json

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.ontology_registry import COMMANDS, READS
from engine.workbench.routes import BINDINGS, INVENTORY_ROUTES, ONTOLOGY_ROUTES
from tests.engine.workbench.ontology_registry.support import (
    ROUTES,
    command_target,
    context_body,
)
from tests.support.ontology import filings, module_document, permits, ref

MODULES = "/v1/engine/ontology/modules"


def _body(response):
    return json.loads(response.content)


def test_the_routes_are_exactly_the_catalog_bindings():
    for path, method, operation_id in (*ONTOLOGY_ROUTES, *INVENTORY_ROUTES):
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in ONTOLOGY_ROUTES} == set(READS) | set(COMMANDS)
    assert {op for _, _, op in INVENTORY_ROUTES} == {f"arch_c01_{i}" for i in range(1, 6)}


def test_the_shipped_runtime_refuses_every_route(workbench_mount, workbench_client):
    from tests.engine.workbench.ontology_registry.support import OntologyWorld

    world = OntologyWorld(workbench_mount, workbench_client)
    workbench_mount.command_provider = None
    workbench_mount.ontology = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in ONTOLOGY_ROUTES:
        concrete = path.replace("{id}", "permits")
        if method == "GET":
            response = session.get(concrete)
        else:
            response = session.post(
                concrete,
                {"context": context_body(context.tenant_id), "input": {}},
                HTTP_IDEMPOTENCY_KEY="k",
                HTTP_IF_MATCH="m",
            )
        seen[operation_id] = (response.status_code, _body(response)["code"])
    assert {status for status, _ in seen.values()} == {503}, seen


def test_a_provider_without_the_registry_owner_still_refuses(ontology_world):
    ontology_world.mount.ontology = None
    response = ontology_world.get(MODULES)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")
    target = command_target(ontology_world.sessions["author"][1].tenant_id, "ont_reg_4", None)
    ontology_world.mount.command_registry = None  # nothing installed
    pre = ontology_world.sessions["author"][0].precondition(target)
    assert (pre.status_code, _body(pre)["code"]) == (503, "dependency_unavailable")


def test_empty_first_use_then_the_whole_lifecycle_through_http(ontology_world):
    world = ontology_world
    empty = world.json(MODULES)
    assert (empty["items"], empty["completeness"], empty["next_cursor"]) == (
        [],
        "complete_in_frame",
        None,
    )
    created, _, _ = world.command("ont_reg_4", permits())
    assert created.status_code == 202, created.content
    receipt = _body(created)
    assert receipt["state"] == "succeeded" and receipt["target_ref"]["id"] == "permits"
    page = world.json(MODULES)
    assert page["items"] == [permits()]
    author_view = world.state("permits")
    assert author_view["lifecycle"] == "draft"
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in author_view["actions"]}
    assert actions["ont_reg_6"] == ("blocked", "independent_review_required")
    reviewer_view = world.state("permits", "reviewer")
    assert {a["operation_id"]: a["state"] for a in reviewer_view["actions"]}["ont_reg_6"] == (
        "available"
    )
    reviewed, _, _ = world.command(
        "ont_reg_6",
        world.review_input("permits", "ont_reg_6", "reviewer"),
        "permits",
        who="reviewer",
    )
    assert reviewed.status_code == 202, reviewed.content
    own = world.command(
        "ont_reg_7", world.review_input("permits", "ont_reg_7", "author"), "permits"
    )[0]
    assert (own.status_code, _body(own)["code"]) == (403, "forbidden")
    approver = world.command(
        "ont_reg_7",
        world.review_input("permits", "ont_reg_7", "reviewer"),
        "permits",
        who="reviewer",
    )[0]
    assert (approver.status_code, _body(approver)["code"]) == (403, "forbidden")
    activated, _, _ = world.command(
        "ont_reg_7",
        world.review_input("permits", "ont_reg_7", "operator"),
        "permits",
        who="operator",
    )
    assert activated.status_code == 202, activated.content
    assert world.state("permits")["lifecycle"] == "active"
    suspended = world.command(
        "ont_reg_8",
        world.review_input("permits", "ont_reg_8", "reviewer"),
        "permits",
        who="reviewer",
    )[0]
    assert suspended.status_code == 202, suspended.content
    retired = world.command(
        "ont_reg_9",
        world.review_input("permits", "ont_reg_9", "reviewer"),
        "permits",
        who="reviewer",
    )[0]
    assert retired.status_code == 202, retired.content
    history = world.json(f"{MODULES}/permits/history")
    assert [e["action"] for e in history["items"]] == [
        "created",
        "review: approve",
        "activate",
        "suspend",
        "retire",
    ]
    own_receipt = history["items"][0]["operation_id"]
    assert own_receipt == receipt["operation_id"]  # the author's own retained receipt
    # Another principal's command identifier is withheld (ADR-124 §6; was: its ``cmd`` id).
    assert history["items"][1]["operation_id"] == "withheld"
    assert "cmd" not in json.dumps([e["operation_id"] for e in history["items"][1:]])
    assert history["items"][0]["actor_display"] == "you"
    assert history["items"][1]["actor_display"].startswith("principal ")
    assert world.principal("reviewer") not in json.dumps(history)


def test_a_revision_names_the_exact_head_and_a_stale_admission_is_412(ontology_world):
    world = ontology_world
    world.command("ont_reg_4", permits())
    session, context = world.sessions["author"]
    target = command_target(context.tenant_id, "ont_reg_5", "permits")
    pre = _body(session.precondition(target))
    head = world.state("permits")["ref"]
    world.command(
        "ont_reg_6",
        world.review_input("permits", "ont_reg_6", "reviewer"),
        "permits",
        who="reviewer",
    )  # the head's transport ETag moves
    revision = permits("2", parent=head, plan=ref("CompatibleAddition", "c"))
    stale = session.post(
        ROUTES["ont_reg_5"].replace("{id}", "permits"),
        {"context": context_body(context.tenant_id), "input": revision},
        HTTP_IDEMPOTENCY_KEY="stale",
        HTTP_IF_MATCH=pre["admission_etag"],
    )
    assert (stale.status_code, _body(stale)["code"]) == (412, "stale_version")
    wrong_parent = permits(
        "2",
        parent=ref("OntologyVersion", "permits", "1", "0" * 64),
        plan=ref("CompatibleAddition", "c"),
    )
    conflict = world.command("ont_reg_5", wrong_parent, "permits")[0]
    assert (conflict.status_code, _body(conflict)["code"]) == (409, "conflict")
    fresh, _, _ = world.command("ont_reg_5", revision, "permits")
    assert fresh.status_code == 202, fresh.content


def test_a_replay_returns_the_original_and_a_changed_body_conflicts(ontology_world):
    world = ontology_world
    first, if_match, key = world.command("ont_reg_4", permits())
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id), "input": permits()}
    again = session.post(MODULES, body, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)) == (202, _body(first))
    changed = {"context": context_body(context.tenant_id), "input": permits("9")}
    clash = session.post(MODULES, changed, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (clash.status_code, _body(clash)["code"]) == (409, "conflict")
    assert len(world.registry.module("synthetic", "permits").versions) == 1


def test_current_rights_decide_every_action_and_read(ontology_world):
    world = ontology_world
    world.command("ont_reg_4", permits())
    world.provider.denied[world.principal("reviewer")] = frozenset({"engine.meaning.review"})
    actions = {
        a["operation_id"]: (a["state"], a["reason_code"])
        for a in world.state("permits", "reviewer")["actions"]
    }
    assert actions["ont_reg_6"] == ("disabled", "permission_denied")
    session, context = world.sessions["reviewer"]
    pre = session.precondition(command_target(context.tenant_id, "ont_reg_6", "permits"))
    assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden")
    world.provider.denied[world.principal("reviewer")] = frozenset({"engine.meaning.read"})
    denied = world.get(f"{MODULES}/permits", "reviewer")
    assert (denied.status_code, _body(denied)["code"]) == (403, "forbidden")
    assert world.get(f"{MODULES}/permits/history", "reviewer").status_code == 403


def test_a_policy_epoch_change_makes_a_prepared_command_stale(ontology_world):
    world = ontology_world
    session, context = world.sessions["author"]
    pre = _body(session.precondition(command_target(context.tenant_id, "ont_reg_4", None)))
    world.provider.epoch = "6"
    body = {"context": context_body(context.tenant_id), "input": permits()}
    stale = session.post(
        MODULES, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH=pre["admission_etag"]
    )
    assert stale.status_code == 412
    assert world.registry.module("synthetic", "permits") is None


@pytest.mark.parametrize(
    ("document", "status", "pointer"),
    [
        pytest.param({**permits(), "extension": 1}, 400, "/input/extension", id="shape"),
        pytest.param(
            permits(plan=ref("CompatibleAddition", "c")),
            422,
            "/input/compatibility_plan_ref",
            id="meaning",
        ),
    ],
)
def test_an_invalid_version_is_refused_with_its_field(ontology_world, document, status, pointer):
    response = ontology_world.command("ont_reg_4", document)[0]
    body = _body(response)
    assert response.status_code == status
    assert pointer in {e["pointer"] for e in body["field_errors"]}
    assert ontology_world.json(MODULES)["items"] == []


def test_a_held_family_is_blocked_with_its_reason(ontology_world):
    world = ontology_world
    world.command("ont_reg_4", filings())
    world.command(
        "ont_reg_6",
        world.review_input("filings", "ont_reg_6", "reviewer"),
        "filings",
        who="reviewer",
    )
    actions = {
        a["operation_id"]: (a["state"], a["reason_code"])
        for a in world.state("filings", "operator")["actions"]
    }
    assert actions["ont_reg_7"] == ("blocked", "horizon_held")
    refused = world.command(
        "ont_reg_7",
        world.review_input("filings", "ont_reg_7", "operator"),
        "filings",
        who="operator",
    )[0]
    assert (refused.status_code, _body(refused)["code"]) == (409, "conflict")


def test_an_owner_failure_after_admission_is_outcome_unknown_and_looked_up(ontology_world):
    world = ontology_world
    original = world.registry.create

    def lost(*args, **kwargs):
        original(*args, **kwargs)
        raise ConnectionResetError("answer lost after the effect")

    world.registry.create = lost
    response, if_match, key = world.command("ont_reg_4", permits())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    world.registry.create = original
    session, context = world.sessions["author"]
    from engine.workbench.commands import command_fingerprint, read_body

    body = {"context": context_body(context.tenant_id), "input": permits()}
    fingerprint = command_fingerprint(
        principal_id=context.principal_id,
        tenant_id=context.tenant_id,
        realm="synthetic",
        method="POST",
        operation_id="ont_reg_4",
        path_parameters=(),
        if_match=if_match,
        input_body=read_body(json.dumps(body).encode()).exact,
    )
    lookup = session.lookup(
        {
            "target": command_target(context.tenant_id, "ont_reg_4", None),
            "idempotency_key": key,
            "request_fingerprint": fingerprint,
        }
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(MODULES, body, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")


def test_an_engine_key_and_a_repeated_query_parameter_are_refused(ontology_world):
    """The engineering API key alternative is not issued (D-ADMIN01B-3): a key header is refused,
    never used to choose an identity; a repeated query parameter is ambiguous and refused."""
    session, _ = ontology_world.sessions["author"]
    keyed = session.get(MODULES, HTTP_X_ENARGEIA_ENGINE_KEY="engine-key")
    assert (keyed.status_code, _body(keyed)["code"]) == (400, "invalid_request")
    repeated = session.get(MODULES + "?limit=1&limit=2")
    assert (repeated.status_code, _body(repeated)["code"]) == (400, "invalid_request")


def test_activation_and_lifecycle_commands_need_an_approve_decision(ontology_world):
    world = ontology_world
    world.command("ont_reg_4", permits())
    world.command(
        "ont_reg_6",
        world.review_input("permits", "ont_reg_6", "reviewer"),
        "permits",
        who="reviewer",
    )
    body = world.review_input("permits", "ont_reg_7", "operator", decision="abstain")
    refused = world.command("ont_reg_7", body, "permits", who="operator")[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    assert world.state("permits")["lifecycle"] == "reviewed"


def test_the_activation_impact_is_served_with_its_changes(ontology_world):
    """The impact the reviewer approves is served: its classification, the version it compares
    with and each change (a client never computes it)."""
    world = ontology_world
    world.command("ont_reg_4", permits())
    world.command(
        "ont_reg_6",
        world.review_input("permits", "ont_reg_6", "reviewer"),
        "permits",
        who="reviewer",
    )
    world.command(
        "ont_reg_7",
        world.review_input("permits", "ont_reg_7", "operator"),
        "permits",
        who="operator",
    )
    head = world.state("permits")["ref"]
    revision = permits("2", parent=head, plan=ref("BreakingMigration", "grain", "1"))
    revision["type_signatures"][0]["identity_policy_ref"] = ref("IdentityPolicy", "revision")
    world.command("ont_reg_5", revision, "permits")
    links = {(link["rel"], link["resource_id"]) for link in world.state("permits")["links"]}
    assert ("impact_classification", "breaking") in links
    assert ("impact_base", "1") in links
    assert ("impact_change", "type permit grain_changed") in links


def test_version_and_history_pages_are_bounded_and_filtered(ontology_world):
    world = ontology_world
    for module_id in ("alpha", "beta", "gamma"):
        world.command("ont_reg_4", module_document(module_id, "1", ("H3",), [], []))
    first = world.json(f"{MODULES}?limit=2")
    assert [v["module_id"] for v in first["items"]] == ["alpha", "beta"]
    assert first["next_cursor"] is not None
    rest = world.json(f"{MODULES}?limit=2&cursor={first['next_cursor']}")
    assert [v["module_id"] for v in rest["items"]] == ["gamma"]
    assert rest["next_cursor"] is None
    only = world.json(f"{MODULES}?filter_ref=beta")
    assert [v["module_id"] for v in only["items"]] == ["beta"]
    assert world.get(f"{MODULES}?cursor={'0' * 64}").status_code == 400
    world.command(
        "ont_reg_6", world.review_input("beta", "ont_reg_6", "reviewer"), "beta", who="reviewer"
    )
    history = world.json(f"{MODULES}/beta/history?limit=1")
    assert len(history["items"]) == 1 and history["next_cursor"] == "0"
    later = world.json(f"{MODULES}/beta/history?limit=1&cursor=0")
    assert [e["action"] for e in later["items"]] == ["review: approve"]


def test_each_read_needs_its_own_operation_in_the_grant(ontology_world):
    """A grant for the list read alone does not read a module or its history."""
    from dataclasses import replace

    world = ontology_world
    world.command("ont_reg_4", permits())
    original = world.provider.current

    def list_only(context, realm, purpose, now):
        scope = original(context, realm, purpose, now)
        return replace(scope, operations=scope.operations - {"ont_reg_2", "ont_reg_3"})

    world.provider.current = list_only
    assert world.get(MODULES).status_code == 200
    assert world.get(f"{MODULES}/permits").status_code == 403
    assert world.get(f"{MODULES}/permits/history").status_code == 403
