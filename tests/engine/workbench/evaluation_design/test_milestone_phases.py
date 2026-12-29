"""The prospective BR-PROOF milestone guard (PROOF03A, ADR-238, ADR-239).

Every O208 ``phase_cases`` row runs through the shared protocol's trusted phase selection (a
command's ``CommandRegistry.phase`` from the operation ID and the stored claim purpose, a read's
``CommandRegistry.read_invocation``) and then ``MilestonePhases.admit`` over a real recorded
protocol. The outcomes that are the guard's own: phase selection and trust, present-input
integrity (``reject_phase_integrity``), the typed 503s and the routing of each phase. The
outcomes that come from fixture seams: the role-chain owner (PROOF03D, ``FixtureRoleChain``)
reports the descriptive lock's inconclusive state and, for the two ``denied`` cases, refuses as
the operation owner's existing guard would (it runs inside ``admit``, which passes its refusal
through and admits nothing); the complete-readiness owner (PROOF03B, ``IncompleteReadiness``)
rejects the complete claim. Without them every dependent milestone branch is a typed 503, while
ordinary operations and records with no stored association keep only their own gates; omission
of a stored association never demotes a milestone-role run, lock or read.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pytest

from engine.evaluation_design import MilestoneRoleInputs, Version
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal, CommandRegistry, Invocation, ReadInvocation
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
    """Binds every role chain and reports the duties a descriptive lock leaves unmet; ``deny``:
    refuses as the operation owner's existing guard does (current authority, independence)."""

    deny: bool = False
    calls: list[tuple[str, str | None]] = field(default_factory=list)

    def bind(
        self,
        phase: str,
        protocol: Version,
        inputs: MilestoneRoleInputs | None,
        invocation: Invocation | ReadInvocation,
    ) -> tuple[str, ...]:
        self.calls.append((phase, None if inputs is None else inputs.role))
        if self.deny:
            raise CommandRefusal("forbidden", 403, "existing_owner_guard_denied")
        return ("descriptive_inconclusive",) if phase == "descriptive_lock" else ()


@dataclass
class IncompleteReadiness:
    """A complete-readiness owner that finds the claim incomplete (as it is here)."""

    asked: list[Any] = field(default_factory=list)

    def judge(self, protocol: Version, invocation: Invocation) -> tuple[str, ...]:
        self.asked.append(protocol.ref)
        raise CommandRefusal("conflict", 409, "complete_readiness_shortfall")


REGISTRY = CommandRegistry(catalog())


def _invocation(
    operation: str, phase: str | None, tenant: str | None, now: datetime,
    readiness: object | None = None,
) -> Invocation:  # fmt: skip
    return Invocation(
        operation, "cmd-phase", phase, s.AUTHOR, tenant, s.REALM, "evaluation design", (),
        None, {}, None, now, complete_readiness=readiness,
    )  # type: ignore[arg-type]  # fmt: skip


def _read(operation: str, tenant: str | None, now: datetime) -> ReadInvocation:
    """The shared protocol's trusted read of a GET (its phase is the registry's own)."""
    return REGISTRY.read_invocation(
        operation, principal_id=s.AUTHOR, tenant_id=tenant, realm=s.REALM,
        purpose="evaluation design", scope=None, now=now,
    )  # type: ignore[arg-type]  # fmt: skip


def _trusted(
    operation: str, reliance: bool, readiness: object | None, world: m.MilestoneWorld
) -> Invocation | ReadInvocation:
    """What the shared protocol hands the owner for ``operation``: a GET's minted read, or a
    command's invocation with the phase and readiness owner it selected."""
    tenant, now = world.world.tenant, world.world.clock
    if catalog().operation(operation).http()["method"] == "get":
        return _read(operation, tenant, now)
    phase = REGISTRY.phase(operation, lambda: reliance, readiness)
    return _invocation(operation, phase, tenant, now,
                       readiness if phase == "complete_claim" else None)  # fmt: skip


def _outcome(case: dict[str, Any], world: m.MilestoneWorld, ref: dict[str, Any]) -> str:
    """Run one phase case as an owner handler would; returns the observed outcome name."""
    operation = case["operation"]
    readiness = IncompleteReadiness()
    chain = FixtureRoleChain(deny=case["existing_owner_guards"] == "denied")
    guards = MilestonePhases(world.designs, catalog(), role_chain=chain)
    try:
        invocation = _trusted(operation, case["stored_complete_reliance"], readiness, world)
        if invocation.phase == "author":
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
    except CommandRefusal as refusal:
        if refusal.guard == "existing_owner_guard_denied":
            return "reject_existing_owner_guard"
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


def test_the_phase_cases_cover_every_br_proof_phase(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, _ = recorded
    phases = {
        _trusted(c["operation"], c["stored_complete_reliance"], object(), world).phase
        for c in _cases()
    }
    assert phases == {
        "author", "run", "read", "descriptive_lock", "complete_claim", "ordinary_constituent",
    }  # fmt: skip


def _admit(guards: MilestonePhases, world: m.MilestoneWorld, operation: str, phase: str | None,
           ref: Any, role: str | None = "business", submitted: Any = "same") -> Any:  # fmt: skip
    tenant, now = world.world.tenant, world.world.clock
    invocation: Any = (
        _read(operation, tenant, now) if phase == "read" else
        _invocation(operation, phase, tenant, now)
    )  # fmt: skip
    return guards.admit(
        invocation,
        stored_protocol_ref=ref,
        stored_task_kind=m.TASK_KINDS[role] if role else "semantic_mapping",
        submitted_role=role if submitted == "same" else submitted,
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
    wrong = _refusal(lambda: _admit(guards, world, "sem_c07_4", "run", ref, submitted="resolution"))
    assert wrong == (409, "milestone_role_differs")


def test_omitting_the_stored_protocol_never_demotes_a_milestone_role(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    """MP-RUN "omission cannot demote claim": a run or lock whose stored task kind selects a
    milestone role, or that submits one, with no stored protocol is refused; a read names it."""
    world, _ = recorded
    guards = MilestonePhases(world.designs, catalog(), role_chain=FixtureRoleChain())
    branches = (("sem_c07_4", "run"), ("sem_c06_4", "run"), ("sem_c07_6", "descriptive_lock"))
    for operation, phase in branches:
        for role, submitted in (("business", None), ("business", "business"),
                                (None, "business"), ("draft", None)):  # fmt: skip
            assert _refusal(
                lambda o=operation, p=phase, r=role, b=submitted: _admit(
                    guards, world, o, p, None, r, b
                )
            ) == (409, "milestone_protocol_required"), (operation, role, submitted)
    for operation in ("sem_c07_2", "sem_c06_2", "e201_authoring_read"):
        read = _admit(guards, world, operation, "read", None, "resolution", None)
        assert (read.milestone, read.pending) == (True, ("milestone_protocol_required",))
    # An ordinary record (no role kind, no submitted role) stays ordinary.
    for operation, phase in (*branches, ("sem_c07_2", "read")):
        plain = _admit(guards, world, operation, phase, None, None, None)
        assert (plain.phase, plain.milestone, plain.inputs) == (phase, False, None)


def test_an_unknown_later_owner_rejects_a_complete_claim(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    # The shared protocol refuses before any owner runs while no readiness owner is connected.
    assert _refusal(lambda: REGISTRY.phase("sem_c09_4", lambda: True, None)) == (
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


def _claim(world: m.MilestoneWorld, ref: Any, readiness: object | None) -> Any:
    guards = MilestonePhases(world.designs, catalog())
    invocation = _invocation(
        "sem_c09_4", "complete_claim", world.world.tenant, world.world.clock, readiness
    )
    return guards.admit(
        invocation, stored_protocol_ref=ref, stored_task_kind=None, submitted_role=None
    )


def test_the_one_readiness_owner_is_the_providers_and_sees_only_the_current_protocol() -> None:
    """The guard asks only the readiness owner the shared protocol checked (the provider's,
    handed over on the invocation); an unknown or superseded protocol never reaches it."""
    world = m.milestone_world()
    first = dict(world.author(world.body()).head.ref)
    readiness = IncompleteReadiness()
    assert _refusal(lambda: _claim(world, first, readiness)) == (
        409, "complete_readiness_shortfall",
    )  # fmt: skip
    assert readiness.asked == [first]
    # Without the provider's owner on the invocation the guard has none of its own: 503.
    assert _refusal(lambda: _claim(world, first, None)) == (503, "complete_readiness_unavailable")
    assert _refusal(lambda: _claim(world, first, object())) == (
        503, "complete_readiness_unavailable",
    )  # fmt: skip
    # An unknown protocol is the original not-found result; a superseded one is refused first.
    unknown = first | {"id": "milestone-protocol-absent"}
    assert _refusal(lambda: _claim(world, unknown, readiness)) == (
        404, "milestone_protocol_unresolved",
    )  # fmt: skip
    world.author(world.body(version="3", expected_previous=first))
    assert _refusal(lambda: _claim(world, first, readiness)) == (
        409, "milestone_protocol_superseded",
    )  # fmt: skip
    assert readiness.asked == [first]


def test_only_the_servers_phase_is_trusted(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog(), role_chain=FixtureRoleChain())
    tenant, now = world.world.tenant, world.world.clock
    for invocation in (
        _invocation("sem_c07_4", None, tenant, now),  # no phase selected
        _invocation("sem_c07_4", "read", tenant, now),  # another branch's phase
        _invocation("sem_c07_6", "run", tenant, now),
        _invocation("sem_c07_2", "complete_claim", tenant, now),
        _invocation("e201_authoring_create", "author", tenant, now),  # the kind owner's
        _invocation("sem_c07_2", "read", tenant, now),  # a read phase never comes on a command
        ReadInvocation("sem_c07_4", "run", s.AUTHOR, tenant, s.REALM, "evaluation design",
                       None, now),  # a read never carries another phase  # type: ignore[arg-type]
    ):  # fmt: skip
        assert _refusal(
            lambda i=invocation: guards.admit(
                i, stored_protocol_ref=ref, stored_task_kind=m.TASK_KINDS["business"],
                submitted_role="business",
            )
        ) == (503, "milestone_phase_untrusted"), invocation  # fmt: skip
    # The shared protocol mints a read only for a GET.
    with pytest.raises(ValueError, match="not a read"):
        _read("sem_c07_4", tenant, now)


def test_ordinary_operations_keep_only_their_own_gates(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog())
    outside = _admit(guards, world, "e201_evaluation_frames_create", None, ref)
    assert (outside.phase, outside.milestone) == (None, False)
    for operation, phase in (("sem_c07_4", "run"), ("sem_c07_6", "descriptive_lock"),
                             ("sem_c07_2", "read")):  # fmt: skip
        # No stored protocol, no milestone task kind and no submitted role: an ordinary record.
        plain = _admit(guards, world, operation, phase, None, None, None)
        assert (plain.phase, plain.milestone, plain.inputs) == (phase, False, None)
    constituent = _admit(guards, world, "sem_c09_5", "ordinary_constituent", ref)
    assert (constituent.milestone, constituent.inputs) == (False, None)


def test_a_tenantless_grant_never_acts_on_a_milestone(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    world, ref = recorded
    guards = MilestonePhases(world.designs, catalog(), role_chain=FixtureRoleChain())
    invocation = _invocation("sem_c07_4", "run", None, world.world.clock)
    assert _refusal(
        lambda: guards.admit(
            invocation, stored_protocol_ref=ref, stored_task_kind=m.TASK_KINDS["business"],
            submitted_role="business",
        )
    ) == (403, "platform_scope_required")  # fmt: skip


def test_a_tenantless_grant_is_refused_before_any_milestone_state_is_named(
    recorded: tuple[m.MilestoneWorld, dict[str, Any]],
) -> None:
    """Re-review nit N5 (ADR-240): scope before state. With no stored protocol, a tenantless run,
    lock, read or complete claim of a claimed record is 403 ``platform_scope_required``, not
    409 ``milestone_protocol_required`` or ``complete_readiness_unproven``; an ordinary
    record's own gates stay its owner's."""
    world, _ = recorded
    guards = MilestonePhases(world.designs, catalog(), role_chain=FixtureRoleChain())
    now = world.world.clock

    def tenantless(operation: str, phase: str, role: str | None, submitted: Any) -> Any:
        invocation: Any = (
            _read(operation, None, now) if phase == "read" else
            _invocation(operation, phase, None, now)
        )  # fmt: skip
        return guards.admit(
            invocation, stored_protocol_ref=None,
            stored_task_kind=m.TASK_KINDS[role] if role else "semantic_mapping",
            submitted_role=submitted,
        )  # fmt: skip

    for operation, phase in (("sem_c07_4", "run"), ("sem_c06_4", "run"),
                             ("sem_c07_6", "descriptive_lock"), ("sem_c07_2", "read")):  # fmt: skip
        for role, submitted in (("business", None), (None, "business")):
            assert _refusal(
                lambda o=operation, p=phase, r=role, b=submitted: tenantless(o, p, r, b)
            ) == (403, "platform_scope_required"), (operation, role, submitted)
        plain = tenantless(operation, phase, None, None)
        assert (plain.phase, plain.milestone) == (phase, False)
    for operation in ("sem_c09_5", "sem_c09_4", "arch_c04_5"):
        assert _refusal(lambda o=operation: tenantless(o, "complete_claim", None, None)) == (
            403, "platform_scope_required",
        )  # fmt: skip
    constituent = tenantless("sem_c09_5", "ordinary_constituent", "business", "business")
    assert (constituent.phase, constituent.milestone) == ("ordinary_constituent", False)


def test_a_descriptive_lock_is_not_blocked_by_its_own_bound_runs_exposure() -> None:
    """Re-review MINOR-2 through the guard: on a descriptive lock the lock owner's stored bound
    run admission instant is passed to the inputs, so its own served outcomes never block it;
    without it, and on a run admission (which ignores it), every recorded exposure blocks."""
    world = m.milestone_world()
    ref = dict(world.author(world.body()).head.ref)
    chain = FixtureRoleChain()
    guards = MilestonePhases(world.designs, catalog(), role_chain=chain)
    frame = world.chains["business"]["frame"]
    found = world.designs.record(s.REALM, str(frame["id"]), tenant_id=world.world.tenant)
    assert found is not None and found.frozen is not None
    admitted = world.world.tick()
    world.designs.record_outcome_exposure(
        s.REALM, frame,
        [str(e["opportunity_id"]) for e in found.frozen["opportunities"]
         if e["disposition"] == "included"],
        tenant_id=world.world.tenant, exposed_by={"id": "run-own"}, at=world.world.tick(),
    )  # fmt: skip
    world.world.tick()

    def admit(operation: str, phase: str, at: datetime | None) -> Any:
        invocation = _invocation(operation, phase, world.world.tenant, world.world.clock)
        return guards.admit(
            invocation, stored_protocol_ref=ref, stored_task_kind=m.TASK_KINDS["business"],
            submitted_role="business", stored_run_admitted_at=at,
        )  # fmt: skip

    lock = admit("sem_c07_6", "descriptive_lock", admitted)
    assert lock.inputs is not None and lock.pending[-1] == "descriptive_inconclusive"
    blocked = (409, "protocol_blocked:untouched_exposed")
    assert _refusal(lambda: admit("sem_c07_6", "descriptive_lock", None)) == blocked
    assert _refusal(lambda: admit("sem_c07_4", "run", admitted)) == blocked
    assert chain.calls == [("descriptive_lock", "business")]
