"""The prospective milestone guard of the BR-PROOF operations (PROOF03A, ADR-238).

``MilestonePhases.admit`` is the one hook a milestone-bound operation's owner calls inside its
handler, after its own existing guards, with what its *stored* record says: the exact
``MilestoneProtocolV1Ref`` its task policy or charter is bound to (``None``: the record is not
milestone-bound), the stored task kind and the request's submitted ``milestone_role``. The phase
is only the server's: ``Invocation.phase``, which the shared protocol selected from the operation
ID and the owner's stored claim purpose (``CommandRegistry.phase``); a phase outside the
operation's BR-PROOF branches, or none, is refused 503 ``milestone_phase_untrusted``, so no
client field can choose or demote it.

* ``run`` and ``descriptive_lock``: the protocol's present inputs for the role the stored task
  kind selects (``EvaluationDesigns.milestone_inputs``: exact current protocol, the submitted role
  equal to the stored one, the role's adopted thresholds and runnable study), then the role-chain
  owner's binding of the charter, run, readout and lock closure (``RoleChain``, PROOF03D). Until
  that owner is connected every such call is 503 ``milestone_role_chain_unavailable`` (the
  dependent milestone branch fails closed); another role's pending result is never required.
* ``read``: the exact protocol version and its pending decisions and checks (a superseded version
  is ``superseded``); no future result, readout or lock is required, and an absent role-chain
  owner is named (``role_chain_unavailable``), never waited for.
* ``complete_claim``: the complete-readiness owner's judgement (``CompleteReadiness``, PROOF03B),
  503 ``complete_readiness_unavailable`` while it is absent; a complete claim with no stored
  protocol is 409 ``complete_readiness_unproven``.
* ``ordinary_constituent``, an operation outside BR-PROOF and a record with no stored protocol:
  no milestone requirement (``milestone=False``); the operation's own gates stay its owner's.

Refusals: the registry's (absent 404, conflict 409, invalid 422, unknown authority 503) at the
request pointer; a tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is
connected in the shipped runtime (no owner calls this yet: D-PROOF03A-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Protocol

from engine.evaluation_design import (
    DesignRefusal,
    EvaluationDesigns,
    MilestoneRoleInputs,
    Version,
)

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Invocation, proof_phases
from .owner import _refused, _tenant

_CHAIN_PHASES: Final = frozenset({"run", "descriptive_lock"})


class RoleChain(Protocol):
    def bind(
        self,
        phase: str,
        protocol: Version,
        inputs: MilestoneRoleInputs | None,
        invocation: Invocation,
    ) -> tuple[str, ...]:
        """Bind the role's charter, run, readout and lock closure for ``phase`` (``inputs``:
        ``None`` for a read); returns the unmet role and duty states it reports (empty: none),
        or raises ``CommandRefusal``."""
        ...


class CompleteReadiness(Protocol):
    def judge(self, protocol: Version, invocation: Invocation) -> tuple[str, ...]:
        """Judge the complete first-milestone claim over every role chain and duty; raises
        ``CommandRefusal`` with its typed shortfall when the claim is not complete now."""
        ...


@dataclass(frozen=True, slots=True)
class MilestoneAdmission:
    """What the hook admitted: the trusted ``phase`` (``None``: outside BR-PROOF), whether a
    milestone requirement applied, the exact protocol and role inputs it bound and the pending
    states the caller must keep naming (never a pass)."""

    phase: str | None
    milestone: bool
    protocol_ref: Mapping[str, Any] | None = None
    inputs: MilestoneRoleInputs | None = None
    pending: tuple[str, ...] = ()


class MilestonePhases:
    """The milestone guard (module docstring)."""

    def __init__(
        self,
        designs: EvaluationDesigns,
        operations: Catalog,
        *,
        role_chain: RoleChain | None = None,
        complete_readiness: CompleteReadiness | None = None,
    ) -> None:
        self.designs = designs
        self.phases = proof_phases(operations)
        self.role_chain = role_chain
        self.complete_readiness = complete_readiness

    def admit(
        self,
        invocation: Invocation,
        *,
        stored_protocol_ref: Mapping[str, Any] | None,
        stored_task_kind: object,
        submitted_role: object,
    ) -> MilestoneAdmission:
        allowed = self.phases.get(invocation.operation_id, ())
        if not allowed:
            return MilestoneAdmission(None, False)
        phase = invocation.phase
        if phase is None or phase not in allowed or phase == "author":
            # Authoring is the kind owner's (MP-AUTHOR); a phase the shared protocol did not
            # select from this operation's branches is never trusted.
            raise CommandRefusal("dependency_unavailable", 503, "milestone_phase_untrusted")
        if stored_protocol_ref is None:
            if phase == "complete_claim":
                raise CommandRefusal("conflict", 409, "complete_readiness_unproven")
            return MilestoneAdmission(phase, False)
        if phase == "ordinary_constituent":
            return MilestoneAdmission(phase, False, stored_protocol_ref)
        tenant_id = _tenant(invocation.tenant_id)
        realm = invocation.realm
        try:
            version = self.designs.milestone_protocol(
                realm, stored_protocol_ref, tenant_id=tenant_id
            )
            if version is None:
                raise DesignRefusal(
                    "absent", "milestone_protocol_unresolved", "/milestone_protocol_ref"
                )
            if phase == "read":
                pending = self.designs.milestone_pending(
                    realm, stored_protocol_ref, tenant_id=tenant_id
                )
                states = ("superseded",) if pending is None else pending
                if self.role_chain is None:
                    states = (*states, "role_chain_unavailable")
                else:
                    states += self.role_chain.bind(phase, version, None, invocation)
                return MilestoneAdmission(phase, True, version.ref, None, states)
            if phase == "complete_claim":
                if self.complete_readiness is None:
                    raise CommandRefusal(
                        "dependency_unavailable", 503, "complete_readiness_unavailable"
                    )
                states = self.complete_readiness.judge(version, invocation)
                return MilestoneAdmission(phase, True, version.ref, None, states)
            if phase not in _CHAIN_PHASES:
                raise CommandRefusal("dependency_unavailable", 503, "milestone_phase_untrusted")
            inputs = self.designs.milestone_inputs(
                realm, stored_protocol_ref, tenant_id=tenant_id, task_kind=stored_task_kind,
                submitted_role=submitted_role, now=invocation.now,
            )  # fmt: skip
        except DesignRefusal as refusal:
            raise _refused(refusal) from None
        if self.role_chain is None:
            raise CommandRefusal("dependency_unavailable", 503, "milestone_role_chain_unavailable")
        # The other roles' pending decisions stay named: a role run confers no complete status.
        recorded = self.designs.milestone_pending(realm, stored_protocol_ref, tenant_id=tenant_id)
        states = (*(recorded or ()), *self.role_chain.bind(phase, version, inputs, invocation))
        return MilestoneAdmission(phase, True, version.ref, inputs, states)
