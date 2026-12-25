"""The kinds, schema URIs, enumerations and lifecycles of mapping, joinability and
ontology-extension proposals.

Every value is the contracts' own: C202 ``MappingProposal``, ``MappingEdge``,
``JoinabilityProposal``, ``ApprovedJoinContract`` and ``EmissionRule``; E201
``OntologyExtensionDraft`` and ``ReviewInput``; 07 §4 (relations, join semantics) and §4.2 (the
ontology owner's adjudications).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from engine.schemas import C202

C202_SCHEMA: Final = C202.uri
C202_VERSION: Final = C202.version
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
# The E201 contract version an authored draft's identity carries as its schema version.
E201_VERSION: Final = "1"

MAPPING_KIND: Final = "MappingProposal"
JOIN_KIND: Final = "JoinabilityProposal"
CONTRACT_KIND: Final = "ApprovedJoinContract"
EMISSION_KIND: Final = "EmissionRule"
EXTENSION_KIND: Final = "OntologyExtensionDraft"
PROFILE_KIND: Final = "SemanticMappingProfile"
VIEW_KIND: Final = "SemanticEvidenceView"
RULE_KIND: Final = "SemanticRule"
TRANSFORM_KIND: Final = "TransformRule"
DECISION_KIND: Final = "SemanticReviewDecision"

SCHEMA_URI: Final = MappingProxyType(
    {
        **{
            kind: f"{C202_SCHEMA}#/$defs/{kind}"
            for kind in (MAPPING_KIND, JOIN_KIND, CONTRACT_KIND, EMISSION_KIND)
        },
        EXTENSION_KIND: f"{E201_SCHEMA}#/$defs/{EXTENSION_KIND}",
    }
)

# The permission of the review of a mapping or joinability proposal (the shared
# ``sem_review_decisions_create``) and of an extension's adjudication (``sem_c12_6``).
REVIEW_PERMISSION: Final = "engine.meaning.review"
DECIDE_PERMISSION: Final = "engine.meaning.decide"

# MappingEdge.relation (07 §4 step 5): direction is explicit.
RELATIONS: Final = (
    "equivalent_in_scope",
    "source_narrower_than_target",
    "source_broader_than_target",
    "approximate",
    "no_supported_mapping",
    "not_representable",
)
# A relation with no supported target: a null target and an abstaining emission (C202 §3).
UNMAPPED_RELATIONS: Final = frozenset({"no_supported_mapping", "not_representable"})
# A relation that may not emit the (narrower or more specific) target as a canonical fact: only
# the source-qualified native value under another (native) predicate, or abstention (C202 §24).
BROAD_RELATIONS: Final = frozenset({"source_broader_than_target", "approximate"})
# The native value operator a broad or approximate edge's assertion must preserve.
NATIVE_VALUE_OPERATOR: Final = "preserve_native"

# MappingProposal.status: only ``proposed`` is authored; the others are an independent decision's
# outcome or a revision's (ADR-188 §2).
AUTHORABLE_MAPPING_STATUS: Final = "proposed"
# JoinabilityProposal.status a create may author (``needs_evidence``/``rejected`` are outcomes).
AUTHORABLE_JOIN_STATUS: Final = frozenset({"opportunity_only", "proposed"})
# The temporal predicates that need a temporal (valid-extent) rule, and the one that has none.
TEMPORAL_RULED: Final = frozenset(
    {"overlapping_valid_intervals", "as_of", "explicit_source_relation"}
)
UNKNOWN: Final = "unknown"

# The SemanticRule body kind each cited rule slot must hold (C202 SemanticRule oneOf).
RULE_SLOTS: Final = MappingProxyType(
    {
        "condition_rule_refs": "condition",
        "native_preservation_rule_ref": "native_preservation",
        "null_rule_ref": "null_policy",
        "ambiguity_rule_ref": "ambiguity_policy",
        "multiplicity_aggregation_rule_ref": "multiplicity_policy",
        "multiplicity_rule_ref": "multiplicity_policy",
        "temporal_rule_ref": "valid_extent",
        "valid_extent_rule_ref": "valid_extent",
        "evidence_selector_refs": "evidence_selector",
        "support_selector_refs": "evidence_selector",
        "contrary_selector_refs": "evidence_selector",
    }
)

# Owner lifecycles of a recorded version (never active: activation is SEM02B's program binding).
MAPPING_LIFECYCLES: Final = (
    "draft",
    "proposed",
    "reviewed",
    "needs_evidence",
    "rejected",
    "superseded",
)
JOIN_LIFECYCLES: Final = ("opportunity_only", "proposed", "reviewed", "needs_evidence", "rejected")
# The one review book's decisions and the lifecycle each sets.
LIFECYCLE_OF_DECISION: Final = MappingProxyType(
    {"reviewed": "reviewed", "needs_evidence": "needs_evidence", "reject": "rejected"}
)

# E201 OntologyExtensionDraft enumerations and the ontology owner's adjudications (07 §4.2).
EXTENSION_SCOPES: Final = ("source_local", "jurisdiction", "shared")
LOCAL_SCOPES: Final = frozenset({"source_local", "jurisdiction"})
COMPATIBILITY: Final = ("compatible", "migration_required", "unknown")
ADJUDICATIONS: Final = (
    "local_extension",
    "shared_candidate",
    "needs_evidence",
    "reject",
    "out_of_horizon",
)
# The independent evidence bases a shared (global) extension needs: repeated copies are one basis.
SHARED_MIN_BASES: Final = 2
EXTENSION_TEXT_MAX: Final = 256
EXTENSION_LONG_TEXT_MAX: Final = 4096
EXTENSION_ITEMS_MAX: Final = 1000
EXTENSION_MEMBERS: Final = (
    "name",
    "version",
    "expected_previous",
    "scope",
    "family_ids",
    "proposed_definition",
    "proposed_signature",
    "nearest_existing_refs",
    "why_existing_insufficient",
    "evidence_refs",
    "counterexample_refs",
    "query_ids",
    "identity_constraints",
    "time_constraints",
    "value_constraints",
    "migration_plan_ref",
    "backward_compatibility",
    "evaluation_case_refs",
    "owner_id",
)
# The E201 kinds a ``nearest_existing_refs`` entry may name in the ontology registry.
ONTOLOGY_VERSION_KIND: Final = "OntologyVersion"
ONTOLOGY_TYPE_KIND: Final = "OntologyType"
# The published rubric of an extension's adjudication (07 §4.2), cited exactly by every decision.
EXTENSION_RUBRIC_ID: Final = "sem-c12-extension-adjudication"
EXTENSION_RUBRIC_KIND: Final = "ReviewRubric"
EXTENSION_RUBRIC_TEXT: Final = (
    "Ontology extension adjudication (07 §4.2): local_extension, shared_candidate, needs_evidence, "
    "reject or out_of_horizon. One well-documented source can justify a local extension; repeated "
    "copies are not independent support for global meaning. Global adoption is the ontology "
    "registry's module review and activation, never this decision."
)
