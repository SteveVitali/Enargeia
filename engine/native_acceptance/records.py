"""The inputs, recorded values and the one refusal type of native acceptance."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from .vocabulary import EXTRACTION_KIND, SCHEMA_OF

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


class AcceptanceError(Exception):
    """The error base of native acceptance."""


class AcceptanceRefusal(AcceptanceError):
    """A refused act, before any change: its kind (the HTTP class the workbench maps it to) and
    its exact code."""

    def __init__(self, kind: RefusalKind, code: str) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code


class AcceptanceOutcomeUnknown(AcceptanceError):
    """The acceptance transaction's commit outcome is unknown (the connection was lost at its
    commit): nothing is recorded in process until it is reconciled from the stored batch."""


@dataclass(frozen=True, slots=True)
class IntakeSpec:
    """How one native intake reads a stream's retained JSON pages, as the native schema and
    connector owners declare them (never guessed from a page): the RFC 6901 pointer of the rows
    array, the projected fields and the exact F1 field-policy version (``{id, version}``) of each
    one, and the F2 resource version the rows are observations of."""

    rows: str
    fields: Mapping[str, Mapping[str, str]]
    resource: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry of a coverage assessment or an acceptance decision."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    command_id: str
    before: Mapping[str, Any] | None = None
    after: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class StagedBatch:
    """A native intake staged for acceptance: its exact run, profile and extraction, the
    observations it parsed, the coverage assessment of the run and the identities its
    acceptance will carry (frozen deep copies)."""

    batch_id: str
    decision_id: str
    realm: str
    tenant_id: str
    run_id: str
    run_ref: tuple[str, str, str]
    stream_id: str
    stream_ref: Mapping[str, Any] = field(repr=False)
    profile: Mapping[str, Any] = field(repr=False)
    extraction: Mapping[str, Any] = field(repr=False)
    observations: tuple[Mapping[str, Any], ...] = field(repr=False)
    adapters: tuple[Mapping[str, Any], ...] = field(repr=False)
    coverage: Mapping[str, Any] = field(repr=False)
    decision_class: str
    blocked_claims: tuple[str, ...]
    reasons: tuple[str, ...]
    extract_evaluation_id: str
    evidence: tuple[tuple[str, str, str, int], ...]  # (id, sha256, media type, bytes)
    supersedes_batch_id: str | None
    staged_at: datetime
    state: str  # "staged", "proposed", "decided" or "outcome_unknown"
    events: tuple[Event, ...]
    # The intake's declared resource and field policies (the ``store`` gate must cover them,
    # as the ``extract`` gate did at staging).
    spec: IntakeSpec = field(repr=False)

    def extraction_ref(self) -> dict[str, Any]:
        """The E201 ``Ref`` of the staged batch's parse manifest."""
        artifact = self.extraction["ref"]
        return {
            "schema_uri": SCHEMA_OF[EXTRACTION_KIND],
            "kind": EXTRACTION_KIND,
            "id": artifact["id"],
            "version": artifact["version"],
            "digest": artifact["digest"]["hex"],
        }


@dataclass(frozen=True, slots=True)
class Proposal:
    """A pending acceptance proposal: the staged batch it names, the store binding exactly as
    the caller cited it (verified against the recorded evaluation), the expected native head and
    the kernel job admitted to decide it."""

    proposal_id: str
    batch_id: str
    tenant_id: str
    binding: Mapping[str, Any] = field(repr=False)
    store_evaluation_id: str
    expected_head: str | None
    job_id: str | None
    command_id: str
    actor_id: str
    proposed_at: datetime
    state: str  # "pending", "decided", "refused:<code>" or "outcome_unknown"


@dataclass(frozen=True, slots=True)
class Decision:
    """A recorded F2 ``AcceptanceDecision`` (its document) and what it decided."""

    decision_id: str
    tenant_id: str
    batch_id: str
    document: Mapping[str, Any] = field(repr=False)
    accepted_batch_id: str | None
    events: tuple[Event, ...]


@dataclass(frozen=True, slots=True)
class Draft:
    """One immutable version of an E201 ``RebaselineDraft`` proposal (never applied here)."""

    draft_id: str
    version: str
    digest: str
    tenant_id: str
    body: Mapping[str, Any] = field(repr=False)
    previous: tuple[str, str, str] | None
    author_id: str
    created_at: datetime
    command_id: str
