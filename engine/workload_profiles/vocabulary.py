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
  never an activation or a source admission).

Every table is immutable. Nothing here admits a source or activates a profile.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

SOURCE_RECORD: Final = "source_record"
ENTITY: Final = "entity"
TYPE_CLASSES: Final = (SOURCE_RECORD, ENTITY)
SOURCE_OCCURRENCE: Final = "source_occurrence"
REAL_WORLD_CANDIDATE: Final = "real_world_candidate"
IDENTITY_SCOPE_KINDS: Final = (
    "issuer_program", SOURCE_OCCURRENCE, "jurisdiction_epoch", REAL_WORLD_CANDIDATE, "reference"
)  # fmt: skip
# The registration action of each type class (D203 x_types).
REGISTRATION_ACTIONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        SOURCE_RECORD: "add_source_record_type",
        ENTITY: "reuse_existing_B201_type_with_exact_registry_version",
    }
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
        "string": frozenset({"identifier", "text", "native", "concept"}),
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
UNAVAILABLE: Final = "unavailable:admission_owners_not_connected"

# The SourceRecordHandle transport envelope of a source-record relation (D203 §3).
INHERITED_NATIVE: Final = "inherited_native"
ENTITY_LINK_VALUE: Final = "EntityLinkValue"
ENVELOPE_TARGET_TYPE: Final = "SourceRecordHandle"
