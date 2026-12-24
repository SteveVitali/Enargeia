"""The production ``EntryUse``: a manifest entry's use judged through ``engine.use_policy``.

A retrieval manifest entry's E201 ``use_scope_ref`` (kind ``UseScope``) names the recorded
admission desk use review of that exact scope by its evaluation ID. ``DeskEntryUse`` reads that
review of the caller's tenant and evaluates its exact request again now with the one evaluator
(``evaluate_use``), never a second one; the entry is used only on ``permit`` (ADR-179 §4).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import CandidateAdmission
from engine.use_policy import GateFailure, evaluate_use

from .records import KnowledgeRefusal
from .vocabulary import E201_SCHEMA

USE_SCOPE_KIND: Final = "UseScope"


class DeskEntryUse:
    def __init__(self, desk: CandidateAdmission) -> None:
        self.desk = desk

    def use(self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime) -> str:
        if ref.get("schema_uri") != E201_SCHEMA or ref.get("kind") != USE_SCOPE_KIND:
            return "use_scope_wrong_kind"
        review = self.desk.review(realm, str(ref.get("id")))
        if review is None or review.tenant_id != tenant_id:
            return "use_scope_unknown"
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            raise KnowledgeRefusal("unavailable", "policy_service_unavailable")
        return "permit" if outcome.result == "permit" else f"use_{outcome.result}"
