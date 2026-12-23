"""The C201-UI03 routes are the native-contract bindings, fail closed, and run every operation
through the one shared command protocol with the registry's own guards (AC-UI, handler leg).

Shipped runtime: every route is a typed 503. Connected (fixture provider, in-process registry):
empty first use; connector profile, stream contract and native schema create, inspect, revise,
history and stream retirement; capability probe plans through the authoring read; each claimed
capability's qualification shown on the stream (partial until qualified); stale (412), conflict
(409), invalid (400/422), absent and wrong-kind (404), another tenant's record (404), denied (403),
unknown authority (503), the generic authoring create (403) and a lost answer (outcome unknown,
looked up, never replayed as new); each through the same handler an API client uses. ADR-150.
"""

from __future__ import annotations

import json
from typing import Any

from engine.native_contracts import CapabilityObservation
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import command_fingerprint, read_body
from engine.workbench.native_contracts import COMMANDS, READS
from engine.workbench.native_contracts.owner import RETIREMENT_BASIS_KINDS
from engine.workbench.native_contracts.projection import WITHHELD_OPERATION
from engine.workbench.routes import BINDINGS, NATIVE_CONTRACT_ROUTES
from tests.engine.native_contracts.support import e201_defs
from tests.engine.workbench.admission.support import member_session
from tests.engine.workbench.native_contracts.support import (
    ARTIFACTS,
    CONNECTORS,
    PROBES,
    SCHEMAS,
    STREAMS,
    ContractsRouteWorld,
    command_target,
    context_body,
)
from tests.support.native_contracts import E201, wire_time


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _accepted(world: ContractsRouteWorld, op: str, body: Any, ident: str | None = None) -> Any:
    response, _, _ = world.command(op, body, ident)
    assert response.status_code == 202, response.content
    return _body(response)["target_ref"]


def _c201(target: dict[str, Any]) -> dict[str, Any]:
    subject = "schema" if target["kind"] == "native_schema_revision" else "contract"
    digest = {"algorithm": "sha256", "hex": target["digest"], "subject": subject}
    return {"kind": target["kind"], "id": target["id"], "version": target["version"],
            "digest": digest}  # fmt: skip


def test_the_routes_are_exactly_the_catalog_bindings() -> None:
    for path, method, operation_id in NATIVE_CONTRACT_ROUTES:
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in NATIVE_CONTRACT_ROUTES} == set(READS) | set(COMMANDS)
    assert len(READS) + len(COMMANDS) == 17


def test_the_shipped_runtime_refuses_every_route(contracts_routes: ContractsRouteWorld) -> None:
    world = contracts_routes
    world.mount.command_provider = None
    world.mount.native_contracts = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in NATIVE_CONTRACT_ROUTES:
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            response = session.post(
                concrete, {"context": context_body(context.tenant_id), "input": {}},
                HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m",
            )  # fmt: skip
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_a_provider_without_the_owner_or_with_unknown_authority_refuses(
    contracts_routes: ContractsRouteWorld,
) -> None:
    contracts_routes.mount.native_contracts = None
    response = contracts_routes.get(STREAMS)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")
    contracts_routes.mount.native_contracts = contracts_routes.owner
    contracts_routes.provider.unknown = True
    assert contracts_routes.get(STREAMS).status_code == 503


def test_empty_first_use_lists_nothing_in_frame(contracts_routes: ContractsRouteWorld) -> None:
    for path in (STREAMS, SCHEMAS, CONNECTORS):
        empty = contracts_routes.json(path)
        assert (empty["items"], empty["completeness"], empty["next_cursor"]) == (
            [], "complete_in_frame", None,
        )  # fmt: skip


def test_the_full_lifecycle_through_http(contracts_routes: ContractsRouteWorld) -> None:
    """Connector, stream (unbound, documentation only: partial), schema, binding, qualification
    by an actual observation, history and retirement; every read is the same handler's."""
    world, lib = contracts_routes, contracts_routes.world
    connector = _accepted(world, "c201_ui03_15", lib.connector())
    assert connector["kind"] == "ConnectorDraft" and connector["version"] == "1"
    inspected = world.json(f"{CONNECTORS}/{connector['id']}")
    assert inspected["state"]["lifecycle"] == "draft" and inspected["document"] == lib.connector()
    authored = world.json(f"{ARTIFACTS}/{connector['id']}")
    assert authored["document"]["kind"] == "ConnectorDraft"
    assert world.json(CONNECTORS)["items"] == [lib.connector()]

    stream = _accepted(world, "c201_ui03_4", lib.stream_contract(connector_ref=_c201(connector)))
    read = world.json(f"{STREAMS}/{stream['id']}")
    state = read["state"]
    assert state["availability"] == "partial"
    assert state["omissions"] == ["capability_bulk:capability_documented_only", "schema_unbound"]
    assert {"rel": "connector", "operation_id": "c201_ui03_13",
            "resource_id": connector["id"]} in state["links"]  # fmt: skip
    actions = {a["operation_id"]: (a["state"], a["prerequisite_refs"]) for a in state["actions"]}
    assert actions == {
        "c201_ui03_5": ("available", [stream]),
        "c201_ui03_6": ("available", [stream]),
    }

    schema = _accepted(world, "c201_ui03_10", lib.native_schema(stream["id"]))
    shown = world.json(f"{SCHEMAS}/{schema['id']}")
    assert shown["document"]["fields"][0]["declared_type"] is None  # unresolved, as stated
    assert shown["state"]["lifecycle"] == "recorded"

    observation = "observation-route"
    lib.observations.found[observation] = CapabilityObservation(
        observation, lib.tenant, "bulk", lib.system.body()["ref"], "v2", stream["id"],
        "2030-portal-v2", _c201(connector), "qualified", lib.now, lib.now.replace(year=2100),
    )  # fmt: skip
    claim = lib.capability("bulk", "qualified", observations=[observation],
                           expires_at=wire_time(lib.now.replace(year=2099)))  # fmt: skip
    revised = read["document"] | {"schema_ref": _c201(schema), "key_selectors": ["PERMIT_NUM"],
                                  "capabilities": [claim]}  # fmt: skip
    head = _accepted(world, "c201_ui03_5", revised, stream["id"])
    qualified = world.json(f"{STREAMS}/{stream['id']}")["state"]
    assert (qualified["availability"], qualified["omissions"]) == ("available", [])
    assert {"rel": "qualified:bulk", "operation_id": "c201_ui03_2",
            "resource_id": stream["id"]} in qualified["links"]  # fmt: skip

    history = world.json(f"{STREAMS}/{stream['id']}/history")["items"]
    assert [(h["action"], h["actor_display"]) for h in history] == [
        ("create", "you"), ("revise", "you"),
    ]  # fmt: skip
    assert history[1]["operation_id"].startswith("op_")  # the caller's own retained receipt
    versions = world.json(f"{STREAMS}?filter_ref={stream['id']}")["items"]
    assert [v["ref"]["version"] for v in versions] == ["1", "2"]

    basis = [{"schema_uri": f"{E201}#/$defs/DispositionRequest", "kind": "DispositionRequest",
              "id": "d-1"}]  # fmt: skip
    retire = {"target_ref": head, "checkpoint_ref": None, "basis_refs": basis}
    _accepted(world, "c201_ui03_6", retire, stream["id"])
    retired = world.json(f"{STREAMS}/{stream['id']}")["state"]
    assert retired["lifecycle"] == "retired"
    assert {a["state"] for a in retired["actions"]} == {"blocked"}


def test_a_probe_plan_is_authored_and_read_as_planned(
    contracts_routes: ContractsRouteWorld,
) -> None:
    world, lib = contracts_routes, contracts_routes.world
    connector = _accepted(world, "c201_ui03_15", lib.connector())
    probe = _accepted(world, "c201_ui03_17", lib.probe(connector))
    read = world.json(f"{ARTIFACTS}/{probe['id']}")
    assert read["document"]["kind"] == "CapabilityProbeDraft"
    assert read["state"]["omissions"] == ["probe_not_executed"]
    assert read["document"]["body"] == lib.probe(connector)
    nothing = world.command(
        "c201_ui03_17", lib.probe(connector, probe_class="admitted_bounded_sample")
    )
    assert (nothing[0].status_code, _body(nothing[0])["code"]) == (422, "invalid_semantics")


def test_a_stale_admission_or_head_is_refused(contracts_routes: ContractsRouteWorld) -> None:
    world, lib = contracts_routes, contracts_routes.world
    stream = _accepted(world, "c201_ui03_4", lib.stream_contract())
    document = world.json(f"{STREAMS}/{stream['id']}")["document"]
    _, stale_if_match, _ = world.command("c201_ui03_5", document, stream["id"])
    # The head moved: the admission ETag bound to the old head is stale (412).
    response, _, _ = world.command("c201_ui03_5", document, stream["id"], if_match=stale_if_match)
    assert response.status_code == 412, response.content
    # A fresh admission over a body naming the old head conflicts in the owner (409).
    conflict, _, _ = world.command("c201_ui03_5", document, stream["id"])
    assert (conflict.status_code, _body(conflict)["code"]) == (409, "conflict")


def test_invalid_bodies_are_refused_with_pointers(contracts_routes: ContractsRouteWorld) -> None:
    world, lib = contracts_routes, contracts_routes.world
    shape, _, _ = world.command("c201_ui03_4", lib.stream_contract(capabilities="bulk"))
    assert shape.status_code == 400
    assert {"pointer": "/input/capabilities", "code": "array_expected"} in _body(shape)[
        "field_errors"
    ]
    meaning, _, _ = world.command(
        "c201_ui03_4", lib.stream_contract(capabilities=[lib.capability("bulk", "qualified")])
    )
    assert meaning.status_code == 422
    assert {e["code"] for e in _body(meaning)["field_errors"]} >= {
        "capability_expiry_missing", "capability_observation_missing",
    }  # fmt: skip
    claim = lib.capability("bulk", "qualified")
    connector, _, _ = world.command("c201_ui03_15", lib.connector(claimed_capabilities=[claim]))
    assert {"pointer": "/input/claimed_capabilities/0/status",
            "code": "claim_beyond_documentation"} in _body(connector)["field_errors"]  # fmt: skip


def test_absent_wrong_kind_and_another_tenants_records_are_absent(
    contracts_routes: ContractsRouteWorld,
) -> None:
    world, lib = contracts_routes, contracts_routes.world
    stream = _accepted(world, "c201_ui03_4", lib.stream_contract())
    assert world.get(f"{STREAMS}/no-such-stream").status_code == 404
    assert world.get(f"{SCHEMAS}/{stream['id']}").status_code == 404
    assert world.get(f"{CONNECTORS}/{stream['id']}").status_code == 404
    assert world.get(f"{STREAMS}/{stream['id']}", who="other").status_code == 404
    assert world.json(STREAMS, who="other")["items"] == []
    assert world.get(f"{ARTIFACTS}/{stream['id']}").status_code == 404


def test_a_removed_permission_is_denied(contracts_routes: ContractsRouteWorld) -> None:
    world, lib = contracts_routes, contracts_routes.world
    world.provider.removed = frozenset({"engine.catalog.configure"})
    session, context = world.sessions["author"]
    pre = session.precondition(command_target(context.tenant_id, "c201_ui03_15", None))
    assert pre.status_code == 403, pre.content
    response, _, _ = world.command("c201_ui03_15", lib.connector(), if_match="m")
    assert response.status_code == 403, response.content
    assert world.json(CONNECTORS)["items"] == []
    world.provider.removed = frozenset({"engine.catalog.read.read"})
    assert world.get(SCHEMAS).status_code == 403


def test_the_generic_authoring_create_never_authors_a_draft(
    contracts_routes: ContractsRouteWorld,
) -> None:
    world, lib = contracts_routes, contracts_routes.world
    session, context = world.sessions["author"]
    target = command_target(context.tenant_id, "e201_authoring_create", None)
    pre = session.precondition(target)
    if_match = _body(pre)["admission_etag"] if pre.status_code == 200 else "m"
    body = {"context": context_body(context.tenant_id),
            "input": {"kind": "ConnectorDraft", "body": lib.connector()}}  # fmt: skip
    response = session.post(PROBES.replace("capability-probes", "authoring-artifacts"), body,
                            HTTP_IDEMPOTENCY_KEY="g", HTTP_IF_MATCH=if_match)  # fmt: skip
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), response.content
    assert world.json(CONNECTORS)["items"] == []


def test_a_lost_answer_is_outcome_unknown_and_never_replayed_as_new(
    contracts_routes: ContractsRouteWorld,
) -> None:
    world, lib = contracts_routes, contracts_routes.world
    world.contracts.lose_next()  # type: ignore[attr-defined]
    response, if_match, key = world.command("c201_ui03_15", lib.connector())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id), "input": lib.connector()}
    fingerprint = command_fingerprint(
        principal_id=context.principal_id, tenant_id=context.tenant_id, realm="synthetic",
        method="POST", operation_id="c201_ui03_15", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(body).encode()).exact,
    )  # fmt: skip
    lookup = session.lookup({
        "target": command_target(context.tenant_id, "c201_ui03_15", None),
        "idempotency_key": key,
        "request_fingerprint": fingerprint,
    })  # fmt: skip
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(CONNECTORS, body, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.json(CONNECTORS)["items"]) == 1  # the effect happened once


def test_the_same_key_and_body_replays_the_receipt(contracts_routes: ContractsRouteWorld) -> None:
    world, lib = contracts_routes, contracts_routes.world
    first, if_match, key = world.command("c201_ui03_15", lib.connector())
    again, _, _ = world.command("c201_ui03_15", lib.connector(), key=key, if_match=if_match)
    assert again.status_code == 202 and _body(again) == _body(first)
    changed, _, _ = world.command("c201_ui03_15", lib.connector(name="Other"), key=key,
                                  if_match=if_match)  # fmt: skip
    assert changed.status_code == 409, changed.content


def test_a_command_without_its_admission_etag_is_refused(
    contracts_routes: ContractsRouteWorld,
) -> None:
    world, lib = contracts_routes, contracts_routes.world
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id), "input": lib.connector()}
    response = session.post(CONNECTORS, body, HTTP_IDEMPOTENCY_KEY="no-if-match")
    assert response.status_code == 428, response.content
    assert world.json(CONNECTORS)["items"] == []


def test_a_completed_receipt_is_not_replayed_after_a_current_denial(
    contracts_routes: ContractsRouteWorld,
) -> None:
    """Receipt replay rechecks current authority: a revoked permission refuses the replay."""
    world, lib = contracts_routes, contracts_routes.world
    first, if_match, key = world.command("c201_ui03_15", lib.connector())
    assert first.status_code == 202
    world.provider.removed = frozenset({"engine.catalog.configure"})
    again, _, _ = world.command("c201_ui03_15", lib.connector(), key=key, if_match=if_match)
    assert again.status_code == 403, again.content


def test_a_retirement_names_the_paths_own_stream(contracts_routes: ContractsRouteWorld) -> None:
    """The control's exact target must be the path's stream: another stream's head is refused
    and neither stream is retired."""
    world, lib = contracts_routes, contracts_routes.world
    first = _accepted(world, "c201_ui03_4", lib.stream_contract())
    second = _accepted(world, "c201_ui03_4", lib.stream_contract())
    basis = [{"schema_uri": f"{E201}#/$defs/DispositionRequest", "kind": "DispositionRequest",
              "id": "d-1"}]  # fmt: skip
    control = {"target_ref": second, "checkpoint_ref": None, "basis_refs": basis}
    response, _, _ = world.command("c201_ui03_6", control, first["id"])
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    for stream in (first, second):
        assert world.json(f"{STREAMS}/{stream['id']}")["state"]["lifecycle"] == "active"
    unexact = {"target_ref": {k: v for k, v in first.items() if k not in ("version", "digest")},
               "checkpoint_ref": None, "basis_refs": basis}  # fmt: skip
    refused, _, _ = world.command("c201_ui03_6", unexact, first["id"])
    assert refused.status_code == 422, refused.content


def test_the_retirement_basis_kinds_are_e201_definitions() -> None:
    """Every kind a retirement may cite is an E201 ``$defs`` entry (audit U1)."""
    assert set(RETIREMENT_BASIS_KINDS) <= set(e201_defs())
    assert "Disposition" not in e201_defs()  # the panel's former constant named no definition


def test_an_undefined_basis_or_a_checkpoint_refuses_a_retirement(
    contracts_routes: ContractsRouteWorld,
) -> None:
    """Audit U1 and review o3: a basis of a kind E201 does not define (or under another URI) is
    422 ``retirement_basis_kind``; a checkpoint is 422 ``checkpoint_unsupported``; the stream
    stays active."""
    world, lib = contracts_routes, contracts_routes.world
    stream = _accepted(world, "c201_ui03_4", lib.stream_contract())
    good = {"schema_uri": f"{E201}#/$defs/DispositionRequest", "kind": "DispositionRequest",
            "id": "d-1"}  # fmt: skip
    for basis, pointer in (
        ({"schema_uri": f"{E201}#/$defs/Disposition", "kind": "Disposition",
          "id": "operator-retirement"}, "/input/basis_refs/0/kind"),
        (good | {"schema_uri": "urn:x"}, "/input/basis_refs/0/kind"),
    ):  # fmt: skip
        control = {"target_ref": stream, "checkpoint_ref": None, "basis_refs": [basis]}
        response, _, _ = world.command("c201_ui03_6", control, stream["id"])
        assert response.status_code == 422, response.content
        assert {"pointer": pointer, "code": "retirement_basis_kind"} in _body(response)[
            "field_errors"
        ]
    checkpoint = {"target_ref": stream, "checkpoint_ref": stream, "basis_refs": [good]}
    response, _, _ = world.command("c201_ui03_6", checkpoint, stream["id"])
    assert response.status_code == 422, response.content
    assert {"pointer": "/input/checkpoint_ref", "code": "checkpoint_unsupported"} in _body(
        response
    )["field_errors"]
    assert world.json(f"{STREAMS}/{stream['id']}")["state"]["lifecycle"] == "active"
    retire = {"target_ref": stream, "checkpoint_ref": None, "basis_refs": [good]}
    _accepted(world, "c201_ui03_6", retire, stream["id"])
    assert world.json(f"{STREAMS}/{stream['id']}")["state"]["lifecycle"] == "retired"


def test_probe_bounds_and_failure_preservation_are_enforced(
    contracts_routes: ContractsRouteWorld,
) -> None:
    """Review o2 and o6: ``preserve_failures`` is the const true and each ``max_*`` is at least
    one; otherwise 400 with the pointer, and nothing is recorded."""
    world, lib = contracts_routes, contracts_routes.world
    connector = _accepted(world, "c201_ui03_15", lib.connector())
    manifest = lib.probe(connector)["test_manifest"] | {"preserve_failures": False}
    cases: list[tuple[dict[str, Any], str, str]] = [
        ({"test_manifest": manifest}, "/input/test_manifest/preserve_failures", "const"),
        *(({name: 0}, f"/input/{name}", "minimum")
          for name in ("max_requests", "max_bytes", "max_elapsed_ms")),
    ]  # fmt: skip
    for change, pointer, code in cases:
        response, _, _ = world.command("c201_ui03_17", lib.probe(connector, **change))
        assert response.status_code == 400, response.content
        assert {"pointer": pointer, "code": code} in _body(response)["field_errors"]
    assert world.contracts.records("synthetic", "CapabilityProbeDraft", tenant_id=lib.tenant) == ()


def test_an_unversioned_origin_policy_and_nul_text_are_refused(
    contracts_routes: ContractsRouteWorld,
) -> None:
    """Audit L4 and D1 through the route: 422 for an unversioned origin policy, 400 for NUL."""
    world, lib = contracts_routes, contracts_routes.world
    unversioned = {k: v for k, v in lib.connector()["origin_policy_ref"].items()
                   if k not in ("version", "digest")}  # fmt: skip
    response, _, _ = world.command("c201_ui03_15", lib.connector(origin_policy_ref=unversioned))
    assert response.status_code == 422, response.content
    assert {"pointer": "/input/origin_policy_ref", "code": "origin_policy_not_exact"} in _body(
        response
    )["field_errors"]
    nul, _, _ = world.command("c201_ui03_15", lib.connector(name="bad\x00name"))
    assert nul.status_code == 400, nul.content
    assert {"pointer": "/input/name", "code": "nul_character"} in _body(nul)["field_errors"]
    assert world.json(CONNECTORS)["items"] == []


def test_history_shows_only_the_readers_own_receipts(contracts_routes: ContractsRouteWorld) -> None:
    """Review o4: another principal of the same tenant reads the history without the author's
    operation ids (a disclosure guard)."""
    world, lib = contracts_routes, contracts_routes.world
    stream = _accepted(world, "c201_ui03_4", lib.stream_contract())
    path = f"{STREAMS}/{stream['id']}/history"
    assert world.json(path)["items"][0]["operation_id"].startswith("op_")
    _, context = world.sessions["author"]
    world.sessions["member"] = member_session(world.mount, "member@example.invalid",
                                              context.tenant_id)  # fmt: skip
    shown = world.json(path, who="member")["items"]
    assert [h["action"] for h in shown] == ["create"]
    assert shown[0]["operation_id"] == WITHHELD_OPERATION
