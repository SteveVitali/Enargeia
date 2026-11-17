"""The 83 C202 fixture-schema assignments, in companion order: 66 journey artifacts, then the 7
``/x_review_correction_instances``, then the 10 ``/schema_instance_checks``.

Source: ``docs/build/planning/v09/packets/DATA00F0/companion.json``
``roots.c202_fixture_schema_adapter.assignments`` (decoded losslessly). Each assignment names the
original case (``case_selector`` in ``C202-contracts.json``), its body (``<case>/instance``,
owned and loaded by SEM00F), its schema target (``C202-contracts.json#/$defs/<schema_def>``) and
the original case metadata (every case member except ``instance``, in source order, with its
types). The metadata is pinned here so a changed expectation in the loaded fixture is detected;
a test proves this table equals the companion and the original source cases.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

from engine.data.data00j0 import C202

FIXTURE_BODY_OWNER: Final = "SEM00F"
# Case groups in assignment order: (C202 selection, list pointer inside it).
GROUPS: Final = (
    ("/x_review_journey", "/artifacts"),
    ("/x_review_correction_instances", ""),
    ("/schema_instance_checks", ""),
)


@dataclass(frozen=True, slots=True)
class FixtureSchemaAssignment:
    """One original C202 case: where its body is and which registered schema validates it."""

    case_selector: str
    _metadata: Mapping[str, Any] = field(repr=False)

    @property
    def body_selector(self) -> str:
        return f"{self.case_selector}/instance"

    @property
    def group(self) -> str:
        """The C202 list holding the case (``/x_review_journey/artifacts``, ...)."""
        return self.case_selector.rpartition("/")[0]

    @property
    def index(self) -> int:
        return int(self.case_selector.rpartition("/")[2])

    @property
    def schema_def(self) -> str:
        return str(self._metadata["schema_def"])

    @property
    def schema_selector(self) -> str:
        return f"/$defs/{self.schema_def}"

    @property
    def schema_target(self) -> str:
        return f"{C202.path}#{self.schema_selector}"

    @property
    def case_id(self) -> str:
        return str(self._metadata["id"])

    @property
    def expected_valid(self) -> bool:
        return self._metadata["expected_valid"] is True

    def metadata(self) -> dict[str, Any]:
        """A fresh copy of the original case metadata (source member order)."""
        return dict(self._metadata)


def _case(case_selector: str, metadata: dict[str, Any]) -> FixtureSchemaAssignment:
    return FixtureSchemaAssignment(case_selector, MappingProxyType(dict(metadata)))


C202_ASSIGNMENTS: Final[tuple[FixtureSchemaAssignment, ...]] = (
    _case(
        "/x_review_journey/artifacts/0",
        {
            "id": "view-permit-0007",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/1",
        {
            "id": "positive-sample-only",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/2",
        {
            "id": "permit-profile-1-assurance_policy_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/3",
        {
            "id": "permit-profile-1",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/4",
        {
            "id": "licence-profile-1-assurance_policy_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/5",
        {
            "id": "licence-profile-1",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/6",
        {
            "id": "preserve-native",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/7",
        {
            "id": "status-selector",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/8",
        {
            "id": "crossref-selector",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/9",
        {
            "id": "unknown-validity",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/10",
        {
            "id": "crossref-equality",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/11",
        {
            "id": "null-abstain",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/12",
        {
            "id": "ambiguity-abstain",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/13",
        {
            "id": "relation-witness-grain",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/14",
        {
            "id": "predicate.source_permit_status",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/15",
        {
            "id": "predicate.review_pending",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/16",
        {
            "id": "predicate.source_declared_shared_site",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/17",
        {
            "id": "emit-native-status",
            "schema_def": "EmissionRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/18",
        {
            "id": "emit-scoped-relation",
            "schema_def": "EmissionRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/19",
        {
            "id": "P-paused-counterexample",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/20",
        {
            "id": "join-proposal-1-diagnostic_manifest_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/21",
        {
            "id": "join-proposal-1-counterexample_refs-item",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/22",
        {
            "id": "join-proposal-1",
            "schema_def": "JoinabilityProposal",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/23",
        {
            "id": "ontology-H3-H4",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/24",
        {
            "id": "author-trace",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/25",
        {
            "id": "mapping-proposal-1",
            "schema_def": "MappingProposal",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/26",
        {
            "id": "reviewer-role",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/27",
        {
            "id": "profile-review-1",
            "schema_def": "SemanticReviewDecision",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/28",
        {
            "id": "join-review-1",
            "schema_def": "SemanticReviewDecision",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/29",
        {
            "id": "approved-join-1",
            "schema_def": "ApprovedJoinContract",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/30",
        {
            "id": "fixture-budget",
            "schema_def": "BudgetProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/31",
        {
            "id": "task-policy-1-input_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/32",
        {
            "id": "task-policy-1-result_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/33",
        {
            "id": "task-policy-1",
            "schema_def": "TaskPolicyVersion",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/34",
        {
            "id": "contract-read",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/35",
        {
            "id": "implementation-read",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/36",
        {
            "id": "IR-input",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/37",
        {
            "id": "ValueResult",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/38",
        {
            "id": "contract-preserve_native",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/39",
        {
            "id": "implementation-preserve_native",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/40",
        {
            "id": "contract-eq",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/41",
        {
            "id": "implementation-eq",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/42",
        {
            "id": "contract-emit_assertion",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/43",
        {
            "id": "implementation-emit_assertion",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/44",
        {
            "id": "contract-emit_native_relation",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/45",
        {
            "id": "implementation-emit_native_relation",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/46",
        {
            "id": "operators-1",
            "schema_def": "OperatorRegistryVersion",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/47",
        {
            "id": "program-compiler_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/48",
        {
            "id": "program-runtime_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/49",
        {
            "id": "program-transform_library_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/50",
        {
            "id": "program-input_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/51",
        {
            "id": "program-output_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/52",
        {
            "id": "dependency-closure-1",
            "schema_def": "DependencyManifest",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/53",
        {
            "id": "program-1",
            "schema_def": "SemanticProgram",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/54",
        {
            "id": "compile-1",
            "schema_def": "CompileRecord",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/55",
        {
            "id": "fixture-charter",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/56",
        {
            "id": "fixture-oracle",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/57",
        {
            "id": "fixture-inputs",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/58",
        {
            "id": "evaluation-1",
            "schema_def": "EvaluationBinding",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/59",
        {
            "id": "repair-plan",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/60",
        {
            "id": "replay-impact-1",
            "schema_def": "ReplayImpact",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/61",
        {
            "id": "fixture-authority",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/62",
        {
            "id": "fixture-promotion-1-rollback_plan_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/63",
        {
            "id": "fixture-promotion-1",
            "schema_def": "PromotionDecision",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/64",
        {
            "id": "activation-1",
            "schema_def": "ActivationBinding",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/65",
        {
            "id": "view-licence-L001",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_correction_instances/0",
        {"id": "R2-native-ready", "schema_def": "C201Packet", "expected_valid": True},
    ),
    _case(
        "/x_review_correction_instances/1",
        {"id": "R1-execution", "schema_def": "ExecutionRequest", "expected_valid": True},
    ),
    _case(
        "/x_review_correction_instances/2",
        {
            "id": "R1-partial-status-output",
            "schema_def": "AssertionProposalV2",
            "expected_valid": True,
        },
    ),
    _case(
        "/x_review_correction_instances/3",
        {
            "id": "R1-scoped-join-output",
            "schema_def": "AssertionProposalV2",
            "expected_valid": True,
        },
    ),
    _case(
        "/x_review_correction_instances/4",
        {"id": "R1-emission-batch", "schema_def": "EmissionBatch", "expected_valid": True},
    ),
    _case(
        "/x_review_correction_instances/5",
        {
            "id": "R1-no-invented-commit",
            "schema_def": "AssertionProposalV2",
            "expected_valid": False,
        },
    ),
    _case(
        "/x_review_correction_instances/6",
        {"id": "R1-no-self-activation", "schema_def": "ActivationBinding", "expected_valid": False},
    ),
    _case(
        "/schema_instance_checks/0",
        {
            "id": "SEAM-PACKET-POS",
            "schema_def": "C201Packet",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Metadata-only source-understanding intake; no actual source truth",
        },
    ),
    _case(
        "/schema_instance_checks/1",
        {
            "id": "SEAM-RECEIPT-POS",
            "schema_def": "ConsumerReceipt",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Accepted for semantic authoring; semantic_activation_claim remains false",
        },
    ),
    _case(
        "/schema_instance_checks/2",
        {
            "id": "SEAM-VIEW-POS",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": (
                "Derived view binds original structured C201 digest without widening authority"
            ),
        },
    ),
    _case(
        "/schema_instance_checks/3",
        {
            "id": "SEAM-PROFILE-POS",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Unknown grain remains needs_evidence with no activation",
        },
    ),
    _case(
        "/schema_instance_checks/4",
        {
            "id": "SEAM-NEED-POS",
            "schema_def": "EvidenceNeed",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Typed proposal to admission owner; no fetch",
        },
    ),
    _case(
        "/schema_instance_checks/5",
        {
            "id": "SEAM-BATCH-NEG",
            "schema_def": "C201Packet",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "NativeBatchReady cannot have null accepted_batch",
        },
    ),
    _case(
        "/schema_instance_checks/6",
        {
            "id": "SEAM-RECEIPT-NEG",
            "schema_def": "ConsumerReceipt",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Intake receipt cannot grant semantic activation",
        },
    ),
    _case(
        "/schema_instance_checks/7",
        {
            "id": "SEAM-VIEW-NEG",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Derived semantic view cannot lose exact upstream packet",
        },
    ),
    _case(
        "/schema_instance_checks/8",
        {
            "id": "SEAM-PROFILE-NEG",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Unsupported author-controlled activation state rejected",
        },
    ),
    _case(
        "/schema_instance_checks/9",
        {
            "id": "SEAM-NEED-NEG",
            "schema_def": "EvidenceNeed",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Evidence gap cannot authorize acquisition",
        },
    ),
)
