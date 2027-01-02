"""The generation, release and serving-head reads and commands (ARCH-C04, ARCH-C05) over
``engine.generation_releases``.

* ``requests``: the closed inputs, compared with what the owner finds and never used in its place;
* ``projection``: the E201 state and history; the document is the D201 manifest itself;
* ``records``: ``StoredReleases``, what the owner asks of the stored records;
* ``owner``: ``ReleasesOwner`` over a ``JobStore``, the reconciler of its jobs, and
  ``read_releases``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.generation_releases``. The shipped
runtime connects no owner, so every route refuses with a typed 503 (ADR-328). The components of a
generation (``arch_c04_7``) are served by ``engine.workbench.indexes``.
"""

from .owner import (
    COMMANDS,
    READS,
    RELEASES_PURPOSE,
    ReleaseOperationReconciler,
    ReleasesOwner,
    read_releases,
)
from .records import ReleaseRecords, StoredReleases

__all__ = [
    "COMMANDS",
    "READS",
    "RELEASES_PURPOSE",
    "ReleaseOperationReconciler",
    "ReleaseRecords",
    "ReleasesOwner",
    "StoredReleases",
    "read_releases",
]
