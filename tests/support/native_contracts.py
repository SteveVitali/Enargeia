"""Native-contract test support: a synthetic admission world, document builders and seams.

``contract_world(now)`` builds one source catalog with a publisher, a publishing system, a dataset
and a distribution of ``TENANT`` (created by a fixture discovery agent), the synthetic policy world
of ``tests.support.use_policy`` with R1 bound to the dataset, R2 to the publisher and R3 to the
distribution, each walked to ``active`` by appointed fixture actors over two exact decisions (a
recurring acquisition of all three and a metadata read of R1), two permitting use reviews by the
fixture evaluator (the acquisition review covers the dataset, the publisher and the distribution:
every object a stream acquires from; the metadata review the dataset), and a ``NativeContracts``
registry over that desk with the fixture observation and route seams. Each step is a second after
the previous one, all of them a minute before ``now``.

``FixtureObservations`` stands in for the probe executor's recorded capability observations and
``FixtureRoutes`` for the route owner's admitted routes; both are engineered stand-ins, never
observation, route or current-control evidence. ``LosingContracts`` applies its next effect and
then loses the answer. The builders return exact C201/E201 documents as a client submits them
(server-owned members carry placeholders the registry replaces).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.admission import (
    EVALUATION_KIND,
    EVALUATION_SCHEMA,
    CandidateAdmission,
    UseReviewInput,
)
from engine.egress import AdmittedLimits, ParameterType, PathTemplate
from engine.native_contracts import (
    STREAM_KIND,
    AdmittedRoute,
    CapabilityObservation,
    ContractVersion,
    NativeContracts,
)
from engine.security import SecurityContext
from engine.source_catalog import CATALOG_OBJECT_SCHEMA, CatalogVersion, SourceCatalog
from engine.use_policy import PolicyRegistry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import PathParameter, TargetHead
from engine.workbench.native_contracts import (
    COMMANDS,
    NATIVE_CONTRACTS_PURPOSE,
    READS,
    NativeContractsOwner,
)
from engine.workbench.registration import GrantScope

from .admission import PURPOSE, cited, resource_citation, seeded_registry, use_scope
from .source_catalog import CatalogProvider, catalog_object
from .source_catalog import grant as catalog_grant
from .use_policy import (
    FP_ID,
    FP_R2,
    LIFECYCLE_PATH,
    R1,
    R2,
    R3,
    Available,
    decision_json,
    field_policy_json,
    kv,
    ref,
    resource_json,
    transition_json,
)

Doc = dict[str, Any]
REALM = "synthetic"
TENANT = "tenant-a"
OTHER = "tenant-b"
E201 = "urn:enargeia:phase2:E201:contracts:1"
HOST = "data.example.invalid"
ORIGIN_POLICY = "origin-policy-permits"
PROTOCOL_OPERATIONS = frozenset({"e201_precondition_read", "e201_ops_1", "e201_ops_2"})
CONTRACT_OPERATIONS = (
    PROTOCOL_OPERATIONS | frozenset(READS) | frozenset(COMMANDS)
    | {"e201_authoring_read", "e201_authoring_create"}
)  # fmt: skip
CONTRACT_PERMISSIONS = frozenset(
    catalog().operation(op).permission for op in CONTRACT_OPERATIONS
) | {"engine.catalog.read"}


def hex_of(label: str) -> str:
    """An illustrative non-placeholder digest (a zero digest is refused)."""
    return hashlib.sha256(label.encode()).hexdigest()


def c201(kind: str, identifier: str, version: str = "1", subject: str = "contract") -> Doc:
    """A cited C201 ``Ref`` with an illustrative digest."""
    digest = {"algorithm": "sha256", "hex": hex_of(f"{kind}/{identifier}/{version}"),
              "subject": subject}  # fmt: skip
    return {"kind": kind, "id": identifier, "version": version, "digest": digest}


def e201(kind: str, identifier: str, version: str | None = "1", schema: str | None = None) -> Doc:
    """A cited E201 ``Ref`` (unversioned when ``version`` is ``None``)."""
    out = {"schema_uri": schema or f"{E201}#/$defs/{kind}", "kind": kind, "id": identifier}
    if version is not None:
        out |= {"version": version, "digest": hex_of(f"{kind}/{identifier}/{version}")}
    return out


def exact_e201(version: ContractVersion) -> Doc:
    r = version.ref
    return {"schema_uri": r.schema_uri, "kind": r.kind, "id": r.id, "version": r.version,
            "digest": r.digest}  # fmt: skip


def evidence(kind: str, identifier: str) -> Doc:
    return {"kind": kind, "id": identifier, "locator_id": None}


def envelope() -> Doc:
    return {
        "id": "client-envelope",
        "schema_version": "client",
        "recorded_at": "2000-01-01T00:00:00Z",
        "producer_id": "client-producer",
        "retention_ref": c201("RetentionClass", "native-retention"),
        "input_refs": [evidence("metadata_observation", "catalog-card")],
    }


def wire_time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


@dataclass
class FixtureObservations:
    """The probe executor's recorded observations, as a stand-in (``unanswered``: it faults)."""

    found: dict[str, CapabilityObservation] = field(default_factory=dict)
    unanswered: bool = False

    def observation(
        self, realm: str, tenant_id: str, observation_id: str
    ) -> CapabilityObservation | None:
        if self.unanswered:
            raise ConnectionResetError("the observation owner did not answer")
        found = self.found.get(observation_id)
        return found if found is not None and found.tenant_id == tenant_id else None


@dataclass
class FixtureRoutes:
    """The route owner's admitted routes, keyed by the exact versioned origin policy reference and
    the deployment (``answer``: return this value whatever is asked, as a faulty owner might)."""

    routes: list[AdmittedRoute] = field(default_factory=list)
    calls: list[tuple[Doc, Doc]] = field(default_factory=list)
    answer: object = None

    def route(
        self,
        realm: str,
        tenant_id: str,
        origin_policy_ref: Mapping[str, Any],
        deployment_ref: Mapping[str, Any],
    ) -> AdmittedRoute | None:
        self.calls.append((dict(origin_policy_ref), dict(deployment_ref)))
        if self.answer is not None:
            return self.answer  # type: ignore[return-value]
        return next(
            (
                r for r in self.routes
                if dict(r.origin_policy_ref) == dict(origin_policy_ref)
                and dict(r.deployment_ref) == dict(deployment_ref)
            ),
            None,
        )  # fmt: skip


def admitted_route(
    deployment_ref: Mapping[str, Any], host: str = HOST, **limits: int
) -> AdmittedRoute:
    """The route the fixture route owner admitted for ``deployment_ref`` under the fixture origin
    policy (an engineered stand-in, never a route record)."""
    template = PathTemplate(
        "page", "/api/permits", ("offset",), {"offset": ParameterType("integer", 9)}
    )
    values = {"wire_bytes": 5_000_000, "decoded_bytes": 5_000_000, "request_seconds": 30,
              "connect_seconds": 5}  # fmt: skip
    admitted = AdmittedLimits(**(values | limits))
    return AdmittedRoute(
        e201("OriginPolicy", ORIGIN_POLICY), dict(deployment_ref), host, (template,), admitted
    )


@dataclass
class ContractWorld:
    now: datetime
    desk: CandidateAdmission
    contracts: NativeContracts
    observations: FixtureObservations
    publisher: CatalogVersion
    system: CatalogVersion
    dataset: CatalogVersion
    distribution: CatalogVersion
    acquisition_review: str
    metadata_review: str
    tenant: str = TENANT
    routes: FixtureRoutes = field(default_factory=FixtureRoutes)
    extraction_review: str | None = None
    # The use review of each native intake act (``native_acts``): act → evaluation id.
    native_reviews: dict[str, str] = field(default_factory=dict)

    @property
    def catalog(self) -> SourceCatalog:
        return self.desk.catalog

    @property
    def registry(self) -> PolicyRegistry:
        policy: PolicyRegistry = self.desk.policy
        return policy

    def route(self, host: str = HOST, **limits: int) -> AdmittedRoute:
        """The fixture route admitted for this world's publishing system."""
        return admitted_route(self.system.body()["ref"], host, **limits)

    # --- document builders ----------------------------------------------------------------

    def capability(
        self,
        name: str = "bulk",
        status: str = "documented_only",
        *,
        observations: Sequence[str] = (),
        expires_at: str | None = None,
        api_version: str | None = "v2",
    ) -> Doc:
        refs = [evidence("metadata_observation", "api-documentation")]
        refs += [evidence("capability_observation", o) for o in observations]
        return {
            "name": name,
            "status": status,
            "deployment_ref": self.system.body()["ref"],
            "api_version": api_version,
            "evidence_refs": refs,
            "limitation": "documentation states the bulk export; the source may change it",
            "expires_at": expires_at,
        }

    def stream_contract(self, **changes: Any) -> Doc:
        body: Doc = {
            "envelope": envelope(),
            "ref": c201(STREAM_KIND, "client-proposed"),
            "publisher_ref": self.publisher.body()["ref"],
            "system_ref": self.system.body()["ref"],
            "dataset_ref": self.dataset.body()["ref"],
            "distribution_refs": [self.distribution.body()["ref"]],
            "service_refs": [],
            "native_namespace": "permits-portal/building-permits",
            "source_epoch": "2030-portal-v2",
            "grain_statement": "one publisher-described permit row",
            "universe_statement": "permits the portal lists; see https://evil.example.invalid/x",
            "schema_ref": c201("ExternalSchema", "declared-schema", subject="schema"),
            "projection_ref": c201("Projection", "permitted-id-state"),
            "connector_ref": c201("ExternalConnector", "unregistered"),
            "parser_ref": c201("Parser", "strict-json-literal-parser"),
            "key_selectors": [],
            "capabilities": [self.capability()],
            "clock_semantics_refs": [],
            "deletion_semantics_refs": [],
            "policy_evaluation": {
                "contract_owner": "F1.UseEvaluation",
                "id": self.acquisition_review,
                "evidence_locator": "admission-desk",
            },
            "budget_ref": c201("BudgetRoot", "acquisition-root"),
            "retention_ref": c201("RetentionClass", "native-retention"),
            "allowed_claims": ["complete_for_declared_frame"],
            "owner_id": "client-owner",
        }
        return {**body, **changes}

    def connector(self, **changes: Any) -> Doc:
        body: Doc = {
            "name": "Portal bulk export connector",
            "version": "2.1.0",
            "implementation_ref": e201("ConnectorImplementation", "portal-bulk"),
            "platform": "bulk_file",
            "representation_mime_types": ["application/json"],
            "schema_ref": e201("NativeSchema", "declared-schema"),
            "parser_ref": e201("Parser", "strict-json-literal-parser"),
            "claimed_capabilities": [self.capability()],
            "origin_policy_ref": e201("OriginPolicy", ORIGIN_POLICY),
            "test_manifest_ref": e201("ConnectorTestManifest", "portal-cases"),
            "max_response_bytes": 2_000_000,
            "max_page_count": 50,
            "expected_previous": None,
        }
        return {**body, **changes}

    def probe(self, connector: Doc, **changes: Any) -> Doc:
        target = self.dataset.ref
        body: Doc = {
            "name": "Probe the portal bulk export",
            "version": "1",
            "expected_previous": None,
            "catalog_object_ref": {
                "schema_uri": CATALOG_OBJECT_SCHEMA,
                "kind": target.kind,
                "id": target.id,
                "version": target.version,
                "digest": target.digest,
            },
            "connector_ref": connector,
            "claimed_capabilities": [self.capability()],
            "test_manifest": {
                "cases": [
                    {
                        "case_id": "bulk-headers",
                        "fixture_ref": e201("Fixture", "bulk-headers"),
                        "expected_schema_ref": e201("NativeSchema", "declared-schema"),
                        "expected_verdict": "valid",
                        "expected_codes": [],
                    }
                ],
                "preserve_failures": True,
            },
            "max_requests": 3,
            "max_bytes": 100_000,
            "max_elapsed_ms": 10_000,
            "use_evaluation_ref": {
                "schema_uri": EVALUATION_SCHEMA,
                "kind": EVALUATION_KIND,
                "id": self.metadata_review,
            },
            "probe_class": "metadata_only",
        }
        return {**body, **changes}

    def native_schema(self, stream_id: str, **changes: Any) -> Doc:
        body: Doc = {
            "envelope": envelope(),
            "ref": c201("native_schema_revision", "client-proposed", subject="schema"),
            "stream_id": stream_id,
            "source_epoch": "2030-portal-v2",
            "declared_schema_refs": [evidence("metadata_observation", "declared-schema-page")],
            "observation_refs": [],
            "fields": [schema_field("PERMIT_NUM", key_role="candidate"), schema_field("STATUS")],
            "drift_class": "unknown",
            "affected_contract_refs": [],
        }
        return {**body, **changes}

    # --- library flows --------------------------------------------------------------------

    def create_connector(self, **changes: Any) -> ContractVersion:
        return self.contracts.author_connector(
            REALM, None, self.connector(**changes), None, "engineer", "c-connector", self.now,
            tenant_id=self.tenant,
        )  # fmt: skip

    def create_stream(self, **changes: Any) -> ContractVersion:
        return self.contracts.create_stream(
            REALM, self.stream_contract(**changes), "engineer", "c-stream", self.now,
            tenant_id=self.tenant,
        )  # fmt: skip

    def observe(self, stream: ContractVersion, connector: ContractVersion, **changes: Any) -> str:
        """Record (as the probe executor would) a qualifying observation of ``bulk``."""
        observation_id = f"observation-{len(self.observations.found) + 1}"
        base = CapabilityObservation(
            observation_id=observation_id,
            tenant_id=self.tenant,
            capability="bulk",
            deployment_ref=self.system.body()["ref"],
            api_version="v2",
            stream_id=stream.ref.id,
            source_epoch="2030-portal-v2",
            connector_ref=connector.ref.document(),
            status="qualified",
            observed_at=self.now - timedelta(minutes=5),
            valid_until=self.now + timedelta(days=30),
        )
        self.observations.found[observation_id] = replace(base, **changes)
        return observation_id

    def qualified_stream(self, **capability: Any) -> tuple[ContractVersion, ContractVersion]:
        """A stream bound to its native schema and connector whose ``bulk`` capability is
        claimed ``qualified`` with an actual observation: ``(stream head, connector)``."""
        connector = self.create_connector()
        stream = self.create_stream(connector_ref=connector.ref.document())
        schema = self.contracts.create_native_schema(
            REALM, self.native_schema(stream.ref.id), "engineer", "c-schema", self.now,
            tenant_id=self.tenant,
        )  # fmt: skip
        observation = self.observe(stream, connector)
        claim = self.capability(
            "bulk", "qualified", observations=[observation],
            expires_at=wire_time(self.now + timedelta(days=7)),
        ) | capability  # fmt: skip
        body = stream.body() | {
            "schema_ref": schema.ref.document(),
            "connector_ref": connector.ref.document(),
            "key_selectors": ["PERMIT_NUM"],
            "capabilities": [claim],
        }
        head = self.contracts.revise_stream(
            REALM, stream.ref.id, body, "engineer", "c-qualify", self.now, tenant_id=self.tenant
        )
        return head, connector


def schema_field(selector: str, **changes: Any) -> Doc:
    """A native field as the source states it: no declared type, units or codebook (unresolved
    meaning is kept, never filled in)."""
    body: Doc = {
        "selector": selector,
        "declared_type": None,
        "observed_types": ["string"],
        "units_claim": None,
        "codebook_refs": [],
        "required_for_contract": False,
        "key_role": "none",
        "missingness_states": ["source_omitted"],
    }
    return {**body, **changes}


def contract_world(
    now: datetime,
    tenant: str = TENANT,
    appointments: Mapping[str, frozenset[str]] | None = None,
    observations: FixtureObservations | None = None,
    registry_class: type[NativeContracts] = NativeContracts,
    routes: FixtureRoutes | None = None,
    extract_processors: Sequence[str] = (),
    native_acts: Sequence[str] = (),
) -> ContractWorld:
    """The synthetic admission world and registry (module docstring). With
    ``extract_processors``, the world also decides and reviews the ``extract`` act over the
    acquired resources for exactly those processors (``extraction_review``). With
    ``native_acts``, it decides and reviews each of those acts (``extract``, ``store``) over the
    acquired resources separately, for the native intake (``native_reviews``)."""
    moments = iter(now - timedelta(seconds=60 - i) for i in range(60))
    start = next(moments)
    registry = seeded_registry(start, appointments or {})
    for resource in (R2, R3):
        registry.record_resource(resource_json(resource.id), actor="agent", now=start)
    registry.record_field_policy(
        field_policy_json(FP_R2.id, [R2, R3], ["PERMIT_NUM", "STATUS"]), actor="assessor",
        now=start,
    )  # fmt: skip
    catalog_ = SourceCatalog()
    desk = CandidateAdmission(catalog_, registry, Available(), {PURPOSE: "general"})

    def create(kind: str, name: str) -> CatalogVersion:
        return catalog_.create_object(
            REALM, catalog_object(kind, (name,)), "fixture-discovery", f"fixture-{kind}",
            next(moments), tenant_id=tenant,
        )  # fmt: skip

    publisher = create("publisher", "City permits office")
    system = create("publishing_system", "Permits portal deployment")
    dataset = create("dataset", "Building permits")
    distribution = create("distribution", "Building permits JSON export")
    for target, resource in ((dataset, R1), (publisher, R2), (distribution, R3)):
        desk.bind(REALM, target.ref.id, (resource_citation(registry, resource),), "assessor",
                  "fixture-binding", next(moments))  # fmt: skip
    at = next(moments)
    acquisition = use_scope((R1, R2, R3), (FP_ID, FP_R2), valid_from=at)
    metadata = use_scope(act="access_document", valid_from=at)
    extraction = use_scope(
        (R1, R2, R3), (FP_ID, FP_R2), act="extract", valid_from=at,
        processors=[kv(p) for p in extract_processors],
    )  # fmt: skip
    scopes = [("D-acq", acquisition), ("D-meta", metadata)]
    if extract_processors:
        scopes.append(("D-extract", extraction))
    native = {
        act: use_scope((R1, R2, R3), (FP_ID, FP_R2), act=act, valid_from=at) for act in native_acts
    }
    scopes += [(f"D-native-{act}", scope) for act, scope in native.items()]
    for name, scope in scopes:
        registry.record_decision(decision_json(name, scope, assessed_at=at), actor="assessor",
                                 purpose_class="general", now=at)  # fmt: skip
    extra = [ref("D-extract")] if extract_processors else []
    extra += [ref(f"D-native-{act}") for act in native]
    decisions_of = {
        R1: [ref("D-acq"), ref("D-meta"), *extra],
        R2: [ref("D-acq"), *extra],
        R3: [ref("D-acq"), *extra],
    }
    for resource, decisions in decisions_of.items():
        for frm, nxt, actor, role, reviewer in LIFECYCLE_PATH:
            snapshot = registry.snapshot()
            if snapshot is None or snapshot.lifecycle[resource] != frm:
                continue
            at = next(moments)
            registry.record_transition(
                transition_json(resource, frm, nxt, actor, role, at, decisions=decisions),
                now=at, reviewer=reviewer,
            )  # fmt: skip
    snapshot = registry.snapshot()
    epoch = 0 if snapshot is None else snapshot.epoch
    reviews = []
    reviewed = [(acquisition, ("LM-R1", "LM-R2", "LM-R3")), (metadata, ("LM-R1",))]
    if extract_processors:
        reviewed.append((extraction, ("LM-R1", "LM-R2", "LM-R3")))
    reviewed += [(scope, ("LM-R1", "LM-R2", "LM-R3")) for scope in native.values()]
    for scope, lineage in reviewed:
        given = UseReviewInput(
            scope, (cited("Instrument", "terms-of-use"),), tuple(ref(n) for n in lineage), epoch
        )
        reviews.append(desk.review_use(REALM, given, "evaluator", "fixture-review",
                                       next(moments), tenant_id=tenant))  # fmt: skip
    seen = observations if observations is not None else FixtureObservations()
    routed = routes if routes is not None else FixtureRoutes()
    contracts = registry_class(desk, seen, routed)
    world = ContractWorld(now, desk, contracts, seen, publisher, system, dataset, distribution,
                          reviews[0].ref.id, reviews[1].ref.id, tenant, routed,
                          reviews[2].ref.id if extract_processors else None)  # fmt: skip
    offset = 3 if extract_processors else 2
    world.native_reviews = {act: reviews[offset + i].ref.id for i, act in enumerate(native)}
    if routes is None:
        routed.routes.append(world.route())
    return world


def contract_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> GrantScope:
    scope = catalog_grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == NATIVE_CONTRACTS_PURPOSE:
        scope = replace(scope, operations=CONTRACT_OPERATIONS,
                        permissions=scope.permissions | CONTRACT_PERMISSIONS)  # fmt: skip
    return replace(scope, **changes)


@dataclass
class ContractsProvider(CatalogProvider):
    """The fixture provider of the native-contract tests: the catalog provider, with the native
    contracts purpose's own operations and permissions and that owner's target heads."""

    contracts: NativeContractsOwner | None = None

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        scope = contract_grant(context.principal_id, context.tenant_id,
                               context.principal_scope_ref, now, purpose,
                               policy_epoch=self.epoch)  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        if operation_id.startswith("c201_ui03") and self.contracts is not None:
            return self.contracts.target_head(operation_id, path_parameters, scope)
        return super().target_head(operation_id, path_parameters, scope)


class LosingContracts(NativeContracts):
    """A ``NativeContracts`` whose next change, once armed, applies its effect and then loses
    the answer (a connection reset): the shared protocol must report the outcome unknown."""

    armed = False

    def lose_next(self) -> None:
        self.armed = True

    def _answer(self, result: Any) -> Any:
        if self.armed:
            self.armed = False
            raise ConnectionResetError("the registry's answer was lost after its effect")
        return result

    def create_stream(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().create_stream(*args, **kwargs))

    def author_connector(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().author_connector(*args, **kwargs))
