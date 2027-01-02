"""The closed vocabulary of the NYC first-workload profile contribution (D203 §§2-3).

* The D201 storage domains a type or predicate row must use (``engine_p2.entity_type``,
  ``predicate_revision``): ``TYPE_CLASSES``, ``IDENTITY_SCOPE_KINDS``, ``VALUE_KINDS``,
  ``RELATION_SEMANTICS``, ``MULTIPLICITIES``, ``UNIT_RULES``.
* ``LINK_VALUE_KINDS``: the value kinds of a relation; ``SOURCE_LINK`` targets a source-record
  type and ``OBJECT`` an entity type (a mixed target needs separate predicates).
* ``NATIVE_TYPES`` and ``NATIVE_VALUE_KINDS``: the native types a profile field may declare and the
  predicate value kinds each may bind (ADR-234 §4, a reading).
* ``BINDING_SLOT_PREFIX``: a candidate selector starting ``#binding:`` is an unresolved semantic
  binding slot, never a publisher column; ``ROW_DISCRIMINATOR_SLOT`` is the qualified source-row
  discriminator a candidate key may require.
* ``PLAN_STATE`` and ``DOCUMENTARY_BINDING``: the only state of a profile plan and of its field
  bindings. A plan is a design template, never an admitted, reviewed or active profile.
* ``REFUSED_IDENTITY_BASES``: what never proves occurrence identity.
* ``ADMISSION_GUARDS``: the profile admission guard order (D203 §2, the ``profile_cases``
  oracle) and ``ELIGIBLE``, its only positive outcome (eligibility for the owners' activation,
  never an activation or a source admission); ``ACTIVATION_STEPS``: the eight D203 activation
  steps, ``GUARD_STEPS`` the step each guard answers and ``UNCHECKED_STEPS`` the steps (or step
  parts) no guard here answers (ADR-235 §6).
* ``PROFILE_KIND``: the kind of the profile an admission outcome names; ``RESOURCE_KIND`` and
  ``RESOURCE_SCHEMA``: the cited F1 ``SourceResource`` a key qualification names; ``KEY_TESTS``:
  the four candidate-key tests a qualification cites evidence for (the plans' admission test
  "candidate-key null/collision/multiplicity/reuse tests").
* ``TIME_PLACEHOLDER`` / ``EVIDENCE_PLACEHOLDER`` / ``IDENTITY_PLACEHOLDER``: the template's
  synthetic reference ids (``time-<temporal_role>``, ``evidence-<predicate id>``,
  ``identity-<type id>``); ``LAND_USE_RELATIONS``: the pinned LandUse lookup relation words.

Every table is immutable. Nothing here admits a source or activates a profile.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

SOURCE_RECORD: Final = "source_record"
ENTITY: Final = "entity"
TYPE_CLASSES: Final = (SOURCE_RECORD, ENTITY)
REUSE_B201: Final = "reuse_existing_B201_type_with_exact_registry_version"
SOURCE_OCCURRENCE: Final = "source_occurrence"
REAL_WORLD_CANDIDATE: Final = "real_world_candidate"
IDENTITY_SCOPE_KINDS: Final = (
    "issuer_program", SOURCE_OCCURRENCE, "jurisdiction_epoch", REAL_WORLD_CANDIDATE, "reference"
)  # fmt: skip
# The registration action of each type class (D203 x_types).
REGISTRATION_ACTIONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        SOURCE_RECORD: "add_source_record_type",
        ENTITY: REUSE_B201,
    }
)
# The identity scope of each type class (D203 §3: source records ``source_occurrence``; a physical
# entity reuses its B201 type at its real-world identity scope).
CLASS_SCOPES: Final[Mapping[str, str]] = MappingProxyType(
    {SOURCE_RECORD: SOURCE_OCCURRENCE, ENTITY: REAL_WORLD_CANDIDATE}
)

OBJECT: Final = "object"
SOURCE_LINK: Final = "source_link"
LINK_VALUE_KINDS: Final = (OBJECT, SOURCE_LINK)
LITERAL_VALUE_KINDS: Final = (
    "text", "decimal", "boolean", "concept", "temporal", "geometry", "identifier", "native"
)  # fmt: skip
VALUE_KINDS: Final = (OBJECT, *LITERAL_VALUE_KINDS, SOURCE_LINK)
LITERAL: Final = "literal"
RELATION_SEMANTICS: Final = (LITERAL, "native_relation", "association", "identity", "candidate")
MULTIPLICITIES: Final = ("one", "many", "unknown")
UNIT_RULES: Final = ("none", "explicit_unit", "explicit_currency", "source_quantity_scope")

NATIVE_TYPES: Final = ("string", "date_literal", "integer_literal", "geometry")
NATIVE_VALUE_KINDS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        # A native code never binds a concept directly: only through its codebook lookup.
        "string": frozenset({"identifier", "text", "native"}),
        "date_literal": frozenset({"temporal"}),
        "integer_literal": frozenset({"decimal"}),
        "geometry": frozenset({"geometry"}),
    }
)

BINDING_SLOT_PREFIX: Final = "#binding:"
ROW_DISCRIMINATOR_SLOT: Final = "qualified_source_row_discriminator"
PLAN_STATE: Final = "planned_requires_admission_and_profile_production"
DOCUMENTARY_BINDING: Final = "documentary_candidate_requires_current_schema_check"
OBSERVATION_LOCAL: Final = "observation_local"
QUALIFIED_KEY: Final = "qualified_key"
CONTINUITY_UNKNOWN: Final = "unknown"
REFUSED_IDENTITY_BASES: Final = (
    "content_hash", "latest_timestamp", "source_row_order", "post_hoc_composite"
)  # fmt: skip

ADMISSION_GUARDS: Final = (
    "current_authority",
    "metadata_match",
    "all_required_bindings_verified",
    "key_contract_verified",
    "reviewed",
    "program_evaluated",
)
ELIGIBLE: Final = "eligible_for_owner_activation"
ACTIVATION_STEPS: Final = (
    "current_authority",
    "schema_metadata_epoch_compatibility",
    "required_field_bindings_and_grammar",
    "grain_key_multiplicity_qualification",
    "population_and_temporal_coverage",
    "profile_review",
    "compiled_program_and_dependency_closure",
    "evaluation_replay_impact_and_current_activation_authority",
)
GUARD_STEPS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "current_authority": ACTIVATION_STEPS[0],
        "metadata_match": ACTIVATION_STEPS[1],
        "all_required_bindings_verified": ACTIVATION_STEPS[2],
        "key_contract_verified": ACTIVATION_STEPS[3],
        "reviewed": ACTIVATION_STEPS[5],
        # The compiled program's exact evaluation only: its complete dependency closure is not.
        "program_evaluated": ACTIVATION_STEPS[6],
    }
)
UNCHECKED_STEPS: Final = (
    "population_and_temporal_coverage",
    "complete_dependency_closure",
    "evaluation_replay_impact_and_current_activation_authority",
)
PROFILE_KIND: Final = "SemanticMappingProfile"
# The resource a key qualification is bound to: an exact F1 ``SourceResource`` version, cited as
# the admission desk cites one (``engine.admission.RESOURCE_KIND``/``RESOURCE_SCHEMA``; ADR-236 §2).
RESOURCE_KIND: Final = "F1.SourceResource"
RESOURCE_SCHEMA: Final = "urn:enargeia:schema:F1:1.0.0#/$defs/SourceResource"
KEY_TESTS: Final = ("null", "collision", "multiplicity", "reuse")
UNAVAILABLE: Final = "unavailable:admission_owners_not_connected"

# The SourceRecordHandle transport envelope of a source-record relation (D203 §3).
INHERITED_NATIVE: Final = "inherited_native"
ENTITY_LINK_VALUE: Final = "EntityLinkValue"
ENVELOPE_TARGET_TYPE: Final = "SourceRecordHandle"

TIME_PLACEHOLDER: Final = "time-"
EVIDENCE_PLACEHOLDER: Final = "evidence-"
IDENTITY_PLACEHOLDER: Final = "identity-"
LAND_USE_RELATIONS: Final = ("equivalent_in_scope",)
CANDIDATE_CODEBOOK: Final = "candidate_requires_source_verification"
