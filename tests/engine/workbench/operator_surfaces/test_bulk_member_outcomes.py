"""E201-BULK: a dispatched member's outcome is never lost, never repeated and never misnamed.

ADR-216 §R1, §R5, §R6. Every case runs through the mounted routes and the shared command
protocol. The fixture member owner records every dispatch in ``calls`` (never deduplicated by
command identity) and a ``steady`` target's effect leaves its head where it was, so a repeated
dispatch is visible and no moved ETag hides it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest

from engine.workbench.bulk import owner as bulk_owner
from engine.workbench.commands import CommandRefusal, CommandRegistry, PathParameter, TargetHead
from tests.engine.workbench.operator_surfaces.support import SurfaceWorld
from tests.support.operator_surfaces import plan_body
from tests.support.source_catalog import BUDGET_ROOT

CANCEL, RETRY, PAUSE_JOB = "arch_c11_6", "arch_c11_7", "arch_c11_4"


def results(world: SurfaceWorld, plan_id: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = world.bulk_read(plan_id)["document"]["results"]
    return found


def states(world: SurfaceWorld, plan_id: str) -> list[str]:
    return [r["state"] for r in results(world, plan_id)]


def calls_of(world: SurfaceWorld, target: str) -> list[str]:
    return [command for _, t, command in world.members.calls if t == target]


def steady_plan(world: SurfaceWorld, targets: list[tuple[str, str]], **changes: Any) -> Any:
    world.members.steady.update(t for _, t in targets)
    return world.plan(targets, **changes)


# --- R1: a fault between members, an interleaved execution -------------------------------------


def test_a_provider_fault_between_members_keeps_each_dispatched_outcome(surfaces):
    """The control generation becomes unreadable while member 1 runs: member 1's success is
    recorded under its identity, member 2 is blocked (nothing dispatched) and the command is
    answered, not lost. The next execution runs member 2 only; member 1 runs once."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1"), (CANCEL, "job-2")])
    world.members.hooks["job-1"] = lambda: setattr(world.provider, "generation", -1)
    first = world.execute(plan["id"])
    assert first.status_code == 202, first.content
    shown = results(world, plan["id"])
    assert [r["state"] for r in shown] == ["succeeded", "blocked"]
    assert shown[0]["operation_id"] == f"{plan['id']}:0"
    assert (shown[1]["problem"]["status"], shown[1]["problem"]["code"]) == (
        503, "current_authority_unknown"
    )  # fmt: skip
    assert world.bulk_read(plan["id"])["state"]["ref"]["version"] == "2"
    world.provider.generation = 2
    assert world.execute(plan["id"]).status_code == 202
    assert states(world, plan["id"]) == ["succeeded", "succeeded"]
    assert calls_of(world, "job-1") == [f"{plan['id']}:0"]
    assert calls_of(world, "job-2") == [f"{plan['id']}:1"]


def test_an_execution_interleaved_before_the_claim_never_dispatches_twice(surfaces):
    """Execution B runs between A's first head read and A's claim: A re-reads the head under
    the claim and is refused (412) before any member, so member 1 runs exactly once."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-a")])
    plans = world.bulk.plans
    original = plans.claim
    nested: list[int] = []
    started: list[bool] = []

    def claim(*args: Any) -> bool:
        if not started:
            started.append(True)
            nested.append(world.execute(plan["id"], who="approver").status_code)
        return original(*args)

    plans.claim = claim  # type: ignore[method-assign]
    try:
        outer = world.execute(plan["id"])
    finally:
        plans.claim = original  # type: ignore[method-assign]
    assert nested == [202]
    assert outer.status_code == 412, outer.content
    assert calls_of(world, "job-a") == [f"{plan['id']}:0"]
    assert states(world, plan["id"]) == ["succeeded"]


def test_one_execution_at_a_time(surfaces):
    """R04/X03: a second execution while the first holds the plan is 409; nothing repeats."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1"), (CANCEL, "job-2")])
    nested: list[Any] = []
    world.members.hooks["job-1"] = lambda: nested.append(world.execute(plan["id"], who="approver"))
    assert world.execute(plan["id"]).status_code == 202
    (inner,) = nested
    assert (inner.status_code, json.loads(inner.content)["code"]) == (409, "conflict")
    assert calls_of(world, "job-1") == [f"{plan['id']}:0"]
    assert states(world, plan["id"]) == ["succeeded", "succeeded"]


def test_an_unregistered_member_refusal_code_is_typed_never_a_key_error(surfaces):
    """A member owner's refusal outside the closed codes is an answer outside its contract:
    ``outcome_unknown`` (never retried); one at a recheck is unverifiable authority (blocked)."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1"), (CANCEL, "job-2")])
    world.members.refuse["job-1"] = CommandRefusal("teapot", 418, "fixture")

    def unanswerable(scope: Any, root: str) -> Any:
        raise CommandRefusal("teapot", 418, "fixture")

    world.members.hooks["job-1"] = lambda: setattr(world.provider, "budget_root", unanswerable)
    response = world.execute(plan["id"])
    assert response.status_code == 202, response.content
    shown = results(world, plan["id"])
    assert [r["state"] for r in shown] == ["outcome_unknown", "blocked"]
    assert shown[0]["problem"]["code"] == "outcome_unknown"
    assert shown[1]["problem"]["code"] == "current_authority_unknown"


# --- R5: the surviving mutants ------------------------------------------------------------------


def test_a_lost_member_answer_is_recorded_unknown_and_never_retried(surfaces):
    """X12: a member's typed ``outcome_unknown`` is never ``failed`` (which a retry re-runs)."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1")])
    world.members.refuse["job-1"] = CommandRefusal("outcome_unknown", 503, "fixture")
    world.execute(plan["id"])
    assert states(world, plan["id"]) == ["outcome_unknown"]
    del world.members.refuse["job-1"]
    assert world.execute(plan["id"]).status_code == 202
    assert states(world, plan["id"]) == ["outcome_unknown"]
    assert calls_of(world, "job-1") == []


def test_an_invalid_owner_answer_is_unknown_and_never_retried(surfaces):
    """R07: an owner result that may follow an effect is ``outcome_unknown``, never re-run."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1")])
    world.members.answers["job-1"] = "not-an-operation-state"
    world.execute(plan["id"])
    assert states(world, plan["id"]) == ["outcome_unknown"]
    del world.members.answers["job-1"]
    world.execute(plan["id"])
    assert calls_of(world, "job-1") == [f"{plan['id']}:0"]


def test_an_owner_conflict_is_blocked_and_adds_no_work(surfaces):
    """R03 and R05/X04: a member owner's 409 is ``blocked`` (refused before any effect) and adds
    no work, so the next member still fits ``maximum_new_work``."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-a"), (CANCEL, "job-b")], maximum_new_work=1)
    world.members.refuse["job-a"] = CommandRefusal("conflict", 409, "job_terminal")
    world.execute(plan["id"])
    shown = results(world, plan["id"])
    assert [r["state"] for r in shown] == ["blocked", "succeeded"]
    assert (shown[0]["problem"]["status"], shown[0]["operation_id"]) == (409, None)


def test_a_milestone_bound_member_is_never_bulk_work(surfaces, monkeypatch):
    """X01/R01: a member whose operation is milestone-bound is refused before any dispatch."""
    world = surfaces
    original = CommandRegistry.phase

    def phase(self: CommandRegistry, operation_id: str, *args: Any) -> str | None:
        if operation_id == CANCEL:
            return "ordinary_constituent"
        return original(self, operation_id, *args)

    monkeypatch.setattr(CommandRegistry, "phase", phase)
    plan = steady_plan(world, [(CANCEL, "job-1")])
    (shown,) = results(world, plan["id"])
    assert (shown["state"], shown["problem"]["status"]) == ("blocked", 403)
    world.execute(plan["id"])
    assert world.members.calls == []


@dataclass
class _LookalikeHeads:
    """A head owner whose answer has every ``TargetHead`` member, with a matching ``etag``, but
    is not a ``TargetHead``. (ADR-217 §4: the round-1 lookalike read a ``refs`` member that
    ``TargetHead`` does not have, so its owner raised before the type check was reached and the
    removal mutant B11 survived.)"""

    members: Any

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        head = self.members.target_head(operation_id, path_parameters, scope)
        if head is None:
            return None
        members = {"etag": head.etag, "owner_head_refs": head.owner_head_refs}
        return type("Lookalike", (), members)()


def test_a_member_head_that_is_not_a_target_head_is_unverifiable(surfaces):
    """X02: only an exact ``TargetHead`` is a member's current head, at the preview and at
    execution."""
    world = surfaces
    lookalikes = _LookalikeHeads(world.members)
    world.members.add("job-0")
    assert world.members.target_head(CANCEL, (PathParameter("id", "job-0"),), None) is not None
    assert lookalikes.target_head(CANCEL, (PathParameter("id", "job-0"),), None).etag == (
        world.members.etag("job-0")
    )  # the lookalike answers; only its type differs
    world.provider.heads.insert(0, lookalikes)
    preview = steady_plan(world, [(CANCEL, "job-0")])
    (shown,) = results(world, preview["id"])
    assert (shown["state"], (shown["problem"] or {}).get("code")) == (
        "blocked", "current_authority_unknown"
    )  # fmt: skip
    world.provider.heads.remove(lookalikes)
    plan = steady_plan(world, [(CANCEL, "job-1")])
    world.provider.heads.insert(0, lookalikes)
    world.execute(plan["id"])
    (shown,) = results(world, plan["id"])
    assert (shown["state"], (shown["problem"] or {}).get("code")) == (
        "blocked", "current_authority_unknown"
    )  # fmt: skip
    assert world.members.calls == []
    assert TargetHead is bulk_owner.TargetHead


def test_a_member_whose_owner_declared_no_purpose_is_not_run(surfaces):
    """X10: a member operation installed without a declared purpose is 503, never run under a
    guessed purpose."""
    world = surfaces
    world.members.add("job-1")
    world.mount.command_registry = world.mount.command_registry.with_handler(
        PAUSE_JOB, world.members.handle
    )
    original = world.members.target_head

    def heads(operation_id: str, parameters: Any, scope: Any) -> TargetHead | None:
        if operation_id == PAUSE_JOB:
            return TargetHead(world.members.etag("job-1"), (world.members.ref("job-1"),))
        return original(operation_id, parameters, scope)

    world.members.target_head = heads  # type: ignore[method-assign]
    plan = world.plan([(PAUSE_JOB, "job-1")])
    (shown,) = results(world, plan["id"])
    assert (shown["state"], shown["problem"]["status"], shown["problem"]["code"]) == (
        "blocked", 503, "dependency_unavailable"
    )  # fmt: skip
    world.execute(plan["id"])
    assert world.members.calls == []


# --- R6: words, NULs and the security context ---------------------------------------------------


@pytest.mark.parametrize(
    ("operation_id", "state"), [(CANCEL, "succeeded"), (RETRY, "failed")], ids=["cancel", "retry"]
)
def test_a_terminal_cancelled_answer_never_reads_as_running(surfaces, operation_id, state):
    """D-ADMIN02-9: ``cancelled`` is a cancel's success and any other member's failure."""
    world = surfaces
    plan = world.plan([(operation_id, "job-1")])
    world.members.answers["job-1"] = "cancelled"
    world.execute(plan["id"])
    (shown,) = results(world, plan["id"])
    assert shown["state"] == state
    assert shown["operation_id"] == f"{plan['id']}:0"
    remaining = world.bulk_read(plan["id"])["document"]["remaining_obligation_refs"]
    assert [r["id"] for r in remaining] == ([] if state == "succeeded" else ["job-1"])


def test_a_plan_whose_members_all_failed_is_partial_not_blocked(surfaces):
    world = surfaces
    plan = world.plan([(CANCEL, "job-1"), (CANCEL, "job-2")])
    world.members.fail.update({"job-1", "job-2"})
    world.execute(plan["id"])
    assert states(world, plan["id"]) == ["failed", "failed"]
    assert world.bulk_read(plan["id"])["state"]["lifecycle"] == "partial"


def test_a_failed_member_is_redispatched_under_a_new_identity(surfaces):
    """A recorded dispatch is never sent again under the same identity."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1")])
    world.members.fail.add("job-1")
    world.execute(plan["id"])
    world.members.fail.discard("job-1")
    world.execute(plan["id"])
    assert states(world, plan["id"]) == ["succeeded"]
    assert world.members.calls == [(CANCEL, "job-1", f"{plan['id']}:0:2")]


@pytest.mark.parametrize(
    "change",
    [
        lambda b: {**b, "items": [b["items"][0] | {"expected_etag": '"job-1\x00-1"'}]},
        lambda b: {**b, "budget_root_id": BUDGET_ROOT + "\x00"},
    ],
    ids=["member_etag", "root"],
)
def test_a_plan_with_a_nul_is_refused(surfaces, change):
    world = surfaces
    world.members.add("job-1")
    body = plan_body(world.members, [(CANCEL, "job-1")], budget_root_id=BUDGET_ROOT)
    refused = world.command("e201_bulk_1", change(body))
    assert refused.status_code == 400, refused.content
    assert "nul_character" in [e["code"] for e in json.loads(refused.content)["field_errors"]]


def test_a_member_owner_never_receives_the_minted_context(surfaces):
    """ADR-216 §R6: only owners installed with ``reads_security`` receive it."""
    world = surfaces
    plan = world.plan([(CANCEL, "job-1")])
    world.execute(plan["id"])
    assert world.members.securities == [None]
    registry = world.mount.command_registry
    assert registry.reads_security("e201_bulk_2") and registry.reads_security("e201_access_4")
    assert not registry.reads_security(CANCEL) and not registry.reads_security("e201_access_5")


def test_an_interrupted_execution_still_records_the_members_it_ran(surfaces, monkeypatch):
    """A fault outside any member's own handling (here: building a skipped member's problem)
    still appends the version reached so far, and the command is unknown, never released."""
    world = surfaces
    plan = steady_plan(world, [(CANCEL, "job-1"), (CANCEL, "job-2"), (CANCEL, "job-3")])
    world.members.hooks["job-1"] = lambda: setattr(
        world.provider, "removed", frozenset({"engine.operations.cancel"})
    )

    def interrupted(operation_id: str, guard: str) -> dict[str, Any]:
        raise RuntimeError("interrupted between members")

    monkeypatch.setattr(bulk_owner, "_skip", interrupted)
    response = world.execute(plan["id"], key="interrupted")
    assert (response.status_code, json.loads(response.content)["code"]) == (503, "outcome_unknown")
    world.provider.removed = frozenset()
    shown = results(world, plan["id"])
    assert [r["state"] for r in shown][:2] == ["succeeded", "blocked"]
    assert world.bulk_read(plan["id"])["state"]["ref"]["version"] == "2"
    assert calls_of(world, "job-1") == [f"{plan['id']}:0"]


def test_the_protocol_passes_the_minted_context_only_to_declared_owners(surfaces, monkeypatch):
    """ADR-216 §R6: ``submit`` gives ``Invocation.security`` to the grant issue (declared) and
    ``None`` to the grant revocation (not declared)."""
    from engine.workbench.access import AccessOwner

    world = surfaces
    seen: dict[str, object] = {}
    issue, revoke = AccessOwner.issue, AccessOwner.revoke

    def recording(name: str, original: Any) -> Any:
        def handler(self: AccessOwner, invocation: Any) -> Any:
            seen[name] = invocation.security
            return original(self, invocation)

        return handler

    monkeypatch.setattr(AccessOwner, "issue", recording("issue", issue))
    monkeypatch.setattr(AccessOwner, "revoke", recording("revoke", revoke))
    world.connect()
    grant = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    head = world.json(f"/v1/engine/authority-grants/{grant['id']}")["state"]["ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    world.accepted("e201_access_5", control, grant["id"])
    assert seen["issue"] is not None and seen["revoke"] is None
