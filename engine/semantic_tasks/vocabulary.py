"""The closed vocabulary of bounded semantic task execution (C202 §§5-6; 07 §6; O207).

Kinds, schema URIs and enumerations are the contracts' own: a task is a C202 ``TaskInvocation``,
its answer a C202 ``TaskResult`` (a closed union of ten statuses), each model call's observables a
C202 ``ModelCallReceipt`` (recorded by ``engine.task_configuration``) and the trusted production
record an O207 ``DraftProductionV1``. The methods, tools and sinks are the task configuration's
(the policy's own enumerations), never a second list.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from engine.task_configuration import C202_SCHEMA as C202_SCHEMA
from engine.task_configuration import E201_SCHEMA as E201_SCHEMA

INVOCATION_KIND: Final = "TaskInvocation"
RESULT_KIND: Final = "TaskResult"
TRACE_KIND: Final = "TaskTraceManifest"
USAGE_KIND: Final = "TaskUsageReceipt"
ATTEMPT_KIND: Final = "TaskAttempt"
DRAFT_KIND: Final = "DraftProductionV1"
IMPLEMENTATION_KIND: Final = "ProducerImplementation"
O207_SCHEMA: Final = "urn:enargeia:phase2:O207:contracts:1"
INVOCATION_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{INVOCATION_KIND}"
RESULT_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{RESULT_KIND}"
DRAFT_SCHEMA_URI: Final = O207_SCHEMA
E201_VERSION: Final = "1"
C202_VERSION: Final = "1"
# The trusted producer: the only origin a DraftProductionV1 may carry (O207 ``const``).
ORIGIN: Final = "trusted_semantic_task_owner"
# The producer implementation this library is (its ``producer_implementation_ref``): an exact
# identity of this owner's code version, not a deployed-artifact digest (D-SEM03B-4).
IMPLEMENTATION_ID: Final = "engine.semantic_tasks"
IMPLEMENTATION_VERSION: Final = "1"

INVOCATION_MEMBERS: Final = (
    "task_id",
    "scope",
    "task_policy_ref",
    "packet_ref",
    "package_ref",
    "result_schema_ref",
    "model_program_ref",
    "allowed_tool_operations",
    "current_authority_ref",
    "budget_root_id",
    "budget_profile_ref",
    "deadline",
    "cancellation_generation",
    "effect_fingerprint",
    "output_sink",
    "canonical_write_authority",
)
RESULT_MEMBERS: Final = (
    "task_id",
    "status",
    "output_refs",
    "support",
    "contrary",
    "checkable_rationale",
    "unresolveds",
    "trace_manifest_ref",
    "usage_receipt_ref",
    "error_code",
    "accepted_by",
)
SCOPE_MEMBERS: Final = (
    "task_kind",
    "family_ids",
    "source_refs",
    "jurisdictions",
    "representation_versions",
    "relation_class",
    "consequence_class",
    "population_ref",
)
EVIDENCE_MEMBERS: Final = (
    "capture_ref",
    "representation_ref",
    "locator",
    "coordinate_system",
    "extraction_version",
    "evidence_class",
    "uncertainties",
    "current_use_ref",
)
COORDINATE_SYSTEMS: Final = (
    "native_cell",
    "document_page_region",
    "extracted_text_offset",
    "json_pointer",
    "html_selector",
    "metadata_field",
)
EVIDENCE_CLASSES: Final = (
    "publisher_documentation",
    "publisher_observation",
    "third_party_documentation",
    "human_adjudication",
    "model_hypothesis",
)
SINKS: Final = ("proposal_registry", "evaluation_staging", "typed_judgment_staging")

# C202 TaskResult statuses; the terminal ones end a task (``failed_transient`` may be retried,
# ``outcome_unknown`` is held for reconciliation and never retried blindly).
STATUSES: Final = (
    "proposed",
    "completed_typed_judgment",
    "abstained",
    "needs_evidence",
    "blocked_policy",
    "budget_exhausted",
    "failed_transient",
    "failed_contract",
    "cancelled",
    "outcome_unknown",
)
# The statuses a method's structured output may declare (everything else is the broker's).
OUTPUT_STATUSES: Final = ("proposed", "completed_typed_judgment", "abstained", "needs_evidence")
RETRYABLE: Final = ("failed_transient",)

# The discretion each C202 method grants at runtime, least first (07 §5, §8.1): the trusted
# orchestrator selects the policy's own method and never a more discretionary one.
DISCRETION: Final = MappingProxyType(
    {"human_authored": 0, "deterministic": 1, "fixed_model": 2, "adaptive_proposal": 3}
)
# The methods the broker runs itself (a human-authored method is a person's work, never brokered).
BROKERED: Final = ("deterministic", "fixed_model", "adaptive_proposal")
# The method that may choose among tools at runtime (a fixed model's tools are the program's
# fixed steps; only an adaptive proposal workflow chooses).
ADAPTIVE: Final = "adaptive_proposal"

# What a method's drafts may say of their own review state (C202): a review, rejection,
# supersession or activation is never a method's to claim (SEAM-REVIEW-UNSUPPORTED; ADR-243 §2).
PROFILE_REVIEW_STATES: Final = ("draft", "proposed", "needs_evidence")
MAPPING_STATUSES: Final = ("proposed", "needs_evidence")
JOIN_STATUSES: Final = ("opportunity_only", "proposed", "needs_evidence")
# Where a cited capture may come from in the task's exact packet, and the evidence class that
# provenance gives it (the method never chooses the class; ADR-243 §2).
CAPTURE_SOURCES: Final = MappingProxyType(
    {"catalog_refs": "publisher_documentation", "extraction_refs": "publisher_observation"}
)
# The member of each draft kind whose parts carry their own ``scope``, ``support`` and
# ``contrary`` (C202 ``MeaningClaim``, ``MappingEdge``): resolved like the envelope's (ADR-244 §2).
NESTED_EVIDENCE: Final = MappingProxyType(
    {"SemanticMappingProfile": "claims", "MappingProposal": "edges"}
)
# The evidence lists of a packet a cited locator may not come from, by the citing role: a packet
# ``contrary`` item is never support, a packet ``support`` item never contrary (ADR-244 §5).
OPPOSED_LOCATOR_SOURCES: Final = MappingProxyType({"support": "contrary", "contrary": "support"})
# The packet members whose exact refs are a cited representation.
REPRESENTATION_SOURCES: Final = ("projection_ref", "schema_ref")
# The packet's C201 evidence lists whose ``locator_id`` values are cited locators (with
# ``locator_ids``).
LOCATOR_SOURCES: Final = (
    "evidence_refs",
    "support",
    "contrary",
    "temporal_evidence_refs",
    "discovery_lineage_refs",
    "extraction_unknown_refs",
)

# The tool the broker answers itself: one closed section of the exact packet.
PACKET_TOOL: Final = "read_packet_section"
PACKET_SECTIONS: Final = (
    "catalog_refs",
    "evidence_refs",
    "locator_ids",
    "extraction_refs",
    "support",
    "contrary",
    "candidate_family_ids",
    "temporal_evidence_refs",
    "extraction_unknown_refs",
    "native_continuity",
    "workload_binding",
)
# A tool that would write past the task's sink: never dispatched by the broker (the trusted worker
# records outputs only through the task's own result; AC1 "no sink escape").
SINK_TOOLS: Final = ("submit_proposal",)
TOOL_ARGUMENT_MAX: Final = 4096
TOOL_RESULT_MAX: Final = 65536
OUTPUTS_MAX: Final = 1000
RATIONALE_MAX: Final = 4096

# The structured-output envelope a method returns (ADR-242 §4): its status, the C202 drafts in
# DraftProductionV1's three output lists and the evidence, rationale and unresolveds of the result.
OUTPUT_MEMBERS: Final = (
    "status",
    "profile_outputs",
    "mapping_outputs",
    "join_outputs",
    "support",
    "contrary",
    "checkable_rationale",
    "unresolveds",
)
# Each output list and the registered C202 definition each item must satisfy.
OUTPUT_KINDS: Final = MappingProxyType(
    {
        "profile_outputs": "SemanticMappingProfile",
        "mapping_outputs": "MappingProposal",
        "join_outputs": "JoinabilityProposal",
    }
)

# The G4 kind of a semantic task attempt (G4's closed list has no semantic kind: ADR-242 §6,
# D-SEM03B-5) and its payload prefix.
JOB_KIND: Final = "normalize"
PAYLOAD_PREFIX: Final = "semantic-task:"
