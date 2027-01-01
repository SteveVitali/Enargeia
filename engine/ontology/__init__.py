"""The operational ontology and type registry: horizon families, module versions, signatures,
compatibility, assertion conformance and source-profile intervals.

Modules by responsibility:

* ``vocabulary``: the eight horizon families H1-H8, the separate D1-D8 application map (D8 the
  cross-domain record/change service), the lifecycle and the signature value domains;
* ``signatures``: the closed E201 ``OntologyVersion`` document, its typed type and predicate
  signatures, their meaning checks and the version identity (the codec's artifact digest);
* ``compatibility``: version classification, breaking-change declarations, typed consumer
  incompatibility and version-pinned count frames;
* ``registry``: ``OntologyRegistry``, immutable versions under the guarded lifecycle, and the
  module-family check seam a family owner registers its conformance check into (ADR-235 §4);
* ``conformance``: C202 assertion proposals checked against their registered predicate;
* ``profiles``: source-profile codebook intervals that never remap prior meaning.

Library only (Django-free; depends on the codec alone): the workbench mounts the registry's
operations on the shared command protocol (``engine.workbench.ontology_registry``); consumers
call the checks. Registering or activating a module never activates a source, profile, schedule
or entitlement. See ADR-122.
"""

from .compatibility import (
    BREAKING,
    COMPATIBLE,
    INITIAL,
    Change,
    Compatibility,
    ConsumerFit,
    ConsumerRequirement,
    CountedAssertion,
    Frame,
    Incompatibility,
    check_consumer,
    classify,
    declaration_problem,
    frame_count,
    resolve_frame,
)
from .conformance import (
    CANONICAL,
    NATIVE_EVIDENCE,
    PROPOSAL_MEMBERS,
    REFUSED,
    ProposalCheck,
    ResolvedPredicate,
    StructureCheck,
    check_batch,
    check_proposal,
    endpoint_admits,
)
from .profiles import (
    CodeMeaning,
    Interpretation,
    ProfileBinding,
    ProfileBindings,
    ProfileRefusal,
)
from .registry import (
    REVIEW_RUBRIC,
    Event,
    ModuleFamilyCheck,
    ModuleState,
    OntologyRegistry,
    RegistryRefusal,
    ReviewRecord,
    VersionRecord,
    activation_blockers,
    activation_target,
    impact,
    review_blockers,
)
from .signatures import (
    ONTOLOGY_VERSION_SCHEMA,
    ContractRef,
    DependencyTypes,
    ModuleVersion,
    OntologyError,
    PredicateSignature,
    Problem,
    ShapeError,
    TypeSignature,
    decode_module_version,
    signature_problems,
    type_ref_id,
    version_digest,
    version_record,
    version_ref,
)
from .vocabulary import (
    APPLICATIONS,
    E201_CONTRACTS,
    EVIDENCE_REQUIREMENT_KIND,
    HELD_HORIZONS,
    HORIZONS,
    IDENTITY_POLICY_KIND,
    LITERAL_TYPES,
    TEMPORAL_MODES,
    TEMPORAL_POLICY_KIND,
    TYPE_KIND,
    VERSION_KIND,
    VERSION_STATES,
    Application,
)

__all__ = [
    "APPLICATIONS",
    "BREAKING",
    "CANONICAL",
    "COMPATIBLE",
    "E201_CONTRACTS",
    "EVIDENCE_REQUIREMENT_KIND",
    "HELD_HORIZONS",
    "HORIZONS",
    "IDENTITY_POLICY_KIND",
    "INITIAL",
    "LITERAL_TYPES",
    "NATIVE_EVIDENCE",
    "ONTOLOGY_VERSION_SCHEMA",
    "PROPOSAL_MEMBERS",
    "REFUSED",
    "REVIEW_RUBRIC",
    "TEMPORAL_MODES",
    "TEMPORAL_POLICY_KIND",
    "TYPE_KIND",
    "VERSION_KIND",
    "VERSION_STATES",
    "Application",
    "Change",
    "CodeMeaning",
    "Compatibility",
    "ConsumerFit",
    "ConsumerRequirement",
    "ContractRef",
    "CountedAssertion",
    "DependencyTypes",
    "Event",
    "Frame",
    "Incompatibility",
    "Interpretation",
    "ModuleFamilyCheck",
    "ModuleState",
    "ModuleVersion",
    "OntologyError",
    "OntologyRegistry",
    "PredicateSignature",
    "Problem",
    "ProfileBinding",
    "ProfileBindings",
    "ProfileRefusal",
    "ProposalCheck",
    "RegistryRefusal",
    "ResolvedPredicate",
    "ReviewRecord",
    "ShapeError",
    "StructureCheck",
    "TypeSignature",
    "VersionRecord",
    "activation_blockers",
    "activation_target",
    "check_batch",
    "check_consumer",
    "check_proposal",
    "classify",
    "declaration_problem",
    "decode_module_version",
    "endpoint_admits",
    "frame_count",
    "impact",
    "resolve_frame",
    "review_blockers",
    "signature_problems",
    "type_ref_id",
    "version_digest",
    "version_record",
    "version_ref",
]
