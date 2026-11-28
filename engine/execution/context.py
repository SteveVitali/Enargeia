"""The typed current context every positive durable-execution operation requires.

The context names who acts: the exact scope and tenant. Every operation, positive or
restrictive, acts only on jobs, cancellation scopes and root ledgers of that scope and tenant;
anything else is answered as missing, so no other tenant's identifiers are disclosed (ADR-107).

A positive operation (admitting a job, claiming, renewing, reserving budget, committing an
effect, promoting or reconciling a job, the budget-root answer) also needs the current-control
witness to answer ``available`` for that tenant now, and the stored control scope to be
available, unbarriered and at the same policy epoch. The shipped witness is
``engine.control.CONTROL_UNAVAILABLE``, so every positive operation is refused until the
current-control service is connected. Restrictive operations (cancellation, recording a failure
or unknown outcome, completing a cancellation, reclaiming an expired lease into a reconciliation
hold) never wait for it; which principals may call them is the operational owner's
(D-FUND06-1).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from engine.control import CurrentControl

from .refusals import ExecutionRefusal


@dataclass(frozen=True, slots=True)
class CurrentContext:
    """The witness plus the exact scope, policy epoch and tenant the caller acts under."""

    control: CurrentControl
    scope_id: str
    policy_epoch: int
    tenant_id: str

    def __post_init__(self) -> None:
        for name in ("scope_id", "tenant_id"):
            value = getattr(self, name)
            if type(value) is not str or not 1 <= len(value) <= 256:
                raise ExecutionRefusal("invalid_context", f"{name} must be 1-256 characters")
        if type(self.policy_epoch) is not int or self.policy_epoch < 0:
            raise ExecutionRefusal("invalid_context", "policy_epoch must be a non-negative integer")

    def acts_for(self, scope_id: str, tenant_id: str | None) -> bool:
        """Whether a row of ``scope_id`` and ``tenant_id`` is this caller's."""
        return (scope_id, tenant_id) == (self.scope_id, self.tenant_id)

    def require(self, now: datetime) -> None:
        """Refuse unless the witness answers ``available`` for the context's tenant at
        ``now``."""
        try:
            available = self.control.available(self.tenant_id, now)
        except Exception:
            available = False
        if available is not True:
            raise ExecutionRefusal("control_unavailable", "current control is not available")
