"""What a caller may read of its own scope's repairs: whole and compared, or refused (ADR-301).

The current witness may lock the scope's row, which a read-only transaction cannot. A reader in
one passes ``witnessed=False`` and asks ``require_current`` itself before it tells what it found
(ADR-354).

``context`` decides: the current control of its scope and tenant, at the stored policy epoch. The
runs of any other scope or tenant are absent. Neither the repair tables nor ``j1_contract.job`` have
row security, so the tenant and scope that each statement asks for are the only wall between them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from engine.codec import VersionRef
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
from .rows import Action
from .steps import CHANGE_KIND
from .transitions import TERMINAL

LISTED_MAX: Final = 10_000  # names of one list; its rows are read for one page only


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


def read_repair(
    conn: Connection, context: CurrentContext, run_id: str, *, witnessed: bool = True
) -> RunDetail:
    _current(conn, context, witnessed)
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


def read_run(conn: Connection, context: CurrentContext, run_id: str) -> RunView:
    """The run alone, without its plan and actions. As ``repair_names``."""
    _current(conn, context, witnessed=False)
    run = rows.read_run(conn, context, identifier("run_id", run_id))
    if run is None:
        raise refuse("repair_absent", "absent", "no such run of the scope")
    return run


def find_repair(
    conn: Connection, context: CurrentContext, root_id: str, effect_key: str, *,
    witnessed: bool = True,
) -> RunView | None:  # fmt: skip
    """The run that reserved ``effect_key`` under ``root_id``: how an unknown outcome is resolved.
    ``None`` says that the caller's scope has none at this snapshot."""
    _current(conn, context, witnessed)
    names = identifier("root_id", root_id), identifier("effect_key", effect_key)
    found = rows.find_run(conn, context, *names)
    return None if found is None else rows.read_run(conn, context, found[0])


def list_repairs(
    conn: Connection, context: CurrentContext, after: str | None = None, limit: int = PAGE_MAX
) -> tuple[list[RunView], bool]:
    """The runs of the scope by ID, and whether more follow."""
    require_current(conn, context)
    if after is not None:
        identifier("after", after)
    return rows.list_runs(conn, context, after, _limit(limit))


def repair_history(
    conn: Connection, context: CurrentContext, run_id: str, after: int = -1, limit: int = PAGE_MAX,
    *, witnessed: bool = True,
) -> tuple[tuple[Transition, ...], bool]:  # fmt: skip
    """The transitions that follow revision ``after``, and whether more follow."""
    _current(conn, context, witnessed)
    run = rows.read_run(conn, context, identifier("run_id", run_id))
    if run is None:
        raise refuse("repair_absent", "absent", "no such run of the scope")
    require(type(after) is int and -1 <= after <= run.revision, "revision_malformed", "invalid")
    return rows.read_transitions(conn, run, after, _limit(limit))


@dataclass(frozen=True, slots=True)
class Listed[Name]:
    """The names of what the scope has, in order. ``more``: there is more than ``LISTED_MAX``."""

    names: tuple[Name, ...]
    more: bool


def repair_names(
    conn: Connection, context: CurrentContext, only: str | None = None
) -> Listed[str]:  # fmt: skip
    """The runs of the scope by ID. ``only``: those that have it as their ID, state, plan or
    present effect key. For a reader that asks ``require_current`` itself."""
    _current(conn, context, witnessed=False)
    found = rows.run_names(conn, context, only, LISTED_MAX + 1)
    return Listed(tuple(found[:LISTED_MAX]), len(found) > LISTED_MAX)


def action_names(
    conn: Connection, context: CurrentContext, only: str | None = None, run_id: str | None = None
) -> Listed[Action]:
    """The declared actions of the scope's runs, or of one, by run, layer and action ID. ``only``:
    those that have it as their run, layer or state. As ``repair_names``."""
    _current(conn, context, witnessed=False)
    found = rows.action_names(conn, context, only, run_id, LISTED_MAX + 1)
    return Listed(tuple(found[:LISTED_MAX]), len(found) > LISTED_MAX)


def read_named_actions(
    conn: Connection, context: CurrentContext, names: Sequence[Action]
) -> dict[Action, Doc | None]:
    """The present state of each. ``None``: its row contradicts itself. One that is not the
    scope's is not there."""
    _current(conn, context, witnessed=False)
    require(len(names) <= PAGE_MAX * 2, "limit_malformed", "invalid")
    return rows.read_named_actions(conn, context, names)


def change_accepted(conn: Connection, run: RunView) -> bool:
    """Whether a change that the undecided ``run`` was ready with was accepted since. Nothing but
    the record of that acceptance is a step of it then."""
    if run.decided is not None or run.state in TERMINAL:
        return False
    named = [one for one in rows.named_changes(conn, run.run_id) if one.get("kind") == CHANGE_KIND]
    return bool(named) and rows.accepted_changes(conn, run.root_id, named)


def planned_containment(conn: Connection, context: CurrentContext, ref: VersionRef) -> Doc | None:
    """The exact containment record that a run of the scope is planned with now. A run that takes
    over, or asks again for the same change, names the same one."""
    _current(conn, context, witnessed=False)
    return rows.planned_containment(conn, context, ref)


def _limit(limit: int) -> int:
    require(type(limit) is int and 1 <= limit <= PAGE_MAX, "limit_malformed", "invalid")
    return limit


def require_current(conn: Connection, context: CurrentContext) -> None:
    """The scope's own witness says now that the caller acts under current control."""
    try:
        require(serves(context.control, conn, context.scope_id), "control_unavailable",
                "unavailable", "the witness answers for another connection")  # fmt: skip
        context.require(rows.clock(conn))
    except ExecutionRefusal as refusal:
        raise of_kernel(refusal) from None
    _current(conn, context, witnessed=False)


def _current(conn: Connection, context: CurrentContext, witnessed: bool) -> None:
    if witnessed:
        require_current(conn, context)
        return
    epoch = stored_policy_epoch(conn, context.scope_id)
    require(epoch == context.policy_epoch, "policy_epoch_changed", "stale", context.scope_id)


__all__ = [
    "LISTED_MAX",
    "Listed",
    "RunDetail",
    "action_names",
    "change_accepted",
    "find_repair",
    "list_repairs",
    "planned_containment",
    "read_named_actions",
    "read_repair",
    "read_run",
    "repair_history",
    "repair_names",
    "require_current",
]
