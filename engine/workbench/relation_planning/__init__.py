"""The relation plan reads and commands (RES-C07) over ``engine.relation_planning``.

* ``projection``: the E201 state and history of one plan (its document is the plan itself);
* ``owner``: ``RelationPlansOwner``, its ``PlanStore`` (one fresh connection per read or act) and
  ``read_relation_plans``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.relation_planning``. The shipped runtime
connects no owner, so every route refuses with a typed 503 (ADR-313).
"""

from .owner import (
    COMMANDS,
    READS,
    RELATION_PLANNING_PURPOSE,
    PlanStore,
    RelationPlansOwner,
    read_relation_plans,
)

__all__ = [
    "COMMANDS",
    "READS",
    "RELATION_PLANNING_PURPOSE",
    "PlanStore",
    "RelationPlansOwner",
    "read_relation_plans",
]
