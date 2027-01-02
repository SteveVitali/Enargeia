"""The closed vocabulary of task policies, model programs, prompts and model observations.

Kinds, schema URIs and enumerations are the contracts' own: a task policy is a C202
``TaskPolicyVersion`` over a C202 ``BudgetProfile``; a model configuration is a C202
``ModelProgramVersion`` whose prompt is an E201 ``PromptVersion``; an observation of a model
call is a C202 ``ModelCallReceipt``; the inspection of a model is the E201 ``ModelInspection``.
The kernel's budget dimensions are ``engine.execution``'s, never a second list: ``KERNEL_OF``
names the kernel dimension each ``BudgetProfile`` member is a ceiling of (ADR-182 §3).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from engine.schemas import C202

C202_SCHEMA: Final = C202.uri
C202_VERSION: Final = C202.version
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
# The E201 contracts' schema version (the ``:1`` of its URI), for C202 refs to E201 bodies.
E201_VERSION: Final = "1"

POLICY_KIND: Final = "TaskPolicyVersion"
BUDGET_KIND: Final = "BudgetProfile"
PROGRAM_KIND: Final = "ModelProgramVersion"
RECEIPT_KIND: Final = "ModelCallReceipt"
PROMPT_KIND: Final = "PromptVersion"
INSPECTION_KIND: Final = "ModelInspection"
USE_SCOPE_KIND: Final = "UseScope"
POLICY_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{POLICY_KIND}"
PROGRAM_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{PROGRAM_KIND}"
RECEIPT_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{RECEIPT_KIND}"
PROMPT_SCHEMA_URI: Final = E201_SCHEMA

# C202 TaskPolicyVersion enumerations.
METHODS: Final = ("human_authored", "deterministic", "fixed_model", "adaptive_proposal")
# The methods that dispatch a model call (every other method has no model program and a budget
# of zero model calls and tokens: "budget zero model calls means no model node may dispatch").
MODEL_METHODS: Final = ("fixed_model", "adaptive_proposal")
TOOLS: Final = (
    "read_packet_section",
    "lookup_definition",
    "compare_profiles",
    "profile_admitted_sample",
    "run_mapping_fixture",
    "compute_join_diagnostics",
    "submit_proposal",
)

# C202 ModelProgramVersion and ModelCallReceipt enumerations.
REVISION_STATES: Final = ("reported", "unknown", "unavailable")
CHANGE_STATUSES: Final = ("same_observable_identity", "changed", "unknown")
REVALIDATION_STATES: Final = ("not_due", "required", "quarantined", "unavailable")
PROGRAM_MEMBERS: Final = (
    "artifact",
    "provider",
    "model_id",
    "resolved_provider_version",
    "processor_authority_ref",
    "prompt_artifact_ref",
    "demonstration_refs",
    "retrieval_package_refs",
    "input_schema_ref",
    "output_schema_ref",
    "generation",
    "tool_schema_refs",
    "failure_behavior",
    "provider_revision_state",
    "provider_fingerprint",
    "config_artifact_immutable",
    "remote_behavior_immutable_claim",
    "revision_observed_at",
    "change_policy_ref",
)
GENERATION_MEMBERS: Final = ("temperature", "max_output_tokens", "seed")
RECEIPT_MEMBERS: Final = (
    "model_program_ref",
    "provider_response_id",
    "returned_model_id",
    "reported_revision",
    "reported_fingerprint",
    "observed_at",
    "change_status",
    "revalidation_state",
    "output_digest",
)
# What a receipt reports beside the server's judgement (``change_status``/``revalidation_state``).
OBSERVATION_MEMBERS: Final = tuple(
    m for m in RECEIPT_MEMBERS if m not in ("change_status", "revalidation_state")
)
# Each observable a receipt reports and the program member it is compared with.
OBSERVABLES: Final = (
    ("returned_model_id", "model_id"),
    ("reported_revision", "resolved_provider_version"),
    ("reported_fingerprint", "provider_fingerprint"),
)
# The observables a provider may stop reporting: a declared one reported null is never a match.
DROPPABLE: Final = ("reported_revision", "reported_fingerprint")
PROMPT_MEMBERS: Final = (
    "name",
    "version",
    "instruction_text",
    "variable_names",
    "input_schema_ref",
    "output_schema_ref",
    "prohibition_refs",
    "demonstration_refs",
    "expected_previous",
)
ARTIFACT_REF_MEMBERS: Final = ("id", "version", "kind", "schema_version", "digest")
E201_REF_MEMBERS: Final = ("schema_uri", "kind", "id", "version", "digest")

# E201 ModelInspection enumerations and bounds.
AVAILABILITIES: Final = ("available", "disabled", "unknown")
COST_STATES: Final = ("known", "unknown", "unpriced")
INSPECTION_RECEIPTS_MAX: Final = 1000
PROMPT_TEXT_MAX: Final = 65536

# The kernel dimension (``engine.execution.BUDGET_DIMENSIONS``) each counted BudgetProfile
# member bounds. ``evidence_bytes`` is a ceiling of the bytes read as input, ``output_records``
# of the records produced and ``human_seconds`` of review time: readings of the two contracts
# (ADR-182 §3, D-SEM03A-4). ``wall_seconds`` and the cash pair map to the kernel's own fields.
KERNEL_OF: Final = MappingProxyType(
    {
        "attempts": "attempts",
        "model_calls": "model_calls",
        "tool_calls": "tool_calls",
        "input_tokens": "input_tokens",
        "output_tokens": "output_tokens",
        "evidence_bytes": "input_bytes",
        "output_records": "records",
        "child_jobs": "child_jobs",
        "human_seconds": "review_seconds",
    }
)
# BudgetProfile ceilings the kernel does not count: their owners enforce them (candidate pair
# generation, the incident reserve, the review queue); the ceiling keeps them by name.
PROFILE_ONLY: Final = ("candidate_pairs", "incident_reserved_seconds", "review_queue_limit")
