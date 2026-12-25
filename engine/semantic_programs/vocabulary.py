"""The kinds, schema URIs, checks and bounds of the C202 compiler and IR registry.

Every value is the contracts' own: C202 ``SemanticProgram`` (``execution_mode`` const
``interpreted_ir_v1``), ``DependencyManifest`` (``resolution``/``closure_complete``/
``cycles_allowed`` consts), ``CompileRecord`` (its seven ``checks``), ``EmissionRule`` and E201
``CompileRequest`` (the four exact refs of ``sem_c05_6``).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from engine.schemas import C202

C202_SCHEMA: Final = C202.uri
PROGRAM_KIND: Final = "SemanticProgram"
MANIFEST_KIND: Final = "DependencyManifest"
COMPILE_KIND: Final = "CompileRecord"
EMISSION_KIND: Final = "EmissionRule"
MAPPING_KIND: Final = "MappingProposal"
JOIN_KIND: Final = "JoinabilityProposal"
CONTRACT_KIND: Final = "ApprovedJoinContract"
RULE_KIND: Final = "SemanticRule"
TRANSFORM_KIND: Final = "TransformRule"
REGISTRY_KIND: Final = "OperatorRegistryVersion"
MODEL_PROGRAM_KIND: Final = "ModelProgramVersion"

# The kinds this owner records, with their C202 schema URI (the E201 ``Ref`` of each).
SCHEMA_URI: Final = MappingProxyType(
    {
        kind: f"{C202_SCHEMA}#/$defs/{kind}"
        for kind in (PROGRAM_KIND, MANIFEST_KIND, COMPILE_KIND, EMISSION_KIND)
    }
)
# The one executed format (C202 R1.1: "SemanticProgram interpreted IR is the sole executed
# artifact"); any other mode is never compiled, served or run.
EXECUTION_MODE: Final = "interpreted_ir_v1"
# CompileRecord.checks, in the contract's order: a passed record names every one.
CHECKS: Final = (
    "closed_types",
    "total_rule_resolution",
    "bounded_ops",
    "no_hidden_code",
    "preserve_native",
    "no_unsupported_narrowing",
    "join_grain_scope",
)
# Records that follow a program and bind it: never inside its dependency manifest (no
# self-reference, C202 x_digest_contract.closure).
LATER_KINDS: Final = frozenset(
    {
        PROGRAM_KIND,
        MANIFEST_KIND,
        COMPILE_KIND,
        "EvaluationBinding",
        "ReplayImpact",
        "PromotionDecision",
        "ActivationBinding",
    }
)
# The kinds whose recorded bodies the compiler reads and whose owners are landed: each resolves
# exactly through its own owner (never by ID alone), the rest through the pinned-artifact seam.
RULE_KINDS: Final = frozenset({RULE_KIND, TRANSFORM_KIND, REGISTRY_KIND})
# E201 CompileRequest members (closed; each a C202 ArtifactRef).
COMPILE_REQUEST_MEMBERS: Final = (
    "proposal_ref",
    "compiler_ref",
    "operator_registry_ref",
    "dependency_manifest_ref",
)
# The mapping proposal lifecycles a compile may start from (a draft is not yet authored for
# review; a rejected, needs-evidence or superseded version is not compiled; ADR-203 §2).
COMPILABLE: Final = frozenset({"proposed", "reviewed"})
# The compile step budget: every bound node and re-judged record of one compile (the
# interpreter's own expression bounds apply inside it).
COMPILE_STEPS: Final = 65_536
PROFILE_KIND: Final = "SemanticMappingProfile"
VIEW_KIND: Final = "SemanticEvidenceView"
ONTOLOGY_VERSION_KIND: Final = "OntologyVersion"
REVIEW_KIND: Final = "SemanticReviewDecision"
