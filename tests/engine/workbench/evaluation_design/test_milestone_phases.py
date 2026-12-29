"""The prospective BR-PROOF milestone guard (PROOF03A, ADR-238).

Every O208 ``phase_cases`` row runs through the shared protocol's trusted phase selection
(``CommandRegistry.phase`` from the operation ID and the stored claim purpose) and then
``MilestonePhases.admit`` over a real recorded protocol; a stand-in owner guard plays the
operation owner's existing guards (``denied``: it refuses first). The role-chain owner (PROOF03D)
and the complete-readiness owner (PROOF03B) are fixture seams here; without them every dependent
milestone branch is a typed 503, while ordinary operations and records with no stored protocol
keep only their own gates.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pytest

from engine.evaluation_design import MilestoneRoleInputs, Version
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal, CommandRegistry, Invocation
from engine.workbench.evaluation_design import MilestonePhases
from tests.support import evaluation_design as s
from tests.support import milestone as m
from tests.support.paths import REPO_ROOT

FIXTURES = "docs/design/engine-phase2/O208-fixtures.json"


def _cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = json.loads((REPO_ROOT / FIXTURES).read_bytes())["phase_cases"]
    return cases


@dataclass
class FixtureRoleChain:
    """Binds every role chain and reports the duties a descriptive lock leaves unmet."""

    calls: list[tuple[str, str | None]] = field(default_factory=list)

    def bind(
        self,
        phase: str,
        protocol: Version,
        inputs: MilestoneRoleInputs | None,
        invocation: Invocation,
    ) -> tuple[str, ...]:
        self.calls.append((phase, None if inputs is None else inputs.role))
        return ("descriptive_inconclusive",) if phase == "descriptive_lock" else ()


@dataclass
class IncompleteReadiness:
    """A complete-readiness owner that finds the claim incomplete (as it is here)."""

    def judge(self, protocol: Version, invocation: Invocation) -> tuple[str, ...]:
        raise CommandRefusal("conflict", 409, "complete_readiness_shortfall")


def _invocation(operation: str, phase: str | None, tenant: str, now: datetime) -> Invocation:
    return Invocation(
        operation, "cmd-phase", phase, s.AUTHOR, tenant, s.REALM, "evaluation design", (),
        None, {}, None, now,
    )  # type: ignore[arg-type]  # fmt: skip


def _trusted_phase(operation: str, reliance: bool, readiness: object | None) -> str | None:
    return CommandRegistry(catalog()).phase(operation, lambda: reliance, readiness)


class _OwnerGuardDenied(Exception):
    pass


def _outcome(case: dict[str, Any], world: m.MilestoneWorld, ref: dict[str, Any]) -> str:
    """Run one phase case as an owner handler would; returns the observed outcome name."""
    operation = case["operation"]
    readiness = IncompleteReadiness()
    guards = MilestonePhases(
        world.designs, catalog(), role_chain=FixtureRoleChain(), complete_readiness=readiness
    )
    try:
        phase = _trusted_phase(operation, case["stored_complete_reliance"], readiness)
        invocation = _invocation(operation, phase, world.world.tenant, world.world.clock)
        if case["existing_owner_guards"] == "denied":
            raise _OwnerGuardDenied  # the owner's own guard runs first and refuses
        if phase == "author":
            body = world.body()
            body["thresholds"][0]["value"] = None  # an undecided decision: a named draft
            state = world.author(body)
            return "allow_draft_pending" if state.lifecycle == "draft" else "unexpected"
        role = "business"
        if case["present_phase_integrity"] == "invalid":
            role = "draft"  # the draft role's threshold is undecided: its input is unadopted
        admission = guards.admit(
            invocation,
            stored_protocol_ref=ref,
            stored_task_kind=m.TASK_KINDS[role],
            submitted_role=role,
        )
    except _OwnerGuardDenied:
        return "reject_existing_owner_guard"
    except CommandRefusal as refusal:
        if refusal.guard.startswith("milestone_blocked:"):
            return "reject_phase_integrity"
        if refusal.guard == "complete_readiness_shortfall":
            return "reject_complete_claim"
        return f"refused:{refusal.status}:{refusal.guard}"
    if admission.phase == "ordinary_constituent" and not admission.milestone:
        return "allow_individual_gate_only"
    assert admission.milestone and admission.pending
    return {
        "run": "allow_role_run_pending",
        "read": "allow_pending_read",
        "descriptive_lock": "allow_descriptive_lock_inconclusive",
    }[str(admission.phase)]


@pytest.fixture(scope="module")
def recorded() -> tuple[m.MilestoneWorld, dict[str, Any]]:
    """A recorded draft protocol: the draft role's threshold is undecided, the business role's
    inputs are adopted (its first evaluation needs no other role's result)."""
    world = m.milestone_world()
    body = world.body()
    body["thresholds"][0]["value"] = None
    ref = dict(world.author(body).head.ref)
    return world, ref


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["id"])
def test_each_o208_phase_case_has_its_expected_outcome(
    case: dict[str, Any], recorded: tuple[m.MilestoneWorld, dict[str, Any]]
) -> None:
    world, ref = recorded
    assert _outcome(case, world, ref) == case["expected"]


def test_the_phase_cases_cover_every_br_proof_phase() -> None:
    phases = {
        _trusted_phase(c["operation"], c["stored_complete_reliance"], object()) for c in _cases()
    }
    assert phases == {
        "author", "run", "read", "descriptive_lock", "complete_claim", "ordinary_constituent",
    }  # fmt: skip


def _admit(guards: MilestonePhases, world: m.MilestoneWorld, operation: str, phase: str | None,
           ref: Any, role: str = "business") -> Any:  # fmt: skip
    return guards.admit(
        _invocation(operation, phase, world.world.tenant, world.world.clock),
        stored_protocol_ref=ref,
        stored_task_kind=m.TASK_KINDS[role],
        submitted_role=role,
    )


def _refusal(act: Any) -> tuple[int, str]:
    with pytest.raises(CommandRefusal) as caught:
        act()
    return caught.value.status, caught.value.guard


def test_without_the_role_chain_owner_each_dependent_branch_fails_closed(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog())
    for operation, phase in (("sem_c07_4", "run"), ("sem_c06_4", "run"),
                             ("sem_c07_6", "descriptive_lock")):  # fmt: skip
        assert _refusal(lambda o=operation, p=phase: _admit(guards, world, o, p, ref)) == (
            503, "milestone_role_chain_unavailable",
        )  # fmt: skip
    # A read never waits for the owner: it names it.
    read = _admit(guards, world, "sem_c07_2", "read", ref)
    assert read.milestone and "role_chain_unavailable" in read.pending
    assert "threshold_undefined:/thresholds/0/value" in read.pending
    # Present-input integrity is still checked first: a wrong submitted role is 409.
    wrong = _refusal(
        lambda: guards.admit(
            _invocation("sem_c07_4", "run", world.world.tenant, world.world.clock),
            stored_protocol_ref=ref,
            stored_task_kind=m.TASK_KINDS["business"],
            submitted_role="resolution",
        )
    )
    assert wrong == (409, "milestone_role_differs")


def test_an_unknown_later_owner_rejects_a_complete_claim(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    # The shared protocol refuses before any owner runs while no readiness owner is connected.
    assert _refusal(lambda: _trusted_phase("sem_c09_4", True, None)) == (
        503, "complete_readiness_unavailable",
    )  # fmt: skip
    guards = MilestonePhases(world.designs, catalog())
    for operation in ("sem_c09_5", "sem_c09_4", "arch_c04_5"):
        assert _refusal(lambda o=operation: _admit(guards, world, o, "complete_claim", ref)) == (
            503, "complete_readiness_unavailable",
        )  # fmt: skip
        # A complete claim with no stored protocol is never complete.
        assert _refusal(lambda o=operation: _admit(guards, world, o, "complete_claim", None)) == (
            409, "complete_readiness_unproven",
        )  # fmt: skip


def test_only_the_servers_phase_is_trusted(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog(), role_chain=FixtureRoleChain())
    for operation, phase in (
        ("sem_c07_4", None),  # no phase selected
        ("sem_c07_4", "read"),  # another branch's phase
        ("sem_c07_6", "run"),
        ("sem_c07_2", "complete_claim"),
        ("e201_authoring_create", "author"),  # authoring is the kind owner's
    ):
        assert _refusal(lambda o=operation, p=phase: _admit(guards, world, o, p, ref)) == (
            503, "milestone_phase_untrusted",
        )  # fmt: skip


def test_ordinary_operations_keep_only_their_own_gates(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog())
    outside = _admit(guards, world, "e201_evaluation_frames_create", None, ref)
    assert (outside.phase, outside.milestone) == (None, False)
    for operation, phase in (("sem_c07_4", "run"), ("sem_c07_6", "descriptive_lock"),
                             ("sem_c07_2", "read")):  # fmt: skip
        plain = _admit(guards, world, operation, phase, None)  # no stored protocol
        assert (plain.phase, plain.milestone, plain.inputs) == (phase, False, None)
    constituent = _admit(guards, world, "sem_c09_5", "ordinary_constituent", ref)
    assert (constituent.milestone, constituent.inputs) == (False, None)


def test_a_tenantless_grant_never_acts_on_a_milestone(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog(), role_chain=FixtureRoleChain())
    invocation = _invocation("sem_c07_4", "run", None, world.world.clock)  # type: ignore[arg-type]
    assert _refusal(
        lambda: guards.admit(
            invocation, stored_protocol_ref=ref, stored_task_kind=m.TASK_KINDS["business"],
            submitted_role="business",
        )
    ) == (403, "platform_scope_required")  # fmt: skip
