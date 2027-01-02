"""The job under which one command acts on a repair (ADR-353).

Every step of ``RepairRuns`` needs a job at a live fence, and a person who sends a command has
none. ``act_as_job`` gives the command one of its own: a child of the job that owns the budget root
it names, registered, claimed, used for the one step and finished with its result in the caller's
one transaction. All of it is the execution kernel's own; nothing here schedules or waits. So the
job and the step stand together or neither does, no other session ever sees such a job before it is
over, and a refused step leaves nothing behind, not even the charge.

The job is named by what was asked, by whom and at which revision. The same command sent again,
after a COMMIT that did not answer, finds its job before anything else is judged: then the step
stands, is not taken again, and is told by the name that its own attempt recorded, whatever became
of the root or of the repair since (ADR-358).

What people may bring about is bounded, and what a worker records is not:
``require_within_limits`` (ADR-360).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.codec import VersionRef
from engine.execution import (
    TERMINAL_STATES,
    AttemptOutcome,
    CurrentContext,
    ExecutionRefusal,
    JobPlan,
    JobView,
    LedgerView,
    RecordAuthority,
    RootLedger,
    Usage,
    claim,
    finish,
    read_attempts,
    read_job,
    read_ledger,
    register_job,
    scoped_ref,
)
from engine.schemas import D202
from engine.use_policy import body_sha256

from .holds import HOLDS_MAX
from .plans import require_tellable
from .reads import require_current
from .records import Actor, Connection, RunView, identifier, of_kernel, refuse, require
from .rows import clock, open_triggers, read_plan

COMMAND_KIND: Final = "RepairCommand"
JOB_KIND: Final = "repair_replay"
PAYLOAD_PREFIX: Final = "repair-command:"
_ONE: Final = Usage.of(attempts=1)
_COMMAND: Final = Usage.of(attempts=1, child_jobs=1)  # what one command costs its root


@dataclass(frozen=True, slots=True)
class RepairCommand:
    """What one person asked of one repair. ``said``: everything they sent that has a meaning,
    with the revision they saw. Two commands with the same words are one command."""

    tenant_id: str
    run_id: str
    actor_ref: str
    root_id: str
    said: Mapping[str, Any]

    @property
    def digest(self) -> str:
        return body_sha256({"run_id": self.run_id, "actor_ref": self.actor_ref,
                            "root_id": self.root_id, "said": self.said})  # fmt: skip

    @property
    def job_id(self) -> str:
        """It has no colon, so a route can carry it."""
        return scoped_ref("repair-command", self.tenant_id, self.digest).replace(":", "-")

    @property
    def ref(self) -> VersionRef:
        """How the step names the command as its evidence. Nothing is stored under the name: the
        digest is of what was said."""
        return VersionRef(COMMAND_KIND, self.job_id, "1", self.digest)


@dataclass(frozen=True, slots=True)
class CommandStanding:
    """Under what the commands of one mounted owner act: what their jobs cite, the exact version of
    the code that writes, and what the records are kept under."""

    authority: RecordAuthority
    producer: VersionRef
    retention_ref: str


@dataclass(frozen=True, slots=True)
class CommandDone[T]:
    """A command that stands. ``result_ref``: the name of its result, as its attempt recorded it.
    ``made``: what it did just now; ``None`` when it was done before."""

    result_ref: str
    made: T | None


def act_as_job[T](
    conn: Connection, context: CurrentContext, standing: CommandStanding, command: RepairCommand,
    work: Callable[[Actor], tuple[T, str]], *, first: Callable[[], None] | None = None,
) -> CommandDone[T]:  # fmt: skip
    """What ``work`` did as the command's own job, or what the same command did before.
    ``work`` answers with what it did and the name of its result. A transition of it names
    ``command.ref`` in its evidence: without that the writer takes the same words of one person in
    another command for the step that stands already, and answers with that one.

    ``first`` is asked of a command that is new, before anything is written or locked for it. What
    time or others can change belongs there or into ``work``: asked before this, it would refuse a
    command that was done."""
    if context.tenant_id != command.tenant_id:
        raise refuse("tenant_required", "forbidden", "the command is of another tenant")
    for name in ("run_id", "root_id"):
        identifier(name, getattr(command, name))
    before = _done_before(conn, context, command)
    if before is not None:
        return CommandDone(before, None)
    if first is not None:
        first()
    try:
        _register(conn, context, standing, command)
        job_id = command.job_id
        held = claim(conn, job_id, job_id, _ONE, context)
        actor = Actor(context, job_id, held.fence, command.actor_ref, standing.producer,
                      standing.retention_ref)  # fmt: skip
        made, result_ref = work(actor)
        outcome = AttemptOutcome(job_id, "committed", None, _ONE, result_ref=result_ref)
        ended = finish(conn, job_id, held.fence, outcome, context)
    except ExecutionRefusal as refusal:
        raise of_kernel(refusal) from None
    if ended != "succeeded":  # it would say that the step is still to come
        raise refuse("repair_job_unfinished", "unavailable", ended)
    return CommandDone(result_ref, made)


def _done_before(conn: Connection, context: CurrentContext, command: RepairCommand) -> str | None:
    """The result that the command's own attempt recorded, when it was done before. Nothing of the
    root is asked: what stands was paid for."""
    job = read_job(conn, command.job_id, (context.scope_id,), command.tenant_id)
    if job is None:
        return None
    require_current(conn, context)
    attempts = [a for a in read_attempts(conn, job) if a.revision == "outcome"]
    result = attempts[-1].body.get("result_ref") if attempts else None
    if job.state != "succeeded" or type(result) is not str:  # no command here leaves such a job
        raise refuse("repair_job_unfinished", "unavailable", job.state)
    return result


@dataclass(frozen=True, slots=True)
class RootStanding:
    """A budget root as a command meets it. ``over``: no job can act under it any more, whatever
    its budget. ``spent``: it is not over, and pays for nothing more."""

    job: JobView
    ledger: LedgerView
    over: bool
    spent: bool


def root_standing(conn: Connection, context: CurrentContext, root_id: str) -> RootStanding | None:
    """The caller's budget root at the database's time: what admits a command, and what a reader is
    told of it. ``None``: the scope has none of this name."""
    scopes, tenant = (context.scope_id,), context.tenant_id
    if tenant is None:
        return None
    ledger = read_ledger(conn, root_id, scopes, tenant)
    job = None if ledger is None else read_job(conn, ledger.ledger.root_job_id, scopes, tenant)
    if ledger is None or job is None:
        return None
    held, now = ledger.ledger, clock(conn)
    ends = min(held.limits.expires_at, held.wall_ends_at, job.deadline)
    over = job.state in TERMINAL_STATES or job.cancellation.cancelled or ends <= now
    return RootStanding(job, ledger, over, not over and not _pays(held, now))


def _pays(ledger: RootLedger, now: datetime) -> bool:
    """Whether the ledger would admit one more command, by its own rule."""
    try:
        ledger.reserve("one more command", _COMMAND, now)
    except ExecutionRefusal:
        return False
    return True


def _register(
    conn: Connection, context: CurrentContext, standing: CommandStanding, command: RepairCommand
) -> None:
    """The command's job, a child of the job that owns the named root."""
    root = root_standing(conn, context, command.root_id)
    if root is None:
        raise refuse("repair_root_absent", "absent", "no such budget root of the scope")
    if root.over:
        raise refuse("repair_root_over", "conflict", "no job can act under it any more")
    limits, now = root.ledger.ledger.limits, clock(conn)
    plan = JobPlan(
        job_id=command.job_id, kind=JOB_KIND, scope_id=context.scope_id,
        tenant_id=command.tenant_id, effect_key=command.job_id,
        payload_ref=PAYLOAD_PREFIX + command.job_id,
        payload_digest=command.digest, contract_refs=(D202.uri,), dependencies=(),
        authority_ref=command.job_id, budget_ledger_id=command.root_id, limits=limits,
        created_at=now, not_before=now, deadline_at=min(limits.expires_at, root.job.deadline),
        lease_key=scoped_ref("repair-run", command.tenant_id, command.run_id),
        parent_job_id=root.job.job_id, cancellation_scope_id=root.job.cancellation_scope_id,
    )  # fmt: skip
    if not register_job(conn, plan, standing.authority, context).created:
        raise refuse("repair_job_unfinished", "unavailable", "its job was not there, and now is")


def require_within_limits(
    conn: Connection, context: CurrentContext, run: RunView, *, added: bool
) -> RunView:  # fmt: skip
    """``run``, as a person's command just left it in this transaction, unless it has a plan that
    nobody could open to work on it or, if it was ``added``, no reader could read all open repairs
    of the tenant any more: that would withhold everything. The last place is kept for a run that
    can take over from an open one: else a tenant whose runs all have a dead root could end none
    of them. A worker's repair is not asked (``RepairRuns.request``)."""
    plan = read_plan(conn, run.scope_id, run.plan_ref)
    require_tellable(plan)
    if added and context.tenant_id is not None:
        others = open_triggers(conn, context.tenant_id, run.run_id, HOLDS_MAX)
        most = HOLDS_MAX if plan.body["trigger_ref"] in others else HOLDS_MAX - 1
        require(len(others) < most, "too_many_open_repairs", "conflict", f"at most {HOLDS_MAX}")
    return run


__all__ = [
    "COMMAND_KIND",
    "JOB_KIND",
    "PAYLOAD_PREFIX",
    "CommandDone",
    "CommandStanding",
    "RepairCommand",
    "RootStanding",
    "act_as_job",
    "require_within_limits",
    "root_standing",
]
