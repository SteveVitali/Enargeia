"""Source meaning profiles and evidence-backed domain knowledge packages (C202 §3, §4).

* ``profiles``: ``SourceProfiles`` (immutable C202 ``SemanticMappingProfile`` versions that
  keep unresolved and contradicted claims, evidence cited by exact ref from a current evidence
  view, the declared ``propose`` transition) and ``ProfileReviewTarget`` (the profile kind's
  target in the one review-decision book: complete current evidence for ``reviewed``);
* ``packages``: ``KnowledgePackages`` (immutable C202 ``DomainKnowledgePackage`` versions over
  exact served ontology versions and exact authored artifacts; propose, retire, retrieve);
* ``retrieval``: the bounded retrieval trace (searched, unsearched, truncated, contrary,
  ``no_candidate``; precedence by declared ontology scope, never rank);
* ``documents``: closed decoding and server identity; ``evidence``: ``IntakeEvidence`` over
  ``engine.semantic_intake``; ``entry_use``: ``DeskEntryUse`` (a manifest entry's use through
  ``engine.use_policy``; its ``use_scope_ref`` names the review exactly: ``use_scope_ref``);
  ``records``: the refusal and the seams.

In process (D-SEM01B-1); no activation, canonical write, network, model or source contact
(ADR-178).
"""

from .documents import decode_definition, decode_manifest, decode_package, decode_profile
from .entry_use import USE_SCOPE_KIND, USE_SCOPE_VERSION, DeskEntryUse, use_scope_ref
from .evidence import IntakeEvidence
from .packages import KnowledgePackages, PackageState, PackageVersion
from .profiles import (
    CLAIM_KIND,
    CLAIM_SCHEMA_URI,
    REFERENCE_MEMBERS,
    REVIEW_PERMISSION,
    ProfileReviewTarget,
    ProfileState,
    ProfileVersion,
    SourceProfiles,
    claim_obligation,
)
from .records import (
    EntryUse,
    Event,
    EvidenceSource,
    KnowledgeArtifacts,
    KnowledgeRefusal,
    OntologyVersions,
    ProfileReferences,
    RefusalKind,
)
from .retrieval import Hit, RetrievalTrace
from .vocabulary import (
    BASIS_CLASSES,
    C202_SCHEMA,
    DEFINITION_KIND,
    E201_SCHEMA,
    MANIFEST_KIND,
    MEMBER_KINDS,
    ONTOLOGY_KIND,
    PACKAGE_KIND,
    PACKAGE_SCHEMA_URI,
    PROFILE_KIND,
    PROFILE_SCHEMA_URI,
)

__all__ = [
    "BASIS_CLASSES",
    "C202_SCHEMA",
    "CLAIM_KIND",
    "CLAIM_SCHEMA_URI",
    "DEFINITION_KIND",
    "E201_SCHEMA",
    "MANIFEST_KIND",
    "MEMBER_KINDS",
    "ONTOLOGY_KIND",
    "PACKAGE_KIND",
    "PACKAGE_SCHEMA_URI",
    "PROFILE_KIND",
    "PROFILE_SCHEMA_URI",
    "REFERENCE_MEMBERS",
    "REVIEW_PERMISSION",
    "USE_SCOPE_KIND",
    "USE_SCOPE_VERSION",
    "DeskEntryUse",
    "EntryUse",
    "Event",
    "EvidenceSource",
    "Hit",
    "IntakeEvidence",
    "KnowledgeArtifacts",
    "KnowledgePackages",
    "KnowledgeRefusal",
    "OntologyVersions",
    "PackageState",
    "PackageVersion",
    "ProfileReferences",
    "ProfileReviewTarget",
    "ProfileState",
    "ProfileVersion",
    "RefusalKind",
    "RetrievalTrace",
    "SourceProfiles",
    "claim_obligation",
    "decode_definition",
    "decode_manifest",
    "decode_package",
    "decode_profile",
    "use_scope_ref",
]
