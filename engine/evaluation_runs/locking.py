"""The independent readout lock's rules (SP-LOCK, EVAL02C; ADR-254): pure checks over recorded
state. ``EvaluationRuns.lock_readout`` and ``invalidate`` run them under the registry's lock and
record nothing until every one has passed.

A lock never computes a metric: it checks that the trusted readout is exactly the recorded one
(its digest and its embedded protocol's digest recomputed) and that each metric result is bound to
its frozen estimand, role, design, estimator, interval plan, opportunities, denominator and
independent groups, over the stored rows (``metric_problems``). The groups are the design owner's
(``independent_groups``, ADR-263), so a readout counted by any other rule is refused, never read
again under this one. A lock already recorded on such a readout stays recorded; a read of it names
that and withholds what the rule does not allow (``earlier_counts``, ``without_earlier_bounds``;
ADR-264 §2). The numerator, the estimate, the bounds and the
missing-power judgment stay ``estimation``'s word (ADR-256 §6).

Every member of a request is resolved against its owner's current record, never taken as stated:

* the branch (``lock_branch``) comes from the run's stored charter version, never from the request;
* the candidate, study protocol, readouts and rubric are compared with the recorded evaluation,
  charter, run, readout and frozen frame;
* independence is the recorded authorship (``barred_reviewers``) of the run, charter, study and
  milestone protocols, the frozen frame and every input it froze, labels, adjudications and arms;
* the reviewer's standing is the appointment owner's answer now for the charter's own
  ``reviewer_role``;
* the impact, the remaining obligations, an invalidation's basis and a milestone readout are owned
  outside this package, so ``LockEvidence`` answers for them (``None``, no owner, or an owner
  that raises: 503). A lock binds the exact milestone readout version it cites: a later version
  alone never ends it, a withdrawn one does.

Only a definite answer its owner's contract declares can end a lock, and only as of an instant no
earlier than the lock and than what the end rests on (ADR-257 §1, §2); anything else is 503.
"""

from __future__ import annotations

import copy
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final, Literal

from engine.evaluation_design import (
    PROTOCOL_KIND,
    DesignRefusal,
    EvaluationDesigns,
    StudyGroups,
    content_digest,
    digest_of,
    same,
)

from .documents import ref_key
from .estimation import RELEASED, bound_allowed, counted_groups, exact, number, plans_of, rows_of
from .records import (
    ArmBinding,
    EvidenceRole,
    EvidenceStanding,
    LockEvidence,
    RunArtifacts,
    RunRefusal,
    answered,
)
from .states import ArmOutcome, CharterState, ReadoutLock, Recorded, RunState
from .vocabulary import DESCRIPTIVE_ROLES, E201, READOUT_KIND, REASON_CODES

Branch = Literal["milestone", "protocol", "legacy"]
LOCKING_DECISION: Final = "approve"
OMISSION_MAX: Final = 256  # E201 ``ResourceState.omissions`` items
EARLY_INSTANT: Final = "instant_before_record"
# A served lock whose readout was counted or bounded by an earlier rule of independent groups, by
# estimand (ADR-264 §2).
EARLIER_COUNT: Final = "lock_counted_by_earlier_rule:"
_GROUP_PROBLEMS: Final = ("independent_group_count", "confidence")
_STANDINGS: Final = ("current", "superseded", "absent")
_WEIGHTED: Final = frozenset({"hajek_ipw_ratio", "horvitz_thompson_total"})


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


def independent_groups(
    designs: EvaluationDesigns, realm: str, tenant_id: str, protocol_ref: Mapping[str, Any]
) -> StudyGroups:
    """The independent groups of an exact study protocol by the design owner's one read. No answer
    is unknown (503): a count is never made up here."""
    try:
        found = designs.study_groups(realm, protocol_ref, tenant_id=tenant_id)
    except DesignRefusal:
        found = None
    if found is None:
        raise RunRefusal("unavailable", "independent_groups_unavailable")
    return found


def check_readout(
    designs: EvaluationDesigns, realm: str, run: RunState, outcome: ArmOutcome
) -> None:
    """The readout is the trusted one, whole: its digest and its embedded protocol's digest are
    recomputed, it names this charter, run and binding, and its metrics implement the frozen
    estimands over the protocol's independent groups (``metric_problems``)."""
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
    problems = _recorded_problems(designs, realm, run.tenant_id, outcome, document)
    if problems:
        raise RunRefusal("conflict", f"readout_not_frozen:{problems[0]}", "/study_readout_ref")


def _recorded_problems(
    designs: EvaluationDesigns, realm: str, tenant_id: str, outcome: ArmOutcome,
    document: Mapping[str, Any],
) -> list[str]:  # fmt: skip
    """``metric_problems`` of a recorded readout over its protocol's groups and stored rows."""
    buckets = {str(row["opportunity_id"]): str(row["bucket"]) for row in outcome.accounting["rows"]}
    groups = independent_groups(designs, realm, tenant_id, document["study_protocol_ref"])
    return metric_problems(document, groups, buckets)


def earlier_counts(
    designs: EvaluationDesigns, realm: str, tenant_id: str, outcome: ArmOutcome
) -> list[str]:
    """``EARLIER_COUNT`` and the estimand, for each result of a locked readout whose group count or
    confidence bound the rule in force does not give (none: no lock, or no study protocol)."""
    readout = outcome.head_readout
    if outcome.lock is None or readout is None:
        return []
    found = _recorded_problems(designs, realm, tenant_id, outcome, readout.body["document"])
    parted = [problem.partition(":") for problem in found]
    names = [name for member, _, name in parted if member in _GROUP_PROBLEMS]
    return [f"{EARLIER_COUNT}{name}" for name in dict.fromkeys(names)]


def without_earlier_bounds(document: dict[str, Any], reasons: Collection[str]) -> dict[str, Any]:
    """The served copy of a readout ``earlier_counts`` names (in ``reasons``): those results have no
    confidence bound and are not eligible, and nor is the readout. The recorded version is
    untouched and nothing is counted again; the recorded group count stays, named as what it is."""
    named = {r.removeprefix(EARLIER_COUNT) for r in reasons if r.startswith(EARLIER_COUNT)}
    for metric in document["metrics"]:
        if metric["estimand_id"] not in named:
            continue
        metric["confidence_lower"] = metric["confidence_upper"] = None
        if metric["disposition"] == "eligible_scoped":
            metric["disposition"] = "inconclusive"
            held = {*metric["reason_codes"], "invalid_sampling_design"} - {"none"}
            metric["reason_codes"] = [code for code in REASON_CODES if code in held]
    if named and document["current_eligibility"] == "eligible_scoped":
        document["current_eligibility"] = "inconclusive"
    return document


def metric_problems(
    document: Mapping[str, Any], groups: StudyGroups, buckets: Mapping[str, str] | None = None
) -> list[str]:
    """Where a readout's metric results depart from its frozen protocol, structurally: one result
    per estimand in order; the estimand's role, design and estimator; only the frozen rows of that
    role and design; the estimand's own interval plan; an unknown outcome never a point estimate
    and never eligible; an inconclusive result with a reason and an eligible one with none; and
    the stored rows (``_row_problems``; ``buckets``: each opportunity's recorded accounting)."""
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
        frozen = rows_of(protocol, estimand)
        rows = {row["opportunity_id"] for row in frozen}
        used, unknown = metric["opportunity_ids"], metric["unknown_outcome_ids"]
        if len(set(used)) != len(used) or not set(used) <= rows or not set(unknown) <= set(used):
            problems.append(f"opportunity_ids:{name}")
        plans = plans_of(protocol, name)
        if metric["interval_plan_index"] not in plans:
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
        rowwise = _row_problems(metric, estimand, frozen, plans, buckets, groups)
        problems += [f"{member}:{name}" for member in rowwise]
    return problems


def _row_problems(
    metric: Mapping[str, Any], estimand: Mapping[str, Any], frozen: Sequence[Mapping[str, Any]],
    plans: Mapping[int, Mapping[str, Any]], buckets: Mapping[str, str] | None,
    groups: StudyGroups,
) -> list[str]:  # fmt: skip
    """The members of one metric result the stored rows alone settle: every frozen row counted
    (only a coding over released outputs may leave one out, and then exactly the unreleased
    ones); the unknown outcomes; the independent groups (the fewest any of the estimand's plans
    counts); the denominator over the frozen weights; no estimate without a denominator or with an
    unknown, and always one otherwise; the identification bounds in order and equal to the estimate;
    no confidence bound that some plan of the estimand does not allow (``bound_allowed``)."""
    coding, problems = str(estimand["outcome_coding"]), []
    released_only = coding == "material_error_is_one"
    used, unknown = set(metric["opportunity_ids"]), metric["unknown_outcome_ids"]
    counted = [row for row in frozen if row["opportunity_id"] in used]
    if released_only and buckets is not None:
        counted = [r for r in frozen if buckets.get(str(r["opportunity_id"])) in RELEASED]
    elif released_only and metric["independent_group_count"] == 0:
        counted = []  # nothing was released: the result names every row and counts none
    if used != {row["opportunity_id"] for row in (counted if released_only else ()) or frozen}:
        problems.append("opportunity_ids")
    if buckets is not None and coding in ("correct_is_one", "material_error_is_one"):
        named = {i for i in used if buckets.get(str(i)) == "unknown_truth"}
        if set(unknown) != named:
            problems.append("unknown_outcome_ids")
    _, independent = counted_groups(plans, groups, [str(r["opportunity_id"]) for r in counted])
    if metric["independent_group_count"] != independent:
        problems.append("independent_group_count")
    weights = [row["analysis_weight"] for row in counted]
    total = exact(len(counted))
    if estimand["estimator"] in _WEIGHTED:
        total = sum((exact(1 if w is None else w) for w in weights), exact(0))
    denominator = number(total) if total and coding != "numeric_measure" else None
    if metric["weighted_denominator"] != denominator:
        problems.append("weighted_denominator")
    if (metric["estimate"] is None) is not (denominator is None or bool(unknown)):
        problems.append("estimate")
    low, high = metric["identification_lower"], metric["identification_upper"]
    if denominator is None:
        identified = low is None and high is None
    else:
        settled = metric["estimate"] is None or low == metric["estimate"] == high
        identified = low is not None and high is not None and low <= high and settled
    if not identified:
        problems.append("identification")
    bounded = metric["estimate"] is not None and bound_allowed(plans, counted, independent)
    if not bounded and (metric["confidence_lower"], metric["confidence_upper"]) != (None, None):
        problems.append("confidence")
    return problems


def arm_authors(
    artifacts: RunArtifacts, realm: str, tenant_id: str, arm: Mapping[str, Any]
) -> frozenset[str]:
    """Who authored one arm, by its owner's word. No answer, a raising owner, an answer that is
    no ``ArmBinding`` or one that names nobody (or not a set of names) is unknown authorship
    (503): nothing was made by no one."""
    unknown = f"arm_identity_unknown:{arm['id']}"
    found = answered(lambda: artifacts.arm(realm, tenant_id, arm), unknown)
    if not isinstance(found, ArmBinding):
        raise RunRefusal("unavailable", unknown)
    authors: object = found.author_ids
    if not isinstance(authors, frozenset) or not authors:
        raise RunRefusal("unavailable", f"arm_authorship_unknown:{arm['id']}")
    if not all(type(a) is str and a for a in authors):
        raise RunRefusal("unavailable", f"arm_authorship_unknown:{arm['id']}")
    return found.author_ids


def barred_reviewers(
    designs: EvaluationDesigns, artifacts: RunArtifacts, realm: str, run: RunState,
    charter: CharterState,
) -> frozenset[str]:  # fmt: skip
    """Everyone who authored what a lock reviews (``reviewed_authorship``)."""
    made = reviewed_authorship(designs, artifacts, realm, run, charter)
    return frozenset(author for author, _ in made)


def reviewed_authorship(
    designs: EvaluationDesigns, artifacts: RunArtifacts, realm: str, run: RunState,
    charter: CharterState,
) -> list[tuple[str, datetime | None]]:  # fmt: skip
    """Who authored what a lock reviews and when, from the recorded versions only: the run, any
    version of its charter and of its study and milestone protocols (``author_can_lock`` is
    false), the frozen frame with every input it froze (``EvaluationDesigns.frame_authorship``,
    the list its freezer was judged by), any label or adjudication of the frame's opportunities,
    and each arm (``arm_authors``; its owner names no instant: ``None``). Two principals held by
    one person are not detected (D-EVAL02C-1)."""
    tenant = run.tenant_id
    made: list[tuple[str, datetime | None]] = [(run.request.author_id, run.request.at)]
    made += [(v.author_id, v.at) for v in charter.versions]
    bound = charter.version(str(run.charter_ref["version"]))
    assert bound is not None
    for member in ("study_protocol_ref", "milestone_protocol_ref"):
        cited = bound.body.get(member)
        if cited is None:
            continue
        record = designs.record(realm, str(cited["id"]), tenant_id=tenant)
        if record is None:
            raise RunRefusal("unavailable", f"authorship_unknown:{member}")
        made += [(v.author_id, v.recorded_at) for v in record.versions]
    frame = designs.record(realm, str(run.request.body["frame_ref"]["id"]), tenant_id=tenant)
    if frame is None:
        raise RunRefusal("unavailable", "authorship_unknown:frame_ref")
    try:
        made += designs.frame_authorship(realm, frame)
    except DesignRefusal as refusal:
        raise RunRefusal(refusal.kind, refusal.code, refusal.pointer) from None
    for label in designs.labels_in(realm, frame):
        made += [(v.author_id, v.recorded_at) for v in label.versions]
        made += [
            (str(d["actor_id"]), datetime.fromisoformat(str(d["at"]))) for d in label.decisions
        ]
    for arm in run.request.body["arm_refs"]:
        made += [(author, None) for author in arm_authors(artifacts, realm, tenant, arm)]
    return made


def reviewer_appointed(
    designs: EvaluationDesigns, realm: str, tenant_id: str, reviewer: str,
    charter: Mapping[str, Any], rubric: Mapping[str, Any], now: datetime,
) -> bool:  # fmt: skip
    """Whether the appointment owner says ``reviewer`` holds the charter's ``reviewer_role`` for
    the frozen rubric now (unknown: 503; a role label never appoints anyone)."""
    standing = designs.appointment(
        realm, tenant_id, reviewer, str(charter["reviewer_role"]), None, rubric, now
    )
    if standing is None:
        raise RunRefusal("unavailable", "reviewer_authority_unknown")
    return standing == "appointed"


def evidence_standing(
    evidence: LockEvidence | None, realm: str, tenant_id: str, role: EvidenceRole,
    ref: Mapping[str, Any], evaluation: Mapping[str, Any],
) -> EvidenceStanding:  # fmt: skip
    """The owner's word on one item in the role it is cited in (no owner, no answer, an owner that
    raises or an answer that is no standing: 503)."""
    unknown = f"{role}_authority_unknown"
    if evidence is None:
        raise RunRefusal("unavailable", unknown)
    owner = evidence
    answer = answered(lambda: owner.resolves(realm, tenant_id, role, ref, evaluation), unknown)
    if type(answer) is not str or answer not in _STANDINGS:
        raise RunRefusal("unavailable", unknown)
    return answer


def require_evidence(
    evidence: LockEvidence | None, realm: str, tenant_id: str, role: EvidenceRole,
    cited: Sequence[tuple[str, Mapping[str, Any]]], evaluation: Mapping[str, Any],
) -> None:  # fmt: skip
    """Every cited item is exact and its owner's current record (404 when it holds none, 409 when a
    later version replaced it)."""
    for pointer, ref in cited:
        if ref.get("version") is None or ref.get("digest") is None:
            raise RunRefusal("invalid", "unversioned_ref", pointer)
        standing = evidence_standing(evidence, realm, tenant_id, role, ref, evaluation)
        if standing == "absent":
            raise RunRefusal("absent", f"{role}_unresolved", pointer)
        if standing == "superseded":
            raise RunRefusal("conflict", f"{role}_superseded", pointer)


def judge_lock(
    designs: EvaluationDesigns, artifacts: RunArtifacts, evidence: LockEvidence | None, realm: str,
    run: RunState, charter: CharterState, lock: ReadoutLock, evaluation: Mapping[str, Any],
    now: datetime,
) -> tuple[list[str], list[str]]:  # fmt: skip
    """``(why the lock no longer stands, what a read of it must name besides)``, judged now: its
    reviewer has since authored something it reviewed or lost the appointment, its impact is no
    longer current, or its milestone readout was withdrawn. A newer version of that milestone
    readout alone is named, never a fall: the lock binds the exact version it cites. Every owner
    is asked; one that cannot answer refuses (503) only when no other already ended the lock.

    ``now`` is the caller's word: a clock can step back and a list judges its rows at one instant.
    Before the lock was recorded nothing about it can be judged (503), and an authorship ends it
    only as of an instant at which it was recorded (ADR-257 §1)."""
    if now < lock.review.at:
        raise RunRefusal("unavailable", EARLY_INSTANT)
    tenant, reviewer = run.tenant_id, lock.review.author_id
    bound = charter.version(str(run.charter_ref["version"]))
    assert bound is not None
    rubric, impact = lock.review.body["rubric_ref"], lock.review.body["impact_ref"]
    aggregate = lock.milestone_readout_ref

    def standing(role: EvidenceRole, ref: Mapping[str, Any]) -> str:
        return evidence_standing(evidence, realm, tenant, role, ref, evaluation)

    def independent() -> str | None:
        made = reviewed_authorship(designs, artifacts, realm, run, charter)
        instants = [at for author, at in made if author == reviewer]
        if instants and all(at is not None and now < at for at in instants):
            raise RunRefusal("unavailable", EARLY_INSTANT)
        return "lock_reviewer_not_independent" if instants else None

    def appointed() -> str | None:
        held = reviewer_appointed(designs, realm, tenant, reviewer, bound.body, rubric, now)
        return None if held else "lock_reviewer_not_appointed"

    def impact_current() -> str | None:
        return None if standing("impact", impact) == "current" else "lock_impact_not_current"

    def aggregate_held() -> str | None:
        if aggregate is None:
            return None
        found = standing("milestone_readout", aggregate)
        if found == "superseded":
            named.append("lock_milestone_readout_superseded")
        return "lock_milestone_readout_not_current" if found == "absent" else None

    named: list[str] = []
    reasons: list[str] = []
    unknown: RunRefusal | None = None
    for judge in (independent, appointed, impact_current, aggregate_held):
        try:
            reason = judge()
        except RunRefusal as refusal:
            unknown = unknown or refusal
            continue
        if reason is not None:
            reasons.append(f"invalidated:{reason}")
    if unknown is not None and not reasons:
        raise unknown
    return reasons, named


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


def bounded_omission(text: str) -> str:
    """``text`` within the wire's limit: a longer one keeps its start and ends with the digest of
    the whole, so two different ones never read alike."""
    if len(text) <= OMISSION_MAX:
        return text
    suffix = f"#{content_digest([text])[:16]}"
    return text[: OMISSION_MAX - len(suffix)] + suffix


def obligation_name(ref: Mapping[str, Any]) -> str:
    """One owed duty: its kind, ID and version and, always whole, a digest of the complete ref
    (the complete refs are in the evaluation's history)."""
    suffix = f"@{ref['version']}"
    if len(suffix) > 64:
        suffix = suffix[:63] + "~"
    suffix += f"#{content_digest(list(ref_key(ref)))[:16]}"
    name = f"remaining_obligation:{ref['kind']}:{ref['id']}"
    return name[: OMISSION_MAX - len(suffix)] + suffix


def act_reasons(outcome: ArmOutcome) -> list[str]:
    """The recorded reasons of the evaluation's lock and invalidation, as given (a long one is
    cut to the wire's limit; the record keeps it whole)."""
    named = [] if outcome.lock is None else [f"lock_reason:{outcome.lock.reason}"]
    if outcome.invalidation is not None:
        named.append(f"invalidation_reason:{outcome.invalidation.reason}")
    return [bounded_omission(text) for text in named]


def owed_obligations(*outcomes: ArmOutcome) -> list[Mapping[str, Any]]:
    """The duties locked evaluations still owe, each once: those a lock names, then those only an
    ended lock it replaced named. A replacement discharges nothing (ADR-257 §3)."""
    locks = [k for o in outcomes for k in (o.lock, *o.former_locks) if k is not None]
    owed: dict[tuple[str, ...], Mapping[str, Any]] = {}
    for lock in locks:
        for ref in lock.review.body["remaining_obligation_refs"]:
            owed.setdefault(ref_key(ref), ref)
    return list(owed.values())


def lock_omissions(outcome: ArmOutcome, reasons: Collection[str] = ()) -> list[str]:
    """What a served lock must keep saying: it is not a pass, whatever eligibility the readout it
    locked was stored with, and the duties still owed, a replaced lock's included. ``reasons``: what
    the read names already; an eligibility that rests on an earlier count (``earlier_counts``) is
    not repeated."""
    lock: ReadoutLock | None = outcome.lock
    if lock is None:
        return []
    named = [f"lock_pending:{state}" for state in lock.pending]
    eligibility = "legacy_descriptive"
    if lock.readout is not None:
        eligibility = str(lock.readout.body["document"]["current_eligibility"])
        if eligibility == "eligible_scoped" and any(r.startswith(EARLIER_COUNT) for r in reasons):
            eligibility = "inconclusive"
    named.append(f"locked_without_pass:{eligibility}")
    owed = sorted(owed_obligations(outcome), key=ref_key)
    return [bounded_omission(text) for text in named] + [obligation_name(ref) for ref in owed]
