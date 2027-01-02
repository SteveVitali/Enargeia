"""The index reads and commands (ARCH-C10) and the components of a generation (``arch_c04_7``)
over ``engine.canonical_projections``.

* ``projection``: the E201 document, state and history of one index, and the D201 components;
* ``owner``: ``IndexesOwner`` over a ``JobStore`` and ``StoredIndexes``, the reconciler of its jobs,
  and ``read_indexes``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.indexes``. The shipped runtime connects no
owner, so every route refuses with a typed 503 (ADR-320).
"""

from .owner import (
    COMMANDS,
    INDEXES_PURPOSE,
    READS,
    IndexesOwner,
    IndexOperationReconciler,
    IndexRecords,
    StoredIndexes,
    read_indexes,
)

__all__ = [
    "COMMANDS",
    "INDEXES_PURPOSE",
    "READS",
    "IndexOperationReconciler",
    "IndexRecords",
    "IndexesOwner",
    "StoredIndexes",
    "read_indexes",
]
