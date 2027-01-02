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
* ``runner``: one step in a transaction of its own.

An internal library: no route, worker, grant or shipped construction. It decides no truth,
recomputes nothing and accepts no canonical change.
"""

from __future__ import annotations

from .adapters import GraphImpacts, PropagationLayers, ServingBarriers, exact_ref
from .containment import CONTAINMENT_KIND, Installed, containment_record, installed
from .holds import HOLDS_MAX, Held, StoredHolds
from .obligations import LAYERS, PLANNED, SETTLED, planned_actions
from .plans import PLAN_KIND, NewPlan, Plan, checked_plan, seal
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
)
from .reads import RunDetail, find_repair, list_repairs, read_repair, repair_history
from .records import Actor, RepairOutcomeUnknown, RunView, Transition
from .runner import transact
from .steps import CHANGE_KIND, ActionUpdate, Receipt, Replan, Request, Step, change_ref
from .transitions import INITIAL, INTERRUPTED, NORMAL, PAIRS, STATES, TERMINAL, Pair, refusal
from .writer import RepairRuns

__all__ = [
    "CHANGE_KIND",
    "CONTAINMENT_KIND",
    "HOLDS_MAX",
    "INITIAL",
    "INTERRUPTED",
    "LAYERS",
    "NORMAL",
    "PAIRS",
    "PLANNED",
    "PLAN_KIND",
    "SETTLED",
    "STATES",
    "TERMINAL",
    "ActionUpdate",
    "Actor",
    "Barriers",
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
    "NewPlan",
    "Owners",
    "Pair",
    "Plan",
    "PropagationLayers",
    "Receipt",
    "RepairOutcomeUnknown",
    "RepairRuns",
    "Replan",
    "Request",
    "RunDetail",
    "RunView",
    "ServingBarriers",
    "Step",
    "StoredHolds",
    "Transition",
    "change_ref",
    "checked_plan",
    "containment_record",
    "exact_ref",
    "find_repair",
    "installed",
    "list_repairs",
    "planned_actions",
    "read_repair",
    "refusal",
    "repair_history",
    "seal",
    "transact",
]
