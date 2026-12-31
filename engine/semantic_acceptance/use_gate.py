"""The kernel's current-use gate over the one use-policy evaluator (D-DATA02A-2; ADR-285 §7,
corrected by ADR-286 §§1-2).

An F1 policy binding quotes an evaluation. It does not state the request that was evaluated: which
native fields of which resource, in which dependency roles, with how complete a lineage and for
which purpose class. Whoever recorded the evaluation did, so the gate asks for that exact record
and evaluates the same request again, now. It never builds a request from the binding.

An evaluation counts only inside its own window. The new one must answer as the recorded one did:
the same scope, lineage, decisions, notices and projected fields, at the same authority and epoch.
A binding also names the retention policy its content is kept under. The governing decisions and
the field policies must name that policy. F1 gives its ID only, so the recorded use states the
exact version its content may be stored under.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.admission import CandidateAdmission
from engine.codec import CodecError, encode
from engine.control import CurrentControl
from engine.semantic_rules import plain
from engine.use_policy import (
    Evaluation,
    PolicySource,
    RecordVersion,
    UseRequest,
    evaluate_use,
    parse_time,
)

# What names or times one evaluation. Every other member is its answer.
_OWN: Final = frozenset({"id", "evaluated_at", "valid_until", "allowed_projection_ref"})


@dataclass(frozen=True, slots=True)
class RecordedUse:
    """One recorded evaluation and the exact request it answered. ``retention``: the exact
    retention policy its content may be stored under (``None``: nobody stated its version)."""

    evaluation: Evaluation
    request: UseRequest
    retention: RecordVersion | None = None


class RecordedUses(Protocol):
    def recorded(self, tenant_id: str, evaluation_id: str) -> RecordedUse | None:
        """The tenant's recorded evaluation. ``None``: absent, or another tenant's."""
        ...


@dataclass(frozen=True, slots=True)
class ReviewedUses:
    """The use reviews the admission desk recorded. A review states no retention version, so a
    ``store`` use found here stays unknown (D-DATA02D-5)."""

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
        if not _same(quoted, recorded.to_json()):
            return False
        if recorded.act != act or recorded.result != "permit":
            return False
        if not parse_time(quoted["evaluated_at"]) <= now < recorded.valid_until:
            return False  # not made yet, or past its own end
        current = evaluate_use(request, self.policy, self.control, now)
        if not isinstance(current, Evaluation):
            return None
        if (
            not _same(_answer(current), _answer(recorded))
            or current.authority_id != recorded.authority_id
            or current.epoch != binding["current_policy_epoch_at_gate"]
        ):
            return False
        return self._retained(binding, current, request, found.retention)

    def _retained(
        self, binding: Mapping[str, Any], current: Evaluation, request: UseRequest,
        exact: RecordVersion | None,
    ) -> bool | None:  # fmt: skip
        """Whether the content may be kept under the policy ``binding`` names."""
        named = RecordVersion.from_json(binding["retention_ref"])
        policy = self.policy.snapshot()
        if policy is None or policy.epoch != current.epoch:
            return None  # the policy moved while it was judged
        decisions = [RecordVersion.from_json(d) for d in current.record["decision_versions"]]
        stated = {policy.decisions[d].decision.raw["retention_policy_ref"] for d in decisions}
        for field_policy in request.scope.field_policy_versions:
            stated.add(policy.field_policies[field_policy].raw["retention_ref"])
        if stated != {named.id} or exact not in (None, named):
            return False
        return None if exact is None and binding["gate_act"] == "store" else True


def _answer(evaluation: Evaluation) -> dict[str, Any]:
    """What ``evaluation`` says, whichever evaluation it is."""
    answer = {k: v for k, v in evaluation.to_json().items() if k not in _OWN}
    if (projection := evaluation.projection) is not None:
        answer["included"] = [
            [resource.to_json(), name, policy.to_json()]
            for resource, name, policy in projection.included
        ]
        answer["omitted"] = [[r.to_json(), name] for r, name in projection.omitted]
    return answer


def _same(stated: Mapping[str, Any], recorded: Mapping[str, Any]) -> bool:
    try:
        return encode(plain(stated)) == encode(plain(recorded))
    except CodecError:
        return False
