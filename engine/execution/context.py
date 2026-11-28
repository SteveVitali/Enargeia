"""The typed current context every positive durable-execution operation requires.

A positive operation (admitting a job, claiming, renewing, reserving budget, committing an
effect, promoting or reconciling a job) needs the current-control witness to answer ``available``
for the job's tenant now, and the stored control scope to be available, unbarriered and at the
same policy epoch. The shipped witness is ``engine.control.CONTROL_UNAVAILABLE``, so every
positive operation is refused until the current-control service is connected. Restrictive
operations (cancellation, recording an unknown outcome, reclaiming an expired lease into a
reconciliation hold) never wait for it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from engine.control import CurrentControl

from .refusals import ExecutionRefusal


@dataclass(frozen=True, slots=True)
class CurrentContext:
    """The witness plus the exact scope and policy epoch the caller acts under."""

    control: CurrentControl
    scope_id: str
    policy_epoch: int

    def require(self, tenant_id: str | None, now: datetime) -> None:
        """Refuse unless the witness answers ``available`` for ``tenant_id`` (``""`` for a
        tenantless job) at ``now``."""
        try:
            available = self.control.available(tenant_id or "", now)
        except Exception:
            available = False
        if available is not True:
            raise ExecutionRefusal("control_unavailable", "current control is not available")
