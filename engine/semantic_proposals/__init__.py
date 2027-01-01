"""Mapping, joinability and ontology-extension proposals and their review (C202
``MappingProposal``, ``JoinabilityProposal``, ``ApprovedJoinContract``; E201
``OntologyExtensionDraft``; 07 §4-§4.2).

* ``mappings``: ``MappingProposals`` (immutable versions whose edges keep direction, partial and
  no-supported mappings distinct; an unsupported narrowing abstains) and ``MappingReviewTarget``;
* ``joins``: ``JoinabilityProposals`` (relation schemas; unknown cardinality or time, missing key
  authority and null-null or first-match rules refused), ``JoinReviewTarget`` and
  ``JoinContracts`` (approved relation-schema admissibility, never pair truth);
* ``pairs``: ``judge_pair``, the per-pair shortcut guard a later executor runs;
* ``extensions``: ``OntologyExtensions`` (drafts with exact expected heads, the ontology owner's
  adjudication, a shared candidate handed to the one ontology registry);
* ``references``: ``ProposalProfileReferences`` (a profile's proposal refs);
* ``checks``, ``documents``, ``book``, ``records``, ``vocabulary``: shared exact-reference checks,
  closed decoding and identity, the append-only store, refusal and seams, the contracts' values.

In process (D-SEM01C-1). No mapping or join is executed, no source contacted, no ontology version
activated (ADR-188).
"""

from .book import VersionBook
from .checks import (
    PROFILE_LISTING_MEMBERS,
    Resolver,
    lineage_decision,
    meaning_lineage,
    profile_meaning,
    scope_problems,
    scopes_disjoint,
    unless_withheld,
)
from .documents import decode, decode_extension, e201_ref, extension_digest, extension_ref
from .extensions import EXTENSION_RUBRIC, ExtensionTarget, OntologyExtensions, adjudication
from .joins import JOIN_RUBRIC, JoinabilityProposals, JoinContracts, JoinReviewTarget
from .mappings import MAPPING_RUBRIC, MappingProposals, MappingReviewTarget, rubric_ref
from .pairs import (
    PAIR_TRUTH,
    TEMPORAL_COMPATIBLE,
    UNKNOWN_TIME,
    KeyValue,
    PairCandidate,
    PairJudgement,
    judge_pair,
)
from .records import (
    EmissionRules,
    Event,
    ProposalReferences,
    ProposalRefusal,
    RecordState,
    RefusalKind,
    Version,
)
from .references import ProposalProfileReferences
from .vocabulary import (
    ADJUDICATIONS,
    CONTRACT_KIND,
    DECIDE_PERMISSION,
    E201_SCHEMA,
    EMISSION_KIND,
    EXTENSION_KIND,
    JOIN_KIND,
    MAPPING_KIND,
    RELATIONS,
    REVIEW_PERMISSION,
    SCHEMA_URI,
)

__all__ = [
    "ADJUDICATIONS",
    "CONTRACT_KIND",
    "DECIDE_PERMISSION",
    "E201_SCHEMA",
    "EMISSION_KIND",
    "EXTENSION_KIND",
    "EXTENSION_RUBRIC",
    "JOIN_KIND",
    "JOIN_RUBRIC",
    "MAPPING_KIND",
    "MAPPING_RUBRIC",
    "PAIR_TRUTH",
    "PROFILE_LISTING_MEMBERS",
    "RELATIONS",
    "REVIEW_PERMISSION",
    "SCHEMA_URI",
    "TEMPORAL_COMPATIBLE",
    "UNKNOWN_TIME",
    "EmissionRules",
    "Event",
    "ExtensionTarget",
    "JoinContracts",
    "JoinReviewTarget",
    "JoinabilityProposals",
    "KeyValue",
    "MappingProposals",
    "MappingReviewTarget",
    "OntologyExtensions",
    "PairCandidate",
    "PairJudgement",
    "ProposalProfileReferences",
    "ProposalReferences",
    "ProposalRefusal",
    "RecordState",
    "RefusalKind",
    "Resolver",
    "Version",
    "VersionBook",
    "adjudication",
    "decode",
    "decode_extension",
    "e201_ref",
    "extension_digest",
    "extension_ref",
    "judge_pair",
    "lineage_decision",
    "meaning_lineage",
    "profile_meaning",
    "rubric_ref",
    "scope_problems",
    "scopes_disjoint",
    "unless_withheld",
]
