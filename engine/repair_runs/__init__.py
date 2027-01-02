"""The durable record of a repair: its states, its owed actions and its completion (RES04B's
concern; canonical §13; 09 §7.3; ADR-301 to ADR-304).

This package is the only writer of ``repair_run``, ``repair_transition``, ``repair_action`` and
``repair_outbox``. Modules by responsibility:

* ``transitions``: which state may follow which, as data, with the source of every pair;
* ``steps``: what a caller asks (``Request``, ``Step``, ``ActionUpdate``);
* ``plans``: the immutable plan, and the kinds that only this package stores;
* ``containment``: the installed containment plan of a run, and what it blocks;
* ``obligations``: the declared actions of the twelve layers and what each state takes;
* ``writer``: ``RepairRuns``, every write under the acting job's current authority;
* ``rows``: every statement, and the comparison of what is stored;
* ``reads``: what a caller may read of its own scope;
* ``holds``: what no release may tell of while a repair is open;
* ``ports`` and ``adapters``: what other owners are asked, and the landed ones that answer;
* ``runner``: one step in a transaction of its own;
* ``acting``: the job of its own under which one command takes a step (ADR-353).

An internal library: no route, worker, grant or shipped construction. It decides no truth,
recomputes nothing and accepts no canonical change.
"""

from __future__ import annotations

from .acting import (
    COMMAND_KIND,
    CommandDone,
    CommandStanding,
    RepairCommand,
    RootStanding,
    act_as_job,
    require_within_limits,
    root_standing,
)
from .adapters import BARRIER_KIND, GraphImpacts, PropagationLayers, ServingBarriers, exact_ref
from .containment import CONTAINMENT_KIND, Installed, containment_record, installed
from .holds import HOLDS_MAX, Held, StoredHolds
from .obligations import LAYERS, PLANNED, SETTLED, planned_actions
from .plans import PLAN_KIND, TRANSITION_KIND, NewPlan, Plan, checked_plan, seal
from .ports import (
    Barriers,
    ComparisonReceipt,
    Comparisons,
    ControlReceipt,
    ControlReceipts,
    CurrentBarrier,
    CurrentImpact,
    Impacts,
    LayerAnswer,
    LayerOwner,
    Owners,
    answered,
)
from .reads import (
    LISTED_MAX,
    Listed,
    RunDetail,
    action_names,
    change_accepted,
    find_repair,
    list_repairs,
    planned_containment,
    read_named_actions,
    read_repair,
    read_run,
    repair_history,
    repair_names,
    require_current,
)
from .records import Actor, RepairOutcomeUnknown, RunView, Transition
from .rows import Action, accepted_by
from .runner import transact
from .steps import CHANGE_KIND, ActionUpdate, Receipt, Replan, Request, Step, change_ref
from .transitions import (
    INITIAL,
    INTERRUPTED,
    NORMAL,
    PAIRS,
    STATES,
    TERMINAL,
    Pair,
    has_room,
    refusal,
)
from .writer import RepairRuns

__all__ = [
    "BARRIER_KIND",
    "CHANGE_KIND",
    "COMMAND_KIND",
    "CONTAINMENT_KIND",
    "HOLDS_MAX",
    "INITIAL",
    "INTERRUPTED",
    "LAYERS",
    "LISTED_MAX",
    "NORMAL",
    "PAIRS",
    "PLANNED",
    "PLAN_KIND",
    "SETTLED",
    "STATES",
    "TERMINAL",
    "TRANSITION_KIND",
    "Action",
    "ActionUpdate",
    "Actor",
    "Barriers",
    "CommandDone",
    "CommandStanding",
    "ComparisonReceipt",
    "Comparisons",
    "ControlReceipt",
    "ControlReceipts",
    "CurrentBarrier",
    "CurrentImpact",
    "GraphImpacts",
    "Held",
    "Impacts",
    "Installed",
    "LayerAnswer",
    "LayerOwner",
    "Listed",
    "NewPlan",
    "Owners",
    "Pair",
    "Plan",
    "PropagationLayers",
    "Receipt",
    "RepairCommand",
    "RepairOutcomeUnknown",
    "RepairRuns",
    "Replan",
    "Request",
    "RootStanding",
    "RunDetail",
    "RunView",
    "ServingBarriers",
    "Step",
    "StoredHolds",
    "Transition",
    "accepted_by",
    "act_as_job",
    "action_names",
    "answered",
    "change_accepted",
    "change_ref",
    "checked_plan",
    "containment_record",
    "exact_ref",
    "find_repair",
    "has_room",
    "installed",
    "list_repairs",
    "planned_actions",
    "planned_containment",
    "read_named_actions",
    "read_repair",
    "read_run",
    "refusal",
    "repair_history",
    "repair_names",
    "require_current",
    "require_within_limits",
    "root_standing",
    "seal",
    "transact",
]
