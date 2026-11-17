"""The 176 schema selections of the DATA00F0 companion, in companion order, with their registrar.

Source: ``docs/build/planning/v09/packets/DATA00F0/companion.json`` ``roots.selections`` (decoded
losslessly). Per the ticket's 2026-11-17 root clarification:

* 110 selections are shared with DATA00J0 (C202 68, C201 24, D201 12, F2 6). DATA00J0 registered
  them; DATA00F0 consumes them and never registers them again (registrar ``J0``).
* 66 are DATA00F0's own (D202 37, D201 23, C202 5, C201 1), registered once by DATA00F0 under
  their source file's unchanged original URI, version and digest (registrar ``F0``).

Only ``(document, selector)`` is listed: every body is read from the SHA-256-pinned original bytes,
and a test proves this list, its order, its split and every body equal the decoded companion.
``KEY_ORDER_RELAXED`` names the four bodies whose companion encoding reorders object members with
equal values (LEDGER F-023); only these are compared by JSON object equality.
"""

from __future__ import annotations

from typing import Final, Literal

from engine.data.data00j0 import C201, C202, D201, F2, SchemaDocument

from .sources import D202

Registrar = Literal["DATA00J0", "DATA00F0"]
J0: Final[Registrar] = "DATA00J0"
F0: Final[Registrar] = "DATA00F0"

F0_INVENTORY: Final[tuple[tuple[SchemaDocument, str, Registrar], ...]] = (
    (D201, "/$defs/CommitGroupReceipt", F0),
    (D202, "/$defs/ContentManifest", F0),
    (D202, "/$defs/NormalizeResult", F0),
    (D201, "/$defs/EngineReleaseManifest", F0),
    (D201, "/$defs/EngineResultManifest", F0),
    (D201, "/$defs/AcceptedAssertionEnvelope", J0),
    (D201, "/$defs/EngineDeliveryReceipt", F0),
    (D202, "/$defs/RepairPlan", F0),
    (D202, "/$defs/RepairRun", F0),
    (D202, "/$defs/RepairTransition", F0),
    (D201, "/$defs/Component", F0),
    (D201, "/$defs/KnowledgeVectorValidation", F0),
    (D201, "/$defs/CanonicalChangeProposal", F0),
    (D201, "/$defs/EngineDeliveryRecord", F0),
    (D202, "/$defs/DependencyManifest", F0),
    (D201, "/$defs/VersionRef", J0),
    (D201, "/$defs/Id", J0),
    (D201, "/$defs/Digest", J0),
    (D201, "/$defs/CommitCut", J0),
    (D201, "/$defs/KnowledgeVector", F0),
    (D201, "/$defs/Time", J0),
    (D202, "/$defs/InlineContentManifest", F0),
    (D202, "/$defs/PartitionedContentManifest", F0),
    (D202, "/$defs/Digest", F0),
    (D202, "/$defs/EmissionBatch", F0),
    (D202, "/$defs/ValueResult", F0),
    (D202, "/$defs/SupportAttachment", F0),
    (D202, "/$defs/VersionRef", F0),
    (D202, "/$defs/Diagnostic", F0),
    (D201, "/$defs/ReleaseScope", F0),
    (D201, "/$defs/ChangeAttempt", F0),
    (D201, "/$defs/EngineResultRef", F0),
    (D201, "/$defs/ResultPart", F0),
    (D201, "/$defs/LogicalRef", F0),
    (D201, "/$defs/ProducerVersionRef", J0),
    (D201, "/$defs/C202AssertionProposalV2", J0),
    (D201, "/$defs/KnowledgeCut", J0),
    (D201, "/$defs/EngineDeliveryRef", F0),
    (F2, "/design_schema/$defs/PolicyBinding", J0),
    (D202, "/$defs/KnowledgeVector", F0),
    (D202, "/$defs/ExpectedHead", F0),
    (D202, "/$defs/ArtifactRef", F0),
    (D202, "/$defs/ExecutionLimits", F0),
    (D202, "/$defs/RepairObligation", F0),
    (D202, "/$defs/KnowledgeCut", F0),
    (D202, "/$defs/Time", F0),
    (D202, "/$defs/LogicalRef", F0),
    (D201, "/$defs/CanonicalChangeEffect", F0),
    (D202, "/$defs/LineageEdge", F0),
    (D202, "/$defs/AssertionEffect", F0),
    (D202, "/$defs/MembershipPlan", F0),
    (D202, "/$defs/RelationPlan", F0),
    (D202, "/$defs/ContentPartitionRef", F0),
    (D202, "/$defs/ContentCounts", F0),
    (C202, "/$defs/EmissionBatch", J0),
    (D202, "/$defs/ValuePayload", F0),
    (D201, "/$defs/NativeAcceptedBatchRef", J0),
    (D201, "/$defs/ParticipantAttempt", F0),
    (D201, "/$defs/NativeRef", F0),
    (D201, "/$defs/C201Ref", J0),
    (D201, "/$defs/C202ArtifactRef", J0),
    (C202, "/$defs/AssertionProposalV2", J0),
    (F2, "/design_schema/$defs/F1UseEvaluation", J0),
    (F2, "/design_schema/$defs/VersionRef", J0),
    (D201, "/$defs/ExpectedHead", F0),
    (C202, "/$defs/ArtifactRef", J0),
    (D201, "/$defs/LineageEdge", F0),
    (D202, "/$defs/MembershipGroup", F0),
    (D202, "/$defs/PairProof", F0),
    (D202, "/$defs/AuthorityProof", F0),
    (D202, "/$defs/ConstraintCheck", F0),
    (D202, "/$defs/PredicateRef", F0),
    (D202, "/$defs/Subject", F0),
    (D202, "/$defs/Extent", F0),
    (C201, "/$defs/F2_PolicyBinding", J0),
    (C202, "/$defs/Port_D202_ValuePayload", J0),
    (C201, "/$defs/NativeAcceptedBatchRef", J0),
    (C201, "/$defs/Ref", J0),
    (C202, "/$defs/Port_D202_Subject", J0),
    (C202, "/$defs/Port_D202_PredicateRef", J0),
    (C202, "/$defs/Port_D202_EntitySubject", J0),
    (C202, "/$defs/Port_D202_Extent", J0),
    (C202, "/$defs/Port_D202_EvidenceLocator", J0),
    (C202, "/$defs/Port_D202_LogicalRef", J0),
    (C202, "/$defs/Port_D202_Time", J0),
    (C202, "/$defs/Port_D202_VersionRef", J0),
    (C201, "/$defs/F2_Clock", J0),
    (C202, "/$defs/F3_TemporalExtent", J0),
    (F2, "/design_schema/$defs/F1UseScope", J0),
    (F2, "/design_schema/$defs/F1VersionRef", J0),
    (D202, "/$defs/EntitySubject", F0),
    (D201, "/$defs/PredicateRef", F0),
    (D201, "/$defs/Extent", F0),
    (C201, "/$defs/F2_F1UseEvaluation", J0),
    (C201, "/$defs/F2_VersionRef", J0),
    (C202, "/$defs/F3_TypedValue", J0),
    (C202, "/$defs/Port_D202_Literal", J0),
    (C202, "/$defs/Port_D202_Geometry", J0),
    (C201, "/$defs/Id", J0),
    (C201, "/$defs/Digest", J0),
    (C202, "/$defs/Port_D202_TypeRef", J0),
    (C202, "/$defs/Port_D201_PredicateRef", J0),
    (C202, "/$defs/Port_D201_Extent", J0),
    (C202, "/$defs/Port_D202_Digest", J0),
    (C202, "/$defs/Port_D201_LogicalRef", J0),
    (C202, "/$defs/Port_D201_VersionRef", J0),
    (C202, "/$defs/F3_TimeEndpoint", J0),
    (F2, "/design_schema/$defs/F1KnownValue", J0),
    (D201, "/$defs/Point", F0),
    (C201, "/$defs/F2_F1UseScope", J0),
    (C201, "/$defs/F2_F1VersionRef", J0),
    (C202, "/$defs/F3_NativeValue", J0),
    (C202, "/$defs/F3_TemporalValue", J0),
    (C202, "/$defs/F3_CodeValue", J0),
    (C202, "/$defs/F3_QuantityValue", J0),
    (C202, "/$defs/F3_ScopedIdentifier", J0),
    (C202, "/$defs/F3_EntityLinkValue", J0),
    (C202, "/$defs/Port_D201_Literal", J0),
    (C202, "/$defs/Port_D201_Geometry", J0),
    (C202, "/$defs/Port_D201_TypeRef", J0),
    (C202, "/$defs/Port_D201_Id", J0),
    (C202, "/$defs/Port_D201_Point", J0),
    (C202, "/$defs/Port_D201_NativeRef", J0),
    (C202, "/$defs/Port_D201_Digest", J0),
    (C202, "/$defs/F2_Unknown", J0),
    (C201, "/$defs/F2_F1KnownValue", J0),
    (C201, "/$defs/F2_NativeCell", J0),
    (C202, "/$defs/F3_SubjectRef", J0),
    (C202, "/$defs/F3_ResourceTargetRef", J0),
    (C201, "/$defs/ConsumerReceipt", J0),
    (C201, "/$defs/CorrectionId", J0),
    (C201, "/$defs/Envelope", J0),
    (C201, "/$defs/EvidenceNeed", F0),
    (C201, "/$defs/EvidenceRef", J0),
    (C201, "/$defs/HorizonId", J0),
    (C201, "/$defs/NativeContinuity", J0),
    (C201, "/$defs/SemanticPacket", J0),
    (C201, "/$defs/Time", J0),
    (C201, "/$defs/UnversionedImport", J0),
    (C201, "/$defs/UseEvaluationRef", J0),
    (C201, "/$defs/WorkloadBinding", J0),
    (C201, "/$defs/WorkloadId", J0),
    (C202, "/$defs/ActivationBinding", J0),
    (C202, "/$defs/ApprovedJoinContract", J0),
    (C202, "/$defs/ArtifactDescriptor", J0),
    (C202, "/$defs/BudgetProfile", F0),
    (C202, "/$defs/C201Packet", F0),
    (C202, "/$defs/C201Ref", J0),
    (C202, "/$defs/CompileRecord", J0),
    (C202, "/$defs/ConditionExpression", J0),
    (C202, "/$defs/ConsumerReceipt", F0),
    (C202, "/$defs/DependencyManifest", J0),
    (C202, "/$defs/EmissionRule", J0),
    (C202, "/$defs/EvaluationBinding", J0),
    (C202, "/$defs/EvidenceNeed", F0),
    (C202, "/$defs/EvidenceRef", J0),
    (C202, "/$defs/ExecutionRequest", J0),
    (C202, "/$defs/IRExpression", J0),
    (C202, "/$defs/JoinabilityProposal", J0),
    (C202, "/$defs/MappingEdge", J0),
    (C202, "/$defs/MappingProposal", J0),
    (C202, "/$defs/MeaningClaim", J0),
    (C202, "/$defs/NativeAcceptedBatchRef", J0),
    (C202, "/$defs/NativeSubjectBinding", J0),
    (C202, "/$defs/OperatorRegistryVersion", F0),
    (C202, "/$defs/PromotionDecision", J0),
    (C202, "/$defs/ReplayImpact", J0),
    (C202, "/$defs/SampleDescriptor", J0),
    (C202, "/$defs/Scope", J0),
    (C202, "/$defs/SemanticEvidenceView", J0),
    (C202, "/$defs/SemanticMappingProfile", J0),
    (C202, "/$defs/SemanticProgram", J0),
    (C202, "/$defs/SemanticReviewDecision", J0),
    (C202, "/$defs/SemanticRule", J0),
    (C202, "/$defs/TaskPolicyVersion", J0),
    (C202, "/$defs/WorkloadBinding", J0),
)

# The DATA00F0 registrar's own selections, in companion order.
F0_SELECTIONS: Final[tuple[tuple[SchemaDocument, str], ...]] = tuple(
    (document, selector) for document, selector, registrar in F0_INVENTORY if registrar == F0
)

# The selections consumed from DATA00J0, in companion order.
SHARED_SELECTIONS: Final[tuple[tuple[SchemaDocument, str], ...]] = tuple(
    (document, selector) for document, selector, registrar in F0_INVENTORY if registrar == J0
)

# Companion bodies whose members are reordered relative to the original (equal values; F-023).
KEY_ORDER_RELAXED: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        (D202.path, "/$defs/ValueResult"),
        (D202.path, "/$defs/Diagnostic"),
        (C202.path, "/$defs/EmissionRule"),
        (C202.path, "/$defs/IRExpression"),
    }
)
