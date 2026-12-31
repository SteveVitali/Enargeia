"""Barrier impact (``arch_c16_4``) and what a barrier's document says is owed (ADR-297), over the
memory control state. The answer is of the whole scope: it is never complete and names no record."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta

import pytest

from engine.canonical_commits import conforms
from engine.causal_lineage import DOMAINS, contain_scopes, whole_scope
from engine.provenance import LAYERS
from engine.schemas import D202
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.operations import OperationsOwner
from engine.workbench.operations.projection import barrier_head
from tests.engine.workbench.causal_lineage.support import wire_valid
from tests.engine.workbench.support import T0
from tests.support.operations import (
    MemoryControlState,
    OperationsProvider,
    command_target,
    context_body,
    operations_grant,
)

IMPACT = "arch_c16_4"
PATH = "/v1/engine/barriers/s1"


class World:
    def __init__(self, mount, signed_in, impact=whole_scope) -> None:
        self.mount = mount
        self.session, self.context = signed_in
        self.state = MemoryControlState(("s1", "s2"))
        self.owner = OperationsOwner(self.state, catalog(), impact)
        c = self.context
        self.provider = OperationsProvider(
            operations_grant(c.principal_id, c.tenant_id, c.principal_scope_ref, T0), self.owner
        )
        mount.command_provider, mount.operations = self.provider, self.owner
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0

    def restrict(self) -> None:
        """One control mutation of ``s1``, then a semantic barrier over it."""
        request = self.state.request("s1", "restrict", False, self.context.principal_id)
        self.state.control(self.provider.grant, request, self.provider.root_id)
        self.state.barriers.add("s1")

    def read(self):
        found = json.loads(self.session.get(PATH).content)
        return found["state"], found["document"]

    def question(self, **changes):
        state, document = self.read()
        cut = document["evidence_refs"][:1] or [state["ref"]]
        return {
            "root_refs": [state["ref"]], "direction": "outbound", "edge_kinds": [],
            "max_depth": 3, "max_nodes": 200, "max_edges": 500, "cut_ref": cut[0],
        } | changes  # fmt: skip

    def admission(self, scope="s1"):
        return self.session.precondition(command_target(self.context.tenant_id, IMPACT, scope))

    def ask(self, question, if_match=None, key=None):
        self.keys += 1  # an admission admits one key, so each question has its own instant
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        if if_match is None:
            if_match = json.loads(self.admission().content)["admission_etag"]
        body = {"context": context_body(self.context.tenant_id), "input": question}
        response = self.session.post(
            f"{PATH}/impact", body, HTTP_IF_MATCH=if_match,
            HTTP_IDEMPOTENCY_KEY=key or f"k{self.keys}",
        )  # fmt: skip
        return response.status_code, json.loads(response.content)


@pytest.fixture
def world(workbench_mount, operations_session):
    return World(workbench_mount, operations_session)


def test_the_answer_is_the_whole_scope_and_never_a_complete_one(world) -> None:
    world.restrict()
    question = world.question()
    status, receipt = world.ask(question)
    assert status == 202
    assert wire_valid(receipt, "Operation") == []
    state, document = world.read()
    assert receipt["target_ref"] == state["ref"] and receipt["result_refs"] == [state["ref"]]
    assert (receipt["state"], receipt["job_id"]) == ("partial", None)
    assert receipt["progress"] == {
        "completed": 0, "total": len(DOMAINS), "unit": "consumer domains that answered",
        "basis_ref": document["evidence_refs"][0],
    }  # fmt: skip


def test_a_scope_with_no_recorded_control_is_asked_about_as_it_stands(world) -> None:
    question = world.question()
    assert question["cut_ref"] == question["root_refs"][0]
    assert world.ask(question)[0] == 202


def test_a_scope_without_a_semantic_barrier_is_held_whole_all_the_same(world) -> None:
    """The question is what a containment of it would hold. That nothing is owed yet is what the
    document says, and the answer does not (ADR-298 §12)."""
    world.restrict()
    world.state.barriers.clear()
    state, document = world.read()
    assert document["required_obligations"] == []
    assert "required_obligations_unavailable" in state["omissions"]
    status, receipt = world.ask(world.question())
    assert status == 202 and receipt["result_refs"] == [state["ref"]]
    assert (receipt["state"], receipt["progress"]["completed"]) == ("partial", 0)


def test_a_mirror_that_is_pending_is_another_state_of_the_scope(world) -> None:
    scope = next(s for s in world.state.scopes(world.provider.grant) if s.scope_id == "s1")
    pending = replace(scope, mirror_pending=not scope.mirror_pending)
    assert barrier_head(scope)[1] == barrier_head(pending)[1]
    assert barrier_head(scope)[0] != barrier_head(pending)[0]


def test_a_barriers_document_names_what_is_owed_in_each_layer(world) -> None:
    world.restrict()
    state, document = world.read()
    owed = document["required_obligations"]
    assert [o["layer"] for o in owed] == [layer.layer_id[:3] for layer in LAYERS]
    assert wire_valid(document | {"required_obligations": []}, "BarrierInspection") == []
    assert wire_valid(state, "ResourceState") == []
    last = document["evidence_refs"][0]
    for one in owed:
        assert conforms(one, D202, "RepairObligation")
        assert one["scope_ref"] == {k: last[k] for k in ("kind", "id", "version", "digest")}
        assert (one["state"], one["completed_at"]) == ("unavailable", None)
    assert "required_obligations_unavailable" not in state["omissions"]
    assert "impact_incomplete" in state["omissions"]
    # The page still says it of the other scope, of which nobody can say what is owed.
    page = json.loads(world.session.get("/v1/engine/barriers").content)
    assert "required_obligations_unavailable" in page["omission_codes"]
    alone = json.loads(world.session.get("/v1/engine/barriers?filter_ref=s1").content)
    assert alone["omission_codes"] == []


def test_a_barrier_never_reopens_on_an_incomplete_impact(world) -> None:
    world.restrict()
    world.ask(world.question())
    state, document = world.read()
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert actions == {"arch_c16_5": ("blocked", "impact_incomplete"), IMPACT: ("available", None)}
    assert document["reopen_eligible"] is False


@pytest.mark.parametrize("case", ["no barrier", "no evidence", "retired", "no provider"])
def test_where_nobody_can_say_what_is_owed_the_document_says_that(world, case) -> None:
    if case != "no evidence":
        world.restrict()
    world.state.barriers = set() if case == "no barrier" else {"s1"}
    world.state.retired = ("s1",) if case == "retired" else ()
    if case == "no provider":
        world.owner.impact = None
    state, document = world.read()
    assert document["required_obligations"] == []
    assert "required_obligations_unavailable" in state["omissions"]


@pytest.mark.parametrize(
    ("change", "status", "code"),
    [
        ({"direction": "inbound"}, 422, "invalid_semantics"),
        ({"edge_kinds": ["value"]}, 422, "invalid_semantics"),
        ({"max_depth": 4}, 400, "invalid_request"),
        ({"other": 1}, 400, "invalid_request"),
    ],
)
def test_a_question_about_less_than_the_scope_is_refused(world, change, status, code) -> None:
    world.restrict()
    told, problem = world.ask(world.question(**change))
    assert (told, problem["code"]) == (status, code)


def test_another_root_or_an_older_control_is_refused(world) -> None:
    world.restrict()
    question = world.question()
    root = question["root_refs"][0]
    status, problem = world.ask(question | {"root_refs": [root | {"id": "s2"}]})
    assert (status, problem["code"]) == (422, "invalid_semantics")
    for older in (root, question["cut_ref"] | {"digest": "0" * 63 + "1"}):
        status, problem = world.ask(question | {"cut_ref": older})
        assert (status, problem["code"]) == (409, "conflict")


def test_a_control_that_moved_since_the_admission_is_a_stale_head(world) -> None:
    question = world.question()
    admitted = json.loads(world.admission().content)["admission_etag"]
    world.restrict()
    status, problem = world.ask(question, if_match=admitted)
    assert (status, problem["code"]) == (412, "stale_version")


def test_an_unknown_hidden_or_retired_scope_has_no_impact(world, monkeypatch) -> None:
    assert world.admission("s9").status_code == 404
    visible = world.state.scopes
    question = world.question()
    admitted = json.loads(world.admission().content)["admission_etag"]
    monkeypatch.setattr(
        world.state, "scopes", lambda grant: tuple(s for s in visible(grant) if s.scope_id != "s1")
    )
    assert world.admission().status_code == 404
    assert world.ask(question, if_match=admitted)[0] == 404
    met = []
    for before in range(5):  # hidden from any later look on, the handler's own among them
        looks = iter(range(before))

        def seen(grant, looks=looks):
            return visible(grant) if next(looks, None) is not None else ()

        monkeypatch.setattr(world.state, "scopes", visible)
        fresh = json.loads(world.admission().content)["admission_etag"]
        monkeypatch.setattr(world.state, "scopes", seen)
        met.append(world.ask(question, if_match=fresh)[0])
    assert met[:2] == [404, 404] and set(met) <= {404, 202}
    monkeypatch.setattr(world.state, "scopes", visible)
    world.state.retired = ("s1",)
    status, problem = world.ask(question)
    assert (status, problem["code"]) == (409, "conflict")
    actions = {a["operation_id"]: a["reason_code"] for a in world.read()[0]["actions"]}
    assert actions[IMPACT] == "scope_retired"


def _fails(scope_id):
    raise RuntimeError("the semantic owner is down")


@pytest.mark.parametrize(
    "answer",
    [
        None,
        _fails,
        lambda scope_id: None,
        lambda scope_id: {"scopes": [scope_id]},
        lambda scope_id: whole_scope("s2"),
        lambda scope_id: contain_scopes(whole_scope(scope_id).cause, {}, [scope_id], ()),
    ],
)
def test_an_owner_that_does_not_answer_leaves_a_typed_refusal(world, answer) -> None:
    world.restrict()
    question = world.question()
    world.owner.impact = answer
    status, problem = world.ask(question)
    assert (status, problem["code"]) == (503, "dependency_unavailable")
    if answer is None:
        state, _ = world.read()
        assert "impact_unavailable" in state["omissions"]
        reasons = {a["operation_id"]: a["reason_code"] for a in state["actions"]}
        assert set(reasons.values()) == {"impact_provider_unavailable"}


def test_a_replayed_question_is_answered_by_its_receipt(world) -> None:
    question = world.question()
    admitted = json.loads(world.admission().content)["admission_etag"]
    first = world.ask(question, admitted, "same")
    world.owner.impact = _fails
    assert world.ask(question, admitted, "same") == first
    changed = world.ask(question | {"max_nodes": 1}, admitted, "same")
    assert (changed[0], changed[1]["code"]) == (409, "conflict")


def test_a_grant_without_the_permission_is_refused(world) -> None:
    grant = world.provider.grant
    without = grant.permissions - {"engine.operations.inspect"}
    world.provider.grant = replace(grant, permissions=without)
    assert world.admission().status_code == 403
