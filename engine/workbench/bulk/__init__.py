"""The E201-BULK operations: finite frozen plans dispatched member by member.

* ``owner``: ``BulkOwner`` (the plan and execute handlers on the shared command registry, the
  read), ``BulkPlans`` (the in-process plan store), ``membership_digest`` and ``read_bulk``, the
  shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.bulk``. The shipped runtime connects no
owner, so every E201-BULK route refuses with a typed 503 (ADR-212).
"""

from .owner import (
    BULK_OPERATIONS,
    BULK_PURPOSE,
    COMMANDS,
    MEMBERS_MAX,
    PLAN_KIND,
    READS,
    SELECTION_KIND,
    BulkOwner,
    BulkPlans,
    membership_digest,
    read_bulk,
    selection_ref,
)

__all__ = [
    "BULK_OPERATIONS",
    "BULK_PURPOSE",
    "COMMANDS",
    "MEMBERS_MAX",
    "PLAN_KIND",
    "READS",
    "SELECTION_KIND",
    "BulkOwner",
    "BulkPlans",
    "membership_digest",
    "read_bulk",
    "selection_ref",
]
