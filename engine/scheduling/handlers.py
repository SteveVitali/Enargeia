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

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Protocol

from engine.execution import AttemptOutcome, Claim, JobView, Usage

Heartbeat = Callable[[], datetime]


class JobHandler(Protocol):
    """One job kind's attempt runner (module docstring)."""

    def reservation(self, job: JobView) -> Usage: ...

    def run(self, job: JobView, claim: Claim, heartbeat: Heartbeat) -> AttemptOutcome: ...


class PayloadHandlers:
    """One ``JobHandler`` for a job kind several owners run, chosen by the job's payload prefix.

    ``acquire`` is the G4 kind of both discovery iterations (``discovery-iteration:``) and
    acquisition runs (``acquisition-run:``); the worker takes one handler per kind, so the kind's
    owners are composed here by exact payload prefix (D-DISC02-3 (a)). A payload no owner claims
    is a known no-effect attempt (``payload``), never dispatched to a guessed owner.
    """

    def __init__(self, owners: Mapping[str, JobHandler]) -> None:
        prefixes = tuple(owners)
        for prefix in prefixes:
            if not prefix or any(p != prefix and p.startswith(prefix) for p in prefixes):
                raise ValueError("payload prefixes are non-empty and none is another's prefix")
        self._owners = dict(owners)

    def _owner(self, job: JobView) -> JobHandler | None:
        payload = str(job.spec["payload_ref"])
        return next((h for p, h in self._owners.items() if payload.startswith(p)), None)

    def reservation(self, job: JobView) -> Usage:
        owner = self._owner(job)
        return Usage.of(attempts=1) if owner is None else owner.reservation(job)

    def run(self, job: JobView, claim: Claim, heartbeat: Heartbeat) -> AttemptOutcome:
        owner = self._owner(job)
        if owner is None:
            nothing = Usage.of(attempts=1)
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", nothing)
        return owner.run(job, claim, heartbeat)
