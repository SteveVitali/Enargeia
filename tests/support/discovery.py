"""Discovery test support: a synthetic catalog site, admitted seeds and campaign documents.

``FixtureSource`` answers metadata reads from in-memory synthetic pages (never a network; a
stand-in, never a source observation). A page lists its links; a conditional read whose validator
is the page's current one answers ``not_modified``. ``DiscoveryWorld`` builds the admission world
of ``tests.support.admission`` (one candidate catalog object of ``TENANT`` with R1 bound and an
active exact-use decision over a metadata read, ``access_document``), records ``SEED_URL`` on that
object as a locator of its metadata before its independent triage reviews that version (a seed is
admitted only at a locator the latest independent review saw and the head still records, ADR-144
§1; ``record_locator`` revises unreviewed, ``admit_locator`` revises and has it triaged), records a
permitting use review, a seed over it and a campaign registry. Fixture times are the policy
fixtures' synthetic clock (``future-ok: synthetic``), never observations.
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.admission import (
    CandidateAdmission,
    TriageInput,
    UseReview,
    UseReviewInput,
)
from engine.discovery import (
    RANKING_POLICY_REF,
    DiscoveryCampaigns,
    Fetched,
    FetchRequest,
    FieldValue,
    Link,
    MetadataFreshness,
    SeedInput,
)
from engine.discovery.documents import c201_ref
from engine.source_catalog import SourceCatalog
from engine.workbench.commands import PathParameter, TargetHead
from engine.workbench.discovery import DiscoveryOwner
from engine.workbench.registration import GrantScope

from .admission import (
    PURPOSE,
    REALM,
    TENANT,
    AdmissionProvider,
    AdmissionWorld,
    cited,
    resource_citation,
    seeded_registry,
    use_scope,
)
from .source_catalog import catalog_object, evidence, revision
from .use_policy import LIFECYCLE_PATH, R1, Available, decision_json, ref, transition_json

PORTAL = "https://portal.example.test"
OTHER_SITE = "https://other.example.test"
BLOCKED_SITE = "https://blocked.example.test"
SEED_URL = PORTAL + "/catalog"
BUDGET_ROOT = "ledger-discovery-root"
MAX_RESPONSE_BYTES = 4096


def cell(identifier: str = "cell-nyc-permits") -> dict[str, Any]:
    digest = hashlib.sha256(identifier.encode()).hexdigest()
    return c201_ref("CoverageCell", identifier, "1", digest, "contract")


def route(origin: str) -> dict[str, Any]:
    digest = hashlib.sha256(origin.encode()).hexdigest()
    return c201_ref("RoutePolicy", origin, "1", digest, "contract")


@dataclass
class Page:
    """One synthetic page: its links (``(locator, candidate kind or None)``), fields and names."""

    links: tuple[tuple[str, str | None], ...] = ()
    fields: tuple[FieldValue, ...] = ()
    names: tuple[str, ...] = ()
    validator: str = "v1"
    result: str = "new_representation"
    retained: bool = True


@dataclass
class FixtureSource:
    """In-memory synthetic pages answered as a ``MetadataSource`` (module docstring)."""

    pages: dict[str, Page] = field(default_factory=dict)
    reads: list[FetchRequest] = field(default_factory=list)
    max_response_bytes: int = MAX_RESPONSE_BYTES

    def fetch(self, request: FetchRequest) -> Fetched:
        self.reads.append(request)
        page = self.pages.get(request.locator)
        if page is None:
            return Fetched("unavailable", None, None, None, False, (), (), (), 0)
        if page.result != "new_representation":
            return Fetched(page.result, None, None, None, False, (), (), (), 10)
        if request.validator is not None and request.validator == page.validator:
            return Fetched("not_modified", None, page.validator, None, False, (), (), (), 10)
        digest = hashlib.sha256(f"{request.locator}|{page.validator}".encode()).hexdigest()
        links = tuple(Link(url, kind, "listed on the page") for url, kind in page.links)
        return Fetched(
            "new_representation", digest, page.validator, digest, page.retained, page.fields,
            links, page.names, 100,
        )  # fmt: skip


def site() -> dict[str, Page]:
    """The default synthetic portal: a catalog listing two datasets, a sub-catalog and links to
    an unlisted origin; the sub-catalog lists a third dataset."""
    return {
        SEED_URL: Page(
            links=(
                (PORTAL + "/dataset/permits", "dataset"),
                (PORTAL + "/dataset/inspections", "dataset"),
                (PORTAL + "/catalog/archive", None),
                (BLOCKED_SITE + "/dataset/x", "dataset"),
            ),
            fields=(FieldValue("title", "present", "NYC portal catalog"),),
            names=("NYC portal catalog",),
        ),
        PORTAL + "/dataset/permits": Page(
            fields=(
                FieldValue("title", "present", "Building permits"),
                FieldValue("download_locator", "present", PORTAL + "/files/permits.csv"),
                FieldValue("rights", "source_omitted", None),
            ),
            names=("Building permits",),
        ),
        PORTAL + "/dataset/inspections": Page(
            fields=(FieldValue("title", "present", "Inspections"),), names=("Inspections",)
        ),
        PORTAL + "/catalog/archive": Page(
            links=(
                (PORTAL + "/dataset/archive-permits", "dataset"),
                (PORTAL + "/dataset/permits", "dataset"),
            ),
        ),
        PORTAL + "/dataset/archive-permits": Page(
            fields=(FieldValue("title", "present", "Archived permits"),),
            names=("Archived permits",),
        ),
    }


def campaign_document(
    seeds: Iterable[str],
    review_id: str,
    *,
    cells: Iterable[dict[str, Any]] = (),
    routes: Iterable[str] = (PORTAL, OTHER_SITE),
    deadline: datetime,
    limits: Mapping[str, float | None] | None = None,
    **changes: Any,
) -> dict[str, Any]:
    """A closed C201 ``Campaign`` proposal (client-side envelope, ref and state: the registry
    replaces them)."""
    dims = limits if limits is not None else {
        "requests": 50, "attempts": 5, "wire_bytes": 10**6, "children": 50,
    }  # fmt: skip
    body: dict[str, Any] = {
        "envelope": {
            "id": "client-envelope",
            "schema_version": "client",
            "recorded_at": "2000-01-01T00:00:00Z",
            "producer_id": "client",
            "retention_ref": c201_ref(
                "RetentionClass", "metadata-retention", "1", "0" * 64, "contract"
            ),
            "input_refs": [],
        },
        "ref": c201_ref(
            "DiscoveryCampaign", "client-proposed", "0", "0" * 64, "selected_projection"
        ),
        "purpose": "find NYC building-permit sources",
        "workload_refs": [],
        "coverage_cell_refs": list(cells) or [cell()],
        "seed_refs": [{"kind": "evidence_object", "id": s, "locator_id": None} for s in seeds],
        "allowed_route_refs": [route(o) for o in routes],
        "metadata_admission": {
            "contract_owner": "F1.UseEvaluation",
            "id": review_id,
            "evidence_locator": "admission desk use review",
        },
        "ranking_policy_ref": dict(RANKING_POLICY_REF),
        "max_depth": 2,
        "max_new_origins": 1,
        "max_candidates": 10,
        "exploration_share": 0.5,
        "discovery_disabled": False,
        "budget": {
            "root_id": BUDGET_ROOT,
            "revision": "0",
            "absolute_deadline": deadline.isoformat().replace("+00:00", "Z"),
            "dimensions": [
                {
                    "name": n,
                    "limit": v,
                    "spent": 0,
                    "reserved": 0,
                    "unit": "count",
                    "currency": None,
                    "unknown_expenditure": False,
                }
                for n, v in dims.items()
            ],
            "owner_id": "budget-owner",
            "execution_enabled": True,
        },
        "schedule_ref": None,
        "state": "draft",
        "stop_rule": "stop when the frontier is exhausted or a cap is reached",
    }
    body.update(changes)
    return body


class Crashes:
    """A boundary seam that raises ``Crash`` once at a named boundary."""

    def __init__(self) -> None:
        self.at: str | None = None
        self.seen: list[str] = []

    def __call__(self, boundary: str) -> None:
        from engine.discovery import Crash

        self.seen.append(boundary)
        if boundary == self.at:
            self.at = None
            raise Crash(boundary)


class DiscoveryWorld:
    """An admission world with a permitting metadata use review, a seed and a registry."""

    def __init__(
        self,
        pages: dict[str, Page] | None = None,
        *,
        boundary: Callable[[str], None] | None = None,
        triaged: bool = True,
    ) -> None:
        self.base = AdmissionWorld()
        base = self.base
        # ``SEED_URL`` is recorded on the object before its independent triage reviews it.
        self.record_locator(SEED_URL)
        base.walk("provenance_checked")
        base.bind()
        if triaged:  # ``False``: no independent approval of the object exists
            base.triage()
        self.scope = use_scope(act="access_document")
        base.decide(self.scope)
        base.walk("active", decision="D-use")
        self.review = base.review(self.scope)
        self.source = FixtureSource(pages if pages is not None else site())
        self.crashes = Crashes()
        self.ids = 0
        self.uid = secrets.token_hex(3)  # unique across worlds sharing one kernel database
        self.campaigns = DiscoveryCampaigns(
            base.desk, self.source, freshness=MetadataFreshness(self.new_id),
            new_id=self.new_id, boundary=boundary or self.crashes,
        )  # fmt: skip
        self.registered: list[Any] = []
        self.keys = 0

    def record_locator(self, locator: str, object_id: str | None = None) -> None:
        """Record ``locator`` on the catalog object (default: the reviewed one) as a locator of
        its metadata, by a revision of its own tenant that no independent step reviews."""
        admit_locator(self.base.catalog, object_id or self.base.candidate_id, locator,
                      self.base.tick())  # fmt: skip

    def admit_locator(self, locator: str) -> None:
        """Record ``locator`` on the reviewed catalog object (``record_locator``), then have an
        approver who never authored the object triage that exact version (one readiness step):
        a seed is admitted only at a locator the latest independent review saw (ADR-144 §1)."""
        self.record_locator(locator)
        self.base.triage()

    def new_id(self, prefix: str) -> str:
        self.ids += 1
        return f"{prefix}-{self.uid}-{self.ids:04d}"

    @property
    def now(self) -> datetime:
        return self.base.clock

    def tick(self) -> datetime:
        return self.base.tick()

    def register(self, start: Any) -> str:
        self.registered.append(start)
        return f"job-{start.iteration_id}-{start.start_ordinal}"

    def seed(self, locator: str = SEED_URL, **changes: Any) -> Any:
        given = SeedInput(locator, "catalog", cell(), self.review.evaluation.id, "admitted portal")
        given = replace(given, **changes)
        self.keys += 1
        return self.campaigns.add_seed(
            REALM, given, "operator", f"cmd-{self.keys}", self.tick(), tenant_id=TENANT
        )

    def document(self, seeds: Iterable[str], **changes: Any) -> dict[str, Any]:
        return campaign_document(
            seeds, self.review.evaluation.id, deadline=self.now + timedelta(days=30), **changes
        )

    def create(self, seeds: Iterable[str] | None = None, **changes: Any) -> Any:
        ids = [self.seed().seed_id] if seeds is None else list(seeds)
        self.keys += 1
        return self.campaigns.create(
            REALM, self.document(ids, **changes), "operator", f"cmd-{self.keys}", self.tick(),
            tenant_id=TENANT,
        )  # fmt: skip

    def start(self, version: Any, *, tenant_id: str = TENANT) -> Any:
        self.keys += 1
        return self.campaigns.start_iteration(
            REALM, version.campaign_id, version.ref, "operator", f"cmd-{self.keys}", self.tick(),
            tenant_id=tenant_id, register=self.register,
        )  # fmt: skip

    def run(self, iteration_id: str, fence: int = 1, holder: str = "job-a") -> Any:
        return self.campaigns.run_iteration(REALM, iteration_id, holder, fence, self.tick)

    def second_use(self) -> tuple[Any, dict[str, Any]]:
        """A second permitting metadata use review (another channel, its own decision)."""
        scope = use_scope(act="access_document", channels=("internal_design",))
        self.base.decide(scope, object_id="D-seed")
        return self.base.review(scope), scope

    def withdraw_second_use(self) -> None:
        """Suspend the second use's decision by a superseding version: its exact request is
        denied from now on, the first use's still permits."""
        now = self.tick()
        scope = use_scope(act="access_document", channels=("internal_design",), valid_from=now)
        value = decision_json("D-seed", scope, version="2", supersedes=ref("D-seed"),
                              record_state="suspended", assessed_at=now)  # fmt: skip
        self.base.registry.record_decision(value, actor="assessor", purpose_class="general",
                                           now=now)  # fmt: skip

    def head(self, campaign_id: str) -> Any:
        state = self.campaigns.campaign(REALM, campaign_id)
        assert state is not None
        return state.head

    def entries(self, iteration_id: str) -> Any:
        frontier = self.campaigns.frontier(REALM, iteration_id)
        assert frontier is not None
        return self.campaigns.read(frontier.views)

    def candidates(self) -> list[Any]:
        """The catalog objects the campaigns created (not the admission world's own)."""
        return [
            s for s in self.base.catalog.objects(REALM)
            if s.events and s.events[0].command_id.startswith("discovery-candidate:")
        ]  # fmt: skip


class DiscoveryProvider(AdmissionProvider):
    """The fixture provider with the discovery owner's campaign head for an item command."""

    discovery: DiscoveryOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        if operation_id.startswith("c201_ui05") and self.discovery is not None:
            return self.discovery.target_head(operation_id, path_parameters, scope)
        return super().target_head(operation_id, path_parameters, scope)


def admit_locator(catalog: SourceCatalog, object_id: str, locator: str, now: datetime) -> None:
    """Revise the catalog object (by its own tenant, ``TENANT`` or the object's) so its
    ``metadata_observation_refs`` record ``locator`` as a locator of its metadata."""
    state = catalog.record(REALM, object_id)
    assert state is not None
    head = state.head.body()
    refs = [
        *head["metadata_observation_refs"],
        evidence("metadata_observation", f"admitted-locator-{len(state.versions)}", locator),
    ]
    catalog.revise_object(
        REALM, object_id, revision(head, metadata_observation_refs=refs), "author",
        f"admit-{object_id}-{len(state.versions)}", now, tenant_id=state.tenant_id,
    )  # fmt: skip


def metadata_admission(
    now: datetime, tenant_id: str, appointments: Mapping[str, frozenset[str]]
) -> tuple[CandidateAdmission, str, UseReview]:
    """An admission desk on ``now``'s clock (the browser server's) whose tenant owns one catalog
    object admitted for a metadata read: ``SEED_URL`` recorded on it, R1 bound to it by the
    platform-scope library act, an
    effective exact decision over an ``access_document`` scope, R1 walked to ``active`` by
    appointed fixture actors, an independent triage approval of the version recording
    ``SEED_URL`` (ADR-144 §1) and a permitting use review by the fixture evaluator. Each step is
    a second after the previous one, all of them a minute before ``now``. Returns the desk, the
    catalog object and the review."""
    moments = iter(now - timedelta(seconds=60 - i) for i in range(60))
    start = next(moments)
    registry = seeded_registry(start, appointments)
    catalog = SourceCatalog()
    desk = CandidateAdmission(catalog, registry, Available(), {PURPOSE: "general"})
    created = catalog.create_object(
        REALM, catalog_object("catalog", ("NYC portal catalog",)), "fixture-discovery",
        "fixture-seed-object", next(moments), tenant_id=tenant_id,
    )  # fmt: skip
    admit_locator(catalog, created.ref.id, SEED_URL, next(moments))
    desk.bind(REALM, created.ref.id, (resource_citation(registry),), "assessor",
              "fixture-binding", next(moments))  # fmt: skip
    at = next(moments)
    scope = use_scope(act="access_document", valid_from=at)
    registry.record_decision(decision_json("D-use", scope, assessed_at=at), actor="assessor",
                             purpose_class="general", now=at)  # fmt: skip
    for frm, nxt, actor, role, reviewer in LIFECYCLE_PATH:
        snapshot = registry.snapshot()
        if snapshot is None or snapshot.lifecycle[R1] != frm:
            continue
        at = next(moments)
        registry.record_transition(
            transition_json(R1, frm, nxt, actor, role, at, decisions=[ref("D-use")]), now=at,
            reviewer=reviewer,
        )  # fmt: skip
    # An approver who never authored the object triages the exact version recording SEED_URL.
    state = catalog.record(REALM, created.ref.id)
    assert state is not None
    citation = resource_citation(registry)
    triage = TriageInput(state.head.ref, "approve", (citation,),
                         (cited("Rubric", "triage-rubric"),), ())  # fmt: skip
    desk.triage(REALM, created.ref.id, triage, "assessor", "fixture-triage", next(moments),
                tenant_id=tenant_id)  # fmt: skip
    snapshot = registry.snapshot()
    epoch = 0 if snapshot is None else snapshot.epoch
    given = UseReviewInput(scope, (cited("Instrument", "terms-of-use"),), (ref("LM-R1"),), epoch)
    review = desk.review_use(REALM, given, "evaluator", "fixture-review", next(moments),
                             tenant_id=tenant_id)  # fmt: skip
    return desk, created.ref.id, review
