"""The sole review-decision book: independent, exact, typed semantic review decisions.

``ReviewDecisionBook.record`` checks one reviewer's E201 ``ReviewInput`` and appends one C202
``SemanticReviewDecision``. The checks, in order, each refusing before any change:

1. the decision is representable (``approve`` -> ``reviewed``, ``reject`` -> ``reject``,
   ``request_changes`` -> ``needs_evidence``; ``abstain`` records no decision and is refused);
2. the candidate, rubric, readouts and impact are exact references (version and digest);
3. the candidate's kind has a registered target (else ``unavailable``: an unlanded kind);
4. the reviewer's current grant holds the kind's own permission;
5. the target knows the candidate (else ``absent``) and the cited version is its current one
   (else ``conflict``: a changed artifact);
6. the reviewer did not author it where independence is required (``forbidden``);
7. the cited rubric is exactly the kind's published rubric;
8. every cited rubric, readout and impact is available evidence of this review in the role it was
   cited in (``EVIDENCE_ROLES``);
9. the kind's own validator finds nothing;
10. this reviewer has not already decided this exact candidate version in this realm and tenant
    (a changed mind needs a new candidate version; ADR-139 §6), and, for a target that declares
    ``single_decision`` (one decision per version), nobody has (``candidate_already_decided``,
    checked under the book's lock so two concurrent reviews record one; ADR-179 §6);
11. the decision document is a C202 ``SemanticReviewDecision`` under the one schema validator.

The target's answers are checked, never trusted: the subject's ``ArtifactRef`` must name exactly the
current candidate, and each evidence ``ArtifactRef`` exactly the cited item (kind, id, version,
digest), else ``unavailable`` (``review_target_invalid``: the kind's owner answered wrongly);
closed members and the digest pattern are the schema's (step 11, ``decision_schema_invalid``).
The recorded decision's reviewer, authority, independence, time and identity are the server's,
never the request's; ``canonical_activation`` is always false (a review is not an activation).
Its identity is the sole codec's ``logical-artifact/1`` digest of the body without
``/artifact/digest`` (the C202 logical subject). In-process, append-only (D-DISC01A-3).
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any, Final

from engine.codec import owner_digest
from engine.schemas import C202, InstanceError, schema_validator

from .targets import EvidenceRole, Locator, ReviewSubject, ReviewTargets

C202_SCHEMA: Final = C202.uri
DECISION_FRAGMENT: Final = "/$defs/SemanticReviewDecision"
DECISION_SCHEMA: Final = C202_SCHEMA + "#" + DECISION_FRAGMENT
DECISION_KIND: Final = "SemanticReviewDecision"
DECISION_SCHEMA_VERSION: Final = "1"
# E201 ReviewInput.decision -> C202 SemanticReviewDecision.decision (``abstain`` has none).
DECISIONS: Final = {"approve": "reviewed", "reject": "reject", "request_changes": "needs_evidence"}


class ReviewRefusal(Exception):
    """A refusal before any change: ``kind`` is ``unavailable``, ``absent``, ``conflict``,
    ``forbidden`` or ``invalid``; ``pointer`` locates the cited reference when there is one."""

    def __init__(self, kind: str, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind, self.code, self.pointer = kind, code, pointer


@dataclass(frozen=True, slots=True)
class ReviewRequest:
    """One reviewer's E201 ``ReviewInput`` with every reference as cited."""

    candidate: Locator
    decision: str
    rubric: Locator
    readouts: tuple[Locator, ...]
    impact: Locator
    remaining: tuple[Locator, ...]


@dataclass(frozen=True, slots=True)
class DecisionRecord:
    """A recorded decision: its C202 document, the cited request and who recorded it where."""

    document: Mapping[str, Any] = field(repr=False)
    request: ReviewRequest
    realm: str
    tenant_id: str | None
    reviewer_id: str
    command_id: str

    @property
    def locator(self) -> Locator:
        artifact = self.document["artifact"]
        return Locator(DECISION_SCHEMA, DECISION_KIND, artifact["id"], "1", artifact["digest"])

    def body(self) -> dict[str, Any]:
        """A deep copy of the recorded C202 document."""
        copied: dict[str, Any] = _copy(self.document)
        return copied


def _freeze(value: Any) -> Any:
    """A recorded document: read only through ``DecisionRecord.body`` (a deep copy)."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_freeze(v) for v in value)
    return value


def _copy(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_copy(v) for v in value]
    return value


def _time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _identifier() -> str:
    return f"review-decision-{secrets.token_hex(12)}"


class ReviewDecisionBook:
    """The in-process, append-only book of review decisions (module docstring)."""

    def __init__(self, new_id: Callable[[], str] = _identifier) -> None:
        self._lock = threading.Lock()
        self._new_id = new_id
        self._records: list[DecisionRecord] = []

    def decisions(self, realm: str, tenant_id: str | None) -> tuple[DecisionRecord, ...]:
        """The decisions recorded in ``realm`` for ``tenant_id`` (never another tenant's)."""
        with self._lock:
            return tuple(r for r in self._records if r.realm == realm and r.tenant_id == tenant_id)

    def record(
        self,
        targets: ReviewTargets,
        realm: str,
        tenant_id: str | None,
        request: ReviewRequest,
        *,
        reviewer_id: str,
        permissions: frozenset[str],
        authority: Mapping[str, str],
        command_id: str,
        now: datetime,
    ) -> DecisionRecord:
        """Check and append one decision (module docstring); ``authority`` is the C202
        ``ArtifactRef`` of the reviewer's current grant, built by the caller from it."""
        decided = DECISIONS.get(request.decision)
        if decided is None:
            raise ReviewRefusal("invalid", "decision_unrepresentable", "/input/decision")
        cited = [("/input/candidate_ref", request.candidate), ("/input/rubric_ref", request.rubric)]
        cited += [(f"/input/readout_refs/{i}", r) for i, r in enumerate(request.readouts)]
        cited.append(("/input/impact_ref", request.impact))
        for pointer, locator in cited:
            if not locator.exact:
                raise ReviewRefusal("invalid", "reference_not_exact", pointer)
        target = targets.target(request.candidate.kind)
        if target is None:
            raise ReviewRefusal("unavailable", "review_kind_unavailable", "/input/candidate_ref")
        if target.permission not in permissions:
            raise ReviewRefusal("forbidden", "kind_permission_missing")
        subject = target.subject(realm, tenant_id, request.candidate)
        if subject is None:
            raise ReviewRefusal("absent", "review_subject_absent", "/input/candidate_ref")
        if subject.current != request.candidate:
            raise ReviewRefusal("conflict", "candidate_changed", "/input/candidate_ref")
        if not _names(subject.artifact, subject.current):
            raise ReviewRefusal("unavailable", "review_target_invalid", "/input/candidate_ref")
        if subject.independent and reviewer_id in subject.author_ids:
            raise ReviewRefusal("forbidden", "self_review")
        if request.rubric != subject.rubric:
            raise ReviewRefusal("invalid", "rubric_mismatch", "/input/rubric_ref")
        readouts: list[EvidenceRole] = ["readout"] * len(request.readouts)
        roles: list[EvidenceRole] = ["rubric", *readouts, "impact"]
        evidence = []
        for (pointer, locator), role in zip(cited[1:], roles, strict=True):
            found = target.evidence(realm, tenant_id, locator, role)
            if found is None:
                raise ReviewRefusal("invalid", "evidence_unavailable", pointer)
            if not _names(found, locator):
                raise ReviewRefusal("unavailable", "review_target_invalid", pointer)
            evidence.append(dict(found))
        problems = list(target.check(subject, decided, request))
        if problems:
            raise ReviewRefusal("invalid", problems[0])
        document = _decision(
            subject, decided, reviewer_id, authority, evidence, request.remaining, now
        )
        with self._lock:
            if any(
                (r.realm, r.tenant_id, r.reviewer_id, r.request.candidate)
                == (realm, tenant_id, reviewer_id, request.candidate)
                for r in self._records
            ):
                raise ReviewRefusal("conflict", "decision_already_recorded", "/input/candidate_ref")
            if getattr(target, "single_decision", False) and any(
                (r.realm, r.tenant_id, r.request.candidate) == (realm, tenant_id, request.candidate)
                for r in self._records
            ):
                # A kind whose version takes one decision: its guard ran before this lock, so a
                # concurrent decision on the same exact version is refused here (ADR-179 §6).
                raise ReviewRefusal("conflict", "candidate_already_decided", "/input/candidate_ref")
            artifact_id = self._new_id()
            if any(r.document["artifact"]["id"] == artifact_id for r in self._records):
                raise ReviewRefusal("conflict", "identifier_exhausted")
            document["artifact"] = {
                "id": artifact_id,
                "version": "1",
                "kind": DECISION_KIND,
                "schema_version": DECISION_SCHEMA_VERSION,
            }
            try:
                document["artifact"]["digest"] = owner_digest("logical-artifact/1", document).hex
                valid = schema_validator().validate(
                    document, C202.uri, DECISION_FRAGMENT, version=C202.version, digest=C202.sha256
                )
            except (InstanceError, TypeError, ValueError):
                valid = None
            if valid is None or not valid.valid:
                raise ReviewRefusal("unavailable", "decision_schema_invalid")
            record = DecisionRecord(
                _freeze(document), request, realm, tenant_id, reviewer_id, command_id
            )
            self._records.append(record)
            return record


def _decision(
    subject: ReviewSubject,
    decided: str,
    reviewer_id: str,
    authority: Mapping[str, str],
    evidence: Sequence[dict[str, str]],
    remaining: Sequence[Locator],
    now: datetime,
) -> dict[str, Any]:
    return {
        "subject_ref": dict(subject.artifact),
        "decision": decided,
        "reviewer_id": reviewer_id,
        "reviewer_authority_ref": dict(authority),
        "independent_of_author": reviewer_id not in subject.author_ids,
        "evidence_refs": list(evidence),
        "required_unresolveds": [_obligation(r) for r in remaining],
        "decided_at": _time(now),
        "canonical_activation": False,
    }


def _names(artifact: Mapping[str, Any], cited: Locator) -> bool:
    """Whether a target's C202 ``ArtifactRef`` names exactly the cited item."""
    return all(
        artifact.get(name) == value
        for name, value in (
            ("kind", cited.kind),
            ("id", cited.id),
            ("version", cited.version),
            ("digest", cited.digest),
        )
    )


def _obligation(ref: Locator) -> str:
    """A remaining obligation as the reviewer cited it, without losing any of its identity:
    ``<schema_uri> <kind>:<id>`` and, when exact, ``@<version>#<digest>``. The obligations are
    the reviewer's statement of what stays owed; they are recorded, not resolved, here."""
    exact = f"@{ref.version}#{ref.digest}" if ref.exact else ""
    return f"{ref.schema_uri} {ref.kind}:{ref.id}{exact}"
