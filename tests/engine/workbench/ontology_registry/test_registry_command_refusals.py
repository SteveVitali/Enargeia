"""ONT-REG commands refuse malformed input, dependent evaluators and other purposes cleanly.

Over the mounted Django stack and the shared command protocol (fixture provider, in-process
registry): a malformed ``OntologyVersion`` is a 400 before submission, so its idempotency key is
never left unknown; a principal who evaluated a version is never offered, nor granted, its
activation; a grant under another purpose never reaches an ONT-REG handler (the owner declares the
``ontology registry`` purpose, refused 403 ``purpose_differs`` before any grant or permission);
and current-control loss or an unconnected runtime is a typed 503. ADR-124 §§2-3; ADR-123.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.workbench.inventory import INVENTORY_PURPOSE
from engine.workbench.ontology_registry import MEANING_PURPOSE
from tests.engine.workbench.ontology_registry.support import (
    ROUTES,
    OntologyWorld,
    command_target,
    context_body,
)
from tests.engine.workbench.support import ControlWitness
from tests.support.ontology import ONTOLOGY_OPERATIONS, permits

MODULES = "/v1/engine/ontology/modules"


def _body(response):
    return json.loads(response.content)


def _send(world, who, operation_id, body, identifier, purpose, key):
    """One command whose precondition and guard name ``purpose``."""
    session, context = world.sessions[who]
    target = command_target(context.tenant_id, operation_id, identifier) | {"purpose": purpose}
    pre = session.precondition(target)
    sent = {"context": context_body(context.tenant_id), "input": body}
    sent["context"]["guard"]["scope"]["purpose"] = purpose
    if_match = _body(pre)["admission_etag"] if pre.status_code == 200 else "stale"
    response = session.post(
        ROUTES[operation_id].replace("{id}", identifier or ""),
        sent,
        HTTP_IDEMPOTENCY_KEY=key,
        HTTP_IF_MATCH=if_match,
    )
    return pre, response


@pytest.mark.parametrize("bad", [["H3"], {"H": 1}])
def test_R01_a_malformed_horizon_is_a_400_and_never_poisons_the_key(ontology_world, bad):
    """Audit R01 / review p1: a list or object horizon id raised inside the handler, answered 503
    ``outcome_unknown`` and left the key unknown forever. It is a 400 shape refusal with its
    pointer, nothing is registered, and the same key then admits the corrected command."""
    world = ontology_world
    document = permits()
    document["horizon_ids"] = [bad]
    response, _, _ = world.command("ont_reg_4", document, key="poison")
    assert (response.status_code, _body(response)["code"]) == (400, "invalid_request")
    assert {"pointer": "/input/horizon_ids/0", "code": "enum"} in [
        {"pointer": e["pointer"], "code": e["code"]} for e in _body(response)["field_errors"]
    ]
    assert world.registry.module("synthetic", "permits") is None
    fixed, _, _ = world.command("ont_reg_4", permits(), key="poison")
    assert fixed.status_code == 202, fixed.content
    # for contrast: a hashable bad horizon is the same clean 400
    document["horizon_ids"] = [7]
    assert world.command("ont_reg_4", document)[0].status_code == 400


def test_R02_an_evaluator_is_never_offered_or_granted_the_activation(ontology_world):
    """Audit R02: the reviewer approved, the operator approved too, and the view then offered the
    reviewer ``ont_reg_7`` as available and the activation succeeded. Every evaluator of the
    version is blocked in the view and refused by the handler."""
    world = ontology_world
    assert world.command("ont_reg_4", permits())[0].status_code == 202
    for who in ("reviewer", "operator"):  # reviewer approves, then operator approves too
        done = world.command(
            "ont_reg_6", world.review_input("permits", "ont_reg_6", who), "permits", who=who
        )[0]
        assert done.status_code == 202, done.content
    for who in ("reviewer", "operator"):
        view = world.state("permits", who)
        action = next(a for a in view["actions"] if a["operation_id"] == "ont_reg_7")
        assert (action["state"], action["reason_code"]) == (
            "blocked",
            "independent_approval_required",
        ), who
        refused = world.command(
            "ont_reg_7", world.review_input("permits", "ont_reg_7", who), "permits", who=who
        )[0]
        assert (refused.status_code, _body(refused)["code"]) == (403, "forbidden"), who
    assert world.state("permits")["lifecycle"] == "reviewed"


def _widened(world, removed_meaning_permission=None):
    """The provider grants the ONT-REG operations under the inventory purpose too (a real
    provider may hold overlapping grants), and optionally removes one permission from the
    operator's registry-purpose grant only."""
    operator = world.principal("operator")
    base = world.provider.current

    def current(context, realm, purpose, now):
        scope = base(context, realm, purpose, now)
        if scope is None:
            return None
        if purpose == INVENTORY_PURPOSE:
            scope = replace(scope, operations=scope.operations | ONTOLOGY_OPERATIONS)
        if (
            removed_meaning_permission is not None
            and purpose == MEANING_PURPOSE
            and context.principal_id == operator
        ):
            scope = replace(scope, permissions=scope.permissions - {removed_meaning_permission})
        return scope

    world.provider.current = current  # type: ignore[method-assign]


def test_R03_a_grant_under_another_purpose_never_reaches_an_ontology_handler(ontology_world):
    """Audit R03: the operator's registry-purpose grant denied ``engine.meaning.activate``, yet
    naming the inventory purpose in the precondition and guard activated the module. The owner
    declares its one purpose: another purpose is refused 403 ``purpose_differs`` at the
    precondition, the command and the outcome lookup, before any grant is consulted."""
    world = ontology_world
    _widened(world, "engine.meaning.activate")
    world.command("ont_reg_4", permits())
    world.command(
        "ont_reg_6", world.review_input("permits", "ont_reg_6", "reviewer"), "permits",
        who="reviewer",
    )  # fmt: skip
    view = world.state("permits", "operator")
    action = next(a for a in view["actions"] if a["operation_id"] == "ont_reg_7")
    assert (action["state"], action["reason_code"]) == ("disabled", "permission_denied")
    session, context = world.sessions["operator"]
    denied = session.precondition(command_target(context.tenant_id, "ont_reg_7", "permits"))
    assert denied.status_code == 403
    pre, other = _send(world, "operator", "ont_reg_7",
                       world.review_input("permits", "ont_reg_7", "operator"), "permits",
                       INVENTORY_PURPOSE, "i1")  # fmt: skip
    assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden")
    assert (other.status_code, _body(other)["code"]) == (403, "forbidden")
    assert world.state("permits")["lifecycle"] == "reviewed"
    lookup = session.post(
        "/v1/engine/operations/lookup",
        {
            "target": command_target(context.tenant_id, "ont_reg_7", "permits")
            | {"purpose": INVENTORY_PURPOSE},
            "idempotency_key": "i1",
            "request_fingerprint": "0" * 64,
        },
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (403, "denied")


@pytest.mark.parametrize("operation_id", ["ont_reg_4", "ont_reg_6"])
def test_every_ontology_command_runs_under_the_registry_purpose_only(ontology_world, operation_id):
    """Creation and review too: a fully permitting grant under another purpose is refused before
    any effect, and the registry purpose itself still works."""
    world = ontology_world
    _widened(world)
    if operation_id == "ont_reg_6":
        world.command("ont_reg_4", permits())
        body = world.review_input("permits", "ont_reg_6", "reviewer")
        identifier, who = "permits", "reviewer"
    else:
        body, identifier, who = permits(), None, "author"
    pre, response = _send(world, who, operation_id, body, identifier, INVENTORY_PURPOSE, "p1")
    assert pre.status_code == 403 and response.status_code == 403
    assert _body(response)["code"] == "forbidden"
    registry = world.mount.command_registry
    assert registry.declared_purpose(operation_id) == MEANING_PURPOSE
    allowed = world.command(operation_id, body, identifier, who=who)[0]
    assert allowed.status_code == 202, allowed.content


def test_R04_control_unavailable_refuses_reads_and_commands(ontology_world):
    world = ontology_world
    world.command("ont_reg_4", permits())
    world.mount.identity.control = ControlWitness(False)
    assert world.get(MODULES).status_code == 503
    session, context = world.sessions["author"]
    pre = session.precondition(command_target(context.tenant_id, "ont_reg_5", "permits"))
    assert pre.status_code == 503
    assert world.get("/v1/engine/capabilities").status_code == 503


def test_R07_the_shipped_capability_and_component_reads_are_503(workbench_mount, workbench_client):
    world = OntologyWorld(workbench_mount, workbench_client)
    workbench_mount.command_provider = None
    workbench_mount.ontology = None
    workbench_mount.command_registry = None
    for path in ("/v1/engine/capabilities", "/v1/engine/components",
                 "/v1/engine/components/x", "/v1/engine/components/x/health"):  # fmt: skip
        response = world.get(path)
        assert response.status_code == 503, (path, response.content)


def test_R08_an_approval_cancelled_by_a_later_rejection_cannot_be_cited(ontology_world):
    world = ontology_world
    world.command("ont_reg_4", permits())
    world.command(
        "ont_reg_6", world.review_input("permits", "ont_reg_6", "reviewer"), "permits",
        who="reviewer",
    )  # fmt: skip
    cited = world.review_input("permits", "ont_reg_7", "operator")
    world.command(
        "ont_reg_6", world.review_input("permits", "ont_reg_6", "reviewer", "reject"), "permits",
        who="reviewer",
    )  # fmt: skip
    stale = world.command("ont_reg_7", cited, "permits", who="operator")[0]
    assert stale.status_code in (409, 412)
    assert world.state("permits")["lifecycle"] == "draft"
