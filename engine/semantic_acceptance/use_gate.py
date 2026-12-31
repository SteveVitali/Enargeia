"""The kernel's current-use gate over the one use-policy evaluator (D-DATA02A-2; ADR-285 §7).

An F1 policy binding quotes an evaluation. It does not state the request that was evaluated: which
native fields of which resource, in which dependency roles, with how complete a lineage and for
which purpose class. Whoever recorded the evaluation did, so the gate asks for that exact record
and evaluates the same request again, now. It never builds a request from the binding.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from engine.admission import CandidateAdmission
from engine.codec import CodecError, encode
from engine.control import CurrentControl
from engine.use_policy import Evaluation, PolicySource, UseRequest, evaluate_use


@dataclass(frozen=True, slots=True)
class RecordedUse:
    """One recorded evaluation and the exact request it answered."""

    evaluation: Evaluation
    request: UseRequest


class RecordedUses(Protocol):
    def recorded(self, tenant_id: str, evaluation_id: str) -> RecordedUse | None:
        """The tenant's recorded evaluation. ``None``: absent, or another tenant's."""
        ...


@dataclass(frozen=True, slots=True)
class ReviewedUses:
    """The use reviews the admission desk recorded."""

    desk: CandidateAdmission
    realm: str

    def recorded(self, tenant_id: str, evaluation_id: str) -> RecordedUse | None:
        review = self.desk.review(self.realm, evaluation_id)
        if review is None or review.tenant_id != tenant_id:
            return None
        return RecordedUse(review.evaluation, review.request)


@dataclass(frozen=True, slots=True)
class PolicyUseGate:
    """The ``UseGate``. F1 names no control scope, so ``scope_id`` is not judged here: the kernel
    compares each binding's epoch with its scope's stored one."""

    policy: PolicySource
    control: CurrentControl
    uses: RecordedUses

    def judge(
        self, binding: Mapping[str, Any], scope_id: str, tenant_id: str, now: datetime
    ) -> bool | None:
        quoted, act = binding["f1_evaluation"], binding["gate_act"]
        found = self.uses.recorded(tenant_id, quoted["id"])
        if type(found) is not RecordedUse:
            return None
        recorded, request = found.evaluation, found.request
        if not recorded.sealed or request.tenant_id != tenant_id:
            return None
        if not _same(quoted, recorded.to_json()) or recorded.act != act:
            return False
        if request.scope.act != act or recorded.result != "permit" or now >= recorded.valid_until:
            return False
        current = evaluate_use(request, self.policy, self.control, now)
        if not isinstance(current, Evaluation):
            return None
        return (
            current.result == "permit"
            and current.authority_id == recorded.authority_id
            and current.epoch == recorded.epoch == binding["current_policy_epoch_at_gate"]
            and _permits(current) == _permits(recorded)
        )


def _permits(evaluation: Evaluation) -> tuple[object, ...]:
    """What the permit is for: its projection (whose ID is each evaluation's own) and notices."""
    projection = evaluation.projection
    held = None if projection is None else (projection.included, projection.omitted)
    return held, tuple(evaluation.record["required_notice_refs"])


def _same(stated: Mapping[str, Any], recorded: Mapping[str, Any]) -> bool:
    try:
        return encode(dict(stated)) == encode(dict(recorded))
    except CodecError:
        return False
