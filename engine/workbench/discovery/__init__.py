"""The C201-UI05 discovery campaign and C201-UI07 metadata freshness operations over
``engine.discovery``.

* ``projection``: a campaign's E201 ``ResourceState`` and ``HistoryEntry`` values, a catalog
  object's metadata freshness state, and a metadata check draft's ``ResourceState`` and
  ``AuthoredDocument``;
* ``owner``: ``DiscoveryOwner`` (handlers and the check-draft kind's read installed on the shared
  command registry, the reads, the transport head) and ``read_discovery``, the shared read path of
  the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.discovery``. The shipped runtime
connects no discovery owner, so every UI05/UI07 route refuses with a typed 503 (ADR-142).
"""

from .owner import COMMANDS, DISCOVERY_PURPOSE, READS, DiscoveryOwner, read_discovery

__all__ = ["COMMANDS", "DISCOVERY_PURPOSE", "READS", "DiscoveryOwner", "read_discovery"]
