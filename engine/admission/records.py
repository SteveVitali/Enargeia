"""The admission desk's typed inputs, recorded values and refusal.

Every value here is immutable. The inputs are what the workbench owner decodes from the closed
E201 command bodies (``ReviewInput``, ``UseReviewRequest``, ``AdmissionProposalDraft``); the
recorded values are what the desk keeps, append-only: candidate events, use reviews (each holding
the sealed F1 ``UseEvaluation`` the sole evaluator produced), admission proposal versions and
activations. ``Cited`` is an E201 ``Ref`` value (a transport locator of one artifact), kept as
cited; the desk never resolves a cited reference it does not own except an F1 resource version
(through the policy registry) and its own proposals and use reviews.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.source_catalog import CatalogRef
from engine.use_policy import (
    Evaluation,
    RecordError,
    RecordVersion,
    SchemaError,
    UseRequest,
    UseScope,
)

F1_SCHEMA: Final = "urn:enargeia:schema:F1:1.0.0"
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
RESOURCE_KIND: Final = "F1.SourceResource"
RESOURCE_SCHEMA: Final = F1_SCHEMA + "#/$defs/SourceResource"
FIELD_POLICY_KIND: Final = "F1.FieldPolicy"
FIELD_POLICY_SCHEMA: Final = F1_SCHEMA + "#/$defs/FieldPolicy"
DECISION_KIND: Final = "F1.AdmissionDecision"
DECISION_SCHEMA: Final = F1_SCHEMA + "#/$defs/AdmissionDecision"
EVALUATION_KIND: Final = "F1.UseEvaluation"
EVALUATION_SCHEMA: Final = F1_SCHEMA + "#/$defs/UseEvaluation"
PROPOSAL_KIND: Final = "AdmissionProposalDraft"
PROPOSAL_SCHEMA: Final = E201_SCHEMA + "#/$defs/AdmissionProposalDraft"
DISPOSITIONS: Final = ("admit", "deny", "defer")
DECISIONS: Final = ("approve", "reject", "abstain", "request_changes")


class AdmissionRefusal(Exception):
    """A refusal before any change of the desk's own state. ``kind`` is ``absent``,
    ``conflict``, ``forbidden``, ``invalid``, ``stale`` or ``unavailable``."""

    def __init__(self, kind: str, code: str) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind, self.code = kind, code


@dataclass(frozen=True, slots=True)
class Cited:
    """An E201 ``Ref``: versioned (``version`` and ``digest``) or unversioned."""

    schema_uri: str
    kind: str
    id: str
    version: str | None = None
    digest: str | None = None

    def wire(self) -> dict[str, str]:
        out = {"schema_uri": self.schema_uri, "kind": self.kind, "id": self.id}
        if self.version is not None and self.digest is not None:
            out |= {"version": self.version, "digest": self.digest}
        return out

    @property
    def record_version(self) -> RecordVersion | None:
        """The F1 ``VersionRef`` a versioned citation names (``None``: unversioned)."""
        return None if self.version is None else RecordVersion(self.id, self.version)


@dataclass(frozen=True, slots=True)
class TriageInput:
    """One reviewer's triage of a candidate at its exact catalog head. ``resources`` are the F1
    ``SourceResource`` versions the reviewer cites as recordings of this candidate; ``basis`` is
    every cited reference, kept as the event's evidence."""

    candidate: CatalogRef
    decision: str
    resources: tuple[Cited, ...]
    basis: tuple[Cited, ...]
    remaining: tuple[Cited, ...]


@dataclass(frozen=True, slots=True)
class UseReviewInput:
    """An exact per-act use review: the F1 ``UseScope`` document (as submitted, closed), the
    cited instruments (terms, licences, permissions), one lineage version per scope resource in
    the scope's order, and the policy epoch the requester saw."""

    scope: Mapping[str, Any] = field(repr=False)
    instruments: tuple[Cited, ...]
    lineage: tuple[RecordVersion, ...]
    expected_epoch: int


@dataclass(frozen=True, slots=True)
class ProposalBody:
    """A closed E201 ``AdmissionProposalDraft`` body."""

    name: str
    version: str
    expected_previous: Cited | None
    resource: Cited
    requested_scope: Mapping[str, Any] = field(repr=False)
    evidence: tuple[Cited, ...] = ()
    field_policies: tuple[Cited, ...] = ()
    uncertainties: tuple[str, ...] = ()
    disposition: str = "defer"
    review_owner: str = ""

    def document(self) -> dict[str, Any]:
        """The E201 ``AdmissionProposalDraft`` wire body."""
        return {
            "name": self.name,
            "version": self.version,
            "expected_previous": None
            if self.expected_previous is None
            else self.expected_previous.wire(),
            "resource_ref": self.resource.wire(),
            "requested_scope": _plain(self.requested_scope),
            "evidence_refs": [r.wire() for r in self.evidence],
            "field_policy_refs": [r.wire() for r in self.field_policies],
            "uncertainties": list(self.uncertainties),
            "requested_disposition": self.disposition,
            "review_owner": self.review_owner,
        }


@dataclass(frozen=True, slots=True)
class ActivationInput:
    """A review owner's decision over an exact admission proposal version. To approve, the
    reviewer cites the F1 ``AdmissionDecision`` versions (``decisions``) and the use review
    (``evaluation``, an F1 ``UseEvaluation``) the activation relies on."""

    proposal: Cited
    decision: str
    decisions: tuple[Cited, ...]
    evaluation: Cited | None
    basis: tuple[Cited, ...]
    remaining: tuple[Cited, ...]


@dataclass(frozen=True, slots=True)
class AdmissionEvent:
    """One entry of a candidate's admission history, in order."""

    sequence: int
    at: datetime
    actor: str
    action: str
    before: Cited | None
    after: Cited | None
    basis: tuple[Cited, ...]
    remaining: tuple[Cited, ...]
    command_id: str
    tenant_id: str | None


@dataclass(frozen=True, slots=True)
class UseReview:
    """One recorded use review: the sealed evaluation and the exact request it answered."""

    evaluation: Evaluation = field(repr=False)
    request: UseRequest = field(repr=False)
    scope: Mapping[str, Any] = field(repr=False)
    candidates: tuple[str, ...]
    instruments: tuple[Cited, ...]
    actor: str
    at: datetime
    tenant_id: str
    command_id: str

    @property
    def ref(self) -> Cited:
        """The unversioned F1 ``UseEvaluation`` reference (F1 evaluations have no version)."""
        return Cited(EVALUATION_SCHEMA, EVALUATION_KIND, self.evaluation.id)


@dataclass(frozen=True, slots=True)
class ProposalVersion:
    """One immutable admission proposal version."""

    artifact_id: str
    number: str
    digest: str
    body: ProposalBody
    candidate_id: str
    author: str
    created_at: datetime
    previous: Cited | None
    tenant_id: str
    command_id: str

    @property
    def ref(self) -> Cited:
        return Cited(PROPOSAL_SCHEMA, PROPOSAL_KIND, self.artifact_id, self.number, self.digest)


@dataclass(frozen=True, slots=True)
class Activation:
    """A recorded activation decision. ``transition`` is the F1 lifecycle step it executed
    (``None``: a decision recorded without a transition)."""

    proposal: Cited
    evaluation_id: str | None
    resource: RecordVersion
    decision: str
    transition: tuple[str, str] | None
    actor: str
    at: datetime
    tenant_id: str
    command_id: str
    decisions: tuple[RecordVersion, ...] = ()  # the F1 decisions the transition relied on
    # The transition's commit outcome was lost (it may be stored; ADR-141 §5).
    outcome_unknown: bool = False


@dataclass(frozen=True, slots=True)
class Reliance:
    """Whether an activated use still rests on current terms (REQ-POL-0007). ``state`` is
    ``current``, ``review_required``, ``paused`` (quarantined or suspended) or ``unknown``
    (current policy or control could not be read)."""

    resource: RecordVersion
    proposal: Cited
    state: str
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CandidateAdmissionState:
    """A consistent read of one candidate's admission records (the desk keeps its own)."""

    candidate_id: str
    tenant_id: str | None  # the tenant that admitted it (its catalog record's tenant)
    resources: tuple[RecordVersion, ...]
    events: tuple[AdmissionEvent, ...]
    reviews: tuple[UseReview, ...]
    proposals: tuple[ProposalVersion, ...]
    activations: tuple[Activation, ...]


def use_scope_shape_valid(raw: object) -> bool:
    """Whether ``raw`` is a closed F1 ``UseScope`` document (the policy record validator)."""
    if not isinstance(raw, Mapping):
        return False
    try:
        UseScope.from_json(raw)
    except (RecordError, SchemaError):
        return False
    return True


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def plain(value: Any) -> Any:
    """A plain mutable JSON copy of a frozen document."""
    return _plain(value)
