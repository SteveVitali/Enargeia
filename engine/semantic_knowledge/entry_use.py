"""The production ``EntryUse``: a manifest entry's use judged through ``engine.use_policy``.

A retrieval manifest entry's E201 ``use_scope_ref`` (kind ``UseScope``) names the recorded
admission desk use review of that exact scope, exactly: its ``id`` is the review's evaluation
ID, its ``version`` is ``USE_SCOPE_VERSION`` (a recorded review holds one immutable scope and is
never revised) and its ``digest`` is ``engine.use_policy.body_sha256`` of the F1 ``UseScope``
the review recorded (the desk's citation of F1 records). An unversioned ref, or one whose version
or digest differs, is ``use_scope_not_exact``: a matching ID alone never vouches (C202).
``use_scope_ref`` builds the exact ref of a review. ``DeskEntryUse`` reads that review of the
caller's tenant and evaluates its exact request again now with the one evaluator
(``evaluate_use``), never a second one; the entry is used only on ``permit`` (ADR-179 §4,
ADR-180 §2). Whether the review's scope covers the entry's artifact, source and act is a reading
the packet does not settle (D-SEM01B-5).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import CandidateAdmission, UseReview
from engine.use_policy import GateFailure, body_sha256, evaluate_use

from .records import KnowledgeRefusal
from .vocabulary import E201_SCHEMA

USE_SCOPE_KIND: Final = "UseScope"
USE_SCOPE_VERSION: Final = "1"


def use_scope_ref(review: UseReview) -> dict[str, Any]:
    """The exact E201 ``UseScope`` ref of a recorded desk use review (module docstring)."""
    return {
        "schema_uri": E201_SCHEMA,
        "kind": USE_SCOPE_KIND,
        "id": review.evaluation.id,
        "version": USE_SCOPE_VERSION,
        "digest": body_sha256(review.scope),
    }


class DeskEntryUse:
    def __init__(self, desk: CandidateAdmission) -> None:
        self.desk = desk

    def use(self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime) -> str:
        if ref.get("schema_uri") != E201_SCHEMA or ref.get("kind") != USE_SCOPE_KIND:
            return "use_scope_wrong_kind"
        review = self.desk.review(realm, str(ref.get("id")))
        if review is None or review.tenant_id != tenant_id:
            return "use_scope_unknown"
        if dict(ref) != use_scope_ref(review):
            return "use_scope_not_exact"
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            raise KnowledgeRefusal("unavailable", "policy_service_unavailable")
        return "permit" if outcome.result == "permit" else f"use_{outcome.result}"
