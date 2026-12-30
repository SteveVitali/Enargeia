"""The independent readout lock's rules (SP-LOCK, EVAL02C; ADR-254): pure checks over recorded
state. ``EvaluationRuns.lock_readout`` and ``invalidate`` run them under the registry's lock and
record nothing until every one has passed.

A lock never computes a metric: it checks that the trusted readout is exactly the recorded one
(its digest and its embedded protocol's digest recomputed) and that each metric result is bound to
its frozen estimand, role, design, estimator, interval plan and opportunities
(``metric_problems``). Values, weights and bounds stay ``estimation``'s.

Every member of a request is resolved against its owner's current record, never taken as stated:

* the branch (``lock_branch``) comes from the run's stored charter version, never from the request;
* the candidate, study protocol, readouts and rubric are compared with the recorded evaluation,
  charter, run, readout and frozen frame;
* independence is the recorded authorship (``barred_reviewers``) of the run, charter, study and
  milestone protocols, metric policy, labels, adjudications and arms;
* the reviewer's standing is the appointment owner's answer now for the charter's own
  ``reviewer_role``;
* the impact, the remaining obligations, an invalidation's basis and a milestone readout are owned
  outside this package, so ``LockEvidence`` answers for them (``None``, or no owner: 503).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final, Literal

from engine.evaluation_design import PROTOCOL_KIND, EvaluationDesigns, digest_of, same

from .documents import ref_key
from .records import EvidenceRole, LockEvidence, RunArtifacts, RunRefusal
from .states import ArmOutcome, CharterState, ReadoutLock, Recorded, RunState
from .vocabulary import DESCRIPTIVE_ROLES, E201, READOUT_KIND

Branch = Literal["milestone", "protocol", "legacy"]
LOCKING_DECISION: Final = "approve"


@dataclass(frozen=True, slots=True)
class LockRequest:
    """One decoded lock request: the E201 ``ReviewInput`` and, as submitted, the study and
    milestone members of its branch (``None``: the request had none)."""

    review: Mapping[str, Any]
    study_protocol_ref: Mapping[str, Any] | None = None
    study_readout_ref: Mapping[str, Any] | None = None
    milestone_protocol_ref: Mapping[str, Any] | None = None
    milestone_readout_ref: Mapping[str, Any] | None = None
    study_role: str | None = None


def lock_branch(charter: Mapping[str, Any]) -> Branch:
    """The lock branch the stored charter version selects (SP-LOCK ``input_projection``)."""
    if charter.get("milestone_protocol_ref") is not None:
        return "milestone"
    return "protocol" if charter.get("study_protocol_ref") is not None else "legacy"


def _wire(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def check_branch(request: LockRequest, charter: Mapping[str, Any], run: RunState) -> None:
    """The request has exactly the members its stored branch requires, equal to the stored
    ones: a legacy ``ReviewInput`` never locks a protocol run, and an unbound run takes none."""
    branch = lock_branch(charter)
    milestone = (
        request.milestone_protocol_ref, request.milestone_readout_ref, request.study_role
    )  # fmt: skip
    if branch == "milestone":
        if any(member is None for member in milestone):
            raise RunRefusal("conflict", "milestone_lock_required")
        if not same(request.milestone_protocol_ref, charter["milestone_protocol_ref"]):
            raise RunRefusal("conflict", "milestone_protocol_mismatch", "/milestone_protocol_ref")
        if request.study_role != run.request.body.get("milestone_role"):
            raise RunRefusal("conflict", "milestone_role_differs", "/study_role")
    elif any(member is not None for member in milestone):
        raise RunRefusal("conflict", "milestone_protocol_required", "/milestone_protocol_ref")
    study = (request.study_protocol_ref, request.study_readout_ref)
    if charter.get("study_protocol_ref") is not None:
        if any(member is None for member in study):
            raise RunRefusal("conflict", "study_protocol_lock_required")
    elif any(member is not None for member in study):
        raise RunRefusal("conflict", "study_protocol_not_charter", "/study_protocol_ref")


def check_identity(
    request: LockRequest, charter: Mapping[str, Any], run: RunState, outcome: ArmOutcome,
    rubric: Mapping[str, Any], known: Sequence[Mapping[str, Any]],
) -> None:  # fmt: skip
    """The request names exactly this evaluation, its protocol, its trusted readout and the frozen
    rubric. ``known``: every recorded readout ref of the tenant, so a ref to another evaluation's
    readout is a conflict (409) and one that resolves to nothing is absent (404)."""
    review = request.review
    if not same(review["candidate_ref"], outcome.binding.ref):
        raise RunRefusal("conflict", "candidate_not_evaluation", "/candidate_ref")
    if not same(review["rubric_ref"], rubric):
        raise RunRefusal("conflict", "rubric_differs", "/rubric_ref")
    readout = outcome.head_readout
    cited = list(review["readout_refs"])
    if readout is None:
        if cited:
            raise RunRefusal("conflict", "readout_not_evaluation", "/readout_refs")
        return
    document = readout.body["document"]
    for stored in (
        charter["study_protocol_ref"],
        run.request.body.get("study_protocol_ref"),
        document["study_protocol_ref"],
    ):
        if not same(request.study_protocol_ref, stored):
            raise RunRefusal("conflict", "study_protocol_mismatch", "/study_protocol_ref")
    if not same(request.study_readout_ref, readout.ref):
        if any(same(request.study_readout_ref, ref) for ref in known):
            raise RunRefusal("conflict", "study_readout_mismatch", "/study_readout_ref")
        raise RunRefusal("absent", "study_readout_unresolved", "/study_readout_ref")
    if len(cited) != 1 or not same(cited[0], readout.ref):
        raise RunRefusal("conflict", "readout_not_evaluation", "/readout_refs")


def check_readout(run: RunState, outcome: ArmOutcome) -> None:
    """The readout is the trusted one, whole: its digest and its embedded protocol's digest are
    recomputed, it names this charter, run and binding, and its metrics implement the frozen
    estimands (``metric_problems``)."""
    readout = outcome.head_readout
    if readout is None:
        return
    document, ref = readout.body["document"], readout.ref
    protocol = document["study_protocol_ref"]
    whole = digest_of(PROTOCOL_KIND, protocol["id"], protocol["version"], document["protocol"])
    if whole != protocol["digest"]:
        raise RunRefusal("conflict", "protocol_body_differs", "/study_protocol_ref")
    if digest_of(READOUT_KIND, ref["id"], ref["version"], document) != ref["digest"]:
        raise RunRefusal("conflict", "readout_body_differs", "/study_readout_ref")
    for member, stored in (
        ("charter_ref", run.charter_ref),
        ("run_ref", run.request.ref),
        ("c202_evaluation_binding_ref", outcome.binding.ref),
        ("frame_ref", run.request.body["frame_ref"]),
        ("split_manifest_ref", run.request.body["split_manifest_ref"]),
    ):
        if not same(document[member], stored):
            raise RunRefusal("conflict", f"readout_mismatch:{member}", "/study_readout_ref")
    problems = metric_problems(document)
    if problems:
        raise RunRefusal("conflict", f"readout_not_frozen:{problems[0]}", "/study_readout_ref")


def metric_problems(document: Mapping[str, Any]) -> list[str]:
    """Where a readout's metric results depart from its frozen protocol, structurally: one result
    per estimand in order; the estimand's role, design and estimator; only the frozen rows of that
    role and design; the estimand's own interval plan; an unknown outcome never a point estimate
    and never eligible; an inconclusive result with a reason and an eligible one with none."""
    protocol = document["protocol"]
    estimands, metrics = protocol["estimands"], document["metrics"]
    if [m["estimand_id"] for m in metrics] != [e["estimand_id"] for e in estimands]:
        return ["estimands"]
    if document["look_id"] not in {look["look_id"] for look in protocol["stopping"]["looks"]}:
        return ["look_id"]
    problems: list[str] = []
    for metric, estimand in zip(metrics, estimands, strict=True):
        name = str(estimand["estimand_id"])
        for member in ("analytic_role", "sampling_design_id", "estimator"):
            if metric[member] != estimand[member]:
                problems.append(f"{member}:{name}")
        rows = {
            row["opportunity_id"]
            for row in protocol["opportunities"]
            if row["analytic_role"] == estimand["analytic_role"]
            and row["sampling_design_id"] == estimand["sampling_design_id"]
        }
        used, unknown = metric["opportunity_ids"], metric["unknown_outcome_ids"]
        if len(set(used)) != len(used) or not set(used) <= rows or not set(unknown) <= set(used):
            problems.append(f"opportunity_ids:{name}")
        plans, index = protocol["interval_plans"], metric["interval_plan_index"]
        if index >= len(plans) or plans[index]["estimand_id"] != name:
            problems.append(f"interval_plan_index:{name}")
        reasons, disposition = metric["reason_codes"], metric["disposition"]
        clean = reasons == ["none"]
        if unknown and (metric["estimate"] is not None or disposition == "eligible_scoped"):
            problems.append(f"unknown_outcome_ids:{name}")
        if (disposition == "eligible_scoped" and not clean) or (
            disposition == "inconclusive" and clean
        ):
            problems.append(f"disposition:{name}")
        if disposition == "eligible_scoped" and estimand["analytic_role"] in DESCRIPTIVE_ROLES:
            problems.append(f"analytic_role:{name}")
    return problems


def barred_reviewers(
    designs: EvaluationDesigns, artifacts: RunArtifacts, realm: str, run: RunState,
    charter: CharterState,
) -> frozenset[str]:  # fmt: skip
    """Everyone who authored what a lock reviews, from the recorded versions only: the run, any
    version of its charter, its study and milestone protocols and its metric policy
    (``author_can_lock`` is false), any label or adjudication of the frame's opportunities, and
    each arm (its owner's word; unknown identity 503)."""
    tenant = run.tenant_id
    barred = {run.request.author_id} | {v.author_id for v in charter.versions}
    bound = charter.version(str(run.charter_ref["version"]))
    assert bound is not None
    for member in ("study_protocol_ref", "milestone_protocol_ref", "metric_policy_ref"):
        cited = bound.body.get(member)
        if cited is None:
            continue
        record = designs.record(realm, str(cited["id"]), tenant_id=tenant)
        if record is None:
            raise RunRefusal("unavailable", f"authorship_unknown:{member}")
        barred |= {v.author_id for v in record.versions}
    frame = designs.record(realm, str(run.request.body["frame_ref"]["id"]), tenant_id=tenant)
    if frame is None:
        raise RunRefusal("unavailable", "authorship_unknown:frame_ref")
    for label in designs.labels_in(realm, frame):
        barred |= {v.author_id for v in label.versions}
        barred |= {str(d["actor_id"]) for d in label.decisions}
    for arm in run.request.body["arm_refs"]:
        found = artifacts.arm(realm, tenant, arm)
        if found is None:
            raise RunRefusal("unavailable", f"arm_identity_unknown:{arm['id']}")
        barred |= found.author_ids
    return frozenset(barred)


def reviewer_appointed(
    designs: EvaluationDesigns, realm: str, tenant_id: str, reviewer: str,
    charter: Mapping[str, Any], rubric: Mapping[str, Any], now: datetime,
) -> bool:  # fmt: skip
    """Whether the appointment owner says ``reviewer`` holds the charter's ``reviewer_role`` for
    the frozen rubric now (unknown: 503; a role label never appoints anyone)."""
    standing = designs.authorities.judge(
        realm, tenant_id, reviewer, str(charter["reviewer_role"]), None, rubric, now
    )
    if standing is None:
        raise RunRefusal("unavailable", "reviewer_authority_unknown")
    return standing == "appointed"


def evidence_resolves(
    evidence: LockEvidence | None, realm: str, tenant_id: str, role: EvidenceRole,
    ref: Mapping[str, Any], evaluation: Mapping[str, Any],
) -> bool:  # fmt: skip
    """The owner's word on one item in the role it is cited in (no owner or no answer: 503)."""
    answer = None
    if evidence is not None:
        answer = evidence.resolves(realm, tenant_id, role, ref, evaluation)
    if answer is None:
        raise RunRefusal("unavailable", f"{role}_authority_unknown")
    return answer is True


def require_evidence(
    evidence: LockEvidence | None, realm: str, tenant_id: str, role: EvidenceRole,
    cited: Sequence[tuple[str, Mapping[str, Any]]], evaluation: Mapping[str, Any],
) -> None:  # fmt: skip
    """Every cited item is exact and resolved by its owner (404 otherwise)."""
    for pointer, ref in cited:
        if ref.get("version") is None or ref.get("digest") is None:
            raise RunRefusal("invalid", "unversioned_ref", pointer)
        if not evidence_resolves(evidence, realm, tenant_id, role, ref, evaluation):
            raise RunRefusal("absent", f"{role}_unresolved", pointer)


def next_readout(readout: Recorded | None, changes: Mapping[str, Any], actor: str,
                 now: datetime, command_id: str) -> Recorded | None:  # fmt: skip
    """The next immutable version of a readout with only ``changes`` (its lock or invalidation
    members) different; the earlier version stays as recorded."""
    if readout is None:
        return None
    stored = readout.document()
    document = {**stored["document"], **copy.deepcopy(dict(changes))}
    identifier, version = str(readout.ref["id"]), str(int(readout.ref["version"]) + 1)
    digest = digest_of(READOUT_KIND, identifier, version, document)
    ref = {"schema_uri": E201, "kind": READOUT_KIND, "id": identifier, "version": version,
           "digest": digest}  # fmt: skip
    return Recorded(ref, {**stored, "document": document}, actor, now, command_id)


def locked_members(review: Recorded) -> dict[str, Any]:
    """The members a lock sets on the readout; its metrics and eligibility stay as produced."""
    return {
        "locked": True, "locked_by": review.author_id, "locked_at": _wire(review.at),
        "lock_review_ref": dict(review.ref),
    }  # fmt: skip


def invalidated_members(control: Recorded) -> dict[str, Any]:
    """The members an invalidation sets on the readout; a historical lock is preserved."""
    return {"current_eligibility": "invalidated", "invalidation_refs": [dict(control.ref)]}


def lock_omissions(outcome: ArmOutcome) -> list[str]:
    """What a served lock must keep saying: it is not a pass, and the duties still owed."""
    lock: ReadoutLock | None = outcome.lock
    if lock is None:
        return []
    named = [f"lock_pending:{state}" for state in lock.pending]
    eligibility = "legacy_descriptive"
    if lock.readout is not None:
        eligibility = str(lock.readout.body["document"]["current_eligibility"])
    if eligibility != "eligible_scoped":
        named.append(f"locked_without_pass:{eligibility}")
    for ref in sorted(lock.review.body["remaining_obligation_refs"], key=ref_key):
        named.append(f"remaining_obligation:{ref['kind']}:{ref['id']}")
    return named
