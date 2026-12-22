"""The sole shared semantic review-decision handler's domain: targets and the decision book.

* ``targets``: ``ReviewTarget`` (a reviewable kind's owner: its current exact subject, its
  published rubric, the evidence a review may cite and its own validator), ``ReviewTargets`` (the
  immutable one-owner-per-kind registry), ``Locator`` and ``ReviewSubject``;
* ``decisions``: ``ReviewDecisionBook`` (checks one E201 ``ReviewInput`` and appends one C202
  ``SemanticReviewDecision``), ``ReviewRequest``, ``DecisionRecord`` and ``ReviewRefusal``.

A library (layer ``review_decisions -> schemas, codec``: each decision is validated by the one
schema validator before it is recorded, ADR-139 §5). Later domains register their exact kinds; a
kind with no registered target stays unavailable. A review decision is never an activation, a
grant or a source admission.
"""

from .decisions import (
    DECISION_KIND,
    DECISION_SCHEMA,
    DECISIONS,
    DecisionRecord,
    ReviewDecisionBook,
    ReviewRefusal,
    ReviewRequest,
)
from .targets import (
    EVIDENCE_ROLES,
    EvidenceRole,
    Locator,
    ReviewSubject,
    ReviewTarget,
    ReviewTargets,
)

__all__ = [
    "DECISIONS",
    "DECISION_KIND",
    "DECISION_SCHEMA",
    "EVIDENCE_ROLES",
    "DecisionRecord",
    "EvidenceRole",
    "Locator",
    "ReviewDecisionBook",
    "ReviewRefusal",
    "ReviewRequest",
    "ReviewSubject",
    "ReviewTarget",
    "ReviewTargets",
]
