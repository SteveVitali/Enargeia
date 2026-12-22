"""The C201-UI06 candidate triage and exact per-use admission operations over
``engine.admission``.

* ``projection``: a candidate's E201 ``ResourceState`` with its four independent axes, its
  admission ``HistoryEntry`` values and an admission proposal's ``AuthoredDocument``;
* ``owner``: ``CandidateAdmissionOwner`` (handlers and the proposal kind's read installed on the
  shared command registry, the reads, the transport head) and ``read_candidates``, the shared read
  path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.admission``. The shipped runtime
connects no admission owner, so every UI06 route refuses with a typed 503 (ADR-140).
"""

from .owner import (
    ADMISSION_PURPOSE,
    COMMANDS,
    READS,
    CandidateAdmissionOwner,
    read_candidates,
)

__all__ = ["ADMISSION_PURPOSE", "COMMANDS", "READS", "CandidateAdmissionOwner", "read_candidates"]
