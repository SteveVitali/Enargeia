"""SEM-C06 configuration over the shared protocol (AC-UI direct-HTTP leg; the mounted panels are
deferred, D-SEM03A-3): one handler for the browser and API clients; success, empty, unknown,
stale, denied, partial, conflict, outcome unknown and immutable history; negatives for
permission, scope, schema and digest, currentness, expected heads and wrong kind."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import Any

from engine.task_configuration import (
    E201_SCHEMA,
    POLICY_SCHEMA_URI,
    PROGRAM_SCHEMA_URI,
    prompt_e201_ref,
)
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import (
    CommandRefusal,
    CommandRegistry,
    command_fingerprint,
    read_body,
)
from engine.workbench.resources import wire_time
from engine.workbench.routes import BINDINGS, TASK_CONFIGURATION_ROUTES
from engine.workbench.task_configuration import COMMANDS, READS, TASK_CONFIGURATION_PURPOSE
from tests.engine.workbench.task_configuration.support import (
    MODELS,
    POLICIES,
    POSTS,
    PROGRAMS,
    PROMPTS,
    TaskRouteWorld,
    artifact,
    command_target,
    context_body,
)
from tests.support.task_configuration import (
    PROCESSOR,
    policy_body,
    program_body,
    prompt_body,
    task_grant,
)


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _policy(world: TaskRouteWorld, **budget: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    program = world.program()
    body = policy_body(world.world.budget(**budget), [artifact(program)])
    return program, world.created("sem_c06_10", body)


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in TASK_CONFIGURATION_ROUTES}
    bound = {o for (p, m), b in BINDINGS.items() if p in paths for o in b.operations}
    assert bound == set(READS) | set(COMMANDS) == {f"sem_c06_{i}" for i in range(7, 25)}
    assert len(TASK_CONFIGURATION_ROUTES) == 18


def test_without_an_owner_every_route_is_a_typed_503(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    world.mount.task_configuration = None  # the shipped runtime: no owner, no handler, no head
    world.provider.configuration_owner = None
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, op in TASK_CONFIGURATION_ROUTES:
        concrete = path.replace("{id}", "record-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": {}}
            response = world.sessions["author"][0].post(
                concrete, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m"
            )
        assert response.status_code == 503, (op, response.content)


def test_every_empty_list_is_complete(task_routes: TaskRouteWorld) -> None:
    for path in (POLICIES, PROGRAMS, PROMPTS, MODELS):
        page = task_routes.json(path)
        assert (page["items"], page["completeness"], page["omission_codes"]) == (
            [],
            "complete_in_frame",
            [],
        )


def test_a_prompt_program_and_policy_are_authored_and_inspected(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    program, policy = _policy(world)
    assert (program["schema_uri"], policy["schema_uri"]) == (PROGRAM_SCHEMA_URI, POLICY_SCHEMA_URI)
    item = world.json(f"{POLICIES}/{policy['id']}")
    assert item["state"]["lifecycle"] == "candidate" and item["state"]["omissions"] == []
    assert item["document"]["allowed_model_program_refs"] == [artifact(program)]
    assert [a["operation_id"] for a in item["state"]["actions"]] == ["sem_c06_11"]
    assert [p["artifact"]["id"] for p in world.json(POLICIES)["items"]] == [policy["id"]]
    model = world.json(f"{MODELS}/{program['id']}")
    document = model["document"]
    assert set(document) == {
        "program",
        "observable_receipts",
        "availability",
        "cost_state",
        "assurance_refs",
    }
    assert (document["availability"], document["cost_state"], document["assurance_refs"]) == (
        "available",
        "unknown",
        [],
    )
    assert document["program"]["remote_behavior_immutable_claim"] is False
    assert document["program"]["resolved_provider_version"] is None
    assert "provider_revision:unknown" in model["state"]["omissions"]
    assert "cost_unknown" in model["state"]["omissions"]
    listed = world.json(MODELS)["items"]
    assert [m["program"]["artifact"]["id"] for m in listed] == [program["id"]]
    prompts = world.json(PROMPTS)["items"]
    assert len(prompts) == 1 and prompts[0]["name"] == prompt_body()["name"]
    history = world.json(f"{POLICIES}/{policy['id']}/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in history] == [("created", "sem_c06_10")]


def test_a_revision_is_a_challenger_with_immutable_history(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    program = world.program()
    document = world.json(f"{PROGRAMS}/{program['id']}")["document"]
    revised, _, _, _ = world.command(
        "sem_c06_16", document | {"provider": "another-provider"}, program["id"]
    )
    assert revised.status_code == 202, revised.content
    state = world.json(f"{PROGRAMS}/{program['id']}")["state"]
    assert {"challenger_of:1", "assurance_not_inherited"} <= set(state["omissions"])
    history = world.json(f"{PROGRAMS}/{program['id']}/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in history] == [
        ("created", "sem_c06_15"),
        ("revised:substitution", "sem_c06_16"),
    ]
    assert history[1]["before_ref"]["version"] == "1"
    assert history[1]["after_ref"]["version"] == "2"


def test_a_prompt_revision_uses_expected_previous(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    prompt = world.prompt()
    head = {k: prompt[k] for k in ("schema_uri", "kind", "id", "version", "digest")}
    assert head["schema_uri"] == E201_SCHEMA
    missing, _, _, _ = world.command("sem_c06_21", prompt_body(), prompt["id"])
    assert (missing.status_code, _body(missing)["code"]) == (409, "conflict")
    ok, _, _, _ = world.command("sem_c06_21", prompt_body(expected_previous=head), prompt["id"])
    assert ok.status_code == 202, ok.content
    stale, _, _, _ = world.command("sem_c06_21", prompt_body(expected_previous=head), prompt["id"])
    assert (stale.status_code, _body(stale)["field_errors"]) == (
        409,
        [{"pointer": "/input/expected_previous", "code": "expected_previous_stale"}],
    )
    assert prompt_e201_ref(artifact(prompt)) == head


def test_a_schema_invalid_body_is_422_with_its_pointer(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    prompt = world.prompt()
    claims = program_body(artifact(prompt), remote_behavior_immutable_claim=True)
    response, _, _, _ = world.command("sem_c06_15", claims)
    problem = _body(response)
    assert (response.status_code, problem["code"]) == (422, "invalid_semantics")
    assert problem["field_errors"] == [
        {"pointer": "/input/remote_behavior_immutable_claim", "code": "program_schema_invalid"}
    ]
    assert world.json(PROGRAMS)["items"] == []


def test_a_wrong_kind_body_or_path_is_refused(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    prompt = world.prompt()
    as_policy, _, _, _ = world.command("sem_c06_10", program_body(artifact(prompt)))
    assert (as_policy.status_code, _body(as_policy)["field_errors"][0]["code"]) == (
        422,
        "policy_schema_invalid",
    )
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c06_16", prompt["id"]))
    assert pre.status_code == 404, pre.content
    assert world.get(f"{PROGRAMS}/{prompt['id']}").status_code == 404


def test_a_stale_if_match_is_412(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    program = world.program()
    document = world.json(f"{PROGRAMS}/{program['id']}")["document"]
    first, stale, _, _ = world.command("sem_c06_16", document, program["id"])
    assert first.status_code == 202
    again, _, _, _ = world.command("sem_c06_16", document, program["id"], if_match=stale)
    assert again.status_code == 412, again.content


def test_another_tenant_never_sees_or_changes_a_record(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    program, policy = _policy(world)
    for path in (
        f"{POLICIES}/{policy['id']}",
        f"{PROGRAMS}/{program['id']}",
        f"{MODELS}/{program['id']}",
    ):
        assert world.get(path, "other").status_code == 404
    for path in (POLICIES, PROGRAMS, PROMPTS, MODELS):
        assert world.json(path, "other")["items"] == []
    session, signed = world.sessions["other"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c06_11", policy["id"]))
    assert pre.status_code == 404, pre.content
    cited = policy_body(world.world.budget(), [artifact(program)])
    response, _, _, _ = world.command("sem_c06_10", cited, who="other")
    assert response.status_code == 422, response.content


def test_permission_scope_and_unknown_authority(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    world.provider.removed = frozenset({"engine.meaning.read"})
    assert world.get(POLICIES).status_code == 403
    assert world.get(MODELS).status_code == 200  # its own exact permission string
    world.provider.removed = frozenset({"engine.meaning.read.read"})
    assert world.get(MODELS).status_code == 403
    world.provider.removed = frozenset({"engine.meaning.create"})
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c06_20", None))
    assert pre.status_code == 403, pre.content
    world.provider.removed = frozenset()
    world.provider.unknown = True
    assert world.get(POLICIES).status_code == 503


def test_processor_permission_is_judged_at_recording_and_at_every_read(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    program, policy = _policy(world)
    world.world.processor.set(PROCESSOR, "processor_deny", tenant=world.tenant)
    model = world.json(f"{MODELS}/{program['id']}")
    assert model["document"]["availability"] == "disabled"
    assert model["state"]["lifecycle"] == "disabled"
    assert "processor_not_current:processor_deny" in model["state"]["omissions"]
    assert world.json(f"{POLICIES}/{policy['id']}")["state"]["omissions"] == [
        f"processor_not_current:{program['id']}"
    ]
    prompt = world.prompt()
    denied, _, _, _ = world.command("sem_c06_15", program_body(artifact(prompt)))
    assert (denied.status_code, _body(denied)["code"]) == (403, "forbidden")
    world.world.processor.unknown = True
    unknown = world.json(f"{MODELS}/{program['id']}")
    assert unknown["document"]["availability"] == "unknown"
    assert world.get(f"{POLICIES}/{policy['id']}").status_code == 503


def test_a_changed_observable_is_visible_and_blocks_new_policies(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    program = world.program()
    state = world.world.configurations.record(
        "synthetic", "ModelProgramVersion", program["id"], tenant_id=world.tenant
    )
    assert state is not None
    observed = wire_time(world.mount.now())
    world.world.configurations.record_receipt(
        "synthetic",
        world.world.observation(
            state, returned_model_id="synthetic-model-next", observed_at=observed
        ),
        tenant_id=world.tenant,
        actor="executor",
        command_id="receipt-1",
        operation_id="sem_c06_4",
        now=world.mount.now(),
    )
    model = world.json(f"{MODELS}/{program['id']}")
    receipts = model["document"]["observable_receipts"]
    assert [(r["change_status"], r["revalidation_state"]) for r in receipts] == [
        ("changed", "required")
    ]
    assert model["document"]["availability"] == "disabled"
    assert world.json(f"{PROGRAMS}/{program['id']}")["state"]["lifecycle"] == (
        "revalidation_required"
    )
    histories = {
        path: [h["action"] for h in world.json(path)["items"]]
        for path in (f"{MODELS}/{program['id']}/history", f"{PROGRAMS}/{program['id']}/history")
    }
    assert histories == {
        f"{MODELS}/{program['id']}/history": ["created", "observed:changed"],
        f"{PROGRAMS}/{program['id']}/history": ["created"],
    }
    cited = policy_body(world.world.budget(), [artifact(program)])
    blocked, _, _, _ = world.command("sem_c06_10", cited)
    assert (blocked.status_code, _body(blocked)["field_errors"][0]["code"]) == (
        409,
        "model_program_revalidation_required",
    )


def test_a_policy_with_blocked_paid_dispatch_is_partial(task_routes: TaskRouteWorld) -> None:
    _, policy = _policy(task_routes, cash_minor_units=500)
    state = task_routes.json(f"{POLICIES}/{policy['id']}")["state"]
    assert state["omissions"] == ["paid_dispatch_blocked:charge_bound_missing"]


def test_read_refusals_and_paging(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    assert world.get(f"{POLICIES}/absent").status_code == 404
    assert world.get(f"{POLICIES}?cursor=nope").status_code == 410
    assert world.get(f"{POLICIES}?colour=red").status_code == 400
    # A PromptVersion carries no identity of its own (E201): the page cursor is the record ID,
    # and a prompt page names its last item too (ADR-183 §10; the last page's cursor was null
    # before repair round 1), so following it reaches an empty page.
    first, second = world.prompt(name="first"), world.prompt(name="second")
    page = world.json(f"{PROMPTS}?limit=1")
    assert len(page["items"]) == 1 and page["next_cursor"] is not None
    rest = world.json(f"{PROMPTS}?limit=1&cursor={page['next_cursor']}")
    assert len(rest["items"]) == 1 and rest["next_cursor"] is not None
    assert {page["next_cursor"], rest["next_cursor"]} == {first["id"], second["id"]}
    names = {page["next_cursor"]: page["items"][0], rest["next_cursor"]: rest["items"][0]}
    assert (names[first["id"]]["name"], names[second["id"]]["name"]) == ("first", "second")
    end = world.json(f"{PROMPTS}?limit=1&cursor={rest['next_cursor']}")
    assert (end["items"], end["next_cursor"]) == ([], None)
    assert world.get(f"{PROMPTS}/{first['id']}?limit=1").status_code == 400


def test_a_tenantless_grant_is_refused_by_the_owner(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    grant = replace(
        task_grant("p", world.tenant, "s", world.mount.now(), TASK_CONFIGURATION_PURPOSE),
        tenant_id=None,
    )
    for op in READS:
        try:
            world.owner.read(op, grant, "x", {}, world.mount.now())
        except CommandRefusal as refusal:
            assert (refusal.status, refusal.guard) == (403, "platform_scope_required")
        else:
            raise AssertionError(op)


def test_a_lost_create_answer_is_outcome_unknown_and_never_replayed_as_new(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    world.world.configurations.lose_next = True  # type: ignore[attr-defined]
    response, if_match, key, sent = world.command("sem_c06_20", prompt_body())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprinted = command_fingerprint(
        principal_id=signed.principal_id,
        tenant_id=signed.tenant_id,
        realm="synthetic",
        method="POST",
        operation_id="sem_c06_20",
        path_parameters=(),
        if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )
    target = command_target(signed.tenant_id, "sem_c06_20", None)
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprinted}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(
        POSTS["sem_c06_20"], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.json(PROMPTS)["items"]) == 1


def test_an_unchanged_key_returns_the_same_operation(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    response, if_match, key, sent = world.command("sem_c06_20", prompt_body())
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    again = session.post(
        POSTS["sem_c06_20"], copy.deepcopy(sent), HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert _body(again)["operation_id"] == _body(response)["operation_id"]
    assert len(world.json(PROMPTS)["items"]) == 1
