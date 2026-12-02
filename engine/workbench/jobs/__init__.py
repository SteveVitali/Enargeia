"""The job, original-root budget, capacity and work operations over the one execution kernel.

Modules by responsibility:

* ``store``: ``JobStore``, fresh-connection snapshot reads and READ COMMITTED kernel acts with a
  witness bound to each act's connection and scope;
* ``projection``: the E201 ``JobInspection``, G4 ``BudgetLedger``, ``Lease``, effect and
  ``HistoryEntry`` documents and the job and ledger heads;
* ``work_items``: the E201 ``WorkInspection`` of each J1 work item, re-resolved at its actual
  origin and effect owners; ``work_assignment``: the work assignment command's act;
* ``owner``: ``JobsOwner`` (handlers installed on the shared command registry, the reads, the
  target-head and budget-root seams a command provider connects) and ``read_jobs``, the shared
  read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.jobs``. The shipped runtime connects no
owner, so every job, budget, capacity and work route refuses with a typed 503 (ADR-125).
"""

from .owner import (
    COMMANDS,
    JOBS_PURPOSE,
    OWNED,
    READS,
    UNAVAILABLE,
    BudgetDecisionRequest,
    JobsOwner,
    Lookup,
    Reconciler,
    decode_budget_request,
    read_jobs,
)
from .store import JobStore, OutcomeUnknown

__all__ = [
    "COMMANDS",
    "JOBS_PURPOSE",
    "OWNED",
    "READS",
    "UNAVAILABLE",
    "BudgetDecisionRequest",
    "JobStore",
    "JobsOwner",
    "Lookup",
    "OutcomeUnknown",
    "Reconciler",
    "decode_budget_request",
    "read_jobs",
]
