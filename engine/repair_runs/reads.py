"""What a caller may read of its own scope's repairs: whole and compared, or refused (ADR-301).

``context`` decides: the current control of its scope and tenant, at the stored policy epoch. The
runs of any other scope or tenant are absent. Neither the repair tables nor ``j1_contract.job`` have
row security, so the tenant and scope that each statement asks for are the only wall between them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from engine.control import serves
from engine.execution import CurrentContext, ExecutionRefusal, stored_policy_epoch

from . import rows
from .obligations import SETTLED, Key, as_declared
from .plans import Plan
from .records import (
    PAGE_MAX,
    Connection,
    Doc,
    RunView,
    Transition,
    identifier,
    of_kernel,
    refuse,
    require,
)


@dataclass(frozen=True, slots=True)
class RunDetail:
    """One run with its plan, the state of every action and the state of each owed outbox."""

    run: RunView
    plan: Plan
    actions: Mapping[Key, Doc] = field(repr=False)
    outboxes: Mapping[str, str]

    @property
    def owed(self) -> tuple[Key, ...]:
        return tuple(sorted(k for k, a in self.actions.items() if a["state"] not in SETTLED))


def read_repair(conn: Connection, context: CurrentContext, run_id: str) -> RunDetail:
    _current(conn, context)
    run = rows.read_run(conn, context, identifier("run_id", run_id))
    if run is None:
        raise refuse("repair_absent", "absent", "no such run of the scope")
    plan = rows.read_plan(conn, run.scope_id, run.plan_ref)
    actions = rows.read_actions(conn, run.run_id)
    outboxes = rows.read_outboxes(conn, run.run_id)
    owned = set(outboxes) == {o["id"] for o in run.body["outbox_refs"]}
    require(owned and as_declared(plan.actions, actions), "repair_rows_differ", "unavailable",
            "actions or outboxes")  # fmt: skip
    return RunDetail(run, plan, actions, outboxes)


def find_repair(
    conn: Connection, context: CurrentContext, root_id: str, effect_key: str
) -> RunView | None:
    """The run that reserved ``effect_key`` under ``root_id``: how an unknown outcome is resolved.
    ``None`` says that the caller's scope has none at this snapshot."""
    _current(conn, context)
    names = identifier("root_id", root_id), identifier("effect_key", effect_key)
    found = rows.find_run(conn, context, *names)
    return None if found is None else rows.read_run(conn, context, found[0])


def list_repairs(
    conn: Connection, context: CurrentContext, after: str | None = None, limit: int = PAGE_MAX
) -> tuple[list[RunView], bool]:
    """The runs of the scope by ID, and whether more follow."""
    _current(conn, context)
    if after is not None:
        identifier("after", after)
    return rows.list_runs(conn, context, after, _limit(limit))


def repair_history(
    conn: Connection, context: CurrentContext, run_id: str, after: int = -1, limit: int = PAGE_MAX
) -> tuple[tuple[Transition, ...], bool]:
    """The transitions that follow revision ``after``, and whether more follow."""
    _current(conn, context)
    run = rows.read_run(conn, context, identifier("run_id", run_id))
    if run is None:
        raise refuse("repair_absent", "absent", "no such run of the scope")
    require(type(after) is int and -1 <= after <= run.revision, "revision_malformed", "invalid")
    return rows.read_transitions(conn, run, after, _limit(limit))


def _limit(limit: int) -> int:
    require(type(limit) is int and 1 <= limit <= PAGE_MAX, "limit_malformed", "invalid")
    return limit


def _current(conn: Connection, context: CurrentContext) -> None:
    try:
        require(serves(context.control, conn, context.scope_id), "control_unavailable",
                "unavailable", "the witness answers for another connection")  # fmt: skip
        context.require(rows.clock(conn))
    except ExecutionRefusal as refusal:
        raise of_kernel(refusal) from None
    epoch = stored_policy_epoch(conn, context.scope_id)
    require(epoch == context.policy_epoch, "policy_epoch_changed", "stale", context.scope_id)


__all__ = ["RunDetail", "find_repair", "list_repairs", "read_repair", "repair_history"]
