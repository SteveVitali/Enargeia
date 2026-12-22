"""The C201-UI01 catalog inventory and C201-UI04 source group operations over
``engine.source_catalog``.

* ``projection``: the E201 ``ResourceState`` of a catalog object or source group (lifecycle,
  actions with their exact head prerequisite, dependents, parents, members and their
  eligibility) and ``HistoryEntry`` values;
* ``owner``: ``SourceCatalogOwner`` (handlers installed on the shared command registry, the reads,
  the transport head) and ``read_source_catalog``, the shared read path of the browser and API
  clients.

Django-free: the view adapter is ``engine.workbench.views.source_catalog``. The shipped runtime
connects no catalog owner, so every UI01/UI04 route refuses with a typed 503 (ADR-137).
"""

from .owner import CATALOG_PURPOSE, COMMANDS, READS, SourceCatalogOwner, read_source_catalog

__all__ = ["CATALOG_PURPOSE", "COMMANDS", "READS", "SourceCatalogOwner", "read_source_catalog"]
