"""Discovery inputs, recorded values and the one refusal type.

A recorded value is immutable once returned; the registry keeps its own state under its lock and
hands out frozen views. ``DiscoveryRefusal`` carries a kind (``absent``, ``conflict``,
``forbidden``, ``invalid``, ``stale``, ``unavailable``, ``exhausted``) and a stable code; the
workbench maps the kind to its HTTP status and never sends caller data back.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

RefusalKind = Literal[
    "absent", "conflict", "forbidden", "invalid", "stale", "unavailable", "exhausted"
]


class DiscoveryError(Exception):
    """The base of every discovery error."""


class DiscoveryRefusal(DiscoveryError):
    """A refused discovery act; nothing was changed (``kind: code``)."""

    def __init__(self, kind: RefusalKind, code: str) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code


class Crash(DiscoveryError):
    """Raised only by a test's boundary seam: a process dying at a named durable boundary."""


@dataclass(frozen=True, slots=True)
class SeedInput:
    """A closed E201 ``SeedDraft``: the starting locator, its kind, its coverage cell (a C201
    ``Ref`` document), the desk use review that admits reading it and the reason."""

    locator: str
    kind: str
    cell: Mapping[str, Any] = field(repr=False)
    use_review_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class Seed:
    """One admitted seed: the exact use review it rests on and that review's catalog object."""

    seed_id: str
    locator: str
    kind: str
    cell: Mapping[str, Any] = field(repr=False)
    use_review_id: str
    candidate_id: str
    reason: str
    tenant_id: str
    actor: str
    at: datetime
    command_id: str

    def evidence_ref(self) -> dict[str, Any]:
        """The C201 ``EvidenceRef`` a campaign's ``seed_refs`` names this seed by."""
        return {"kind": "evidence_object", "id": self.seed_id, "locator_id": None}


@dataclass(frozen=True, slots=True)
class CampaignVersion:
    """One immutable campaign version: its recorded C201 ``Campaign`` document and identity."""

    campaign_id: str
    number: str
    digest: str
    document: Mapping[str, Any] = field(repr=False)
    recorded_by: str
    recorded_at: datetime
    command_id: str

    @property
    def ref(self) -> Mapping[str, Any]:
        """The version's C201 ``Ref`` document."""
        ref: Mapping[str, Any] = self.document["ref"]
        return ref


@dataclass(frozen=True, slots=True)
class CampaignEvent:
    """One immutable campaign history event (creation, revision, seed binding, iteration start or
    stop, pause, resume, cancellation)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: Mapping[str, Any] | None
    after: Mapping[str, Any] | None
    basis: tuple[Mapping[str, Any], ...]
    command_id: str


@dataclass(frozen=True, slots=True)
class IterationSummary:
    """What a stopped iteration persists (C201 §6): why it stopped, the unseen/unexpanded count,
    the cells visited, the failures and the skipped cells."""

    stopped_reason: str
    unexpanded: int
    cells_visited: tuple[str, ...]
    failures: int
    skipped_cells: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Iteration:
    """One iteration of a campaign, with its parent iteration and its kernel job (if any)."""

    iteration_id: str
    campaign_id: str
    ordinal: int
    parent_iteration_id: str | None
    campaign_version: str
    started_at: datetime
    state: Literal["running", "paused", "stopped"]
    job_ids: tuple[str, ...]
    summary: IterationSummary | None


@dataclass(frozen=True, slots=True)
class IterationStart:
    """What the kernel bridge needs to admit an iteration's next attempt as a job: the realm,
    tenant, iteration, how many times it was (re)started, the campaign's budget root and the
    worst-case usage of the attempt in G4 dimensions."""

    realm: str
    tenant_id: str
    iteration_id: str
    campaign_id: str
    start_ordinal: int
    budget_root_id: str
    reservation: Mapping[str, int]
    authority_ref: str


@dataclass(frozen=True, slots=True)
class StepReport:
    """One run of an iteration: the steps taken, what they used (G4 dimension → amount), whether
    any durable effect was committed, and the stop (``None``: it ended for its caller's reason)."""

    steps: int
    usage: Mapping[str, int]
    committed: bool
    stopped_reason: str | None
