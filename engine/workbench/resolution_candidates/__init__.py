"""The resolution candidate reads and command (RES-C02) over ``engine.resolution_candidates``.

* ``projection``: the E201 state and history of one candidate run, and what it says was not
  searched;
* ``owner``: ``ResolutionCandidatesOwner`` over a ``JobStore`` and ``StoredCandidates``, the
  reconciler of its jobs, and ``read_resolution_candidates``, the shared read path of the browser
  and API clients.

Django-free: the view adapter is ``engine.workbench.views.resolution_candidates``. The shipped
runtime connects no owner, so every route refuses with a typed 503 (ADR-348).
"""

from .owner import (
    COMMANDS,
    READS,
    RESOLUTION_CANDIDATES_PURPOSE,
    CandidateRecords,
    CandidateRunReconciler,
    ResolutionCandidatesOwner,
    StoredCandidates,
    read_resolution_candidates,
)

__all__ = [
    "COMMANDS",
    "READS",
    "RESOLUTION_CANDIDATES_PURPOSE",
    "CandidateRecords",
    "CandidateRunReconciler",
    "ResolutionCandidatesOwner",
    "StoredCandidates",
    "read_resolution_candidates",
]
