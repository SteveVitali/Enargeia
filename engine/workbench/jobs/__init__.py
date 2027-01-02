"""The job, original-root budget, capacity and work operations over the one execution kernel.

Modules by responsibility:

* ``store``: ``JobStore``, fresh-connection snapshot reads and READ COMMITTED kernel acts with a
  witness bound to each act's connection and scope;
* ``projection``: the E201 ``JobInspection``, G4 ``BudgetLedger``, ``Lease``, effect and
  ``HistoryEntry`` documents and the job and ledger heads;
* ``list_pages``: the bounded list and history pages, their signed cursors and query manifests;
* ``work_items``: the E201 ``WorkInspection`` of each J1 work item, re-resolved at its actual
  origin and effect owners; ``work_assignment``: the work assignment command's act;
* ``budget_decisions``: an appointed budget owner's restatement of a root's approved limits, the
  seam of the source gate and reviews it needs; ``cost_readouts``: the E201 ``CostReadout`` of one
  root; ``origins``: the E201 ``RateInspection`` over a connected ``OriginSource`` and the circuit
  action's refusal; ``rate_policies``: the append-only rate-policy proposals;
* ``owner``: ``JobsOwner`` (handlers installed on the shared command registry, the reads, the
  target-head and budget-root seams a command provider connects, every other owner's seam absent
  by default) and ``read_jobs``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.jobs``. The shipped runtime connects no
owner, so every job, budget, capacity and work route refuses with a typed 503 (ADR-125).
"""

from .budget_decisions import BudgetDecisionRequest, DecisionEvidence, decode_budget_request
from .list_pages import (
    ENVELOPE_BYTES,
    ITEM_WITHHELD,
    RESPONSE_BYTES,
    Frame,
    ListQuery,
    PageCursors,
)
from .list_pages import serve as serve_page
from .origins import OriginRecord, OriginSource
from .owner import (
    COMMANDS,
    JOBS_PURPOSE,
    ORIGIN_COMMANDS,
    OWNED,
    READS,
    JobsOwner,
    Lookup,
    Reconciler,
    read_jobs,
)
from .rate_policies import RateReferences
from .store import Connection, JobStore, OutcomeUnknown, refused, require_current_records
from .work_assignment import WorkDisposition, decode_disposition

__all__ = [
    "COMMANDS",
    "ENVELOPE_BYTES",
    "ITEM_WITHHELD",
    "JOBS_PURPOSE",
    "ORIGIN_COMMANDS",
    "OWNED",
    "READS",
    "RESPONSE_BYTES",
    "BudgetDecisionRequest",
    "Connection",
    "DecisionEvidence",
    "Frame",
    "JobStore",
    "JobsOwner",
    "ListQuery",
    "Lookup",
    "OriginRecord",
    "OriginSource",
    "OutcomeUnknown",
    "PageCursors",
    "RateReferences",
    "Reconciler",
    "WorkDisposition",
    "decode_budget_request",
    "decode_disposition",
    "read_jobs",
    "refused",
    "require_current_records",
    "serve_page",
]
