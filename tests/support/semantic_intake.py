"""Semantic intake fixtures: a packet builder over the native contract world's admission desk, the
checked-ref, stored-batch and evidence-inbox fakes, and the in-process intake world.

Fixtures only: the refs are synthetic records the fake resolver verifies exactly (never source
data), the admission reviews are the contract world's recorded ``access_document`` and ``store``
reviews, and nothing fetches.
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.schemas import C202, schema_validator
from engine.semantic_intake import (
    AssembleRequest,
    EvidenceViews,
    IntakeRefusal,
    PacketState,
    SemanticIntake,
    ViewState,
)
from engine.use_policy import RecordVersion, SourceHold
from engine.workbench.capability_catalog import catalog
from engine.workbench.semantic_intake import COMMANDS, READS, SEMANTIC_INTAKE_PURPOSE

from .native_contracts import REALM, TENANT, ContractWorld, contract_world
from .source_catalog import CatalogProvider, grant
from .use_policy import R1

Doc = dict[str, Any]
WORKLOAD = {
    "charter_path": "docs/design/engine-phase2/05_ontology_workload_charter.md",
    "charter_sha256": "0ee2f76fda614ba1835ddfbf6959856f365c04b97d7f54ef55e0a2d8aaab0055",
    "manifest_path": "docs/design/engine-phase2/B201-workloads.json",
    "manifest_sha256": "384c5d1483e48e9f58e23ad1cae1fc5d2de36e379fe9f23c0ea7e8e633d95fd3",
    "workload_ids": ["Q14"],
    "correction_ids": [],
    "horizon_ids": ["H3"],
    "oracle_status": "expected_design_pending_F201_O201",
    "oracle_refs": [],
}


def c201_ref(kind: str, identifier: str, *, version: str = "1", subject: str = "contract") -> Doc:
    """A synthetic C201 ``Ref`` with an illustrative non-placeholder digest."""
    hexed = hashlib.sha256(f"{kind}/{identifier}/{version}".encode()).hexdigest()
    return {"kind": kind, "id": identifier, "version": version,
            "digest": {"algorithm": "sha256", "hex": hexed, "subject": subject}}  # fmt: skip


def fingerprint(label: str) -> Doc:
    return {"algorithm": "sha256", "hex": hashlib.sha256(label.encode()).hexdigest(),
            "subject": "manifest"}  # fmt: skip


@dataclass
class FixtureReferences:
    """The checked resolver fake: answers a schema version only for an exactly registered ref
    (kind, ID, version and digest) of the tenant, and a stream's catalog sources only for an
    exactly registered stream version registered with them."""

    known: dict[tuple[str, str], str] = field(default_factory=dict)
    sources: dict[tuple[str, str], tuple[str, ...]] = field(default_factory=dict)
    calls: int = 0

    @staticmethod
    def key(tenant_id: str, ref: Mapping[str, Any]) -> tuple[str, str]:
        exact = copy.deepcopy(dict(ref))
        return tenant_id, repr(sorted((k, repr(v)) for k, v in exact.items()))

    def add(
        self,
        ref: Mapping[str, Any],
        *,
        tenant_id: str = TENANT,
        schema: str = "1",
        sources: tuple[str, ...] | None = None,
    ) -> None:
        """Register ``ref`` exactly (its tenant's record now verified), with the catalog object
        IDs it acquires from when it is a stream."""
        self.known[self.key(tenant_id, ref)] = schema
        if sources is not None:
            self.sources[self.key(tenant_id, ref)] = tuple(sources)

    def drop(self, ref: Mapping[str, Any], *, tenant_id: str | None = None) -> None:
        """Forget ``ref`` (for every tenant when none is named)."""
        for key in [k for k in self.known if k[1] == self.key("", ref)[1]]:
            if tenant_id is None or key[0] == tenant_id:
                del self.known[key]

    def schema_version(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> str | None:
        self.calls += 1
        return self.known.get(self.key(tenant_id, ref)) if realm == REALM else None

    def stream_sources(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> tuple[str, ...] | None:
        if self.schema_version(realm, tenant_id, ref) is None:
            return None
        return self.sources.get(self.key(tenant_id, ref))


@dataclass
class FixtureBatches:
    """Stored native batch inspections by (tenant, batch ID); ``down`` makes the store fail."""

    stored: dict[tuple[str, str], Doc] = field(default_factory=dict)
    calls: list[tuple[str, str]] = field(default_factory=list)
    down: bool = False

    def inspect(self, tenant_id: str, batch_id: str) -> Mapping[str, Any] | None:
        self.calls.append((tenant_id, batch_id))
        if self.down:
            raise IntakeRefusal("unavailable", "native_batch_store_unavailable")
        return self.stored.get((tenant_id, batch_id))


@dataclass
class FixtureInbox:
    """The admission owner's need intake fake (``down``: it cannot answer)."""

    received: list[tuple[str, str, Doc]] = field(default_factory=list)
    down: bool = False

    def propose(self, realm: str, tenant_id: str, need: Mapping[str, Any]) -> None:
        if self.down:
            raise IntakeRefusal("unavailable", "admission_inbox_unavailable")
        self.received.append((realm, tenant_id, copy.deepcopy(dict(need))))


@dataclass
class IntakeWorld:
    contracts: ContractWorld
    refs: FixtureReferences
    batches: FixtureBatches
    inbox: FixtureInbox
    intake: SemanticIntake
    views: EvidenceViews
    clock: datetime
    tenant: str = TENANT
    commands: int = 0

    def tick(self) -> datetime:
        self.clock += timedelta(seconds=1)
        return self.clock

    def command(self) -> str:
        self.commands += 1
        return f"cmd-{self.commands}"

    @property
    def metadata_review(self) -> str:
        return self.contracts.metadata_review

    @property
    def store_review(self) -> str:
        return self.contracts.native_reviews["store"]

    def packet(
        self,
        *,
        kind: str = "source_understanding",
        packet_id: str = "packet-1",
        effect_key: str | None = None,
        batch_id: str | None = None,
        register: bool = True,
        stream_sources: tuple[str, ...] | None = None,
        **changes: Any,
    ) -> Doc:
        """A closed C201 packet whose refs the fake resolver verifies (``register``), admitted
        by the world's ``access_document`` review (``store`` for a native batch packet) at its
        epoch. Its stream acquires from ``stream_sources`` (the dataset by default)."""
        native = kind == "native_batch_ready"
        review = self.store_review if native else self.metadata_review
        recorded = self.contracts.desk.review(REALM, review)
        assert recorded is not None
        stream = c201_ref("acquisition_stream", "stream-1")
        coverage = c201_ref("CoverageAssessment", "coverage-1", subject="manifest")
        batch = None
        if batch_id is not None:
            batch = {"contract_owner": "C201.NativeAcceptedBatchV2", "id": batch_id,
                     "evidence_locator": f"native-batch:{batch_id}"}  # fmt: skip
        dataset = self.contracts.dataset.ref
        catalog = {"kind": dataset.kind, "id": dataset.id, "version": dataset.version,
                   "digest": {"algorithm": "sha256", "hex": dataset.digest,
                              "subject": dataset.subject}}  # fmt: skip
        packet: Doc = {
            "envelope": {
                "id": packet_id, "schema_version": "1", "recorded_at": "2030-01-01T00:00:00Z",
                "producer_id": "C201.native_intake",
                "retention_ref": c201_ref("RetentionDisposition", "retention-1",
                                          subject="original_bytes"),
                "input_refs": [],
            },
            "kind": kind,
            "stream_ref": stream,
            "schema_ref": c201_ref("NativeSchemaRevision", "schema-1", subject="schema"),
            "projection_ref": c201_ref("NativeProjection", "projection-1",
                                       subject="selected_projection"),
            "accepted_batch": batch,
            "catalog_refs": [catalog],
            "evidence_refs": [{"kind": "metadata_observation", "id": "obs-1", "locator_id": None}],
            "locator_ids": ["locator-1"],
            "extraction_refs": [],
            "support": [],
            "contrary": [],
            "candidate_family_ids": [],
            "coverage_ref": coverage,
            "admission": {"contract_owner": "F1.UseEvaluation", "id": review,
                          "evidence_locator": f"f1-use-evaluation:{review}"},
            "policy_epoch": str(recorded.evaluation.epoch),
            "effect_key": effect_key or f"semantic-packet:{packet_id}",
            "fingerprint": fingerprint(packet_id),
            "semantic_truth_claim": False,
            "workload_binding": copy.deepcopy(WORKLOAD),
            "discovery_lineage_refs": [],
            "native_continuity": {
                "namespace": "permits", "source_epoch": "epoch-1", "key_selectors": ["/PERMIT_NUM"],
                "reuse_discriminator": None, "state": "candidate_continuity",
                "evidence_refs": [], "reason": "documented native key, not yet qualified",
            },
            "temporal_evidence_refs": [],
            "allowed_evidence_purpose": "reference-sync",
            "extraction_unknown_refs": [],
            "packet_schema_version": "1",
        }  # fmt: skip
        packet.update(changes)
        if register:
            sources = (dataset.id,) if stream_sources is None else stream_sources
            self.refs.add(packet["stream_ref"], tenant_id=self.tenant, sources=sources)
            for name in ("schema_ref", "projection_ref", "coverage_ref"):
                self.refs.add(packet[name], tenant_id=self.tenant)
            self.refs.add(packet["envelope"]["retention_ref"], tenant_id=self.tenant)
            for ref in [*packet["catalog_refs"], *packet["extraction_refs"]]:
                self.refs.add(ref, tenant_id=self.tenant)
        return packet

    def store_batch(
        self,
        packet: Mapping[str, Any],
        batch_id: str,
        *,
        binding: Mapping[str, Any] | None = None,
        observations: list[Doc] | None = None,
        **changes: Any,
    ) -> Doc:
        """A stored batch inspection for ``packet``: its stream, coverage and source epoch,
        stored under the packet's own ``store`` review (its sidecar embeds that exact F1
        evaluation at its epoch) with one observation of the review's first resource; the
        fields intake compares, the body otherwise opaque here. ``changes`` replace batch
        members, ``binding`` sidecar members."""
        review = self.contracts.desk.review(REALM, str(packet["admission"]["id"]))
        assert review is not None
        evaluation = review.evaluation.to_json()
        resource = evaluation["request_scope"]["resource_versions"][0]
        body = {"kind": "NativeAcceptedBatchV2", "id": batch_id,
                "contract_ref": {"id": packet["stream_ref"]["id"],
                                 "version": packet["stream_ref"]["version"]},
                "resource_epoch": packet["native_continuity"]["source_epoch"],
                "acceptance_decision_ref": f"decision-{batch_id}",
                "coverage_ref": packet["coverage_ref"]["id"],
                "policy_epoch": evaluation["policy_epoch"]} | changes  # fmt: skip
        sidecar = {"batch_id": batch_id, "acceptance_decision_ref": f"decision-{batch_id}",
                   "policy_binding": {"gate_act": "store", "f1_evaluation": evaluation,
                                      "current_policy_epoch_at_gate": evaluation["policy_epoch"]},
                   "captured_at": "2030-01-01T00:00:00Z"} | dict(binding or {})  # fmt: skip
        if observations is None:
            observations = [{"id": "observation-1", "resource_ref": {
                "id": resource["id"], "version": resource["version"]}}]  # fmt: skip
        document = {"batch": body, "observations": observations, "store_binding": sidecar,
                    "adapter_refs": [], "completeness": "complete_in_frame"}  # fmt: skip
        self.batches.stored[self.tenant, batch_id] = document
        return document

    def deliver(self, packet: Mapping[str, Any], *, tenant_id: str | None = None) -> PacketState:
        return self.intake.deliver(REALM, copy.deepcopy(dict(packet)),
                                   tenant_id=tenant_id or self.tenant,
                                   actor="producer", command_id=self.command(),
                                   now=self.tick())  # fmt: skip

    def request(self, packet: PacketState | Mapping[str, Any], **changes: Any) -> AssembleRequest:
        ref = packet.ref if isinstance(packet, PacketState) else packet
        values: dict[str, Any] = {
            "source_packet_refs": (copy.deepcopy(dict(ref)),), "task_kind": "grain_review",
            "profile_ref": None, "knowledge_package_refs": (),
            "requested_sections": ("metadata", "native_schema", "sample", "coverage",
                                   "admission"),
            "max_bytes": 65536,
        }  # fmt: skip
        return AssembleRequest(**(values | changes))

    def assemble(self, packet: PacketState | Mapping[str, Any], **changes: Any) -> ViewState:
        return self.views.assemble(REALM, self.request(packet, **changes), tenant_id=self.tenant,
                                   actor="author", command_id=self.command(),
                                   now=self.tick())  # fmt: skip

    def hold(self, resource: RecordVersion = R1, hold_id: str = "H-1") -> None:
        """A source hold on ``resource`` (R1): every review over it is denied from now on."""
        policy = self.contracts.desk.policy
        policy.install_hold(SourceHold(hold_id, frozenset({resource}), frozenset(),
                                       "protected file", True, "operator", self.tick()),
                            now=self.tick())  # fmt: skip

    def cited(self, name: str) -> Doc:
        """The exact C201 ``Ref`` of the contract world's catalog object ``name``."""
        ref = getattr(self.contracts, name).ref
        return {"kind": ref.kind, "id": ref.id, "version": ref.version,
                "digest": {"algorithm": "sha256", "hex": ref.digest,
                           "subject": ref.subject}}  # fmt: skip


def intake_world(
    now: datetime | None = None, *, tenant: str = TENANT, inbox: bool = True
) -> IntakeWorld:
    """A contract world of ``tenant`` (``access_document`` and ``store`` reviewed) with the
    intake and views over the fakes."""
    start = now or datetime.now(UTC)
    contracts = contract_world(start, tenant, native_acts=("store",))
    refs, batches, needs = FixtureReferences(), FixtureBatches(), FixtureInbox()
    intake = SemanticIntake(contracts.desk, refs, batches)
    views = EvidenceViews(intake, needs if inbox else None)
    return IntakeWorld(contracts, refs, batches, needs, intake, views, start, tenant)


def c202_problems(instance: Any, definition: str) -> list[str]:
    """The one validator's issues against a pinned C202 definition (an independent check)."""
    result = schema_validator().validate(copy.deepcopy(instance), C202.uri,
                                         f"/$defs/{definition}", version=C202.version,
                                         digest=C202.sha256)  # fmt: skip
    return [str(i) for i in result.issues]


def semantic_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant of the semantic intake purpose: its own operations and permissions."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == SEMANTIC_INTAKE_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class SemanticIntakeProvider(CatalogProvider):
    """The fixture provider of the semantic intake route tests: the catalog provider with the
    semantic intake purpose's own operations and permissions and the owner's item heads."""

    intake_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = semantic_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.intake_owner is None:
            return None
        return self.intake_owner.target_head(operation_id, path_parameters, scope)
