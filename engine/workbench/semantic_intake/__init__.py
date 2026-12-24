"""The C201-UI14 semantic input and SEM-C01 evidence-view operations over
``engine.semantic_intake``.

* ``projection``: the E201 ``ResourceState`` of a packet and an evidence view, their E201 refs
  and their history;
* ``owner``: ``SemanticIntakeOwner`` (the redeliver, assemble and validate handlers installed on
  the shared command registry, the seven reads), ``StoredBatches`` (the production batch seam)
  and ``read_semantic_intake``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.semantic_intake``. The shipped runtime
connects no owner, so every UI14 and SEM-C01 route refuses with a typed 503 (ADR-175).
"""

from .owner import (
    COMMANDS,
    READS,
    SEMANTIC_INTAKE_PURPOSE,
    SemanticIntakeOwner,
    StoredBatches,
    decode_assemble,
    read_semantic_intake,
)

__all__ = [
    "COMMANDS",
    "READS",
    "SEMANTIC_INTAKE_PURPOSE",
    "SemanticIntakeOwner",
    "StoredBatches",
    "decode_assemble",
    "read_semantic_intake",
]
