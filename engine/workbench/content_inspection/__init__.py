"""The stored content reads of ARCH-C03 and RES-C09 over ``engine.content_inspection``.

* ``projection``: the three E201 answers;
* ``owner``: ``ContentInspectionOwner``, its ``ContentStore`` (one fresh connection per read) and
  ``read_content``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.content_inspection``. The shipped runtime
connects no owner, so every route refuses with a typed 503 (ADR-309).
"""

from .owner import (
    CONTENT_PURPOSE,
    READS,
    ContentInspectionOwner,
    ContentStore,
    read_content,
)

__all__ = [
    "CONTENT_PURPOSE",
    "READS",
    "ContentInspectionOwner",
    "ContentStore",
    "read_content",
]
