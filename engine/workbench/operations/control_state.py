"""What the operations views read from and ask of the current-control controller.

``ControlState`` is the seam between the ARCH-C15/C16 handlers and the one controller
(``engine.current_control``): per visible control scope its current control, barrier, open intent
phase, generations and recovery floor (``ScopeControl``); the scope's control history
(``ControlEvent``); one control mutation driven through the whole G5 protocol (``control``: one
scope's, or a cross-scope mutation over the deployment's whole inventory); the recovery frontier
decision (``recovery_check``); and RB7 reset and readmission of every scope into a new
incarnation from exactly the recovery fence the decision read (``readmit``).
``DatabaseControlState`` implements it over PostgreSQL and the controller. The shipped runtime
connects none, so every operations route refuses with a typed 503. A timeout or lost connection
is unknown current state.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from ..commands import Ref
from ..registration import GrantScope


@dataclass(frozen=True, slots=True)
class Floor:
    """The scope's recovery floor on its active incarnation (J1 ``recovery_floor``)."""

    incarnation: str
    knowledge_ceiling: int
    publication_ceiling: int
    witness_id: str
    witness_digest: str


@dataclass(frozen=True, slots=True)
class ScopeControl:
    """One control scope's current control as the controller's database records it."""

    scope_id: str
    deployment_id: str
    incarnation: str
    deployment_blocked: bool
    control_available: bool
    barrier_installed: bool
    mirror_pending: bool
    witness_revision: int
    prepare_generation: int
    settled_generation: int
    open_phase: str | None
    review_at: datetime
    floor: Floor | None
    # When the scope's latest control evidence (its T1) was recorded; ``None``: no control
    # mutation is recorded, so the current barrier's installation time is unknown.
    installed_at: datetime | None = None
    # The deployment's active incarnation is under the recovery fence (lost context, or an
    # in-place RB7 readmission that still holds the old data; ADR-115), unlike an ordinary
    # cross-scope denial: no cross-scope mutation but RB7 runs, and every scope stays denied.
    recovery_fenced: bool = False


@dataclass(frozen=True, slots=True)
class ControlEvent:
    """One control intent of a scope and the immutable ``G5.ControlMutation`` evidence it cites."""

    sequence: int
    mutation_id: str
    phase: str
    operation: str
    actor_id: str
    recorded_at: datetime
    evidence_id: str
    evidence_digest: str


@dataclass(frozen=True, slots=True)
class ControlOutcome:
    """Where one control mutation stopped: ``completed``, an unknown state (denied), or
    ``blocked`` after a refusal that followed the durable denial (``refusal`` names it);
    ``reached`` is the controller phase it stopped in. A cross-scope mutation's ``scope_id`` is
    the deployment head's (``@deployment``) and ``evidence_id`` names its evidence."""

    state: str
    scope_id: str
    mutation_id: str
    prepare_generation: int | None
    refusal: str | None = None
    reached: str | None = None
    evidence_id: str | None = None


@dataclass(frozen=True, slots=True)
class RecoveryCheck:
    """The recovery decision over the original's intent frontier, or the prerequisites it lacks
    (``mode`` is ``None`` when no decision could be read)."""

    mode: Literal["selective", "reset_only"] | None
    reasons: tuple[str, ...]
    frontier_id: str | None
    # The recovery fence (its blocked deployment head's nonce) the frontier was read under; RB7
    # runs only while exactly this fence is current (ADR-115).
    fence_nonce: str | None = None


@dataclass(frozen=True, slots=True)
class PlanBinding:
    """The parts of a recovery plan the controller checks: its deployment and incarnations."""

    deployment_id: str
    old_incarnation: str
    new_incarnation: str
    scope_ids: tuple[str, ...]


class ControlState(Protocol):
    """The controller's current state for one grant scope (module docstring)."""

    def scopes(self, grant: GrantScope) -> tuple[ScopeControl, ...] | None: ...

    def events(self, grant: GrantScope, scope_id: str) -> tuple[ControlEvent, ...] | None: ...

    def control(self, grant: GrantScope, request: Ref, budget_root_id: str) -> ControlOutcome: ...

    def recovery_check(self, grant: GrantScope, plan: PlanBinding) -> RecoveryCheck: ...

    def readmit(
        self, grant: GrantScope, plan: PlanBinding, budget_root_id: str, fence_nonce: str | None
    ) -> ControlOutcome: ...
