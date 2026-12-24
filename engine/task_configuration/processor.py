"""The production ``ProcessorAuthority``: a model program's processor permission judged through
``engine.use_policy`` (AC1: "current processor permission").

A model program's ``processor_authority_ref`` (a C202 ``ArtifactRef`` of kind ``UseScope``) names
the recorded admission desk use review of the external processing act, exactly: its ``id`` is
the review's evaluation ID, its ``version`` is ``PROCESSOR_SCOPE_VERSION`` (a recorded review
holds one immutable scope), its ``schema_version`` the E201 contracts' and its ``digest``
``engine.use_policy.body_sha256`` of the F1 ``UseScope`` the review recorded. An ID alone never
vouches (``processor_not_exact``). ``DeskProcessorAuthority`` reads that review of the caller's
tenant, requires its act to be ``process_external`` (sending inputs to a hosted model is the
external processing act) and evaluates its exact request again now with the one evaluator
(``evaluate_use``), never a second one: only ``permit`` permits (ADR-182 §4). Whether the
review's scope covers each input a later task sends is the task owner's judgement at dispatch
(SEM03B).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import CandidateAdmission, UseReview
from engine.use_policy import GateFailure, body_sha256, evaluate_use

from .records import ConfigurationRefusal
from .vocabulary import E201_VERSION, USE_SCOPE_KIND

PROCESSOR_ACT: Final = "process_external"
PROCESSOR_SCOPE_VERSION: Final = "1"


def processor_authority_ref(review: UseReview) -> dict[str, Any]:
    """The exact C202 ``ArtifactRef`` of a recorded desk use review (module docstring)."""
    return {
        "id": review.evaluation.id,
        "version": PROCESSOR_SCOPE_VERSION,
        "kind": USE_SCOPE_KIND,
        "schema_version": E201_VERSION,
        "digest": body_sha256(review.scope),
    }


class DeskProcessorAuthority:
    def __init__(self, desk: CandidateAdmission) -> None:
        self.desk = desk

    def judge(self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime) -> str:
        if ref.get("kind") != USE_SCOPE_KIND:
            return "processor_wrong_kind"
        review = self.desk.review(realm, str(ref.get("id")))
        if review is None or review.tenant_id != tenant_id:
            return "processor_unknown"
        if dict(ref) != processor_authority_ref(review):
            return "processor_not_exact"
        act = review.scope.get("act")
        if act != PROCESSOR_ACT:
            return f"processor_act_{act}"
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            raise ConfigurationRefusal("unavailable", "policy_service_unavailable")
        return "permit" if outcome.result == "permit" else f"processor_{outcome.result}"
