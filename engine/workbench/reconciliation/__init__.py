"""The assertion reconciliation reads (RES-C08) over ``engine.reconciliation``.

* ``projection``: the E201 inspection, state and history of one reconciled question;
* ``owner``: ``ReconciliationOwner``, its ``ReconciliationStore`` (one fresh connection per read)
  and ``read_reconciliations``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.reconciliation``. The shipped runtime
connects no owner, so every route refuses with a typed 503 (ADR-290).
"""

from .owner import (
    READS,
    RECONCILIATION_PURPOSE,
    ReconciliationOwner,
    ReconciliationStore,
    read_reconciliations,
)

__all__ = [
    "READS",
    "RECONCILIATION_PURPOSE",
    "ReconciliationOwner",
    "ReconciliationStore",
    "read_reconciliations",
]
