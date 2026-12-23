"""``DiscoveryCampaigns``: finite discovery campaigns over admitted seeds, their iterations and the
candidates they produce (C201 §6, J01-1; ADR-142).

Every act runs over the sole owners: seeds and a campaign's metadata admission cite use reviews of
the one admission desk (``engine.admission``), each discovery fetch is judged again at its own
time by the one evaluator over that review's exact recorded request (``evaluate_use``: a cached
permit is never reused, a denied entry is kept ``policy_blocked`` with its reasons), candidates
become catalog objects through the one catalog (``SourceCatalog.create_object``, readiness
``discovered``: discovery never admits anything, C201 I01), and every attempt of an iteration is a
job of the one kernel charged to the campaign's original budget root (``stepping``).

* **Seeds** (``add_seed``): a starting locator admitted by a current permitting metadata use
  review (act ``access_document``) of the caller's tenant, at a locator that review's catalog
  object records for its metadata (a ``metadata_observation_refs`` ``locator_id``) both on the
  exact version its latest independent triage approval reviewed and on its current head (ADR-144
  §1, narrowing ADR-143 §1); the seed names that object, and a campaign's seeds lie on its own
  routes.
* **Campaigns** (``create``, ``revise``): closed C201 ``Campaign`` documents. Server-owned members
  are recomputed (identity, envelope, ``state``, spend); a revision names the exact current head;
  a campaign must reserve a nonzero exploration share or say discovery is disabled; its seeds,
  cells, metadata admission and ranking policy must resolve; a null required budget limit or
  disabled execution leaves it ``blocked`` (C201 I03). Every state change (pause, resume, cancel,
  an iteration starting or stopping) appends a version, so heads stay exact.
* **Iterations** (``start_iteration``, ``run_iteration``): a new iteration (its parent the previous
  one) seeds its frontier with the campaign's due metadata rechecks and its seeds, and is admitted
  as a kernel job before anything is recorded. A run steps the frontier under the claim's fence
  until the frontier is exhausted, its own job's reservation is used, the campaign is paused or
  cancelled, or authority is lost or unknown; a stop persists its reason, unexpanded count, cells
  visited, failures and skipped cells. Each step reads an entry only on the campaign's current
  routes, while its seed is the campaign's, under the review of a current seed that covers it
  while its locator stays admitted (``_covering``; ADR-143 §1, §4, ADR-145 §1).
* **Crash safety** (AC2): each step passes five named durable boundaries (``boundary`` seam:
  ``after_lease``, ``after_fetch``, ``inside_commit``, ``after_commit``,
  ``after_catalog_create``). The observation, the entry's disposition, its children and the
  pending candidate are one commit; a candidate's catalog object is created under the command id
  ``discovery-candidate:<entry>``, and recovery finds it by that id before creating, so a crash at
  any boundary loses no child and creates no second object or expansion.

In process under one lock (D-DISC02-1). Tenant scope (ADR-139 §1): a campaign, seed, iteration,
observation and check draft belong to the tenant that made them; another tenant's are absent.
"""

from __future__ import annotations

import copy
import hashlib
import secrets
import threading
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final
from urllib.parse import urlsplit

from engine.admission import CandidateAdmission, UseReview
from engine.codec import CodecError
from engine.source_catalog import OBJECT_KINDS, CatalogRefusal, CatalogVersion
from engine.use_policy import GateFailure, RecordError, evaluate_use, parse_time

from .documents import c201_ref, decode_campaign, record_digest
from .freshness import MetadataFreshness, Observation
from .frontier import (
    UNEXPANDED_REASONS,
    EntryView,
    Frontier,
    FrontierLimits,
    fingerprint,
    normalized,
    origin_of,
)
from .records import (
    CampaignEvent,
    CampaignVersion,
    DiscoveryRefusal,
    Iteration,
    IterationStart,
    IterationSummary,
    Seed,
    SeedInput,
    StepReport,
)
from .sources import MAX_LINKS, Fetched, FetchRequest, Link, MetadataSource
from .vocabulary import (
    CAMPAIGN_KIND,
    CAMPAIGN_SCHEMA,
    G4_DIMENSION,
    METADATA_ACTS,
    RANKING_POLICY_ID,
    RANKING_POLICY_VERSION,
    REQUIRED_DIMENSIONS,
    SCHEMA_VERSION,
    SEED_KINDS,
)

# The identity of the one ranking policy this library implements (``frontier.select``): a
# campaign cites exactly this reference.
RANKING_POLICY_DIGEST: Final = hashlib.sha256(
    b"deterministic-initial-rank/1: due metadata checks, overdue maintained cells, known "
    b"enumeration, new candidates within the exploration share; fair across cells then origins"
).hexdigest()
RANKING_POLICY_REF: Final = c201_ref(
    "RankingPolicy", RANKING_POLICY_ID, RANKING_POLICY_VERSION, RANKING_POLICY_DIGEST, "contract"
)
BOUNDARIES: Final = (
    "after_lease",
    "after_fetch",
    "inside_commit",
    "after_commit",
    "after_catalog_create",
)
REVISABLE: Final = frozenset({"draft", "ready", "paused", "blocked"})
# What a new iteration carries from its parent: every entry it did not expand.
CARRIED: Final = frozenset(
    {"queued", "eligible", "retry_wait", "paused", "leased", "fetching", "budget_exhausted",
     "policy_blocked"}
)  # fmt: skip
CARRIED_REASONS: Final = UNEXPANDED_REASONS
PRODUCER: Final = "discovery frontier"
# The producer a campaign version records (never a principal: readers see actors only through
# the history's pseudonyms, ADR-124 §6; ADR-143 §5).
CAMPAIGN_PRODUCER: Final = "discovery campaigns"
CANDIDATE_COMMAND: Final = "discovery-candidate:"
# The largest budget limit a campaign may state: every limit is exact in a binary float and in the
# kernel's integer reservations (a larger one is refused up front, ADR-143 §7).
MAX_BUDGET_LIMIT: Final = 2**53 - 1


def _identifier(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


def _no_fault(boundary: str) -> None:
    """The shipped boundary seam: no fault (tests inject a crash at a named boundary)."""


@dataclass
class _Campaign:
    campaign_id: str
    tenant_id: str
    versions: list[CampaignVersion] = field(default_factory=list)
    events: list[CampaignEvent] = field(default_factory=list)
    iterations: list[str] = field(default_factory=list)
    open_iteration: str | None = None
    # locator fingerprint -> (catalog object id, locator, seed id) of every candidate it recorded
    known: dict[str, tuple[str, str, str]] = field(default_factory=dict)
    # cumulative spend in the campaign's own C201 budget dimensions (every iteration and attempt)
    spent: Counter[str] = field(default_factory=Counter)

    @property
    def head(self) -> CampaignVersion:
        return self.versions[-1]

    @property
    def state(self) -> str:
        return str(self.head.document["state"])


@dataclass
class _Iteration:
    iteration: Iteration
    frontier: Frontier
    reservation: dict[str, int]  # the latest attempt's (what a new attempt is admitted with)
    pending: dict[str, tuple[Fetched, datetime, datetime]] = field(default_factory=dict)
    failures: int = 0
    # job id -> the reservation that job was admitted with, frozen (ADR-143 §3)
    reservations: dict[str, dict[str, int]] = field(default_factory=dict)
    # advanced by every pause: a run started before it stops at its next step (ADR-143 §3)
    generation: int = 0


@dataclass(frozen=True, slots=True)
class CampaignState:
    """A consistent read of one campaign: versions, events and iterations as of the read."""

    campaign_id: str
    tenant_id: str
    versions: tuple[CampaignVersion, ...]
    events: tuple[CampaignEvent, ...]
    iterations: tuple[Iteration, ...]
    open_iteration: str | None

    @property
    def head(self) -> CampaignVersion:
        return self.versions[-1]


class DiscoveryCampaigns:
    """The discovery campaign registry of one deployment (module docstring)."""

    def __init__(
        self,
        desk: CandidateAdmission,
        source: MetadataSource,
        *,
        freshness: MetadataFreshness | None = None,
        new_id: Callable[[str], str] = _identifier,
        boundary: Callable[[str], None] = _no_fault,
    ) -> None:
        self._lock = threading.RLock()
        self.desk = desk
        self.catalog = desk.catalog
        self.source = source
        self.freshness = freshness or MetadataFreshness(new_id)
        self._new_id = new_id
        self._boundary = boundary
        self._seeds: dict[tuple[str, str], Seed] = {}
        self._campaigns: dict[tuple[str, str], _Campaign] = {}
        self._iterations: dict[tuple[str, str], _Iteration] = {}
        # (realm, tenant, representation digest) -> the links that exact representation listed:
        # a 304 to it lists them, whichever of the tenant's campaigns read it first.
        self._retained_links: dict[tuple[str, str, str], tuple[Link, ...]] = {}

    # --- reads --------------------------------------------------------------------------------

    def seed(self, realm: str, seed_id: str) -> Seed | None:
        with self._lock:
            return self._seeds.get((realm, seed_id))

    def campaigns(self, realm: str, tenant_id: str) -> tuple[CampaignState, ...]:
        """The tenant's campaigns in creation order (another tenant's are never listed)."""
        with self._lock:
            return tuple(
                self._state(realm, c)
                for (r, _), c in self._campaigns.items()
                if r == realm and c.tenant_id == tenant_id
            )

    def campaign(self, realm: str, campaign_id: str) -> CampaignState | None:
        with self._lock:
            record = self._campaigns.get((realm, campaign_id))
            return None if record is None else self._state(realm, record)

    def frontier(self, realm: str, iteration_id: str) -> Frontier | None:
        """The iteration's frontier (read it under ``read``)."""
        with self._lock:
            found = self._iterations.get((realm, iteration_id))
            return None if found is None else found.frontier

    def read[T](self, act: Callable[[], T]) -> T:
        """Run ``act`` under the registry's lock: a consistent read of a frontier."""
        with self._lock:
            return act()

    def reservation(
        self, realm: str, iteration_id: str, job_id: str | None = None
    ) -> Mapping[str, int] | None:
        """The worst case the attempt ``job_id`` was admitted with, frozen at its admission
        (``None``: no such iteration or job); without ``job_id``, the latest attempt's."""
        with self._lock:
            found = self._iterations.get((realm, iteration_id))
            if found is None:
                return None
            if job_id is None:
                return dict(found.reservation)
            frozen = found.reservations.get(job_id)
            return None if frozen is None else dict(frozen)

    def tenant_of_iteration(self, realm: str, iteration_id: str) -> str | None:
        with self._lock:
            found = self._iterations.get((realm, iteration_id))
            if found is None:
                return None
            return self._campaigns[(realm, found.iteration.campaign_id)].tenant_id

    def _state(self, realm: str, record: _Campaign) -> CampaignState:
        iterations = tuple(self._iterations[(realm, i)].iteration for i in record.iterations)
        return CampaignState(
            record.campaign_id, record.tenant_id, tuple(record.versions), tuple(record.events),
            iterations, record.open_iteration,
        )  # fmt: skip

    # --- seeds --------------------------------------------------------------------------------

    def add_seed(
        self, realm: str, given: SeedInput, actor: str, command_id: str, now: datetime,
        *, tenant_id: str,
    ) -> Seed:  # fmt: skip
        """Record an admitted seed (module docstring)."""
        if given.kind not in SEED_KINDS:
            raise DiscoveryRefusal("invalid", "seed_kind_unknown")
        if not _absolute(given.locator) or len(given.locator) > 512:
            raise DiscoveryRefusal("invalid", "seed_locator_invalid")
        with self._lock:
            review = self._metadata_review(realm, given.use_review_id, tenant_id, now)
            if len(review.candidates) != 1:
                raise DiscoveryRefusal("invalid", "metadata_use_candidate_ambiguous")
            if not self._admitted_locator(realm, review.candidates[0], given.locator):
                raise DiscoveryRefusal("invalid", "seed_locator_not_admitted")
            seed = Seed(
                self._new_id("discovery-seed"), given.locator, given.kind, dict(given.cell),
                given.use_review_id, review.candidates[0], given.reason, tenant_id, actor, now,
                command_id,
            )  # fmt: skip
            self._seeds[(realm, seed.seed_id)] = seed
            return seed

    def _admitted_locator(self, realm: str, object_id: str, locator: str) -> bool:
        """Whether ``locator`` is a locator of the use review's catalog object that an
        independent admission step saw: the ``locator_id`` of a ``metadata_observation_refs``
        entry of the exact version the object's latest triage approval reviewed (an approver who
        never created or revised it; ``CandidateAdmission.reviewed_version``) that the live
        object's current head still records (ADR-144 §1, narrowing ADR-143 §1). A locator the
        object's own tenant records by a later, unreviewed revision admits nothing, and a later
        approval of a version without it withdraws it. A URL never establishes identity (C201
        I02); only this binding lets a seed read be the object's observation."""
        state = self.catalog.record(realm, object_id)
        if state is None or state.retired:
            return False
        reviewed = self.desk.reviewed_version(realm, object_id)
        if reviewed is None:
            return False
        wanted = normalized(locator)
        return _records_locator(reviewed.body(), wanted) and _records_locator(
            state.head.body(), wanted
        )

    def _metadata_review(
        self, realm: str, review_id: str, tenant_id: str, now: datetime
    ) -> UseReview:
        """The caller's current permitting metadata use review (refused otherwise)."""
        review = self.desk.review(realm, review_id)
        if review is None or review.tenant_id != tenant_id:
            raise DiscoveryRefusal("invalid", "metadata_use_unknown")
        if review.request.scope.act not in METADATA_ACTS:
            raise DiscoveryRefusal("invalid", "metadata_use_not_metadata")
        result = self._judge(review, now)
        if result is None:
            raise DiscoveryRefusal("unavailable", "policy_service_unavailable")
        if result:
            raise DiscoveryRefusal("forbidden", "metadata_use_not_permitted")
        return review

    def _judge(self, review: UseReview, now: datetime) -> tuple[str, ...] | None:
        """The review's exact request judged now by the one evaluator: ``()`` permits, reasons
        deny, ``None`` is unknown current authority."""
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            return None
        if outcome.result == "permit":
            return ()
        reasons = tuple(sorted(str(r) for r in outcome.record["reason_codes"]))
        return (f"use_{outcome.result}", *reasons)

    # --- campaigns ----------------------------------------------------------------------------

    def create(
        self, realm: str, raw: object, actor: str, command_id: str, now: datetime,
        *, tenant_id: str,
    ) -> CampaignVersion:  # fmt: skip
        """Record a new campaign (its first version) under a new opaque identifier."""
        document = decode_campaign(raw)
        with self._lock:
            state = self._checked(realm, document, tenant_id, now)
            record = _Campaign(self._new_id("discovery-campaign"), tenant_id)
            version = self._append(record, document, state, actor, command_id, now)
            self._campaigns[(realm, record.campaign_id)] = record
            self._event(record, now, actor, "create", None, version.ref, (), command_id)
            return version

    def revise(
        self, realm: str, campaign_id: str, raw: object, actor: str, command_id: str,
        now: datetime, *, tenant_id: str,
    ) -> CampaignVersion:  # fmt: skip
        """Append a revision whose ``ref`` is exactly the current head."""
        document = decode_campaign(raw)
        with self._lock:
            record = self._own(realm, campaign_id, tenant_id)
            head = record.head
            if document["ref"] != head.ref:
                raise DiscoveryRefusal("conflict", "campaign_head_stale")
            if record.state not in REVISABLE:
                raise DiscoveryRefusal("conflict", "campaign_not_revisable")
            if document["budget"]["root_id"] != head.document["budget"]["root_id"]:
                raise DiscoveryRefusal("invalid", "budget_root_changed")
            state = self._checked(realm, document, tenant_id, now)
            if record.state == "paused":
                state = "paused"
            version = self._append(record, document, state, actor, command_id, now)
            self._event(record, now, actor, "revise", head.ref, version.ref, (), command_id)
            return version

    def _checked(self, realm: str, document: dict[str, Any], tenant_id: str, now: datetime) -> str:
        """Check a proposed campaign against current state; its server state (``ready`` or
        ``blocked``)."""
        if document["ranking_policy_ref"] != RANKING_POLICY_REF:
            raise DiscoveryRefusal("invalid", "ranking_policy_unknown")
        share, disabled = document["exploration_share"], document["discovery_disabled"]
        if not disabled and share == 0:
            raise DiscoveryRefusal("invalid", "exploration_share_required")
        if disabled and share != 0:
            raise DiscoveryRefusal("invalid", "exploration_share_with_discovery_disabled")
        cells = {_cell_key(c) for c in document["coverage_cell_refs"]}
        for ref in document["seed_refs"]:
            seed = self._seeds.get((realm, ref["id"]))
            if ref["kind"] != "evidence_object" or seed is None or seed.tenant_id != tenant_id:
                raise DiscoveryRefusal("invalid", "seed_unknown")
            if _cell_key(seed.cell) not in cells:
                raise DiscoveryRefusal("invalid", "seed_cell_outside_campaign")
        if len({r["id"] for r in document["seed_refs"]}) != len(document["seed_refs"]):
            raise DiscoveryRefusal("invalid", "seed_repeated")
        for route in document["allowed_route_refs"]:
            if origin_of(route["id"]) != route["id"] or not _absolute(route["id"] + "/"):
                raise DiscoveryRefusal("invalid", "route_not_origin")
        routes = {r["id"] for r in document["allowed_route_refs"]}
        for ref in document["seed_refs"]:
            # A seed is read only on the campaign's own routes (no seed is route-exempt).
            if origin_of(self._seeds[(realm, ref["id"])].locator) not in routes:
                raise DiscoveryRefusal("invalid", "seed_route_not_allowed")
        self._metadata_review(realm, document["metadata_admission"]["id"], tenant_id, now)
        budget = document["budget"]
        names = [d["name"] for d in budget["dimensions"]]
        if len(set(names)) != len(names):
            raise DiscoveryRefusal("invalid", "budget_dimension_repeated")
        for dimension in budget["dimensions"]:
            limit = dimension["limit"]
            if limit is not None and not 0 <= limit <= MAX_BUDGET_LIMIT:
                raise DiscoveryRefusal("invalid", "budget_limit_out_of_range")
        try:
            deadline = parse_time(budget["absolute_deadline"])
        except (TypeError, ValueError, RecordError):
            raise DiscoveryRefusal("invalid", "budget_deadline_invalid") from None
        if deadline <= now:
            raise DiscoveryRefusal("invalid", "budget_deadline_passed")
        for dimension in budget["dimensions"]:
            # Spend is the kernel root ledger's (module docstring), never the caller's word.
            dimension.update(spent=0, reserved=0, unknown_expenditure=False)
        limits = {d["name"]: d["limit"] for d in budget["dimensions"]}
        executable = budget["execution_enabled"] and all(
            limits.get(name) is not None for name in REQUIRED_DIMENSIONS
        )
        return "ready" if executable else "blocked"

    def _append(
        self,
        record: _Campaign,
        document: dict[str, Any],
        state: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> CampaignVersion:
        number = str(len(record.versions) + 1)
        recorded = copy.deepcopy(document)
        recorded["state"] = state
        recorded["envelope"] = {
            **document["envelope"],
            "id": f"{record.campaign_id}@{number}",
            "schema_version": SCHEMA_VERSION,
            "recorded_at": now.isoformat().replace("+00:00", "Z"),
            "producer_id": CAMPAIGN_PRODUCER,
        }
        digest = record_digest(CAMPAIGN_KIND, record.campaign_id, number, CAMPAIGN_SCHEMA, recorded)
        recorded["ref"] = c201_ref(
            CAMPAIGN_KIND, record.campaign_id, number, digest, "selected_projection"
        )
        version = CampaignVersion(
            record.campaign_id, number, digest, recorded, actor, now, command_id
        )
        record.versions.append(version)
        return version

    def _restate(
        self, record: _Campaign, state: str, actor: str, command_id: str, now: datetime
    ) -> CampaignVersion:
        """Append a version that changes only the campaign's state."""
        return self._append(record, dict(record.head.document), state, actor, command_id, now)

    def _own(self, realm: str, campaign_id: str, tenant_id: str) -> _Campaign:
        record = self._campaigns.get((realm, campaign_id))
        if record is None or record.tenant_id != tenant_id:
            raise DiscoveryRefusal("absent", "campaign_absent")
        return record

    def _event(
        self,
        record: _Campaign,
        now: datetime,
        actor: str,
        action: str,
        before: Mapping[str, Any] | None,
        after: Mapping[str, Any] | None,
        basis: tuple[Mapping[str, Any], ...],
        command_id: str,
    ) -> None:
        record.events.append(
            CampaignEvent(len(record.events), now, actor, action, before, after, basis, command_id)
        )

    # --- controls -----------------------------------------------------------------------------

    def control(
        self,
        realm: str,
        campaign_id: str,
        action: str,
        target: Mapping[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
        register: Callable[[IterationStart], str] | None = None,
    ) -> CampaignVersion:
        """``pause``, ``resume`` or ``cancel`` the campaign at its exact head ``target``. A resume
        of a paused open iteration admits its next attempt as a kernel job first (``register``);
        a cancellation never deletes an observation, candidate or owed obligation."""
        with self._lock:
            record = self._own(realm, campaign_id, tenant_id)
            head = record.head
            if dict(target) != head.ref:
                raise DiscoveryRefusal("conflict", "campaign_head_stale")
            state = record.state
            opened = record.open_iteration
            iteration = None if opened is None else self._iterations[(realm, opened)]
            if action == "pause":
                if state not in ("ready", "running", "blocked"):
                    raise DiscoveryRefusal("conflict", f"campaign_{state}")
                if iteration is not None:
                    iteration.frontier.pause()
                    iteration.iteration = replace(iteration.iteration, state="paused")
                    iteration.generation += 1  # a run in flight stops at its next step
                after = "paused"
            elif action == "resume":
                if state != "paused":
                    raise DiscoveryRefusal("conflict", f"campaign_{state}")
                after = self._checked(realm, copy.deepcopy(dict(head.document)), tenant_id, now)
                if iteration is not None:
                    if after != "ready" or register is None:
                        raise DiscoveryRefusal("invalid", "budget_execution_disabled")
                    reservation = self._reservation(
                        record, iteration.frontier.open_count() + iteration.frontier.paused_count()
                    )
                    # Admitted first: a refused or unknown admission changes nothing.
                    job = register(self._start(realm, record, iteration, reservation))
                    iteration.frontier.limits = _limits(head.document)
                    iteration.reservation = reservation
                    iteration.reservations[job] = dict(reservation)
                    iteration.frontier.resume()
                    iteration.iteration = replace(
                        iteration.iteration, state="running",
                        job_ids=(*iteration.iteration.job_ids, job),
                    )  # fmt: skip
                    after = "running"
            elif action == "cancel":
                if state == "cancelled":
                    raise DiscoveryRefusal("conflict", "campaign_cancelled")
                if iteration is not None:
                    # Owed obligations survive the cancellation: committed candidates are
                    # recorded now, never dropped with the iteration (C201 I17).
                    self._reconcile_candidates(realm, record, iteration, now)
                    iteration.frontier.cancel("campaign_cancelled")
                    self._stop(realm, record, iteration, "cancelled", actor, command_id, now,
                               restate=False)  # fmt: skip
                after = "cancelled"
            else:
                raise DiscoveryRefusal("invalid", "control_action_unknown")
            version = self._restate(record, after, actor, command_id, now)
            self._event(record, now, actor, action, head.ref, version.ref, basis, command_id)
            return version

    # --- iterations ---------------------------------------------------------------------------

    def start_iteration(
        self,
        realm: str,
        campaign_id: str,
        target: Mapping[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
        register: Callable[[IterationStart], str],
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> Iteration:
        """Start a new iteration at the campaign's exact head ``target`` (module docstring). The
        iteration's first attempt is admitted as a kernel job (``register``) before anything is
        recorded: a refusal or an unknown outcome there leaves nothing changed."""
        with self._lock:
            record = self._own(realm, campaign_id, tenant_id)
            head = record.head
            if dict(target) != head.ref:
                raise DiscoveryRefusal("conflict", "campaign_head_stale")
            state = record.state
            if state == "blocked":
                raise DiscoveryRefusal("invalid", "budget_execution_disabled")
            if state != "ready":
                raise DiscoveryRefusal("conflict", f"campaign_{state}")
            document = head.document
            if not document["seed_refs"]:
                raise DiscoveryRefusal("invalid", "no_seeds")
            self._metadata_review(realm, document["metadata_admission"]["id"], tenant_id, now)
            previous = record.iterations[-1] if record.iterations else None
            iteration_id = self._new_id("discovery-iteration")
            if now >= parse_time(document["budget"]["absolute_deadline"]):
                raise DiscoveryRefusal("exhausted", "budget_deadline_passed")
            frontier = Frontier(iteration_id, _limits(document), self._new_id)
            self._seed_frontier(realm, record, frontier, document, now)
            carried = 0 if previous is None else self._carry(
                realm, record, frontier, previous, now
            )  # fmt: skip
            ordinal = len(record.iterations) + 1
            reservation = self._reservation(record, frontier.open_count())
            begun = Iteration(
                iteration_id, campaign_id, ordinal, previous, head.number, now, "running", (),
                None,
            )  # fmt: skip
            pending = _Iteration(begun, frontier, reservation)
            job = register(self._start(realm, record, pending, reservation))
            pending.iteration = replace(begun, job_ids=(job,))
            pending.reservations[job] = dict(reservation)
            self._iterations[(realm, iteration_id)] = pending
            # Carried entries admitted for expansion are children of this iteration, charged only
            # once it exists (a refused or unknown admission changes nothing).
            record.spent["children"] += carried
            record.iterations.append(iteration_id)
            record.open_iteration = iteration_id
            version = self._restate(record, "running", actor, command_id, now)
            self._event(record, now, actor, f"iteration_start {iteration_id}", head.ref,
                        version.ref, basis, command_id)  # fmt: skip
            return pending.iteration

    def _seed_frontier(
        self,
        realm: str,
        record: _Campaign,
        frontier: Frontier,
        document: Mapping[str, Any],
        now: datetime,
    ) -> None:
        seeds = [self._seeds[(realm, r["id"])] for r in document["seed_refs"]]
        # Tier 0: the campaign's recorded candidates whose metadata check of their own locator is
        # due, while the seed that found them is the campaign's. Each is read at its step only on
        # the campaign's current routes and under a current seed's review that covers it
        # (``_covering``); one outside the routes now is recorded unexpanded, never read.
        by_id = {s.seed_id: s for s in seeds}
        for catalog_id, locator, seed_id in record.known.values():
            found = by_id.get(seed_id)
            key = fingerprint(locator)
            if found is None or not self.freshness.due(
                realm, record.tenant_id, catalog_id, key, now
            ):
                continue
            self._insert_start(
                frontier, locator, found, "metadata_recheck_due", 0, catalog_id, record, realm,
                now,
            )  # fmt: skip
        # Tier 2: the admitted seeds (known institutional/catalog enumeration).
        for seed in seeds:
            self._insert_start(
                frontier, seed.locator, seed, f"seed: {seed.reason}", 2, seed.candidate_id,
                record, realm, now,
            )  # fmt: skip

    def _insert_start(
        self,
        frontier: Frontier,
        locator: str,
        seed: Seed,
        reason: str,
        tier: int,
        catalog_id: str,
        record: _Campaign,
        realm: str,
        now: datetime,
    ) -> None:
        """A starting entry on the campaign's routes, or recorded unexpanded off them."""
        route = frontier.limits.allowed_routes.get(origin_of(locator))
        frontier.insert_start(
            locator, seed_id=seed.seed_id, cell=seed.cell, reason=reason, tier=tier,
            candidate_kind=None, route_ref=route, at=now, catalog_id=catalog_id,
            validator=self.freshness.retained_validator(
                realm, record.tenant_id, catalog_id, fingerprint(locator)
            ),
            stop=None if route is not None else "route_not_allowed",
        )  # fmt: skip

    def _carry(
        self, realm: str, record: _Campaign, frontier: Frontier, previous: str, now: datetime
    ) -> int:
        """Carry what the parent iteration left unexpanded (open, paused, beyond a cap, denied)
        into the new one under its own caps: a recurrence never forgets a dangling candidate.
        Returns how many were admitted for expansion (charged once the iteration exists)."""
        parent = self._iterations[(realm, previous)]
        seeds = {r["id"] for r in record.head.document["seed_refs"]}
        admitted = 0
        for view in parent.frontier.views():
            if view.seed_id not in seeds or not (
                view.state in CARRIED or view.stop_reason in CARRIED_REASONS
            ):
                continue
            known = record.known.get(view.fingerprint)
            catalog_id = view.catalog_id or (None if known is None else known[0])
            validator = None if catalog_id is None else self.freshness.retained_validator(
                realm, record.tenant_id, catalog_id, view.fingerprint
            )  # fmt: skip
            left = self._left(record, "children")
            carried = frontier.insert_carried(
                view, previous, now, paused=False, catalog_id=catalog_id, validator=validator,
                children_left=None if left is None else left - admitted,
            )  # fmt: skip
            if carried is not None and carried.state == "queued":
                admitted += 1
        return admitted

    @staticmethod
    def _limit(record: _Campaign, name: str) -> float | None:
        """The campaign head's limit of one C201 budget dimension (``None``: not bounded)."""
        for dimension in record.head.document["budget"]["dimensions"]:
            if dimension["name"] == name:
                limit = dimension["limit"]
                return None if limit is None else float(limit)
        return None

    def _left(self, record: _Campaign, name: str) -> float | None:
        """What the campaign may still spend in one dimension (``None``: not bounded)."""
        limit = self._limit(record, name)
        return None if limit is None else max(0.0, limit - record.spent[name])

    def _reservation(self, record: _Campaign, starts: int) -> dict[str, int]:
        """The worst case of one attempt in G4 dimensions (``G4_DIMENSION``): every start and
        every admitted expansion read once at the source's byte bound, never more than the
        campaign's remaining ``requests``, ``wire_bytes`` and ``children`` (C201 I04); refused
        ``budget_exhausted`` when not one read or attempt is left."""
        document = record.head.document
        bound = self.source.max_response_bytes
        expansions = int(document["max_candidates"])
        children = self._left(record, "children")
        if children is not None:
            expansions = min(expansions, int(children))
        reads = starts + expansions
        for name, per_read in (("requests", 1), ("wire_bytes", bound)):
            left = self._left(record, name)
            if left is not None:
                reads = min(reads, int(left // per_read))
        attempts = self._left(record, "attempts")
        if reads < 1 or (attempts is not None and attempts < 1):
            raise DiscoveryRefusal("exhausted", "budget_exhausted")
        return {
            "attempts": 1,
            G4_DIMENSION["requests"]: reads,
            G4_DIMENSION["wire_bytes"]: reads * bound,
            "records": reads,
        }

    def _start(
        self, realm: str, record: _Campaign, iteration: _Iteration, reservation: Mapping[str, int]
    ) -> IterationStart:
        return IterationStart(
            realm, record.tenant_id, iteration.iteration.iteration_id, record.campaign_id,
            len(iteration.iteration.job_ids) + 1, record.head.document["budget"]["root_id"],
            dict(reservation), record.campaign_id,
        )  # fmt: skip

    def _stop(
        self,
        realm: str,
        record: _Campaign,
        iteration: _Iteration,
        reason: str,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        restate: bool = True,
    ) -> None:
        frontier = iteration.frontier
        visited = frontier.cells_visited()
        cells = {str(c["id"]) for c in record.head.document["coverage_cell_refs"]}
        summary = IterationSummary(
            reason, frontier.unexpanded(), visited, iteration.failures,
            tuple(sorted(cells - set(visited))),
        )  # fmt: skip
        iteration.iteration = replace(iteration.iteration, state="stopped", summary=summary)
        record.open_iteration = None
        if restate:
            head = record.head
            version = self._restate(record, "ready", actor, command_id, now)
            text = (
                f"iteration_stop {iteration.iteration.iteration_id}: {reason}; unexpanded "
                f"{summary.unexpanded}; failures {summary.failures}; cells visited "
                f"{len(summary.cells_visited)}; skipped cells {len(summary.skipped_cells)}"
            )
            self._event(record, now, actor, text, head.ref, version.ref, (), command_id)

    def run_iteration(
        self,
        realm: str,
        iteration_id: str,
        holder: str,
        fence: int,
        clock: Callable[[], datetime],
        heartbeat: Callable[[], object] = lambda: None,
        *,
        reservation: Mapping[str, int] | None = None,
    ) -> StepReport:
        """Step the iteration under ``(holder, fence)`` (module docstring). Only a claim behind
        the frontier's fence at the start raises ``stale_fence`` (nothing was done); every later
        end returns what was read and committed so far, a lost claim as ``stale_fence``.

        ``reservation`` is what the holder's own kernel job reserved (the scheduler's handler
        passes it); without it, the latest attempt's reservation as of this call. The run never
        reads past it, whatever a later resume admits, and a pause made while it runs stops it
        at its next step even when the campaign was resumed since (ADR-143 §3)."""
        usage: Counter[str] = Counter()
        steps = 0
        committed = False

        def report(reason: str) -> StepReport:
            return StepReport(steps, dict(usage), committed, reason)

        with self._lock:
            found = self._iterations.get((realm, iteration_id))
            if found is None:
                raise DiscoveryRefusal("absent", "iteration_absent")
            found.frontier.claim_fence(holder, fence)
            bound = dict(found.reservation if reservation is None else reservation)
            generation = found.generation
            record = self._campaigns[(realm, found.iteration.campaign_id)]
            if found.iteration.state == "running":
                record.spent["attempts"] += 1
            committed |= self._reconcile_candidates(realm, record, found, clock())
        while True:
            with self._lock:
                if (holder, fence) != (found.frontier.holder, found.frontier.fence):
                    return report("stale_fence")
                if found.generation != generation:
                    return report("paused")  # paused since this run began (and maybe resumed)
                now = clock()
                stop = self._stop_reason(realm, record, found, usage, bound, now)
                if stop is not None:
                    self._end(realm, record, found, stop, f"run:{holder}:{fence}", now)
                    return report(stop)
                view = found.frontier.select(now)
                if view is None:  # nothing due (the stop check saw the same frontier)
                    self._end(realm, record, found, "frontier_exhausted",
                              f"run:{holder}:{fence}", now)  # fmt: skip
                    return report("frontier_exhausted")
                if origin_of(view.locator) not in found.frontier.limits.allowed_routes:
                    # The campaign's routes now, for every entry (a seed and a recheck too: a
                    # revision may have narrowed them).
                    found.frontier.block(view.entry_id, "terminal", "route_not_allowed")
                    committed = True
                    continue
                seed, uncovered = self._covering(realm, record, view)
                if seed is None:
                    found.frontier.block(view.entry_id, "terminal", uncovered)
                    committed = True
                    continue
                review = self.desk.review(realm, seed.use_review_id)
                judged = None if review is None else self._judge(review, now)
                if judged is None:
                    self._end(realm, record, found, "authority_unknown",
                              f"run:{holder}:{fence}", now)  # fmt: skip
                    return report("authority_unknown")
                if judged:
                    found.frontier.block(view.entry_id, "policy_blocked", ":".join(judged)[:512])
                    found.failures += 1
                    committed = True
                    continue
                found.frontier.lease(view.entry_id, holder, fence)
                self._boundary("after_lease")
                found.frontier.fetching(view.entry_id, holder, fence)
                validator = found.frontier.validator(view.entry_id)
            started = clock()
            fetched = self.source.fetch(
                FetchRequest(view.locator, validator, self.source.max_response_bytes)
            )
            self._boundary("after_fetch")
            heartbeat()
            with self._lock:
                now = clock()
                # The read happened: it is spent whatever happens to its commit.
                read_bytes = min(fetched.wire_bytes, self.source.max_response_bytes)
                usage["requests"] += 1
                usage["input_bytes"] += read_bytes
                usage["records"] += 1
                record.spent["requests"] += 1
                record.spent["wire_bytes"] += read_bytes
                outcome = _outcome(fetched, self.source.max_response_bytes)
                links, leaf = self._links(realm, record, view, fetched, validator)
                # A read recorded as a MetadataObservation (a known object's, or a candidate's
                # first) is that observation's identifier; any other read is the frontier's own.
                recorded = view.catalog_id is not None or view.candidate_kind in OBJECT_KINDS
                observation_id = self._new_id(
                    "metadata-observation" if recorded else "frontier-observation"
                )
                known = {
                    fp: (catalog_id, self.freshness.retained_validator(
                        realm, record.tenant_id, catalog_id, fp))
                    for fp, (catalog_id, _, _) in record.known.items()
                }  # fmt: skip
                try:
                    staged = found.frontier.stage(
                        view.entry_id, holder, fence, observation_id, outcome, links, now,
                        paused=record.state == "paused", known=known,
                        children_left=self._left(record, "children"), leaf_reason=leaf,
                    )  # fmt: skip
                except DiscoveryRefusal as refusal:
                    if refusal.code != "stale_fence":
                        raise
                    # A cancellation or a newer holder took the entry while it was read.
                    return report("cancelled" if record.state == "cancelled" else "stale_fence")
                self._boundary("inside_commit")
                if view.catalog_id is not None and outcome in RECORDED_OUTCOMES:
                    self._observe(realm, record, view.catalog_id, validator, fetched, started, now,
                                  view.fingerprint, observation_id)  # fmt: skip
                elif view.candidate_kind in OBJECT_KINDS and outcome == "observed":
                    found.pending[view.entry_id] = (fetched, started, now)
                if (
                    fetched.http_result == "new_representation"
                    and fetched.body_retained
                    and fetched.representation_digest is not None
                ):
                    key = (realm, record.tenant_id, fetched.representation_digest)
                    self._retained_links[key] = fetched.links
                found.frontier.apply(staged)
                record.spent["children"] += staged.expanded
                if outcome != "observed":
                    found.failures += 1
                steps += 1
                committed = True
                self._boundary("after_commit")
                self._reconcile_candidates(realm, record, found, now)

    def _links(
        self,
        realm: str,
        record: _Campaign,
        view: EntryView,
        fetched: Fetched,
        validator: str | None,
    ) -> tuple[tuple[Link, ...], str]:
        """The links a read lists and the reason of a read that lists none: a new representation
        lists its own; a 304 lists the links of the exact representation it revalidated (the
        latest observation of the object, whose validator it carried and whose body is still
        usable), else none (``not_modified``). Called before the 304 is recorded."""
        if fetched.http_result == "new_representation":
            return fetched.links, "no_links"
        if fetched.http_result != "not_modified" or validator is None or view.catalog_id is None:
            return (), "no_links"
        latest = self.freshness.validated(
            realm, record.tenant_id, view.catalog_id, view.fingerprint
        )
        if (
            latest is None
            or latest.validator != validator
            or latest.representation is None
            or not self.freshness.body_usable(realm, record.tenant_id, latest.representation)
        ):
            return (), "not_modified"
        return self._retained_links.get(
            (realm, record.tenant_id, latest.representation), ()
        ), "not_modified"

    def _end(
        self, realm: str, record: _Campaign, found: _Iteration, reason: str, command_id: str,
        now: datetime,
    ) -> None:  # fmt: skip
        """End a run for ``reason``: a pause keeps the iteration paused (a resume admits its next
        attempt); a cancellation was recorded by the control; a budget or deadline stop keeps the
        open entries ``budget_exhausted``; every other reason stops the iteration (its open
        entries are carried by the next one)."""
        if reason in ("paused", "cancelled") or found.iteration.state == "stopped":
            return
        if reason in ("budget_exhausted", "deadline_reached"):
            found.frontier.exhaust(reason)
        self._stop(realm, record, found, reason, PRODUCER, command_id, now)

    def _stop_reason(
        self,
        realm: str,
        record: _Campaign,
        found: _Iteration,
        usage: Counter[str],
        bound: Mapping[str, int],
        now: datetime,
    ) -> str | None:
        if found.iteration.state == "stopped":
            return found.iteration.summary.stopped_reason if found.iteration.summary else "stopped"
        if record.state == "paused":
            return "paused"
        if record.state == "cancelled":
            return "cancelled"
        document = record.head.document
        admission = document["metadata_admission"]["id"]
        review = self.desk.review(realm, admission)
        judged = None if review is None else self._judge(review, now)
        if judged is None:
            return "authority_unknown"
        if judged:
            return "authority_lost"
        due = [
            v
            for v in found.frontier.views()
            if v.state in ("queued", "eligible", "retry_wait") and v.next_eligible_at <= now
        ]
        if not due:
            return "frontier_exhausted"
        if now >= parse_time(document["budget"]["absolute_deadline"]):
            return "deadline_reached"
        requests, wire = self._left(record, "requests"), self._left(record, "wire_bytes")
        attempts = self._limit(record, "attempts")
        if (
            (requests is not None and requests < 1)
            or (wire is not None and wire < self.source.max_response_bytes)
            or (attempts is not None and record.spent["attempts"] > attempts)
        ):
            return "budget_exhausted"
        if usage["requests"] + 1 > bound["requests"]:
            return "attempt_reservation_used"
        return None

    def _covering(self, realm: str, record: _Campaign, view: EntryView) -> tuple[Seed | None, str]:
        """The current seed whose admitted use review covers reading the entry (ADR-143 §1),
        or why none does. A seed covers its own locator and the other pages of that locator's
        origin (the admitted portal) only while its locator stays admitted
        (``_admitted_locator``, ADR-144 §1, ADR-145 §1); a seed whose object was retired, whose
        latest independent review no longer saw its locator or whose head dropped it covers
        nothing. An entry is read under its own seed's review when that seed is on the entry's
        origin and still admitted, else under the review of the campaign's first current seed on
        the entry's origin that is still admitted; it is never read when no current seed on its
        origin is admitted, nor at its own seed's locator while that seed is no longer admitted
        (the seed's page is its object's observation). An entry whose seed is no longer the
        campaign's is never read."""
        seeds = [self._seeds[(realm, r["id"])] for r in record.head.document["seed_refs"]]
        own = next((s for s in seeds if s.seed_id == view.seed_id), None)
        if own is None:
            return None, "seed_removed"
        origin = origin_of(view.locator)
        on_origin = [s for s in seeds if origin_of(s.locator) == origin]
        if not on_origin:
            return None, "review_not_covering"
        own_id = own.seed_id
        # The entry's own seed first (when on its origin), then the campaign's seed order.
        on_origin.sort(key=lambda s: s.seed_id != own_id)
        admitted = {
            s.seed_id for s in on_origin if self._admitted_locator(realm, s.candidate_id, s.locator)
        }  # fmt: skip
        # The seed's own page is its object's observation: only its own admission reads it.
        own_page = normalized(view.locator) == normalized(own.locator)
        if not admitted or (own_page and own_id not in admitted):
            return None, "seed_locator_not_admitted"
        return next(s for s in on_origin if s.seed_id in admitted), ""

    def _observe(
        self,
        realm: str,
        record: _Campaign,
        catalog_id: str,
        validator: str | None,
        fetched: Fetched,
        started: datetime,
        now: datetime,
        locator: str,
        observation_id: str,
    ) -> Observation | None:
        state = self.catalog.record(realm, catalog_id)
        if state is None:
            return None
        retention = record.head.document["envelope"]["retention_ref"]
        observation, _ = self.freshness.record(
            realm, record.tenant_id, state.head.ref.document(), validator, fetched, started, now,
            retention, PRODUCER, locator=locator, observation_id=observation_id,
        )  # fmt: skip
        return observation

    def _reconcile_candidates(
        self, realm: str, record: _Campaign, found: _Iteration, now: datetime
    ) -> bool:
        """Create (or find, after a crash) the catalog object of every committed candidate and
        link it; ``True`` when anything was created or linked."""
        changed = False
        for entry_id, (fetched, started, at) in list(found.pending.items()):
            view = found.frontier.view(entry_id)
            if view is None or view.candidate_kind is None:
                continue
            command_id = CANDIDATE_COMMAND + entry_id
            existing = next(
                (s for s in self.catalog.objects(realm)
                 if s.tenant_id == record.tenant_id and s.events
                 and s.events[0].command_id == command_id),
                None,
            )  # fmt: skip
            if existing is None:
                try:
                    created = self._create_candidate(
                        realm, record, view.candidate_kind, view, fetched, command_id, now
                    )
                except (DiscoveryRefusal, CodecError, ValueError):
                    # The catalog refuses what the source said (a name it cannot record): the
                    # entry keeps its observation and the reason; no attempt is blocked by it.
                    found.frontier.mark_unrecordable(entry_id)
                    found.failures += 1
                    del found.pending[entry_id]
                    changed = True
                    continue
                catalog_id = created.ref.id
                self._boundary("after_catalog_create")
            else:
                catalog_id = existing.record_id
            found.frontier.link_catalog(entry_id, catalog_id)
            record.known[view.fingerprint] = (catalog_id, view.locator, view.seed_id)
            # The observation the object cites (``_create_candidate``), under the same id.
            self._observe(realm, record, catalog_id, None, fetched, started, at,
                          view.fingerprint, str(view.observation_id))  # fmt: skip
            del found.pending[entry_id]
            changed = True
        return changed

    def _create_candidate(
        self,
        realm: str,
        record: _Campaign,
        kind: str,
        view: Any,
        fetched: Fetched,
        command_id: str,
        now: datetime,
    ) -> CatalogVersion:
        document = record.head.document
        # The candidate's first MetadataObservation, recorded under this id once it exists
        # (``_reconcile_candidates``); the locator itself is never written to the shared catalog.
        evidence = {"kind": "metadata_observation", "id": view.observation_id, "locator_id": None}
        raw = {
            "envelope": {
                "id": "proposed",
                "schema_version": SCHEMA_VERSION,
                "recorded_at": now.isoformat().replace("+00:00", "Z"),
                "producer_id": PRODUCER,
                "retention_ref": document["envelope"]["retention_ref"],
                "input_refs": [evidence],
            },
            "ref": c201_ref(kind, "proposed", "0", "0" * 64, "selected_projection"),
            "kind": kind,
            # A nameless page is named neutrally: its locator (its query string, credentials or
            # signed tokens) never reaches the catalog every tenant reads (ADR-143 §5).
            "names": [n for n in fetched.names if n][:16] or [f"unnamed discovered {kind}"],
            "native_identities": [],
            "parent_refs": [],
            "authority_scope_claims": [],
            "metadata_observation_refs": [evidence],
            "readiness": "discovered",
            "health": "unknown",
            "expected_prior_ref": None,
        }
        try:
            return self.catalog.create_object(
                realm, raw, PRODUCER, command_id, now, tenant_id=record.tenant_id
            )
        except CatalogRefusal:
            raise DiscoveryRefusal("invalid", "candidate_not_recordable") from None

    # --- metadata check drafts ----------------------------------------------------------------

    def author_check(
        self,
        realm: str,
        body: Mapping[str, Any],
        expected_previous: tuple[str, str, str] | None,
        actor: str,
        now: datetime,
        *,
        tenant_id: str,
        object_version: tuple[str, str, str],
        object_kind: str,
        use_review_id: str,
        comparison_observation_id: str | None,
    ) -> Any:
        """Record a ``MetadataCheckDraft`` version once its references resolve: the exact
        catalog object version, the caller's metadata use review and (if named) an observation of
        that object by the caller's tenant."""
        object_id, version, digest = object_version
        with self._lock:
            state = self.catalog.record(realm, object_id)
            if state is None or state.kind not in OBJECT_KINDS:
                raise DiscoveryRefusal("absent", "catalog_object_absent")
            exact = state.version(version)
            if exact is None or exact.ref.digest != digest or object_kind != state.kind:
                raise DiscoveryRefusal("invalid", "catalog_object_ref_not_exact")
            review = self._metadata_review(realm, use_review_id, tenant_id, now)
            if review.candidates != (object_id,):
                # The review admits reading this object's metadata, not another's.
                raise DiscoveryRefusal("invalid", "metadata_use_not_of_object")
            if comparison_observation_id is not None and not any(
                o.observation_id == comparison_observation_id
                for o in self.freshness.chain(realm, tenant_id, object_id)
            ):
                raise DiscoveryRefusal("invalid", "comparison_observation_unknown")
            return self.freshness.append_check(
                realm, tenant_id, body, expected_previous, actor, now
            )


def _records_locator(document: Mapping[str, Any], wanted: str) -> bool:
    """Whether a catalog object version records the normalized locator ``wanted`` as the
    ``locator_id`` of one of its ``metadata_observation_refs`` (nowhere else on it)."""
    return any(
        ref["kind"] == "metadata_observation"
        and type(ref["locator_id"]) is str
        and normalized(ref["locator_id"]) == wanted
        for ref in document["metadata_observation_refs"]
    )


def _absolute(locator: str) -> bool:
    parts = urlsplit(locator)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _cell_key(cell: Mapping[str, Any]) -> tuple[str, str, str, str]:
    return (str(cell["kind"]), str(cell["id"]), str(cell["version"]), str(cell["digest"]["hex"]))


def _limits(document: Mapping[str, Any]) -> FrontierLimits:
    routes = {str(r["id"]): r for r in document["allowed_route_refs"]}
    return FrontierLimits(
        int(document["max_depth"]), int(document["max_new_origins"]),
        int(document["max_candidates"]), float(document["exploration_share"]),
        bool(document["discovery_disabled"]), routes,
    )  # fmt: skip


# The outcomes whose read of a known object is a metadata observation: a 2xx or 304 read, or a
# failed, restricted or unavailable answer (recorded as an unsuccessful check); a read the step
# itself refused (over its byte bound, too many links) is not.
RECORDED_OUTCOMES: Final = frozenset(
    {"observed", "fetch_failed", "fetch_restricted", "fetch_unavailable"}
)


def _outcome(fetched: Fetched, bound: int) -> str:
    """The step's disposition: observed, or the terminal reason of a failed read."""
    if fetched.wire_bytes > bound:
        return "fetch_over_byte_bound"
    if len(fetched.links) > MAX_LINKS:
        return "fetch_too_many_links"
    if fetched.http_result in ("new_representation", "not_modified"):
        return "observed"
    return f"fetch_{fetched.http_result}"
