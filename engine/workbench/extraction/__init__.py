"""The C201-UI12 document, page, segment, extraction and locator operations over
``engine.extraction``.

* ``projection``: the E201 ``ResourceState`` of a document observation and of a resolved
  locator, and the E201 ``Ref`` of each recorded version;
* ``owner``: ``ExtractionOwner`` (the plan and review handlers installed on the shared command
  registry, the reads) and ``read_extraction``, the shared read path of the browser and API
  clients.

Django-free: the view adapter is ``engine.workbench.views.extraction``. The shipped runtime
connects no owner, so every UI12 route refuses with a typed 503 (ADR-158).
"""

from .owner import (
    COMMANDS,
    EXTRACTION_PURPOSE,
    READS,
    ExtractionOwner,
    decode_plan,
    decode_review,
    processor_admission,
    read_extraction,
)

__all__ = [
    "COMMANDS",
    "EXTRACTION_PURPOSE",
    "READS",
    "ExtractionOwner",
    "decode_plan",
    "decode_review",
    "processor_admission",
    "read_extraction",
]
