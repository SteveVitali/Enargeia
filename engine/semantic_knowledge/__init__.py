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
  ``engine.semantic_intake``; ``records``: the refusal and the seams.

In process (D-SEM01B-1); no activation, canonical write, network, model or source contact
(ADR-178).
"""

from .documents import decode_definition, decode_manifest, decode_package, decode_profile
from .evidence import IntakeEvidence
from .packages import KnowledgePackages, PackageState, PackageVersion
from .profiles import (
    REVIEW_PERMISSION,
    ProfileReviewTarget,
    ProfileState,
    ProfileVersion,
    SourceProfiles,
)
from .records import (
    Event,
    EvidenceSource,
    KnowledgeArtifacts,
    KnowledgeRefusal,
    OntologyVersions,
    RefusalKind,
)
from .retrieval import Hit, RetrievalTrace
from .vocabulary import (
    C202_SCHEMA,
    DEFINITION_KIND,
    E201_SCHEMA,
    MANIFEST_KIND,
    ONTOLOGY_KIND,
    PACKAGE_KIND,
    PACKAGE_SCHEMA_URI,
    PROFILE_KIND,
    PROFILE_SCHEMA_URI,
)

__all__ = [
    "C202_SCHEMA",
    "DEFINITION_KIND",
    "E201_SCHEMA",
    "MANIFEST_KIND",
    "ONTOLOGY_KIND",
    "PACKAGE_KIND",
    "PACKAGE_SCHEMA_URI",
    "PROFILE_KIND",
    "PROFILE_SCHEMA_URI",
    "REVIEW_PERMISSION",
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
    "ProfileReviewTarget",
    "ProfileState",
    "ProfileVersion",
    "RefusalKind",
    "RetrievalTrace",
    "SourceProfiles",
    "decode_definition",
    "decode_manifest",
    "decode_package",
    "decode_profile",
]
