"""The closed vocabulary of the ontology registry: the eight horizon families, the separate
research-application map, the module lifecycle and the signature value domains.

* ``HORIZONS``: the eight accepted ontology-horizon families H1-H8 (B201 ``/horizons``; charter
  §3.2). They are the only family identifiers a module may declare.
* ``APPLICATIONS``: the historical research dossiers D1-D8 as *applications* of the families
  (charter §3.3), kept apart from them. D1-D7 cite the families whose grounding names them in
  the charter's §3.2 table; D8 (normalized records and change infrastructure) is the cross-domain
  record/change service over every family, never an eighth ontology.
* ``HELD_HORIZONS``: the families whose activation stays held (H7 institutions/capital projects
  and H8 secured-financing filings: "horizon design now", activation deferred and the H7/H8 hold
  retained). Registering, revising or reviewing a module of a held family is design work; its
  activation is refused until the hold is lifted by its owner.
* The module and version lifecycles (``draft → reviewed → active ⇄ suspended``, any state →
  ``retired``; a version superseded by a later activation is ``superseded``).
* ``LITERAL_TYPES``: the D201 ``Literal`` kinds a literal predicate may declare (``entity`` is a
  relation, declared by an object type instead); ``TEMPORAL_MODES``: the D201 ``Extent`` shapes a
  predicate's temporal policy names; ``CARDINALITIES``; ``MAPPING_RELATIONS`` (charter §3:
  ``exact|broader|narrower|related|unmapped``).

Every table is immutable. Nothing here activates a source, profile, schedule or entitlement.
See ADR-122.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

# B201-workloads.json /horizons (a test compares this table with the pinned document).
HORIZONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "H1": "organizations/operating presence",
        "H2": "places/property/spatial context",
        "H3": "development/planning/permits",
        "H4": "operating permissions/credentials",
        "H5": "reviews/inspections",
        "H6": "public decisions/procurement",
        "H7": "institutions/capital projects",
        "H8": "secured-financing filings",
    }
)
HELD_HORIZONS: Final = frozenset({"H7", "H8"})


@dataclass(frozen=True, slots=True)
class Application:
    """One research dossier as an application of the horizon families (never a family)."""

    id: str
    title: str
    horizons: tuple[str, ...]
    cross_domain_service: bool


# Charter §3.3 dossiers; D1-D7 horizons from the §3.2 grounding column (H1: D1/D3/D7,
# H3: D2, H4: D1/D3/D7, H5: D1, H6: D4, H7: D5, H8: D6). D8 serves every family.
APPLICATIONS: Final[Mapping[str, Application]] = MappingProxyType(
    {
        a.id: a
        for a in (
            Application("D1", "Food service", ("H1", "H4", "H5"), False),
            Application("D2", "Commercial construction / tenant change", ("H3",), False),
            Application("D3", "Contractor activity / credentials", ("H1", "H4"), False),
            Application("D4", "Government intent", ("H6",), False),
            Application("D5", "Institutional / nonprofit capital activity", ("H7",), False),
            Application("D6", "UCC / equipment-related filings", ("H8",), False),
            Application("D7", "Nonfood licensing", ("H1", "H4"), False),
            Application(
                "D8",
                "Normalized records / change infrastructure",
                tuple(HORIZONS),
                True,
            ),
        )
    }
)

# Version lifecycle states. A module's lifecycle is its head version's state.
DRAFT: Final = "draft"
REVIEWED: Final = "reviewed"
ACTIVE: Final = "active"
SUSPENDED: Final = "suspended"
SUPERSEDED: Final = "superseded"
RETIRED: Final = "retired"
VERSION_STATES: Final = (DRAFT, REVIEWED, ACTIVE, SUSPENDED, SUPERSEDED, RETIRED)

REVIEW_DECISIONS: Final = ("approve", "reject", "abstain", "request_changes")
# D201 /$defs/Literal kinds; ``entity`` endpoints are relations (object_type_ref) instead.
# ``geometry`` and ``native`` are the D201 storage value kinds of ``predicate_revision``
# (D203 §3: "Predicate literal kinds are already supported"; ADR-234 §3): a predicate may declare
# them, but no C202 literal has their shape, so their values stay native evidence and are never
# a canonical literal (``conformance``).
LITERAL_TYPES: Final = (
    "text", "decimal", "boolean", "concept", "temporal", "identifier", "geometry", "native"
)  # fmt: skip
# D201 /$defs/Extent shape enum: the temporal mode a predicate's temporal policy names.
TEMPORAL_MODES: Final = ("point", "state_interval", "change_window", "unknown")
CARDINALITIES: Final = ("one", "many")
MAPPING_RELATIONS: Final = ("exact", "broader", "narrower", "related", "unmapped")

# The E201 contract and the reference kinds an ontology version uses (ADR-122 §2).
E201_CONTRACTS: Final = "urn:enargeia:phase2:E201:contracts:1"
VERSION_KIND: Final = "OntologyVersion"
TYPE_KIND: Final = "OntologyType"
IDENTITY_POLICY_KIND: Final = "IdentityPolicy"
TEMPORAL_POLICY_KIND: Final = "TemporalPolicy"
EVIDENCE_REQUIREMENT_KIND: Final = "EvidenceRequirement"
REVIEW_KIND: Final = "OntologyReview"
IMPACT_KIND: Final = "OntologyImpact"
RUBRIC_KIND: Final = "OntologyReviewRubric"
# The grain of a source-record (native occurrence) subject; never an entity grain.
NATIVE_OCCURRENCE_GRAIN: Final = "native_record_occurrence"

# The compatibility declaration a version carries (``compatibility_plan_ref.kind``).
INITIAL_VERSION: Final = "InitialVersion"
COMPATIBLE_ADDITION: Final = "CompatibleAddition"
BREAKING_MIGRATION: Final = "BreakingMigration"
PLAN_KINDS: Final = (INITIAL_VERSION, COMPATIBLE_ADDITION, BREAKING_MIGRATION)
