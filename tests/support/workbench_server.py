"""The workbench test server for the browser suite: the real workbench on a loopback port.

``frontend/tests/browser/support/workbench-server.ts`` runs it as ``python -u -m
tests.support.workbench_server`` from the repository root (its ``WORKBENCH_SERVER_MODULE`` names
this module). It prints the origin as one JSON line, then answers one JSON command per stdin line
over private process pipes: a synthetic delivery code (no mailbox HTTP URL), the inert account
acknowledgement, and switches for the fixture current-control witness and registration provider.
The commands are ``Op``; the browser side's ``ServerCommand`` union names the same set
(``tests/engine/workbench/test_workbench_server.py`` checks both). ``Control`` and ``Provider`` are
also the pytest tests' fixture witness and provider.
"""

from __future__ import annotations

import json
import os
import select
import socket
import sys
import threading
from collections.abc import Callable, Iterable
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from enum import StrEnum
from functools import partial
from types import SimpleNamespace
from typing import Any
from wsgiref.simple_server import make_server

import psycopg
from django.core.wsgi import get_wsgi_application
from django.template.loader import render_to_string

from engine.admission import CandidateAdmission
from engine.causal_lineage import whole_scope
from engine.content_inspection import Node
from engine.discovery import RANKING_POLICY_REF, DiscoveryCampaigns
from engine.review_decisions import ReviewDecisionBook
from engine.security import SecurityContext
from engine.security.identity.signup import _public_result_supported
from engine.source_catalog import SourceCatalog
from engine.workbench import Evidence, GrantScope, Subject, catalog
from engine.workbench.__main__ import SETTINGS_MODULE, PrivateRequestHandler
from engine.workbench.acquisition import AcquisitionOwner
from engine.workbench.admission import CandidateAdmissionOwner
from engine.workbench.commands import (
    Absence,
    BudgetRootState,
    CommandRegistry,
    Invocation,
    KindOwner,
    Namespace,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    ResultVisibility,
    TargetHead,
)
from engine.workbench.containment import ContainmentOwner
from engine.workbench.discovery import DiscoveryOwner
from engine.workbench.extraction import ExtractionOwner
from engine.workbench.jobs import JOBS_PURPOSE
from engine.workbench.native_contracts import NativeContractsOwner
from engine.workbench.ontology_registry import OntologyRegistryOwner
from engine.workbench.operations import OPERATIONS_PURPOSE, OperationsOwner
from engine.workbench.review_decisions import ReviewDecisionsOwner
from engine.workbench.runtime import runtime
from engine.workbench.source_catalog import SourceCatalogOwner

from .acquisition import (
    AcquisitionProvider,
    AcquisitionWorld,
    FixtureJobs,
    acquisition_world,
)
from .acquisition import ok as acquisition_ok
from .acquisition import page as acquisition_page
from .admission import (
    PURPOSE,
    AdmissionProvider,
    lose_next_review,
    resource_citation,
    seeded_registry,
)
from .canonical_commits import ROOT as COMMIT_ROOT
from .canonical_commits import accepted_proposal
from .causal_lineage import assertion
from .commit_routes import CommitsProvider, LosingStore, mount_commits
from .containment import ContainmentProvider, seed_world
from .content_inspection import content, effect, pinning
from .content_routes import ContentProvider, MountedContent
from .database.contract_rows import CoreContractRows
from .discovery import DiscoveryProvider, FixtureSource, cell, metadata_admission, site
from .extraction import PDF as EXTRACTION_PDF
from .extraction import (
    ExtractionProvider,
    ExtractionWorld,
    ScriptedExtractor,
    extraction_world,
    ten_page_output,
)
from .extraction import e201_ref as extraction_ref
from .index_routes import IndexesProvider, MountedIndexes
from .jobs import (
    BUDGET_OWNER,
    FixtureEvidence,
    FixtureOrigins,
    FixtureReferences,
    JobsProvider,
    JobsWorld,
    build_world,
    install,
    jobs_grant,
    origin_record,
)
from .lineage_routes import LineageProvider, MountedLineage, path_id
from .native_acceptance import AcceptanceProvider, permits
from .native_acceptance_routes import AcceptanceMount
from .native_contracts import REALM as CONTRACT_REALM
from .native_contracts import (
    ContractsProvider,
    ContractWorld,
    LosingContracts,
    contract_world,
    exact_e201,
)
from .native_contracts import wire_time as contract_time
from .native_handle_routes import NativeHandlesProvider, mount_native_handles
from .native_handles import writer_database
from .normalization_routes import ROOT as NORMALIZATION_ROOT
from .normalization_routes import (
    MountedNormalization,
    NormalizationProvider,
    mount_normalization,
)
from .ontology import FixtureComponents, LosingRegistry, MeaningProvider, component
from .operations import (
    BUDGET_ROOT,
    MemoryControlState,
    OperationsProvider,
    operations_grant,
)
from .postgres import (
    PgCluster,
    StorageDb,
    build_core_contract_database,
    build_row_security_database,
    build_storage_database,
    open_cluster,
    session_server,
)
from .provenance import authority as provenance_authority
from .reconciliation_routes import MountedReconciliation, ReconciliationProvider
from .relation_plan_routes import MountedPlans, PlansProvider
from .relation_planning import LICENCE, entity
from .release_routes import MountedReleases, ReleasesProvider
from .repair_routes import MountedRepairs, RepairsProvider
from .resolution_candidate_routes import CandidatesProvider, MountedCandidates
from .source_catalog import BUDGET_ROOT as CATALOG_ROOT
from .source_catalog import (
    FIXTURE_KIND,
    CatalogProvider,
    FixtureReviewTarget,
    LosingCatalog,
    catalog_object,
    fixture_locator,
    rubric_ref,
)
from .source_catalog import REALM as CATALOG_REALM
from .use_policy import Available
from .use_policy import World as PolicyWorld
from .work_items import WorkRows, job_ref


class Control:
    """Fixture current-control witness: always available."""

    def available(self, tenant_id: str, now: datetime) -> bool:
        return True


class Provider:
    """Fixture registration provider for the principal and tenant in ``ids``."""

    def __init__(self, ids: dict[str, Any]) -> None:
        self.ids = ids
        self.allow_registration = True
        self.show_capabilities = True
        self.expired = False
        # ``widen``: every catalog capability and operation is granted (paging and graph bounds).
        self.wide = False
        self.epoch = 0
        # ``connect_ontology``: a second signed-in principal (an independent reviewer).
        self.also: set[tuple[str, str]] = set()

    def current(self, context: SecurityContext, realm: str, now: datetime) -> GrantScope | None:
        principal = (context.principal_id, context.tenant_id)
        if principal != (self.ids["principal_id"], self.ids["tenant_id"]) and (
            principal not in self.also
        ):
            return None
        return GrantScope(
            principal_id=context.principal_id,
            tenant_id=context.tenant_id,
            principal_scope_ref=context.principal_scope_ref,
            realm=realm,
            purpose="workbench_registration",
            operations=self._operations(),
            permissions=frozenset(
                {catalog().operation(key).permission for key in self._operations()}
                if self.allow_registration
                else set()
            ),
            policy_epoch="fixture-epoch" + (f"-{self.epoch}" if self.epoch else ""),
            expires_at=now if self.expired else context.expires_at,
            policy_permits=True,
            lineage_complete=True,
            retention_permits=True,
        )

    def _operations(self) -> frozenset[str]:
        if self.wide:
            return frozenset(catalog().operation_ids)
        return frozenset({"arch_c01_4", "e201_semantic_operator_registries_post"})

    def visible_capabilities(self, scope: GrantScope) -> frozenset[str]:
        if not self.show_capabilities:
            return frozenset()
        if self.wide:
            return frozenset(row["id"] for row in catalog().manifest()["capabilities"])
        return frozenset(
            row["id"]
            for row in catalog().manifest()["capabilities"]
            if row["id"] == "ARCH-C01"
            or "e201_semantic_operator_registries_post" in row["operation_ids"]
        )

    def subject(self, scope: GrantScope, operation_id: str) -> Subject:
        return Subject()

    def evidence(self, scope: GrantScope, cap: str) -> Evidence:
        return Evidence(
            capability_id=cap,
            stage="O208",
            version=catalog().version,
            designed=True,
            implemented=False,
            bound=False,
            fixture_tested=True,
            runtime_verified=None,
            quality_demonstrated=None,
        )


COMMAND_PURPOSE = "workbench fixture authoring"
_COMMAND_OPERATIONS = frozenset(
    {"e201_precondition_read", "e201_ops_1", "e201_ops_2", "e201_authoring_create"}
)


class Commands:
    """Fixture command provider for the principal and tenant in ``ids``: the synthetic realm,
    one journey purpose, control generation 1 and the admitted budget root ``fixture-root``.
    Absence is never reconciled (lookups of unseen keys stay unknown)."""

    realm = "synthetic"
    complete_readiness: object | None = None

    def __init__(self, ids: dict[str, Any]) -> None:
        self.ids = ids

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if purpose != COMMAND_PURPOSE or context.principal_id != self.ids["principal_id"]:
            return None
        return GrantScope(
            principal_id=context.principal_id,
            tenant_id=context.tenant_id,
            principal_scope_ref=context.principal_scope_ref,
            realm=realm,
            purpose=purpose,
            operations=_COMMAND_OPERATIONS,
            permissions=frozenset(
                {
                    "engine.commands.inspect",
                    "engine.operations.read",
                    "engine.operations.lookup",
                    "engine.artifact.author",
                    "engine.meaning.author",
                }
            ),
            policy_epoch="fixture-epoch",
            expires_at=context.expires_at,
            policy_permits=True,
            lineage_complete=True,
            retention_permits=True,
        )

    def control_generation(self, tenant_id: str, now: datetime) -> int:
        return 1

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        return None

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return "admitted" if budget_root_id == "fixture-root" else "absent"

    def reconcile_absence(
        self, namespace: Namespace, fingerprint: str, now: datetime
    ) -> Absence | None:
        return None

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> ResultVisibility | None:
        return "unavailable"

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None:
        return None


class KindOwnerFixture:
    """Fixture owner of the ``KnowledgeDefinition`` authoring kind (no storage, no read)."""

    def author(self, invocation: Invocation) -> OwnerResult:
        ref = Ref(
            "urn:enargeia:phase2:E201:fixture-state:2",
            "KnowledgeDefinition",
            invocation.command_id,
            "1",
            "0" * 64,
        )
        audit = Ref(ref.schema_uri, "AuditReceipt", "audit-" + invocation.command_id, "1", "1" * 64)
        return OwnerResult(
            ref, None, "succeeded", Progress(1, 1, "fixture command", None), (ref,), audit
        )

    def read(
        self,
        scope: GrantScope,
        artifact_id: str,
        version: str | None,
        now: datetime,
        invocation: object,
    ) -> None:
        return None

    def kinds(self, tenant_id: str, realm: str, artifact_id: str) -> None:
        return None


class OperationsCommands(OperationsProvider):
    """The operations fixture provider: the signed-in principal's operations grant (without the
    control permission once ``revoked``) over the in-memory control state's owner."""

    def __init__(self, ids: dict[str, Any], owner: OperationsOwner) -> None:
        self.ids = ids
        self.owner = owner
        self.generation = 0
        self.root = "admitted"
        self.root_id = BUDGET_ROOT
        self.revoked = False

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if purpose != OPERATIONS_PURPOSE or context.principal_id != self.ids["principal_id"]:
            return None
        grant = operations_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now
        )
        if self.revoked:
            return replace(grant, permissions=grant.permissions - {"engine.operations.control"})
        return grant


class JobsCommands(JobsProvider):
    """The job fixture provider: the signed-in principal's job grant (without the permissions a
    test ``revoke_jobs`` removed) over the real job owner and kernel."""

    def __init__(self, ids: dict[str, Any], world: JobsWorld) -> None:
        super().__init__(
            jobs_grant(ids["principal_id"], ids["tenant_id"], "", datetime.now()), world.owner
        )
        self.ids = ids
        self.world = world
        self.admitted = 0
        self.removed: frozenset[str] = frozenset()

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if purpose != JOBS_PURPOSE or context.principal_id != self.ids["principal_id"]:
            return None
        grant = jobs_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now
        )
        return replace(grant, permissions=grant.permissions - self.removed)


def jobs_world(stack: ExitStack, tenant_id: str) -> JobsWorld:
    """A throwaway PostgreSQL installation (Docker, or ``ENARGEIA_TEST_PG_DSN``) with the job
    owner over it and three fixture jobs: ``job-held`` (an unknown hand-off, held for
    reconciliation), ``job-ready`` (an unadopted root, queued) and its child ``job-child``."""
    dsn = stack.enter_context(contextmanager(session_server)())
    cluster = stack.enter_context(contextmanager(open_cluster)(dsn))
    database = build_core_contract_database(cluster)
    with cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    world = build_world(cluster, database, tenant_id=tenant_id)
    world.admit("job-held")
    world.adopt("ledger-job-held")
    world.handler.script["job-held"] = ["unknown"]
    world.worker.run_once()
    world.admit("job-ready")
    world.admit("job-child", parent="job-ready")
    return world


RATE_EVIDENCE = Ref("urn:test:evidence", "SourceLimit", "limit-1")
CANARY_PLAN = Ref("urn:test:plans", "CanaryPlan", "canary-1", "1", "d" * 64)
ALLOCATION_POLICY = Ref("urn:test:policies", "AllocationPolicy", "policy-1", "1", "e" * 64)
WORK_OWNER = "principal-work-owner"


def connect_producers(world: JobsWorld, principal_id: str) -> None:
    """Connect a fixture for every other owner's seam of the job owner and the rows its reads
    show: an appointed budget owner (``principal_id``) with a source gate, two origins with their
    rate references, an exact allocation policy, a root with known cash (``job-cash``), a
    succeeded job (``job-done``) with its cost and work, an unresolved work item of ``job-ready``
    and an eligible work owner. Synthetic stand-ins: no appointment or gate is claimed."""
    owner = world.owner
    origin = origin_record(
        world.scope_id, world.tenant_id, "origin-a", lease_keys=("lease-job-ready",)
    )
    other = origin_record(world.scope_id, world.tenant_id, "origin-b", unknown_codes=())
    owner.origin_source = FixtureOrigins((origin, other))
    owner.rate_references = FixtureReferences(
        {
            ("origin", origin.origin_ref),
            ("source_limit_evidence", RATE_EVIDENCE),
            ("canary_plan", CANARY_PLAN),
        }
    )
    owner.allocation_policy = ALLOCATION_POLICY
    owner.decision_evidence = FixtureEvidence()
    owner.budget_owners = world.appointed(world.member(principal_id), BUDGET_OWNER)
    world.admit("job-cash", cash_minor_units=500, cash_currency="USD")
    world.admit("job-done")
    world.adopt("ledger-job-done")
    world.worker.run_once()
    work = WorkRows(world)
    work.principal(WORK_OWNER)
    work.item("work-done", "job-done")
    work.entry("work-done", job_ref(world, "job-done"), root="ledger-job-done", budget_ref=None)
    work.entry(
        "work-done",
        job_ref(world, "job-done"),
        root="ledger-job-done",
        row_active=None,
        active_seconds=None,
        missing_reason="not timed",
        start="2026-11-12T12:30:00Z",
        end=None,
        budget_ref=None,
    )
    work.wait("work-done")
    work.cash("cash-done", "ledger-job-done")
    work.item("work-ready", "job-ready")


class Op(StrEnum):
    """The test server's commands: the ``op`` member of each stdin line."""

    DELIVERY = "delivery"
    RENDER_ACK = "render_ack"
    ENABLE = "enable"
    DISABLE = "disable"
    EXPIRE_REGISTRATION = "expire_registration"
    HIDE_CAPABILITIES = "hide_capabilities"
    DENY_REGISTRATION = "deny_registration"
    STALL_REFUSAL = "stall_refusal"
    RELEASE_REFUSAL = "release_refusal"
    PEER_CLOSED = "peer_closed"
    WIDEN = "widen"
    ADVANCE_EPOCH = "advance_epoch"
    CONNECT_COMMANDS = "connect_commands"
    CONNECT_OPERATIONS = "connect_operations"
    PREPARE_CONTROL = "prepare_control"
    LOSE_CONTROL_ANSWER = "lose_control_answer"
    FENCE_DEPLOYMENT = "fence_deployment"
    RESET_ONLY_RECOVERY = "reset_only_recovery"
    REVOKE_CONTROL = "revoke_control"
    CONNECT_ONTOLOGY = "connect_ontology"
    LOSE_ONTOLOGY_ANSWER = "lose_ontology_answer"
    REVOKE_MEANING = "revoke_meaning"
    ADVANCE_MEANING_EPOCH = "advance_meaning_epoch"
    CONNECT_JOBS = "connect_jobs"
    REVOKE_JOBS = "revoke_jobs"
    CONNECT_JOB_PRODUCERS = "connect_job_producers"
    ADMIT_JOBS = "admit_jobs"
    HOLD_EXHAUSTED_JOB = "hold_exhausted_job"
    CONNECT_CONTAINMENT = "connect_containment"
    REVOKE_CONTAINMENT = "revoke_containment"
    CONNECT_CATALOG = "connect_catalog"
    LOSE_CATALOG_ANSWER = "lose_catalog_answer"
    REVOKE_CATALOG = "revoke_catalog"
    ADVANCE_CATALOG_EPOCH = "advance_catalog_epoch"
    ADD_REVIEW_CANDIDATE = "add_review_candidate"
    CONNECT_ADMISSION = "connect_admission"
    LOSE_ADMISSION_ANSWER = "lose_admission_answer"
    CONNECT_DISCOVERY = "connect_discovery"
    RUN_DISCOVERY = "run_discovery"
    CONNECT_NATIVE_CONTRACTS = "connect_native_contracts"
    OBSERVE_CAPABILITY = "observe_capability"
    LOSE_NATIVE_CONTRACTS_ANSWER = "lose_native_contracts_answer"
    CONNECT_ACQUISITION = "connect_acquisition"
    RUN_ACQUISITION = "run_acquisition"
    LOSE_ACQUISITION_ANSWER = "lose_acquisition_answer"
    CONNECT_EXTRACTION = "connect_extraction"
    EXECUTE_EXTRACTION = "execute_extraction"
    CONNECT_COMMITS = "connect_commits"
    LOSE_COMMITS_ANSWER = "lose_commits_answer"
    STALE_COMMIT_HEAD = "stale_commit_head"
    CONNECT_NATIVE_HANDLES = "connect_native_handles"
    CONNECT_NATIVE_ACCEPTANCE = "connect_native_acceptance"
    DECIDE_NATIVE_ACCEPTANCE = "decide_native_acceptance"
    LOSE_NATIVE_ACCEPTANCE_ANSWER = "lose_native_acceptance_answer"
    CONNECT_NORMALIZATION = "connect_normalization"
    LOSE_NORMALIZATION_ANSWER = "lose_normalization_answer"
    JUDGE_NORMALIZATION_USE = "judge_normalization_use"
    CONNECT_RECONCILIATION = "connect_reconciliation"
    JUDGE_ASSERTION_USE = "judge_assertion_use"
    CONNECT_LINEAGE = "connect_lineage"
    LOSE_LINEAGE_ANSWER = "lose_lineage_answer"
    CONTAIN_SCOPE = "contain_scope"
    CONNECT_CONTENT = "connect_content"
    SPOIL_CONTENT = "spoil_content"
    CONNECT_RELATIONS = "connect_relations"
    CONNECT_INDEXES = "connect_indexes"
    END_INDEX_OPERATION = "end_index_operation"
    LOSE_INDEXES_ANSWER = "lose_indexes_answer"
    CONNECT_RELEASES = "connect_releases"
    END_RELEASE_OPERATION = "end_release_operation"
    LOSE_RELEASES_ANSWER = "lose_releases_answer"
    CONNECT_CANDIDATES = "connect_candidates"
    END_CANDIDATE_RUN = "end_candidate_run"
    CONNECT_REPAIRS = "connect_repairs"


# The request fields each command carries besides ``op``; the server refuses any other set, and
# tests/engine/workbench/test_workbench_server.py checks the browser union names the same.
OP_FIELDS: dict[Op, frozenset[str]] = {
    Op.DELIVERY: frozenset({"mailbox", "path"}),
    Op.RENDER_ACK: frozenset({"request_id"}),
    Op.ENABLE: frozenset({"mailbox", "password"}),
    Op.DISABLE: frozenset(),
    Op.EXPIRE_REGISTRATION: frozenset(),
    Op.HIDE_CAPABILITIES: frozenset(),
    Op.DENY_REGISTRATION: frozenset(),
    Op.STALL_REFUSAL: frozenset(),
    Op.RELEASE_REFUSAL: frozenset(),
    Op.PEER_CLOSED: frozenset(),
    Op.WIDEN: frozenset(),
    Op.ADVANCE_EPOCH: frozenset(),
    Op.CONNECT_COMMANDS: frozenset({"mailbox", "password"}),
    Op.CONNECT_OPERATIONS: frozenset({"mailbox", "password"}),
    Op.PREPARE_CONTROL: frozenset({"scope", "action", "available"}),
    Op.LOSE_CONTROL_ANSWER: frozenset(),
    Op.FENCE_DEPLOYMENT: frozenset(),
    Op.RESET_ONLY_RECOVERY: frozenset(),
    Op.REVOKE_CONTROL: frozenset(),
    Op.CONNECT_ONTOLOGY: frozenset({"mailbox", "password"}),
    Op.LOSE_ONTOLOGY_ANSWER: frozenset(),
    Op.REVOKE_MEANING: frozenset({"permission"}),
    Op.ADVANCE_MEANING_EPOCH: frozenset(),
    Op.CONNECT_JOBS: frozenset({"mailbox", "password"}),
    Op.REVOKE_JOBS: frozenset({"permission"}),
    Op.CONNECT_JOB_PRODUCERS: frozenset(),
    Op.ADMIT_JOBS: frozenset({"count"}),
    Op.HOLD_EXHAUSTED_JOB: frozenset(),
    Op.CONNECT_CONTAINMENT: frozenset({"mailbox", "password"}),
    Op.REVOKE_CONTAINMENT: frozenset({"permission"}),
    Op.CONNECT_CATALOG: frozenset({"mailbox", "password"}),
    Op.LOSE_CATALOG_ANSWER: frozenset(),
    Op.REVOKE_CATALOG: frozenset({"permission"}),
    Op.ADVANCE_CATALOG_EPOCH: frozenset(),
    Op.ADD_REVIEW_CANDIDATE: frozenset({"id"}),
    Op.CONNECT_ADMISSION: frozenset({"mailbox", "password"}),
    Op.CONNECT_DISCOVERY: frozenset({"mailbox", "password"}),
    Op.RUN_DISCOVERY: frozenset(),
    Op.CONNECT_NATIVE_CONTRACTS: frozenset({"mailbox", "password"}),
    Op.OBSERVE_CAPABILITY: frozenset(),
    Op.LOSE_NATIVE_CONTRACTS_ANSWER: frozenset(),
    Op.CONNECT_ACQUISITION: frozenset({"mailbox", "password"}),
    Op.RUN_ACQUISITION: frozenset(),
    Op.LOSE_ACQUISITION_ANSWER: frozenset(),
    Op.CONNECT_EXTRACTION: frozenset({"mailbox", "password"}),
    Op.EXECUTE_EXTRACTION: frozenset(),
    Op.CONNECT_COMMITS: frozenset({"mailbox", "password"}),
    Op.LOSE_COMMITS_ANSWER: frozenset(),
    Op.STALE_COMMIT_HEAD: frozenset(),
    Op.CONNECT_NATIVE_HANDLES: frozenset({"mailbox", "password"}),
    Op.CONNECT_NATIVE_ACCEPTANCE: frozenset({"mailbox", "password"}),
    Op.DECIDE_NATIVE_ACCEPTANCE: frozenset(),
    Op.LOSE_NATIVE_ACCEPTANCE_ANSWER: frozenset(),
    Op.LOSE_ADMISSION_ANSWER: frozenset(),
    Op.CONNECT_NORMALIZATION: frozenset({"mailbox", "password"}),
    Op.LOSE_NORMALIZATION_ANSWER: frozenset(),
    Op.JUDGE_NORMALIZATION_USE: frozenset({"answer"}),
    Op.CONNECT_RECONCILIATION: frozenset({"mailbox", "password"}),
    Op.JUDGE_ASSERTION_USE: frozenset({"assertion", "answer"}),
    Op.CONNECT_LINEAGE: frozenset({"mailbox", "password", "empty"}),
    Op.LOSE_LINEAGE_ANSWER: frozenset(),
    Op.CONTAIN_SCOPE: frozenset({"scope"}),
    Op.CONNECT_CONTENT: frozenset({"mailbox", "password"}),
    Op.SPOIL_CONTENT: frozenset({"partition", "how"}),
    Op.CONNECT_RELATIONS: frozenset({"mailbox", "password"}),
    Op.CONNECT_INDEXES: frozenset({"mailbox", "password"}),
    Op.END_INDEX_OPERATION: frozenset({"code"}),
    Op.LOSE_INDEXES_ANSWER: frozenset(),
    Op.CONNECT_RELEASES: frozenset({"mailbox", "password"}),
    Op.END_RELEASE_OPERATION: frozenset({"code"}),
    Op.LOSE_RELEASES_ANSWER: frozenset(),
    Op.CONNECT_CANDIDATES: frozenset({"mailbox", "password"}),
    Op.END_CANDIDATE_RUN: frozenset({"rows"}),
    Op.CONNECT_REPAIRS: frozenset({"mailbox", "password"}),
}

# Statuses whose response has no body, so it declares no length (RFC 9110 §8.6).
BODILESS = (204, 304)


class DeclaredLength:
    """Declare ``Content-Length`` on every buffered response.

    wsgiref answers HTTP/1.0 and sets a length only for a one-item iterable, so a Django response
    was close-delimited: a cleanly closed truncated body read as finished. With the length
    declared, Chromium fails a short body (``ERR_CONTENT_LENGTH_MISMATCH``) and the browser
    capture helpers can compare the bytes they captured (D-REPAIR01D-2 gap 2). A streaming
    response keeps close-delimited framing: its length is unknown before its last chunk.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    def __call__(
        self, environ: dict[str, Any], start_response: Callable[..., Any]
    ) -> Iterable[bytes]:
        started: list[tuple[str, list[tuple[str, str]], Any]] = []

        def defer(status: str, fields: list[tuple[str, str]], exc_info: Any = None) -> Any:
            started.append((status, fields, exc_info))
            return lambda data: None

        response = self.app(environ, defer)
        (status, fields, exc_info) = started[-1]
        declared = any(k.lower() == "content-length" for k, _ in fields)
        code = int(status.split(" ", 1)[0])
        bodiless = code < 200 or code in BODILESS
        if not getattr(response, "streaming", True) and not declared and not bodiless:
            fields = [*fields, ("Content-Length", str(len(response.content)))]
        start_response(status, fields, exc_info)
        passed: Iterable[bytes] = response
        return passed


class PeerHandler(PrivateRequestHandler):
    def get_environ(self) -> dict[str, Any]:
        environ: dict[str, Any] = super().get_environ()
        environ["fixture.peer"] = self.connection
        return environ


class StalledRefusal:
    """Delay only a genuine registration refusal. Observe the peer before fixture cleanup."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.armed = threading.Event()
        self.closed = threading.Event()
        self.pending = threading.Event()
        self.release = threading.Event()

    def __call__(
        self, environ: dict[str, Any], start_response: Callable[..., Any]
    ) -> Iterable[bytes]:
        if not self.armed.is_set() or environ["PATH_INFO"] != "/workbench/registration":
            passed: Iterable[bytes] = self.app(environ, start_response)
            return passed
        self.armed.clear()

        def headers(status: str, fields: list[tuple[str, str]], exc_info: Any = None) -> Any:
            assert status.startswith("503 ")
            fields = [(k, v) for k, v in fields if k.lower() != "content-length"]
            write = start_response(status, fields, exc_info)
            write(b" ")
            return write

        response = self.app(environ, headers)
        try:
            peer = environ["fixture.peer"]
            self.pending.set()
            while not self.release.is_set():
                ready, _, _ = select.select([peer], [], [], 0.1)
                if ready:
                    try:
                        closed = not peer.recv(1, socket.MSG_PEEK)
                    except ConnectionResetError:
                        closed = True
                    if closed:
                        self.closed.set()
                        return []
            return list(response)
        finally:
            self.pending.clear()
            response.close()


def main() -> None:
    os.environ["DJANGO_SETTINGS_MODULE"] = SETTINGS_MODULE
    # Keep the reserved loopback socket across Django setup and app installation.
    # The application is installed after Django setup (``set_app``), so none is given here.
    with make_server("localhost", 0, None, handler_class=PeerHandler) as http:  # type: ignore[call-overload]
        os.environ["ENARGEIA_WORKBENCH_PORT"] = str(http.server_port)
        stall = StalledRefusal(DeclaredLength(get_wsgi_application()))
        http.set_app(stall)
        rt = runtime()
        worker = threading.Thread(target=http.serve_forever, daemon=True)
        worker.start()
        print(json.dumps({"origin": f"http://localhost:{http.server_port}"}), flush=True)
        stack = ExitStack()  # the jobs PostgreSQL server, removed when the pipe closes
        contract_worlds: list[ContractWorld] = []  # the connected native-contract world
        acquisition_worlds: list[AcquisitionWorld] = []  # the connected acquisition world
        extraction_worlds: list[ExtractionWorld] = []  # the connected extraction world
        extraction_documents: list[str] = []  # and its observed document
        commit_worlds: list[tuple[LosingStore, PgCluster, StorageDb]] = []  # the commit store
        acceptance_mounts: list[AcceptanceMount] = []  # the connected native acceptance owner
        normalizations: list[MountedNormalization] = []
        # the owner over accepted assertions in memory that was connected last
        indexes: list[MountedIndexes] = []
        candidates: list[MountedCandidates] = []
        releases: list[MountedReleases] = []
        accepted: list[MountedReconciliation | MountedLineage | MountedContent] = []
        try:
            for line in sys.stdin:
                req = json.loads(line)
                op = Op(req["op"])
                if set(req) != {"op", *OP_FIELDS[op]}:
                    raise AssertionError(f"test request {op} carries {sorted(req)}")
                reply: dict[str, object]
                if op is Op.DELIVERY:
                    delivery = next(
                        (
                            d
                            for d in reversed(rt.deliveries)
                            if d.mailbox_ref == req["mailbox"] and d.link.endswith(req["path"])
                        ),
                        None,
                    )
                    reply = {"code": delivery.code if delivery else None}
                elif op is Op.RENDER_ACK:
                    # Inert representation only. No account, proof or receipt lookup.
                    request_id = req["request_id"]
                    reply = {
                        "supported": _public_result_supported(request_id, 3),
                        "html": render_to_string(
                            "account.html",
                            {"done": True, "request_id": request_id, "generation": 3},
                        ),
                    }
                elif op is Op.ENABLE:
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    rt.provider = Provider(ctx.metadata)
                    reply = {"ok": True}
                elif op is Op.EXPIRE_REGISTRATION:
                    assert isinstance(rt.provider, Provider)
                    rt.provider.expired = True
                    reply = {"ok": True}
                elif op is Op.HIDE_CAPABILITIES:
                    assert isinstance(rt.provider, Provider)
                    rt.provider.show_capabilities = False
                    reply = {"ok": True}
                elif op is Op.DENY_REGISTRATION:
                    assert isinstance(rt.provider, Provider)
                    rt.provider.allow_registration = False
                    reply = {"ok": True}
                elif op is Op.STALL_REFUSAL:
                    rt.provider = None
                    stall.release.clear()
                    stall.closed.clear()
                    stall.armed.set()
                    reply = {"ok": True}
                elif op is Op.RELEASE_REFUSAL:
                    pending = stall.pending.is_set() and not stall.release.is_set()
                    stall.release.set()
                    reply = {"pending": pending and not stall.closed.is_set()}
                elif op is Op.PEER_CLOSED:
                    reply = {"closed": stall.closed.is_set()}
                elif op is Op.WIDEN:
                    assert isinstance(rt.provider, Provider)
                    rt.provider.wide = True
                    reply = {"ok": True}
                elif op is Op.ADVANCE_EPOCH:
                    assert isinstance(rt.provider, Provider)
                    rt.provider.epoch += 1
                    reply = {"ok": True}
                elif op is Op.CONNECT_COMMANDS:
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    owner = KindOwnerFixture()
                    rt.command_provider = Commands(ctx.metadata)
                    rt.command_registry = CommandRegistry(catalog()).with_kind(
                        "KnowledgeDefinition", KindOwner(owner.author, owner.read), owner.kinds
                    )
                    reply = {"ok": True}
                elif op is Op.CONNECT_OPERATIONS:
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    state = MemoryControlState(("scope-a", "scope-b"))
                    operations = OperationsOwner(state, catalog())
                    rt.command_provider = OperationsCommands(ctx.metadata, operations)
                    rt.command_registry = operations.install(CommandRegistry(catalog()))
                    rt.operations = operations
                    reply = {"ok": True}
                elif op is Op.PREPARE_CONTROL:
                    assert isinstance(rt.operations, OperationsOwner)
                    memory = rt.operations.state
                    assert isinstance(memory, MemoryControlState)
                    assert isinstance(rt.command_provider, OperationsCommands)
                    actor = rt.command_provider.ids["principal_id"]
                    ref = memory.request(
                        req["scope"], req["action"], req["available"] is True, actor
                    )
                    reply = {"ref": ref.wire()}
                elif op in (Op.LOSE_CONTROL_ANSWER, Op.FENCE_DEPLOYMENT, Op.RESET_ONLY_RECOVERY):
                    assert isinstance(rt.operations, OperationsOwner)
                    memory = rt.operations.state
                    assert isinstance(memory, MemoryControlState)
                    if op is Op.LOSE_CONTROL_ANSWER:
                        memory.lose_next()
                    else:  # the recovery fence; reset-only: the frontier is incomplete (RB7)
                        memory.fenced = True
                        memory.reset_only = op is Op.RESET_ONLY_RECOVERY
                    reply = {"ok": True}
                elif op is Op.REVOKE_CONTROL:
                    assert isinstance(rt.command_provider, OperationsCommands)
                    rt.command_provider.revoked = True
                    reply = {"ok": True}
                elif op is Op.CONNECT_ONTOLOGY:
                    # Every signed-in principal's registry and inventory grant over one in-process
                    # registry (the author and an independent reviewer are separate accounts),
                    # plus two synthetic storage components; the reviewer named here also passes
                    # the registration read. A later call adds a further principal only.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((ctx.metadata["principal_id"], ctx.metadata["tenant_id"]))
                    rt.identity.control = Control()
                    if rt.ontology is not None:  # a further principal joins the same registry
                        print(json.dumps({"ok": True}), flush=True)
                        continue
                    meaning = OntologyRegistryOwner(LosingRegistry(), catalog())
                    rt.command_provider = MeaningProvider(meaning)
                    rt.command_registry = meaning.install(CommandRegistry(catalog()))
                    rt.ontology = meaning
                    rt.components = FixtureComponents(
                        rt.now(),
                        {"serving": component("serving"),
                         "lineage": component("lineage", "lineage_index")},
                    )  # fmt: skip
                    reply = {"ok": True}
                elif op is Op.LOSE_ONTOLOGY_ANSWER:
                    assert isinstance(rt.ontology, OntologyRegistryOwner)
                    assert isinstance(rt.ontology.registry, LosingRegistry)
                    rt.ontology.registry.lose_next()
                    reply = {"ok": True}
                elif op is Op.REVOKE_MEANING:
                    assert isinstance(rt.command_provider, MeaningProvider)
                    provider = rt.command_provider
                    provider.removed = provider.removed | {str(req["permission"])}
                    reply = {"ok": True}
                elif op is Op.ADVANCE_MEANING_EPOCH:
                    assert isinstance(rt.command_provider, MeaningProvider)
                    rt.command_provider.epoch = str(int(rt.command_provider.epoch) + 1)
                    reply = {"ok": True}
                elif op is Op.CONNECT_JOBS:
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    world = jobs_world(stack, ctx.metadata["tenant_id"])
                    jobs = JobsCommands(ctx.metadata, world)
                    rt.command_provider = jobs
                    rt.command_registry = install(world.owner)
                    rt.jobs = world.owner
                    reply = {"ok": True}
                elif op is Op.CONNECT_CONTAINMENT:
                    # The signed-in owner's UI17 grant over one F6 authority seeded with
                    # synthetic lineage, a proposed barrier ``B-1`` and a run ``RUN-1`` behind an
                    # installed barrier; no layer consumer and no semantic impact owner.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    found = provenance_authority(PolicyWorld().registry)
                    seed_world(found, ctx.metadata["tenant_id"], rt.now())
                    containment = ContainmentOwner(found, catalog())
                    rt.command_provider = ContainmentProvider(containment)
                    rt.command_registry = containment.install(CommandRegistry(catalog()))
                    rt.containment = containment
                    reply = {"ok": True}
                elif op is Op.REVOKE_CONTAINMENT:
                    held = rt.command_provider
                    assert isinstance(held, ContainmentProvider)
                    held.removed = held.removed | {str(req["permission"])}
                    reply = {"ok": True}
                elif op is Op.CONNECT_CATALOG:
                    # Every signed-in principal's catalog and review grant over one in-process
                    # source catalog and one review-decision owner with the synthetic
                    # ``FixtureProfile`` kind registered; the principal named here also passes
                    # the registration read. A later call adds a further principal only.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((ctx.metadata["principal_id"], ctx.metadata["tenant_id"]))
                    rt.identity.control = Control()
                    if rt.source_catalog is None:
                        catalog_owner = SourceCatalogOwner(LosingCatalog(), catalog())
                        reviews = ReviewDecisionsOwner(ReviewDecisionBook()).with_target(
                            FIXTURE_KIND, FixtureReviewTarget()
                        )
                        rt.command_provider = CatalogProvider(catalog_owner)
                        rt.command_registry = reviews.install(
                            catalog_owner.install(CommandRegistry(catalog()))
                        )
                        rt.source_catalog = catalog_owner
                        rt.review_decisions = reviews
                    reply = {"ok": True}
                elif op is Op.LOSE_CATALOG_ANSWER:
                    assert rt.source_catalog is not None
                    assert isinstance(rt.source_catalog.catalog, LosingCatalog)
                    rt.source_catalog.catalog.lose_next()
                    reply = {"ok": True}
                elif op is Op.REVOKE_CATALOG:
                    catalog_provider = rt.command_provider
                    assert isinstance(catalog_provider, CatalogProvider)
                    catalog_provider.removed = catalog_provider.removed | {str(req["permission"])}
                    reply = {"ok": True}
                elif op is Op.ADVANCE_CATALOG_EPOCH:
                    assert isinstance(rt.command_provider, CatalogProvider)
                    rt.command_provider.epoch = str(int(rt.command_provider.epoch) + 1)
                    reply = {"ok": True}
                elif op is Op.ADD_REVIEW_CANDIDATE:
                    # A synthetic FixtureProfile candidate authored by the workbench owner, and
                    # the exact references a review of it cites.
                    assert rt.review_decisions is not None and isinstance(rt.provider, Provider)
                    target = rt.review_decisions.targets.target(FIXTURE_KIND)
                    assert isinstance(target, FixtureReviewTarget)
                    author = rt.provider.ids["principal_id"]
                    candidate = target.add(str(req["id"]), "1", "d" * 64, author)
                    reply = {
                        "candidate": candidate,
                        "rubric": rubric_ref(),
                        "readout": fixture_locator("readout", "1", "b" * 64, "Readout"),
                        "impact": fixture_locator("impact", "1", "c" * 64, "ImpactReport"),
                    }
                elif op is Op.CONNECT_ADMISSION:
                    # One catalog, one fixture policy registry on this server's clock (R1 at
                    # provenance_checked) and one admission desk; the named principal is the
                    # appointed source assessor and accountable operator, its tenant owns one
                    # candidate, and it also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    roles = frozenset({"source_assessor", "accountable_operator"})
                    registry = seeded_registry(rt.now(), {principal: roles})
                    catalog_owner = SourceCatalogOwner(SourceCatalog(), catalog())
                    desk = CandidateAdmission(
                        catalog_owner.catalog, registry, Available(), {PURPOSE: "general"}
                    )
                    admission = CandidateAdmissionOwner(desk, catalog())
                    admitting = AdmissionProvider(catalog_owner)
                    admitting.admission = admission
                    rt.command_provider = admitting
                    rt.command_registry = admission.install(
                        catalog_owner.install(CommandRegistry(catalog()))
                    )
                    rt.source_catalog = catalog_owner
                    rt.admission = admission
                    # A discovery by a fixture agent of the owner's tenant (so the owner, not its
                    # author, may triage it), with R1 bound by the platform-scope library act.
                    created = catalog_owner.catalog.create_object(
                        admitting.realm, catalog_object(), "fixture-discovery",
                        "fixture-candidate", rt.now(), tenant_id=tenant,
                    )  # fmt: skip
                    desk.bind(
                        admitting.realm, created.ref.id, (resource_citation(registry),),
                        principal, "fixture-binding", rt.now(),
                    )  # fmt: skip
                    reply = {
                        "candidate": created.ref.id,
                        "resource": resource_citation(registry).wire(),
                        "epoch": registry.epoch,
                        "principal": principal,
                    }
                elif op is Op.CONNECT_DISCOVERY:
                    # One admission desk on this server's clock whose owner's tenant holds a
                    # catalog object admitted for a metadata read (a permitting access_document
                    # use review by the fixture evaluator), one discovery registry over it with
                    # the synthetic portal, and the catalog and discovery owners; iteration
                    # attempts are recorded, and run by ``run_discovery`` (the kernel's part).
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    roles = frozenset({"source_assessor", "accountable_operator"})
                    desk, seed_object, review = metadata_admission(
                        rt.now(), tenant, {principal: roles}
                    )
                    catalog_owner = SourceCatalogOwner(desk.catalog, catalog())
                    campaigns = DiscoveryCampaigns(desk, FixtureSource(site()))
                    discovery = DiscoveryOwner(
                        campaigns, catalog(), iterations=lambda start: f"job-{start.iteration_id}"
                    )
                    discovering = DiscoveryProvider(catalog_owner)
                    discovering.discovery = discovery
                    rt.command_provider = discovering
                    rt.command_registry = discovery.install(
                        catalog_owner.install(CommandRegistry(catalog()))
                    )
                    rt.source_catalog = catalog_owner
                    rt.discovery = discovery
                    reply = {"seed_object": seed_object, "use": review.ref.wire(), "cell": cell(),
                             "ranking_policy": dict(RANKING_POLICY_REF)}  # fmt: skip
                elif op is Op.RUN_DISCOVERY:
                    # Run every open iteration to its stop under a newer fence (as the one
                    # scheduler would run its kernel job).
                    assert rt.discovery is not None and isinstance(rt.provider, Provider)
                    discovering_now = rt.discovery.campaigns
                    for _, tenant in sorted(rt.provider.also):
                        for record in discovering_now.campaigns(CATALOG_REALM, tenant):
                            if record.open_iteration is not None:
                                discovering_now.run_iteration(
                                    CATALOG_REALM, record.open_iteration, "fixture-job",
                                    len(record.iterations) + 1, rt.now,
                                )  # fmt: skip
                    reply = {"ok": True}
                elif op is Op.CONNECT_NATIVE_CONTRACTS:
                    # One admission world of the named principal's tenant on this server's clock
                    # (a publisher, a publishing system, a dataset admitted for recurring
                    # acquisition and a metadata read, a distribution), a native-contract registry
                    # over it with the fixture observation seam, and one connector profile the
                    # principal authored; it also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    native_world = contract_world(rt.now(), tenant, registry_class=LosingContracts)
                    contract_worlds[:] = [native_world]
                    connector = native_world.contracts.author_connector(
                        CONTRACT_REALM, None, native_world.connector(), None, principal,
                        "fixture-connector", rt.now(), tenant_id=tenant,
                    )  # fmt: skip
                    contracts_owner = NativeContractsOwner(native_world.contracts, catalog())
                    contracting = ContractsProvider(None)
                    contracting.contracts = contracts_owner
                    rt.command_provider = contracting
                    rt.command_registry = contracts_owner.install(CommandRegistry(catalog()))
                    rt.native_contracts = contracts_owner
                    reply = {
                        "connector": exact_e201(connector),
                        "stream": native_world.stream_contract(
                            connector_ref=connector.ref.document()
                        ),
                        "probe": native_world.probe(exact_e201(connector)),
                    }
                elif op is Op.OBSERVE_CAPABILITY:
                    # As the probe executor would: a native schema of the tenant's latest stream
                    # recorded by the library and an actual qualifying ``bulk`` observation of
                    # that stream, its deployment, epoch and connector.
                    native_world = contract_worlds[0]
                    streams = native_world.contracts.records(CONTRACT_REALM, "acquisition_stream",
                                                      tenant_id=native_world.tenant)  # fmt: skip
                    head = streams[-1].head
                    profile = native_world.contracts.record(
                        CONTRACT_REALM, head.document["connector_ref"]["id"],
                        tenant_id=native_world.tenant,
                    )  # fmt: skip
                    assert profile is not None
                    native_world.now = rt.now()
                    schema = native_world.contracts.create_native_schema(
                        CONTRACT_REALM, native_world.native_schema(head.ref.id), "fixture-engineer",
                        "fixture-schema", rt.now(), tenant_id=native_world.tenant,
                    )  # fmt: skip
                    observation = native_world.observe(head, profile.head)
                    reply = {
                        "schema_ref": schema.ref.document(),
                        "capability": native_world.capability(
                            "bulk", "qualified", observations=[observation],
                            expires_at=contract_time(rt.now() + timedelta(days=7)),
                        ),
                    }  # fmt: skip
                elif op is Op.LOSE_NATIVE_CONTRACTS_ANSWER:
                    # The registry's next stream or connector change applies and loses its answer.
                    assert rt.native_contracts is not None
                    losing = rt.native_contracts.contracts
                    assert isinstance(losing, LosingContracts)
                    losing.lose_next()
                    reply = {"ok": True}
                elif op is Op.CONNECT_ACQUISITION:
                    # One stream of the named principal's tenant qualified for ``bulk`` over a
                    # fixture route (scripted two-page source, fixture resolver, dialer and TLS),
                    # the refresh schedule, run and evidence registries over it and the fixture
                    # kernel bridge; it also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    acquiring = acquisition_world(rt.now(), tenant=tenant)
                    acquiring.exchange.script["/api/permits?offset=0"] = [
                        acquisition_ok(acquisition_page(10, more=True))
                    ]
                    acquiring.exchange.script["/api/permits?offset=10"] = [
                        acquisition_ok(acquisition_page(2, more=False, start=10))
                    ]
                    acquisition_worlds[:] = [acquiring]
                    acquisition_owner = AcquisitionOwner(
                        acquiring.schedules, acquiring.runs, catalog(), FixtureJobs(acquiring.runs)
                    )
                    acquiring_provider = AcquisitionProvider(None)
                    acquiring_provider.acquisition = acquisition_owner
                    rt.command_provider = acquiring_provider
                    rt.command_registry = acquisition_owner.install(CommandRegistry(catalog()))
                    rt.acquisition = acquisition_owner
                    reply = {"schedule": acquiring.schedule_body()}
                elif op is Op.RUN_ACQUISITION:
                    # As the one scheduler would: step every admitted run of the tenant once.
                    acquiring = acquisition_worlds[0]
                    acquiring.clock_at[0] = rt.now()
                    for run in acquiring.runs.runs(CONTRACT_REALM, tenant_id=acquiring.tenant):
                        if run.job_ids:
                            acquiring.step(run.run_id, fence=len(run.job_ids),
                                           holder=run.job_ids[-1])  # fmt: skip
                    reply = {"ok": True}
                elif op is Op.CONNECT_EXTRACTION:
                    # Connects the document extraction owner for the signed-in owner's tenant:
                    # a ten-page scanned document retained by a real acquisition run, observed;
                    # its OCR run planned and executed by the worker (a scripted report: page 7
                    # missing, page 8 encrypted, the key 001O uncalibrated). It also passes the
                    # registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    extracting = extraction_world(rt.now() - timedelta(minutes=5), tenant=tenant)
                    extraction_worlds[:] = [extracting]
                    document = extracting.observe(extracting.acquire(EXTRACTION_PDF))
                    extraction_documents[:] = [document.document_id]
                    planned = extracting.plan(document)
                    report = ten_page_output(extracting, planned)
                    done = extracting.execute(planned, ScriptedExtractor(report))
                    extraction_owner = ExtractionOwner(extracting.extractions, catalog())
                    rt.command_provider = ExtractionProvider(None)
                    rt.command_registry = extraction_owner.install(CommandRegistry(catalog()))
                    rt.extraction = extraction_owner
                    plan = {
                        "document_ref": {
                            "schema_uri": "urn:enargeia:phase2:c201:candidate:1"
                            "#/$defs/DocumentObservation",
                            "kind": "DocumentObservation",
                            "id": document.document_id,
                            "version": "1",
                            "digest": document.digest,
                        },
                        "page_indices": [7, 8, 9],
                        # The workbench client sends safe integers only (D-DISC02-5), so the
                        # form's plan selects no fractional region.
                        "region_selectors": [],
                        "extractor_ref": extraction_ref("ExtractorContract", "fixture-ocr"),
                        "output_schema_ref": extraction_ref("ExtractionOutputSchema", "v1"),
                        "method": "ocr",
                        "expected_representation_digest": document.evidence_sha256,
                        "max_pages": 3,
                    }
                    authority = [
                        {
                            "schema_uri": "urn:enargeia:schema:F1:1.0.0#/$defs/UseEvaluation",
                            "kind": "F1.UseEvaluation",
                            "id": extracting.review,
                        }
                    ]
                    reply = {
                        "document": document.document_id,
                        "run": done.run_id,
                        "plan": plan,
                        "authority": authority,
                    }
                elif op is Op.CONNECT_COMMITS:
                    # Connects the canonical commit owner for the signed-in owner's tenant over a
                    # throwaway PostgreSQL storage installation (Docker, or
                    # ``ENARGEIA_TEST_PG_DSN``) holding the D201 two-scope starting state, with the
                    # trusted-handler subtype validator, the fixture witness and use gate. The
                    # reply carries the accepted two-scope proposal and its root. It also passes
                    # the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    dsn = stack.enter_context(contextmanager(session_server)())
                    cluster = stack.enter_context(contextmanager(open_cluster)(dsn))
                    database = build_storage_database(cluster, "commits")
                    commits_owner, commit_store = mount_commits(cluster, database, tenant)
                    commit_worlds[:] = [(commit_store, cluster, database)]
                    rt.command_provider = CommitsProvider(None)
                    rt.command_registry = commits_owner.install(CommandRegistry(catalog()))
                    rt.commits = commits_owner
                    reply = {"ok": True, "proposal": accepted_proposal(), "root": COMMIT_ROOT}
                elif op is Op.LOSE_COMMITS_ANSWER:
                    # The store's next commit lands and then loses its acknowledgement.
                    commit_worlds[0][0].armed = True
                    reply = {"ok": True}
                elif op is Op.STALE_COMMIT_HEAD:
                    # Another writer moved scope B's head since the proposal was staged.
                    _, cluster, database = commit_worlds[0]
                    with cluster.role_conn(database.name, database.migrator) as conn:
                        conn.execute(
                            "UPDATE engine_p2.canonical_head SET revision = revision + 1"
                            " WHERE scope_id = 'B'"
                        )
                        conn.commit()
                    reply = {"ok": True}
                elif op is Op.CONNECT_NATIVE_HANDLES:
                    # Connects the native handle read owner for the signed-in owner's tenant over
                    # a throwaway PostgreSQL row-security installation (Docker, or
                    # ``ENARGEIA_TEST_PG_DSN``) where the D201 native trace's two V2 handles were
                    # registered through the library (the fixture witness and use gate). The
                    # reply names the registered handles. It also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    dsn = stack.enter_context(contextmanager(session_server)())
                    cluster = stack.enter_context(contextmanager(open_cluster)(dsn))
                    handles_db = writer_database(
                        cluster, partial(build_row_security_database, cluster)
                    )
                    handles_owner, registration = mount_native_handles(cluster, handles_db, tenant)
                    rt.command_provider = NativeHandlesProvider(None)
                    rt.native_handles = handles_owner
                    reply = {"ok": True, "handles": [h[0] for h in registration.handles]}
                elif op is Op.CONNECT_NATIVE_ACCEPTANCE:
                    # Connects the native acceptance owner for the signed-in owner's tenant: the
                    # in-process native intake over a stream qualified for ``snapshot`` (scripted
                    # fixture pages, its preservation profile recorded), the kernel bridge and the
                    # batch store over a throwaway PostgreSQL storage installation (Docker, or
                    # ``ENARGEIA_TEST_PG_DSN``) holding the run's budget root job. Two intakes are
                    # staged: a complete comparable frame (permits 1, 2) and a conflicting one
                    # (permit 3 twice, with two statuses). The reply carries each one's closed
                    # proposal request and identifiers. It also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    dsn = stack.enter_context(contextmanager(session_server)())
                    cluster = stack.enter_context(contextmanager(open_cluster)(dsn))
                    database = build_storage_database(cluster, "acceptance")
                    accepting = AcceptanceMount(cluster, database, tenant, rt.now())
                    acceptance_mounts[:] = [accepting]
                    staged = {
                        "complete": accepting.staged(),
                        "conflicting": accepting.world.stage(
                            accepting.world.staged_run([*permits(3), *permits(3, status="X")])
                        ),
                    }  # fmt: skip
                    rt.command_provider = AcceptanceProvider(None)
                    rt.command_registry = accepting.owner.install(CommandRegistry(catalog()))
                    rt.native_acceptance = accepting.owner
                    reply = {
                        name: {
                            "input": accepting.request_body(batch),
                            "coverage": batch.coverage["envelope"]["id"],
                            "decision": batch.decision_id,
                            "batch": batch.batch_id,
                        }
                        for name, batch in staged.items()
                    } | {"root": CATALOG_ROOT}
                elif op is Op.DECIDE_NATIVE_ACCEPTANCE:
                    # As the one scheduler would: run every deciding job not yet run once.
                    accepting = acceptance_mounts[0]
                    decided = [accepting.decide(job) for job in accepting.pending_jobs()]
                    reply = {"decided": len(decided)}
                elif op is Op.LOSE_NATIVE_ACCEPTANCE_ANSWER:
                    # The intake's next proposal is recorded and then loses its answer.
                    acceptance_mounts[0].intake.lose_next = True
                    reply = {"ok": True}
                elif op is Op.EXECUTE_EXTRACTION:
                    # As the worker would: execute every planned run of the tenant once.
                    extracting = extraction_worlds[0]
                    extracting.acquisition.clock_at[0] = rt.now()
                    for planned_run in extracting.extractions.runs_of(
                        CONTRACT_REALM, extraction_documents[0], tenant_id=extracting.tenant
                    ):
                        if planned_run.head["status"] == "planned":
                            output = ten_page_output(extracting, planned_run)
                            if not planned_run.head["critical_field_selector_refs"]:
                                unbound = tuple(replace(s, field_id=None) for s in output.segments)
                                output = replace(output, segments=unbound)
                            root = planned_run.budget_root_id
                            extracting.execute(
                                planned_run, ScriptedExtractor(output), budget_root_id=root
                            )
                    reply = {"ok": True}
                elif op is Op.LOSE_ACQUISITION_ANSWER:
                    # The kernel bridge's next admission happens and then loses its answer.
                    assert rt.acquisition is not None and rt.acquisition.jobs is not None
                    bridge = rt.acquisition.jobs
                    assert isinstance(bridge, FixtureJobs)
                    bridge.armed = True
                    reply = {"ok": True}
                elif op is Op.LOSE_ADMISSION_ANSWER:
                    # The desk's next use review applies its effect and then loses the answer.
                    assert rt.admission is not None
                    lose_next_review(rt.admission.desk)
                    reply = {"ok": True}
                elif op is Op.REVOKE_JOBS:
                    commands = rt.command_provider
                    assert isinstance(commands, JobsCommands)
                    commands.removed = commands.removed | {str(req["permission"])}
                    reply = {"ok": True}
                elif op is Op.CONNECT_JOB_PRODUCERS:
                    commands = rt.command_provider
                    assert isinstance(commands, JobsCommands)
                    connect_producers(commands.world, commands.ids["principal_id"])
                    rt.command_registry = install(commands.world.owner)
                    reply = {"ok": True}
                elif op is Op.ADMIT_JOBS:
                    # More queued root jobs, so a list read pages (or its frame changes).
                    commands = rt.command_provider
                    assert isinstance(commands, JobsCommands)
                    for _ in range(int(req["count"])):
                        commands.world.admit(f"job-page-{commands.admitted:03d}")
                        commands.admitted += 1
                    reply = {"ok": True}
                elif op is Op.HOLD_EXHAUSTED_JOB:
                    # ``job-spent``: its one attempt lost (held) and its one request reserved,
                    # so its adopted root has no attempt and no request left (ADR-128).
                    commands = rt.command_provider
                    assert isinstance(commands, JobsCommands)
                    world = commands.world
                    world.admit("job-spent", attempts=1, requests=1)
                    world.adopt("ledger-job-spent")
                    world.handler.script["job-spent"] = ["unknown"]
                    world.worker.run_once()
                    reply = {"ok": True}
                elif op is Op.CONNECT_NORMALIZATION:
                    # Connects the normalization owner for the signed-in owner's tenant over the
                    # review journey's fixture chain, records, claimed job and facts, its run
                    # records in memory. The reply carries the closed D202 request and its root.
                    # It also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    normalizing = mount_normalization(tenant)
                    normalizations[:] = [normalizing]
                    rt.command_provider = NormalizationProvider(None)
                    rt.command_registry = normalizing.owner.install(CommandRegistry(catalog()))
                    rt.normalization = normalizing.owner
                    reply = {"input": normalizing.world.request, "root": NORMALIZATION_ROOT}
                elif op is Op.LOSE_NORMALIZATION_ANSWER:
                    # The next commit keeps its record and then loses its acknowledgement.
                    normalizations[0].commits.append(
                        (psycopg.OperationalError("synthetic: connection lost"), True)
                    )
                    reply = {"ok": True}
                elif op is Op.JUDGE_NORMALIZATION_USE:
                    # What the current use of the recorded runs is from now on.
                    gate = normalizations[0].world.use
                    assert gate is not None
                    used = "semantic-execution-use"
                    gate.denied = {used} if req["answer"] == "denied" else set()
                    gate.unknown = {used} if req["answer"] == "unknown" else set()
                    reply = {"ok": True}
                elif op is Op.CONNECT_RECONCILIATION:
                    # Connects the reconciliation owner for the signed-in owner's tenant over
                    # accepted assertions in memory: ``issued`` (with one later attachment) and
                    # ``final`` state two values of one question. It also passes the registration
                    # read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    principal = str(ctx.metadata["principal_id"])
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((principal, tenant))
                    rt.identity.control = Control()
                    reconciling = MountedReconciliation(tenant=tenant)
                    question = reconciling.accept("issued", "Issued")
                    reconciling.world.records.attach("again", "issued", "observation-again")
                    reconciling.accept("final", "Final")
                    accepted[:] = [reconciling]
                    rt.command_provider = ReconciliationProvider(None)
                    rt.reconciliation = reconciling.owner
                    reply = {"question": question}
                elif op is Op.JUDGE_ASSERTION_USE:
                    # What the current use of one accepted assertion is from now on.
                    judged, used = accepted[0].world.use, f"use-{req['assertion']}"
                    judged.denied = {used} if req["answer"] == "denied" else set()
                    judged.unknown = {used} if req["answer"] == "unknown" else set()
                    reply = {"ok": True}
                elif op is Op.CONNECT_CONTENT:
                    # Connects the content owner for the signed-in owner's tenant over accepted
                    # content in memory: the commit ``two`` in the partitions ``p-0`` (assertion
                    # ``first``) and ``p-1`` (``second``), and ``many`` in 201 partitions. It also
                    # passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((str(ctx.metadata["principal_id"]), tenant))
                    rt.identity.control = Control()
                    stored = MountedContent(tenant=tenant)
                    accepted[:] = [stored]
                    for commit, prefix, names in (
                        ("two", "p", ("first", "second")),
                        ("many", "q", tuple(f"one-{n:03}" for n in range(201))),
                    ):
                        pieces = [
                            content("PartitionContent", f"{prefix}-{n}", [effect(name)],
                                    partition_id=str(n))
                            for n, name in enumerate(names)
                        ]  # fmt: skip
                        stored.accept(commit, pinning(f"manifest-{commit}", pieces), *pieces)
                    rt.command_provider = ContentProvider(None)
                    rt.content_inspection = stored.owner
                    reply = {"ok": True}
                elif op is Op.SPOIL_CONTENT:
                    # The stored body of one partition is gone, or is not what was accepted.
                    spoiled: Node = ("PartitionContent", str(req["partition"]), "1")
                    assert isinstance(accepted[0], MountedContent)
                    bodies = accepted[0].world.records
                    changed = dict(bodies.artifacts[spoiled].body or {}) | {"partition_id": "x"}
                    bodies.keep(None if req["how"] == "gone" else changed, spoiled)
                    reply = {"ok": True}
                elif op is Op.CONNECT_RELATIONS:
                    # Connects the relation plan owner for the signed-in owner's tenant with a
                    # recorded plan of each state: a permit at a site, supported with its effect; a
                    # licence at it, whose frame nobody knows to be complete; and other permits.
                    # Nobody can apply one: that two were sent is the fixture's word.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    relations = MountedPlans(
                        tenant=str(ctx.metadata["tenant_id"]),
                        start=rt.now() - timedelta(hours=1), clock=rt.now,
                    )  # fmt: skip
                    planning = relations.world
                    unsure = planning.contract("License")
                    planning.facts(unsure, LICENCE, complete=None)
                    abstained = planning.create(planning.body(unsure, LICENCE))
                    supported = planning.planned()
                    made = {"supported": supported, "abstained": abstained}
                    at_sites = planning.contract()
                    for name in ("candidate", "contradicted", "unknown", "applied"):
                        permit = entity(f"P-{name}", "Permit")
                        said = planning.facts(at_sites, permit, conditions=name != "contradicted")
                        if name == "candidate":  # it is stated of another thing than one permit
                            left = replace(said.left, grain="one building")
                            planning.pairs.add(replace(said, left=left))
                        made[name] = planning.create(
                            planning.with_effect(planning.body(at_sites, permit))
                        )
                    planning.plans.sending(made["unknown"], object())
                    receipt = {"kind": "CommitGroupReceipt", "id": "receipt", "version": "1",
                               "digest": "e" * 64}  # fmt: skip
                    planning.plans.mark_applied(
                        CONTRACT_REALM, made["applied"], receipt, "fixture", rt.now()
                    )
                    rt.command_provider = PlansProvider(None, relation_plans=relations.owner)
                    rt.command_registry = relations.owner.install(CommandRegistry(catalog()))
                    rt.relation_planning = relations.owner
                    reply = {name: plan.plan_id for name, plan in made.items()}
                elif op is Op.CONNECT_INDEXES:
                    # Connects the index owner for the signed-in owner's tenant, which accepted
                    # something and built nothing, over records in memory.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    indexed = MountedIndexes(tenant=str(ctx.metadata["tenant_id"]), clock=rt.now)
                    indexes[:] = [indexed]
                    rt.command_provider = IndexesProvider(None, indexes=indexed.owner)
                    rt.command_registry = indexed.owner.install(CommandRegistry(catalog()))
                    rt.indexes = indexed.owner
                    reply = {"ok": True}
                elif op is Op.END_INDEX_OPERATION:
                    # The job of the last index operation ends: done, or failed with ``code``.
                    indexes[0].records.finish(req["code"] or None)
                    reply = {"ok": True}
                elif op is Op.LOSE_INDEXES_ANSWER:
                    # The next index command is recorded and its commit does not answer.
                    indexes[0].commits.append((True, False))
                    reply = {"ok": True}
                elif op is Op.CONNECT_CANDIDATES:
                    # Connects the candidate owner for the signed-in owner's tenant, which has three
                    # entities and one run that did not end, over records in memory.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    tenant = str(ctx.metadata["tenant_id"])
                    searching = MountedCandidates(tenant=tenant, clock=rt.now)
                    searching.records.begin()
                    candidates[:] = [searching]
                    rt.command_provider = CandidatesProvider(None, candidates=searching.owner)
                    rt.command_registry = searching.owner.install(CommandRegistry(catalog()))
                    rt.resolution_candidates = searching.owner
                    reply = {"ok": True}
                elif op is Op.END_CANDIDATE_RUN:
                    # The job of the last run ends after ``rows`` partitions, or all (``null``).
                    candidates[0].records.finish(req["rows"])
                    reply = {"ok": True}
                elif op is Op.CONNECT_REPAIRS:
                    # Connects the repair owner for the signed-in owner's tenant, which has one
                    # repair that was only asked for, over rows in memory: the stand-ins of
                    # ``tests/support/repair_rows.py`` stay for the life of this process.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    principal = str(ctx.metadata["principal_id"])
                    repairing = MountedRepairs(
                        SimpleNamespace(setattr=setattr), str(ctx.metadata["tenant_id"])
                    )
                    repairing.member(principal)
                    repairing.begin()
                    rt.command_provider = RepairsProvider(None, repairs=repairing.owner)
                    rt.command_registry = repairing.owner.install(CommandRegistry(catalog()))
                    rt.repairs = repairing.owner
                    reply = {"principal": principal}
                elif op is Op.CONNECT_RELEASES:
                    # Connects the release owner for the signed-in owner's tenant, which has one
                    # generation that nobody validated, over records in memory.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    owned = MountedReleases(tenant=str(ctx.metadata["tenant_id"]), clock=rt.now)
                    owned.records.build()
                    releases[:] = [owned]
                    rt.command_provider = ReleasesProvider(None, releases=owned.owner)
                    rt.command_registry = owned.owner.install(CommandRegistry(catalog()))
                    rt.generation_releases = owned.owner
                    reply = {"ok": True}
                elif op is Op.END_RELEASE_OPERATION:
                    # The job of the last validation or publication ends: done, or failed.
                    releases[0].records.finish(req["code"] or None)
                    reply = {"ok": True}
                elif op is Op.LOSE_RELEASES_ANSWER:
                    # The next release command is recorded and its commit does not answer.
                    releases[0].commits.append((True, False))
                    reply = {"ok": True}
                elif op is Op.CONNECT_LINEAGE:
                    # Connects the lineage owner for the signed-in owner's tenant over accepted
                    # assertions in memory: ``base``, ``middle`` that rests on it, and ``last`` that
                    # rests on that; or none at all. It also passes the registration read.
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    tenant = str(ctx.metadata["tenant_id"])
                    assert isinstance(rt.provider, Provider)
                    rt.provider.also.add((str(ctx.metadata["principal_id"]), tenant))
                    rt.identity.control = Control()
                    lineage = MountedLineage(tenant=tenant)
                    accepted[:] = [lineage]
                    rests_on: list[Any] = []
                    for name in () if req["empty"] is True else ("base", "middle", "last"):
                        lineage.accept(name, *rests_on)
                        rests_on = [assertion(name)]
                    rt.command_provider = LineageProvider(None, lineage=lineage.owner)
                    rt.command_registry = lineage.owner.install(CommandRegistry(catalog()))
                    rt.causal_lineage = lineage.owner
                    reply = {n: path_id(n) for n in ("base", "middle", "last")}
                elif op is Op.LOSE_LINEAGE_ANSWER:
                    # The next question is answered and then loses its answer.
                    assert isinstance(accepted[0], MountedLineage)
                    accepted[0].loses = True
                    reply = {"ok": True}
                elif op is Op.CONTAIN_SCOPE:
                    # One recorded restriction of the scope, a semantic barrier over it, and the
                    # owner that answers for its impact.
                    assert isinstance(rt.operations, OperationsOwner)
                    kept = rt.operations.state
                    assert isinstance(kept, MemoryControlState)
                    grant = operations_grant("operator", "tenant", "scope", rt.now())
                    asked = kept.request(req["scope"], "restrict", False, "operator")
                    kept.control(grant, asked, BUDGET_ROOT)
                    kept.barriers.add(req["scope"])
                    rt.operations.impact = whole_scope
                    reply = {"ok": True}
                elif op is Op.DISABLE:
                    rt.provider = None
                    reply = {"ok": True}
                else:
                    raise AssertionError(f"unhandled test request {op}")
                print(json.dumps(reply), flush=True)
        finally:
            stall.release.set()
            http.shutdown()
            worker.join()
            stack.close()


if __name__ == "__main__":
    main()
