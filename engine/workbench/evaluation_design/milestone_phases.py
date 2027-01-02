"""The prospective milestone guard of the BR-PROOF operations (PROOF03A, ADR-238 to ADR-240).

``MilestonePhases.admit`` is the one hook a milestone-bound operation's owner calls inside its
handler, after its own existing guards, with what its *stored* record says: the exact
``MilestoneProtocolV1Ref`` its task policy or charter is bound to (``None``: no stored
association), the stored task kind and the request's submitted ``milestone_role``. The phase is
only the server's: a command's ``Invocation.phase``, which the shared protocol selected from the
operation ID and the owner's stored claim purpose (``CommandRegistry.phase``), or a GET's
``ReadInvocation`` (``CommandRegistry.read_invocation``, the same table). A phase outside the
operation's BR-PROOF branches, none, a ``read`` not minted as a read or another phase minted as
one is refused 503 ``milestone_phase_untrusted``, so no client field or caller can choose or
demote it.

* ``run`` and ``descriptive_lock``: the protocol's present inputs for the role the stored task
  kind selects, judged now for the acting principal (``EvaluationDesigns.milestone_inputs``:
  exact current protocol, the submitted role equal to the stored one, the role's adopted
  thresholds, its runnable study, its outside references and evidence still confirmed), then the
  role-chain owner's binding of the charter, run, readout and lock closure (``RoleChain``,
  PROOF03D). Until that owner is connected every such call is 503
  ``milestone_role_chain_unavailable`` (the dependent milestone branch fails closed); another
  role's pending result is never required. A descriptive lock passes the lock owner's stored
  bound-run admission instant (``stored_run_admitted_at``), so that run's own served outcomes
  never block its lock; a run ignores it (ADR-249 §2).
* ``read``: the exact protocol version and its pending decisions and checks judged now (a
  superseded version is ``superseded``); no future result, readout or lock is required, and an
  absent role-chain owner is named (``role_chain_unavailable``), never waited for.
* ``complete_claim``: the one complete-readiness owner, the provider's, which the shared protocol
  checked and hands over (``Invocation.complete_readiness``, PROOF03B): 503
  ``complete_readiness_unavailable`` while it is absent, then the exact current protocol (404
  ``milestone_protocol_unresolved``, 409 ``milestone_protocol_superseded``) before it is asked;
  a complete claim with no stored protocol is 409 ``complete_readiness_unproven``.
* Omission never demotes a claim (MP-RUN): with no stored protocol, a run or lock whose stored
  task kind selects a milestone role, or that submits a ``milestone_role``, is 409
  ``milestone_protocol_required``, and such a read names ``milestone_protocol_required``.
* ``ordinary_constituent``, an operation outside BR-PROOF and a record with no stored protocol,
  no milestone task kind and no submitted role: no milestone requirement (``milestone=False``);
  the operation's own gates stay its owner's.

Refusals: the registry's (absent 404, conflict 409, invalid 422, unknown authority 503) at the
request pointer; a tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10), before any
milestone state of a bound or claimed record is judged or named (ADR-240). Nothing is
connected in the shipped runtime (no owner calls this yet: D-PROOF03A-3); the evaluation design
owner's authoring read of a milestone protocol is its one caller today.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.evaluation_design import (
    DesignRefusal,
    EvaluationDesigns,
    MilestoneRoleInputs,
    Version,
    role_of_task_kind,
)

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, FieldError, Invocation, ReadInvocation, proof_phases
from .owner import _refused, _tenant

_CHAIN_PHASES: Final = frozenset({"run", "descriptive_lock"})


class RoleChain(Protocol):
    def bind(
        self,
        phase: str,
        protocol: Version,
        inputs: MilestoneRoleInputs | None,
        invocation: Invocation | ReadInvocation,
    ) -> tuple[str, ...]:
        """Bind the role's charter, run, readout and lock closure for ``phase`` (``inputs``:
        ``None`` for a read); returns the unmet role and duty states it reports (empty: none),
        or raises ``CommandRefusal``."""
        ...


class CompleteReadiness(Protocol):
    def judge(self, protocol: Version, invocation: Invocation) -> tuple[str, ...]:
        """Judge the complete first-milestone claim over every role chain and duty; raises
        ``CommandRefusal`` with its typed shortfall when the claim is not complete now. The one
        owner is the command provider's ``complete_readiness`` (ADR-239)."""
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


def _untrusted() -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, "milestone_phase_untrusted")


class MilestonePhases:
    """The milestone guard (module docstring)."""

    def __init__(
        self,
        designs: EvaluationDesigns,
        operations: Catalog,
        *,
        role_chain: RoleChain | None = None,
    ) -> None:
        self.designs = designs
        self.phases = proof_phases(operations)
        self.role_chain = role_chain

    def admit(
        self,
        invocation: Invocation | ReadInvocation,
        *,
        stored_protocol_ref: Mapping[str, Any] | None,
        stored_task_kind: object,
        submitted_role: object,
        stored_run_admitted_at: datetime | None = None,
    ) -> MilestoneAdmission:
        """``stored_run_admitted_at``: on a descriptive lock, the admission instant of the bound
        run its stored readout names (the lock owner's stored word), so that run's own served
        outcomes never block its lock (ADR-249 §2); every other phase ignores it, so a run
        admission is blocked by every recorded exposure."""
        allowed = self.phases.get(invocation.operation_id, ())
        if not allowed:
            return MilestoneAdmission(None, False)
        phase = invocation.phase
        if phase is None or phase not in allowed or phase == "author":
            # Authoring is the kind owner's (MP-AUTHOR); a phase the shared protocol did not
            # select from this operation's branches is never trusted.
            raise _untrusted()
        if (phase == "read") is not (type(invocation) is ReadInvocation):
            # A read's phase is only the one the shared protocol mints for a GET; a command
            # never carries it, and a read never carries another.
            raise _untrusted()
        claimed = (
            stored_protocol_ref is not None
            or phase == "complete_claim"
            or role_of_task_kind(stored_task_kind) is not None
            or submitted_role is not None
        )
        if claimed and phase != "ordinary_constituent":
            # Scope before state (ADR-240): a tenantless grant is 403 before any milestone
            # state, bound or not, is judged or named.
            _tenant(invocation.tenant_id)
        if stored_protocol_ref is None:
            return self._unbound(phase, claimed)
        if phase == "ordinary_constituent":
            return MilestoneAdmission(phase, False, stored_protocol_ref)
        tenant_id = _tenant(invocation.tenant_id)
        realm = invocation.realm
        principal_id = invocation.principal_id
        try:
            if phase == "complete_claim":
                assert type(invocation) is Invocation
                return self._complete_claim(invocation, stored_protocol_ref, tenant_id)
            version = self.designs.milestone_protocol(
                realm, stored_protocol_ref, tenant_id=tenant_id
            )
            if version is None:
                raise DesignRefusal(
                    "absent", "milestone_protocol_unresolved", "/milestone_protocol_ref"
                )
            if phase == "read":
                pending = self.designs.milestone_pending(
                    realm, stored_protocol_ref, tenant_id=tenant_id, principal_id=principal_id,
                    now=invocation.now,
                )  # fmt: skip
                if pending is None:
                    # A superseded version binds no role chain: it is read as superseded.
                    return MilestoneAdmission(phase, True, version.ref, None, ("superseded",))
                if self.role_chain is None:
                    states = (*pending, "role_chain_unavailable")
                else:
                    states = (*pending, *self.role_chain.bind(phase, version, None, invocation))
                return MilestoneAdmission(phase, True, version.ref, None, states)
            if phase not in _CHAIN_PHASES:
                raise _untrusted()
            inputs = self.designs.milestone_inputs(
                realm, stored_protocol_ref, tenant_id=tenant_id, principal_id=principal_id,
                task_kind=stored_task_kind, submitted_role=submitted_role, now=invocation.now,
                exposed_before=stored_run_admitted_at if phase == "descriptive_lock" else None,
            )  # fmt: skip
            # The other roles' pending decisions stay named: a role run confers no complete
            # status (judged now, as the inputs were).
            recorded = self.designs.milestone_pending(
                realm, stored_protocol_ref, tenant_id=tenant_id, principal_id=principal_id,
                now=invocation.now,
            )  # fmt: skip
        except DesignRefusal as refusal:
            raise _refused(refusal) from None
        if self.role_chain is None:
            raise CommandRefusal("dependency_unavailable", 503, "milestone_role_chain_unavailable")
        states = (*(recorded or ()), *self.role_chain.bind(phase, version, inputs, invocation))
        return MilestoneAdmission(phase, True, version.ref, inputs, states)

    @staticmethod
    def _unbound(phase: str, claimed: bool) -> MilestoneAdmission:
        """A record with no stored protocol association: omission never demotes a claim
        (``claimed``: its stored task kind selects a role, or a role is submitted, or it is a
        complete claim)."""
        if phase == "complete_claim":
            raise CommandRefusal("conflict", 409, "complete_readiness_unproven")
        if not claimed or phase == "ordinary_constituent":
            return MilestoneAdmission(phase, False)
        if phase == "read":
            # The read is still served, never demoted: it names the missing association.
            return MilestoneAdmission(phase, True, None, None, ("milestone_protocol_required",))
        required = "milestone_protocol_required"
        errors = [FieldError("/input/milestone_protocol_ref", required)]
        raise CommandRefusal("conflict", 409, required, field_errors=errors)

    def _complete_claim(
        self, invocation: Invocation, cited: Mapping[str, Any], tenant_id: str
    ) -> MilestoneAdmission:
        """The complete claim: the provider's readiness owner (the one the shared protocol
        checked), asked only about the exact current protocol."""
        readiness = invocation.complete_readiness
        judge = getattr(readiness, "judge", None)
        if readiness is None or not callable(judge):
            raise CommandRefusal("dependency_unavailable", 503, "complete_readiness_unavailable")
        realm = invocation.realm
        version = self.designs.milestone_protocol(realm, cited, tenant_id=tenant_id)
        if version is None:
            raise DesignRefusal(
                "absent", "milestone_protocol_unresolved", "/milestone_protocol_ref"
            )
        if not self.designs.milestone_head(realm, cited, tenant_id=tenant_id):
            raise DesignRefusal(
                "conflict", "milestone_protocol_superseded", "/milestone_protocol_ref"
            )
        states = tuple(judge(version, invocation))
        return MilestoneAdmission("complete_claim", True, version.ref, None, states)
