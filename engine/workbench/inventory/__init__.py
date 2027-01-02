"""The ARCH-C01 operational inventory: capabilities, storage components and their health.

``owner`` holds ``CapabilityInventory`` (the five reads over the capability catalog, the
runtime's installed owners and the connected ``ComponentSource``) and ``read_inventory``, the
shared read path of the browser and API clients. Django-free: the view adapter is
``engine.workbench.views.inventory``. The shipped runtime connects no command provider and no
component source, so every inventory route refuses with a typed 503 (ADR-123).
"""

from .owner import (
    INVENTORY_PURPOSE,
    READS,
    CapabilityInventory,
    ComponentEvent,
    ComponentRecord,
    ComponentSource,
    metric_observation,
    read_inventory,
)

__all__ = [
    "INVENTORY_PURPOSE",
    "READS",
    "CapabilityInventory",
    "ComponentEvent",
    "ComponentRecord",
    "ComponentSource",
    "metric_observation",
    "read_inventory",
]
