"""Shared builders of the native acceptance tests: a qualified stream whose run reads fixture JSON
pages, a recorded preservation profile, the native intake over it, the ``store`` sidecar the
recorded evaluation makes, and the oracle over the definitions the production registry does not
hold.

Everything here is an engineered stand-in (the scripted exchange behind SEC01's fixture doubles,
a synthetic policy world): no source is contacted and nothing is source, runtime, human or
production evidence.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import cache
from typing import Any

from engine.acquisition import RunView, policy_binding
from engine.admission import UseReviewInput
from engine.native_acceptance import (
    IntakeSpec,
    NativeIntake,
    Proposal,
    StagedBatch,
    accept_batch,
    record,
)
from engine.schemas import C201, F2, SELECTIONS, SchemaValidator, Selection, schema_registry
from engine.use_policy import RecordVersion, body_sha256
from engine.workbench.capability_catalog import catalog
from engine.workbench.native_acceptance import COMMANDS, NATIVE_ACCEPTANCE_PURPOSE, READS

from .acquisition import AcquisitionWorld, Scripted, acquisition_world, ok
from .admission import cited, use_scope
from .canonical_commits import context
from .native_contracts import REALM, TENANT
from .source_catalog import CatalogProvider, grant
from .use_policy import FP_ID, R1, ref

Doc = dict[str, Any]
FIELDS = {"PERMIT_NUM": FP_ID.to_json(), "STATUS": FP_ID.to_json()}
SPEC = IntakeSpec("/rows", FIELDS, R1.to_json())
PAGE_PATH = "/api/permits?offset=0"
# The C201/F2 definitions the production registry does not hold (D-DISC03C-2).
C201_DEFINITIONS = (
    "NativePreservationProfile",
    "NativeAcceptancePolicyBinding",
    "NativeIntakeAdapterRecord",
    "CoverageAssessment",
    "Frame",
    "TransportVerdict",
    "FrameVerdict",
    "ConsistencyVerdict",
    "PopulationVerdict",
    "ComparisonVerdict",
    "AbsenceVerdict",
    "ExtractionVerdict",
    "DiscoveryVerdict",
    "HistoryAvailability",
    "Clock",
)


def rows_page(rows: Sequence[Mapping[str, Any]], *, more: bool = False) -> bytes:
    """A fixture JSON page holding exactly ``rows``."""
    body = {"rows": list(rows), "cursor": None, "next": None, "more": more}
    return json.dumps(body, separators=(",", ":")).encode()


def permits(*numbers: int, status: str = "P") -> list[Doc]:
    return [{"PERMIT_NUM": f"P-{n}", "STATUS": status} for n in numbers]


@cache
def oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the definitions above: an
    independent check of the documents built here, never a second production validator."""
    held = {(s.document.path, s.selector) for s in SELECTIONS}
    selections = [
        Selection(C201, f"/$defs/{name}")
        for name in C201_DEFINITIONS
        if (C201.path, f"/$defs/{name}") not in held
    ]
    decision = "/design_schema/$defs/AcceptanceDecision"
    if (F2.path, decision) not in held:
        selections.append(Selection(F2, decision))
    return SchemaValidator(schema_registry().extend("NATIVE-ACCEPTANCE-TEST-ORACLE", selections))


def problems(instance: Any, definition: str, *, document: str = "C201") -> list[str]:
    """The oracle's issues of ``instance`` against a pinned C201 or F2 definition."""
    source = C201 if document == "C201" else F2
    result = oracle().validate(
        copy.deepcopy(instance), source.uri, f"/$defs/{definition}", version=source.version,
        digest=source.sha256,
    )  # fmt: skip
    return [str(issue) for issue in result.issues]


def profile_document(world: AcquisitionWorld, *, version: str = "1", **changes: Any) -> Doc:
    """A C201 ``NativePreservationProfile`` of the world's current stream version."""
    head = world.contracts.contracts.record(REALM, world.stream.ref.id, tenant_id=world.tenant)
    assert head is not None
    body = head.head.body()
    hexed = f"{int(version):064x}"
    document = {
        "ref": {
            "kind": "NativePreservationProfile",
            "id": "native-preserve-permits",
            "version": version,
            "digest": {"algorithm": "sha256", "hex": hexed, "subject": "contract"},
        },
        "schema_version": "1",
        "purpose": "native_preservation_only",
        "source_schema_ref": body["schema_ref"],
        "projection_ref": body["projection_ref"],
        "parser_ref": body["parser_ref"],
        "preserve_literal_type_state_precision": True,
        "preserve_source_locator_and_clocks": True,
        "canonical_predicates": [],
        "identity_resolution_allowed": False,
        "semantic_code_coercion_allowed": False,
        "native_grain_statement": "one source row; real-world continuity unresolved",
        "key_semantics": "candidate",
        "review_ref": {
            "kind": "RepresentationReview",
            "id": "representation-review-1",
            "version": "1",
            "digest": {"algorithm": "sha256", "hex": "1" * 64, "subject": "contract"},
        },
        "input_evidence_refs": [],
    }
    return document | changes


@dataclass
class IntakeWorld:
    acquisition: AcquisitionWorld
    intake: NativeIntake
    profile: Doc
    admitted: list[Proposal] = field(default_factory=list)
    tenant: str = TENANT
    reviews: int = 0

    @property
    def now(self) -> datetime:
        return self.acquisition.now

    def tick(self, seconds: int = 1) -> datetime:
        return self.acquisition.tick(seconds)

    @property
    def store_review(self) -> str:
        return self.acquisition.contracts.native_reviews["store"]

    @property
    def extract_review(self) -> str:
        return self.acquisition.contracts.native_reviews["extract"]

    def run(self, *pages: Scripted, path: str = PAGE_PATH) -> RunView:
        """One run of the stream reading ``pages`` in turn, stepped until it stops."""
        world = self.acquisition
        world.exchange.script[path] = list(pages)
        planned = world.plan(trigger=f"manual:{len(world.runs.runs(REALM, tenant_id=self.tenant))}")
        world.step(planned.run_id)
        view: RunView | None = world.view(planned.run_id)
        assert view is not None
        return view

    def staged_run(self, rows: Sequence[Mapping[str, Any]]) -> RunView:
        return self.run(ok(rows_page(rows)))

    def stage(self, run: RunView, **changes: Any) -> StagedBatch:
        count = len(self.intake.staged_list(REALM, tenant_id=self.tenant))
        values: dict[str, Any] = {
            "profile_ref": self.profile["ref"],
            "spec": SPEC,
            "extract_evaluation_id": self.extract_review,
            "tenant_id": self.tenant,
            "actor": "engineer",
            "command_id": f"stage-{run.run_id}-{count}",
            "now": self.tick(),
        }
        return self.intake.stage(REALM, run.run_id, **(values | changes))

    def binding(self, staged: StagedBatch, *, evaluation_id: str | None = None) -> Doc:
        """The ``NativeAcceptancePolicyBinding`` sidecar the recorded ``store`` evaluation makes
        for ``staged``."""
        review = self.acquisition.contracts.desk.review(REALM, evaluation_id or self.store_review)
        assert review is not None
        record = review.evaluation.to_json()
        stream = self.acquisition.contracts.contracts.record(REALM, staged.stream_id,
                                                             tenant_id=self.tenant)  # fmt: skip
        assert stream is not None
        version = stream.version(str(staged.stream_ref["version"]))
        assert version is not None
        retention = version.body()["retention_ref"]
        return {
            "batch_id": staged.batch_id,
            "acceptance_decision_ref": staged.decision_id,
            "policy_binding": policy_binding(record, retention, body_sha256(record)),
            "captured_at": "2026-12-24T00:00:00Z",
        }

    def use_review(
        self,
        resources: Sequence[RecordVersion],
        field_policies: Sequence[RecordVersion],
        *,
        act: str,
        **scope: Any,
    ) -> str:
        """Another recorded use review of the world's tenant (its evaluation id), over exactly
        ``resources`` and ``field_policies`` for ``act`` (lineage: each resource's own)."""
        desk = self.acquisition.contracts.desk
        snapshot = desk.policy.snapshot()
        assert snapshot is not None
        given = UseReviewInput(
            use_scope(resources, field_policies, act=act, **({"valid_from": self.now} | scope)),
            (cited("Instrument", "terms-of-use"),),
            tuple(ref(f"LM-{r.id}") for r in resources), snapshot.epoch,
        )  # fmt: skip
        self.reviews += 1
        review = desk.review_use(REALM, given, "evaluator", f"test-review-{self.reviews}",
                                 self.tick(), tenant_id=self.tenant)  # fmt: skip
        return str(review.ref.id)

    def propose(
        self,
        staged: StagedBatch,
        *,
        binding: Doc | None = None,
        head: str | None = None,
        receipts: Sequence[Mapping[str, Any]] | None = None,
        job: str = "job-A",
        admit: Callable[[Proposal], str] | None = None,
    ) -> Proposal:
        def admitted(proposal: Proposal) -> str:
            self.admitted.append(proposal)
            return job

        return self.intake.propose(
            REALM, staged.batch_id, binding if binding is not None else self.binding(staged),
            head, receipts if receipts is not None else [staged.extraction_ref()],
            tenant_id=self.tenant, actor="reviewer", command_id=f"propose-{len(self.admitted)}",
            now=self.tick(), admit=admit or admitted,
        )  # fmt: skip


def intake_world(now: datetime, **kw: Any) -> IntakeWorld:
    """A qualified stream whose runs read fixture pages, with ``extract`` and ``store`` reviewed
    separately, a recorded preservation profile and the native intake over its runs."""
    world = acquisition_world(now, native_acts=("extract", "store"), **kw)
    intake = NativeIntake(world.runs, world.contracts.contracts)
    profile = intake.record_profile(REALM, profile_document(world), tenant_id=world.tenant, now=now)
    return IntakeWorld(world, intake, profile, tenant=world.tenant)


def accept_here(
    world: IntakeWorld,
    rows: Any,  # ``tests.support.canonical_commits.CommitWorld``
    proposal: Proposal,
    *,
    job: str = "job-A",
    fence: int | None = None,
    record_it: bool = True,
) -> Any:
    """``accept_batch`` inside ``rows``' open (rolled-back) transaction under ``job``'s claim,
    then the decision recorded in process; the ``Prepared`` result."""
    prepared = accept_batch(
        rows.conn, world.intake, REALM, proposal.proposal_id, job_id=job,
        fence=rows.claims[job].fence if fence is None else fence,
        context=context("A", world.tenant),
    )  # fmt: skip
    if record_it:
        record(world.intake, REALM, prepared, actor="worker")
    return prepared


def native_counts(rows: Any) -> dict[str, int]:
    return {
        table: rows.count(table)
        for table in (
            "engine_p2.native_batch",
            "engine_p2.native_batch_member",
            "engine_p2.native_observation",
            "engine_p2.native_intake_adapter",
            "engine_p2.object_representation",
            "g2_contract.outbox",
        )
    }


class LosingIntake(NativeIntake):
    """The intake whose next proposal is recorded and then loses its answer (a lost
    acknowledgement after the effect: the shared protocol records the outcome unknown)."""

    lose_next: bool = False

    def propose(self, *args: Any, **kwargs: Any) -> Proposal:
        recorded = super().propose(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the native intake's answer was lost after its effect")
        return recorded


def acceptance_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant of the native acceptance purpose: its own operations and permissions."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == NATIVE_ACCEPTANCE_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", "e201_authoring_read",
             *READS, *COMMANDS}
        )  # fmt: skip
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class AcceptanceProvider(CatalogProvider):
    """The fixture provider of the native acceptance route tests: the catalog provider with the
    native acceptance purpose's own operations and permissions."""

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = acceptance_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)
