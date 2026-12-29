"""The E201 economic scenario and cost readout surface over ``engine.economics``.

* ``projection``: the E201 ``ResourceState`` of a scenario and a readout, and their refs;
* ``owner``: ``EconomicsOwner`` (the ``e201_economicscenario_propose`` handler on the shared
  command registry, the scenario and readout reads, the ``ActualCostReadouts`` seam) and
  ``read_economics``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.economics``. The shipped runtime connects
no owner, so every route refuses with a typed 503 (ADR-250).
"""

from .owner import (
    COMMANDS,
    ECONOMICS_PURPOSE,
    READS,
    ActualCostReadouts,
    EconomicsOwner,
    read_economics,
)

__all__ = [
    "COMMANDS",
    "ECONOMICS_PURPOSE",
    "READS",
    "ActualCostReadouts",
    "EconomicsOwner",
    "read_economics",
]
