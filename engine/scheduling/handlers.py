"""What a job kind's owner supplies to the scheduler: ``JobHandler``.

A handler belongs to the owner of one job kind (acquisition, parsing, publication, ...); the
scheduler only dispatches. ``reservation`` is the attempt's worst-case usage (exactly one
attempt plus every dimension the attempt may use), reserved in the original root ledger before
any external work. ``run`` performs the attempt for the claim it is given, calls ``heartbeat``
to renew the claim between steps (it raises ``ExecutionRefusal`` once the claim is lost: the
attempt must stop) and returns what it observed. Any effect it writes is fenced by the kernel's
``require_effect_authority`` inside the writer's own transaction. No handler is installed in the
shipped runtime: every job kind's owner is a later ticket.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from engine.execution import AttemptOutcome, Claim, JobView, Usage

Heartbeat = Callable[[], datetime]


class JobHandler(Protocol):
    """One job kind's attempt runner (module docstring)."""

    def reservation(self, job: JobView) -> Usage: ...

    def run(self, job: JobView, claim: Claim, heartbeat: Heartbeat) -> AttemptOutcome: ...
