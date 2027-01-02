"""SEM-C05 compiled programs over the shared protocol (AC-UI direct-HTTP leg): one handler for
the browser and API clients; success, empty, unknown, stale, denied, partial, conflict, outcome
unknown and immutable history; negatives for permission, scope, schema, digest, currentness,
expected heads and wrong kind. Nothing is activated."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import Any

import pytest

from engine.semantic_programs import CHECKS, EXECUTION_MODE
from engine.semantic_programs import SCHEMA_URI as PROGRAM_SCHEMA_URI
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import (
    CommandRefusal,
    CommandRegistry,
    PathParameter,
    command_fingerprint,
    read_body,
)
from engine.workbench.routes import BINDINGS, SEMANTIC_PROGRAMS_ROUTES
from engine.workbench.semantic_programs import COMMANDS, READS, SEMANTIC_PROGRAMS_PURPOSE
from tests.engine.workbench.semantic_programs.support import (
    COMPILE,
    PROGRAMS,
    ProgramRouteWorld,
    command_target,
    context_body,
)
from tests.support.semantic_knowledge import REALM


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _compiled(world: ProgramRouteWorld) -> tuple[Any, dict[str, Any]]:
    mapping, request = world.ready()
    response, _, _, _ = world.command(request, mapping.record_id)
    assert response.status_code == 202, response.content
    return mapping, _body(response)


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in SEMANTIC_PROGRAMS_ROUTES}
    bound = {o for (p, m), b in BINDINGS.items() if p in paths for o in b.operations}
    assert bound == set(READS) | set(COMMANDS)
    assert len(SEMANTIC_PROGRAMS_ROUTES) == 4
    for path, method, op in SEMANTIC_PROGRAMS_ROUTES:
        declared = catalog().operation(op).http()
        assert (declared["path"], declared["method"].upper()) == (path, method)


def test_without_an_owner_every_route_is_a_typed_503(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    world.mount.semantic_programs = None  # the shipped runtime: no owner, no handler, no head
    world.provider.programs_owner = None
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, op in SEMANTIC_PROGRAMS_ROUTES:
        concrete = path.replace("{id}", "program-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": {}}
            response = world.sessions["author"][0].post(concrete, body, HTTP_IDEMPOTENCY_KEY="k",
                                                        HTTP_IF_MATCH="m")  # fmt: skip
        assert response.status_code == 503, (op, response.content)


def test_the_commands_are_installed_only_with_the_owner(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    assert world.mount.installed("sem_c05_6") and world.mount.installed("sem_c05_1")
    assert world.mount.purpose_of("sem_c05_6") == SEMANTIC_PROGRAMS_PURPOSE
    world.mount.semantic_programs = None
    assert not world.mount.installed("sem_c05_6") and not world.mount.installed("sem_c05_2")


def test_an_empty_list_is_complete(program_routes: ProgramRouteWorld) -> None:
    page = program_routes.json(PROGRAMS)
    assert (page["items"], page["completeness"], page["omission_codes"]) == (
        [], "complete_in_frame", [],
    )  # fmt: skip


def test_a_compile_records_a_program_its_record_and_an_immutable_history(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    mapping, operation = _compiled(world)
    target = operation["target_ref"]
    assert target["schema_uri"] == PROGRAM_SCHEMA_URI["SemanticProgram"]
    item = world.json(f"{PROGRAMS}/{target['id']}")
    state, document = item["state"], item["document"]
    assert (state["lifecycle"], state["availability"], state["omissions"]) == (
        "compiled", "available", []
    )  # fmt: skip
    assert state["etag"].startswith(f'"{target["digest"][:32]}')
    assert document["execution_mode"] == EXECUTION_MODE
    assert document["mapping_proposal_ref"]["id"] == mapping.record_id
    assert [p["artifact"]["id"] for p in world.json(PROGRAMS)["items"]] == [target["id"]]
    history = world.json(f"{PROGRAMS}/{target['id']}/history")
    assert [(h["action"], h["operation_id"], h["actor_display"]) for h in history["items"]] == [
        ("compile", "sem_c05_6", "you")
    ]
    record = history["items"][0]["evidence_refs"][0]
    assert record["kind"] == "CompileRecord"
    compiled = world.world.programs.compiled(REALM, target["id"], tenant_id=world.tenant)
    assert compiled is not None and compiled.compile_record.document()["checks"] == list(CHECKS)
    # a second compile adds a program, never changes the first program's history
    _compiled(world)
    assert world.json(f"{PROGRAMS}/{target['id']}/history") == history
    # the proposal is unchanged: a compile never activates or reviews
    state_after = world.world.mappings.proposal(REALM, mapping.record_id, tenant_id=world.tenant)
    assert state_after is not None and state_after.lifecycle == "proposed"


def test_a_stale_program_is_partial_and_omitted_from_the_list(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    _, first = _compiled(world)
    _, second = _compiled(world)
    population = world.world.base.mapping_body()["scope"]["population_ref"]
    world.world.base.artifacts.unpin(world.tenant, population)
    item = world.json(f"{PROGRAMS}/{first['target_ref']['id']}")
    assert item["state"]["availability"] == "partial"
    assert item["state"]["omissions"][0].startswith("stale:")
    page = world.json(PROGRAMS)
    assert (page["items"], page["completeness"], page["omission_codes"]) == (
        [], "partial", ["program_not_current"]
    )  # fmt: skip
    history = world.json(f"{PROGRAMS}/{second['target_ref']['id']}/history")
    assert history["completeness"] == "partial"
    world.world.base.artifacts.pin(world.tenant, population)
    assert len(world.json(PROGRAMS)["items"]) == 2


def test_unknown_authority_is_never_available(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    _, operation = _compiled(world)
    world.world.base.artifacts.unknown = True
    # the item and its history serve no document under unknown authority (ADR-204 §1; was a
    # ``partial`` item with ``current_authority_unknown``)
    for path in ("", "/history"):
        response = world.get(f"{PROGRAMS}/{operation['target_ref']['id']}{path}")
        assert (response.status_code, _body(response)["code"]) == (503, "current_authority_unknown")
    page = world.json(PROGRAMS)
    assert (page["items"], page["omission_codes"]) == ([], ["current_authority_unknown"])
    world.world.base.artifacts.unknown = False
    world.provider.unknown = True
    assert world.get(PROGRAMS).status_code == 503


def test_a_denied_permission_is_403_and_another_tenant_sees_nothing(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    _, operation = _compiled(world)
    identifier = operation["target_ref"]["id"]
    assert world.get(f"{PROGRAMS}/{identifier}", who="other").status_code == 404
    assert world.json(PROGRAMS, who="other")["items"] == []
    world.provider.removed = frozenset({"engine.meaning.read"})
    assert world.get(f"{PROGRAMS}/{identifier}").status_code == 403
    world.provider.removed = frozenset({"engine.meaning.compile"})
    mapping, request = world.ready()
    response, _, _, _ = world.command(request, mapping.record_id, if_match='"x"')
    assert response.status_code == 403, response.content


def test_if_match_is_required_and_a_stale_head_is_412(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    mapping, request = world.ready()
    session, _ = world.sessions["author"]
    path = COMPILE.replace("{id}", mapping.record_id)
    sent = {"context": context_body(world.tenant), "input": request}
    missing = session.post(path, sent, HTTP_IDEMPOTENCY_KEY="k-missing")
    assert missing.status_code == 428, missing.content
    stale = session.post(path, sent, HTTP_IDEMPOTENCY_KEY="k-stale", HTTP_IF_MATCH='"stale"')
    assert stale.status_code == 412, stale.content


def test_a_revised_proposal_is_412_its_wrong_kind_422_and_its_path_must_match(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    mapping, request = world.ready()
    wrong = copy.deepcopy(request)
    wrong["proposal_ref"]["kind"] = "JoinabilityProposal"
    response, _, _, _ = world.command(wrong, mapping.record_id)
    problem = _body(response)
    assert (response.status_code, problem["field_errors"]) == (
        422, [{"pointer": "/input/proposal_ref", "code": "proposal_wrong_kind"}]
    )  # fmt: skip
    other_mapping, _ = world.ready()
    response, _, _, _ = world.command(request, other_mapping.record_id)
    assert (response.status_code, _body(response)["field_errors"][0]["code"]) == (
        422, "proposal_path_mismatch"
    )  # fmt: skip
    world.world.mappings.revise(
        REALM, mapping.record_id, world.world.base.mapping_body(), tenant_id=world.tenant,
        actor="principal-author", command_id="revise-1", now=world.mount.now(),
    )  # fmt: skip
    response, _, _, _ = world.command(request, mapping.record_id)
    assert (response.status_code, _body(response)["field_errors"]) == (
        412, [{"pointer": "/input/proposal_ref", "code": "proposal_superseded"}]
    )  # fmt: skip


def test_digest_schema_and_closure_negatives(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    mapping, request = world.ready()
    digest = copy.deepcopy(request)
    digest["dependency_manifest_ref"]["digest"] = "0" * 64
    response, _, _, _ = world.command(digest, mapping.record_id)
    assert (response.status_code, _body(response)["field_errors"][0]["code"]) == (
        412, "manifest_not_exact"
    )  # fmt: skip
    shape = copy.deepcopy(request)
    del shape["compiler_ref"]
    response, _, _, _ = world.command(shape, mapping.record_id)
    allowed = ((400, "invalid_request"), (422, "invalid_semantics"))
    assert (response.status_code, _body(response)["code"]) in allowed
    draft = world.world.draft(mapping)
    draft["entries"] = [e for e in draft["entries"] if e["ref"]["kind"] != "EmissionRule"]
    for entry in draft["entries"]:
        entry["requires"] = [r for r in entry["requires"] if r.get("kind") != "EmissionRule"]
    pinned = world.world.pin(draft)
    response, _, _, _ = world.command(world.world.request(mapping, pinned.ref), mapping.record_id)
    problem = _body(response)
    assert (response.status_code, problem["field_errors"]) == (
        422, [{"pointer": "/input/proposal_ref", "code": "dependency_missing"}]
    )  # fmt: skip
    assert world.json(PROGRAMS)["items"] == []


def test_a_proposal_whose_use_is_not_current_is_403_at_its_precondition(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    mapping, _ = world.ready()
    world.world.base.references.unknown = True
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, mapping.record_id))
    assert pre.status_code == 503, pre.content
    world.world.base.references.unknown = False
    population = world.world.base.mapping_body()["scope"]["population_ref"]
    world.world.base.references.drop(population, tenant=world.tenant)
    pre = session.precondition(command_target(signed.tenant_id, mapping.record_id))
    assert pre.status_code == 403, pre.content


def test_a_not_compilable_proposal_is_409(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    draft = world.world.base.create_mapping()
    manifest = world.world.pin(world.world.draft(draft))
    response, _, _, _ = world.command(world.world.request(draft, manifest.ref), draft.record_id)
    assert (response.status_code, _body(response)["code"]) == (409, "conflict")


def test_a_lost_answer_is_outcome_unknown_and_never_repeated(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    mapping, request = world.ready()
    world.world.programs.lose_next = True  # type: ignore[attr-defined]
    response, if_match, key, sent = world.command(request, mapping.record_id)
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprinted = command_fingerprint(
        principal_id=signed.principal_id, tenant_id=signed.tenant_id, realm=REALM,
        method="POST", operation_id="sem_c05_6",
        path_parameters=(PathParameter("id", mapping.record_id),), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    lookup = session.lookup(
        {"target": command_target(signed.tenant_id, mapping.record_id), "idempotency_key": key,
         "request_fingerprint": fingerprinted}
    )  # fmt: skip
    assert lookup.status_code == 200, lookup.content
    assert _body(lookup)["state"] == "unknown"
    path = COMPILE.replace("{id}", mapping.record_id)
    again = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.world.programs.programs(REALM, tenant_id=world.tenant)) == 1


def test_an_unchanged_key_returns_the_same_operation_and_a_changed_body_409(
    program_routes: ProgramRouteWorld,
) -> None:
    world = program_routes
    mapping, request = world.ready()
    response, if_match, key, sent = world.command(request, mapping.record_id)
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    path = COMPILE.replace("{id}", mapping.record_id)
    again = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert _body(again)["operation_id"] == _body(response)["operation_id"]
    changed = copy.deepcopy(sent)
    changed["input"]["compiler_ref"]["digest"] = "1" * 64
    conflict = session.post(path, changed, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert conflict.status_code == 409, conflict.content
    assert len(world.json(PROGRAMS)["items"]) == 1


def test_a_tenantless_grant_is_refused(program_routes: ProgramRouteWorld) -> None:
    world = program_routes
    grant = world.provider.current(world.sessions["author"][1], REALM, SEMANTIC_PROGRAMS_PURPOSE,
                                   world.mount.now())  # fmt: skip
    tenantless = replace(grant, tenant_id=None)
    with pytest.raises(CommandRefusal) as refused:
        world.owner.read("sem_c05_1", tenantless, "", {}, world.mount.now())
    assert (refused.value.status, refused.value.guard) == (403, "platform_scope_required")
    assert world.owner.target_head("sem_c05_6", (), tenantless) is None


def test_a_withheld_use_is_403_at_compile_and_at_every_program_read(
    program_routes: ProgramRouteWorld,
) -> None:
    """Review MAJOR-1 (ADR-204 §1): a use the proposal's owner withholds never answers 412 and
    no program read serves the proposal content the owner withholds."""
    world = program_routes
    _, operation = _compiled(world)
    identifier = operation["target_ref"]["id"]
    mapping, request = world.ready()
    session, signed = world.sessions["author"]
    target = command_target(signed.tenant_id, mapping.record_id)
    admitted = json.loads(session.precondition(target).content)["admission_etag"]
    population = world.world.base.mapping_body()["scope"]["population_ref"]
    world.world.base.references.drop(population, tenant=world.tenant)
    assert session.precondition(target).status_code == 403
    response, _, _, _ = world.command(request, mapping.record_id, if_match=admitted)
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), response.content
    for path in ("", "/history"):
        response = world.get(f"{PROGRAMS}/{identifier}{path}")
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path
        assert b"mapping_edges" not in response.content
    page = world.json(PROGRAMS)
    assert (page["items"], page["omission_codes"]) == ([], ["use_not_current"])
    library = world.world.programs
    with pytest.raises(Exception) as refused:
        world.world.compile(request)
    assert getattr(refused.value, "kind", None) == "forbidden"
    assert library.state(REALM, library.programs(REALM, tenant_id=world.tenant)[0],
                         world.mount.now()).withheld is not None  # fmt: skip


def test_the_list_pages_before_it_judges(
    program_routes: ProgramRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Audit F4 / review MINOR-4: only the programs a page serves are judged again."""
    world = program_routes
    for _ in range(3):
        _compiled(world)
    library = world.world.programs
    judged: list[str] = []
    real = library.state

    def counting(realm: str, compiled: Any, now: Any) -> Any:
        judged.append(compiled.program.record_id)
        return real(realm, compiled, now)

    monkeypatch.setattr(library, "state", counting)
    first = world.json(f"{PROGRAMS}?limit=1")
    assert len(first["items"]) == 1 and len(judged) == 1
    world.json(f"{PROGRAMS}?limit=1&cursor={first['next_cursor']}")
    assert len(judged) == 2 and judged[0] != judged[1]


def test_a_malformed_request_is_422_at_its_own_location(program_routes: ProgramRouteWorld) -> None:
    """Audit F6: the CompileRequest is validated first (a malformed digest is never 404/412) and a
    request-wide refusal names ``/input``."""
    world = program_routes
    mapping, request = world.ready()
    digest = copy.deepcopy(request)
    digest["dependency_manifest_ref"]["digest"] = "not-hex"
    response, _, _, _ = world.command(digest, mapping.record_id)
    assert (response.status_code, _body(response)["field_errors"]) == (
        422, [{"pointer": "/input/dependency_manifest_ref/digest", "code": "compile_request_shape"}]
    )  # fmt: skip
    extra = copy.deepcopy(request) | {"extra": {}}
    response, _, _, _ = world.command(extra, mapping.record_id)
    assert response.status_code == 422, response.content
    assert _body(response)["field_errors"][0]["pointer"] in ("/input/extra", "/input")


@pytest.mark.parametrize("change", ["revise", "reject"])
def test_a_withheld_record_is_403_after_its_proposal_is_superseded_or_rejected(
    program_routes: ProgramRouteWorld, change: str
) -> None:
    """Re-review finding 1 (ADR-206 §1, probe ``test_p01``): compile, then supersede (revise) or
    reject the proposal and withhold its record at SEM01C; no program read answers 200 with the
    proposal's ``mapping_edges``."""
    world = program_routes
    mapping, operation = _compiled(world)
    identifier = operation["target_ref"]["id"]
    base = world.world.base
    if change == "revise":
        world.world.mappings.revise(
            REALM, mapping.record_id, base.mapping_body(), tenant_id=world.tenant,
            actor="principal-author", command_id="revise-p1", now=world.mount.now(),
        )  # fmt: skip
    else:
        base.review(mapping, "reject")
    item = world.json(f"{PROGRAMS}/{identifier}")  # stale, not withheld: still partial
    assert item["state"]["availability"] == "partial"
    base.references.drop(base.mapping_body()["scope"]["population_ref"], tenant=world.tenant)
    assert world.get(f"/v1/engine/semantic/proposals/{mapping.record_id}").status_code == 403
    for path in ("", "/history"):
        response = world.get(f"{PROGRAMS}/{identifier}{path}")
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path
        assert b"mapping_edges" not in response.content
    page = world.json(PROGRAMS)
    assert (page["items"], page["omission_codes"]) == ([], ["use_not_current"])


def test_an_unread_budget_profile_is_a_server_side_503(
    program_routes: ProgramRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Re-review nit (c) (ADR-206 §7): a compiler target whose budget profile its owner does not
    read is the server's misconfiguration, never a client 422 at ``/input/compiler_ref``."""
    from engine.semantic_programs import compiler as compiler_module

    world = program_routes
    mapping, request = world.ready()
    world.world.base.artifacts.pin(world.tenant, world.world.budget_ref)
    kinds = compiler_module.CONFIGURATION_KINDS - {"BudgetProfile"}
    monkeypatch.setattr(compiler_module, "CONFIGURATION_KINDS", kinds)
    response, _, _, _ = world.command(request, mapping.record_id)
    body = _body(response)
    assert (response.status_code, body["code"], body.get("field_errors", [])) == (
        503, "dependency_unavailable", []
    ), response.content  # fmt: skip


def test_a_misconfigured_target_after_compile_is_a_503_on_every_read(
    program_routes: ProgramRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Re-review 2 finding 3 and nit (b) (ADR-207 §3): a compiled program whose target is now
    misconfigured is never served as stale (200 ``partial``): the item and its history answer
    the compile's 503 ``dependency_unavailable`` and the list omits it with that code."""
    from engine.semantic_programs import compiler as compiler_module

    world = program_routes
    _, operation = _compiled(world)
    identifier = operation["target_ref"]["id"]
    assert world.json(f"{PROGRAMS}/{identifier}")["state"]["availability"] == "available"
    world.world.base.artifacts.pin(world.tenant, world.world.budget_ref)
    kinds = compiler_module.CONFIGURATION_KINDS - {"BudgetProfile"}
    monkeypatch.setattr(compiler_module, "CONFIGURATION_KINDS", kinds)
    for path in ("", "/history"):
        response = world.get(f"{PROGRAMS}/{identifier}{path}")
        assert (response.status_code, _body(response)["code"]) == (
            503, "dependency_unavailable"
        ), path  # fmt: skip
        assert b"mapping_edges" not in response.content
    page = world.json(PROGRAMS)
    assert (page["items"], page["omission_codes"]) == ([], ["dependency_unavailable"])
