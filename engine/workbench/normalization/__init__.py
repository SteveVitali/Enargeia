"""The normalization reads, preview and semantic execution over ``engine.normalization``.

* ``store``: ``NormalizationStore``, one fresh connection per read or act;
* ``projection``: the E201 reference, state and history of a kept run;
* ``owner``: ``NormalizationOwner`` (the handlers of ``res_c01_5`` and ``e201_semantic_execute``
  and the three reads) and ``read_normalizations``, the shared read path of the browser and API
  clients.

Django-free: the view adapter is ``engine.workbench.views.normalization``. The shipped runtime
connects no owner, so every route refuses with a typed 503 (ADR-280).
"""

from .owner import (
    COMMANDS,
    NORMALIZATION_PURPOSE,
    READS,
    NormalizationOwner,
    read_normalizations,
)
from .store import NormalizationStore

__all__ = [
    "COMMANDS",
    "NORMALIZATION_PURPOSE",
    "READS",
    "NormalizationOwner",
    "NormalizationStore",
    "read_normalizations",
]
