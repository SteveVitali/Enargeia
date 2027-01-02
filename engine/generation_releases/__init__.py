"""Releases of generations (DATA03B; canonical §11.1, §11.3, §11.4; 08 §5; ADR-323 to ADR-327 and
ADR-330): the one writer that publishes a generation, and what may be told of what was published.

* ``manifests``: the D201 release manifest, its two digests, and what makes one false;
* ``heads``: the serving head, and when a generation is behind it;
* ``references``: what each scope of a release pins, and who states what nobody has recorded;
* ``validation``: whether the rows hold what the generation recorded, and the one candidate of it;
* ``publication``: TX-P, which writes the release, its scopes, the head, the effect and the outbox;
* ``gates``: current control, the serve uses and the open repairs, asked at every gate;
* ``operations``: both acts as jobs of the kernel, and what settles a COMMIT without an answer;
* ``reading``, ``comparison``: the releases and heads that may be told now, and what two differ in;
* ``consumers``: the domain ``publications`` of the causal graph;
* ``fixed_generation`` (by its own path): the fixed synthetic generation of ``arch_c04_4``.

``engine.canonical_projections`` builds generations and ``engine.release`` guards software
releases; this is neither. No Django, route, worker, grant or shipped construction; checkout-only.
Publishing is a row in the installed database: it delivers nothing to anybody, and no delivery,
export or acknowledgement is claimed of it.
"""

from .comparison import (
    COMPARISON,
    Difference,
    comparison_id_of,
    differences,
    read_comparison,
    read_comparisons,
    record_comparison,
)
from .consumers import DOMAIN, PublishedReleases
from .gates import HeldNow, Holds, ReleaseGates
from .heads import Head, behind, read_head
from .manifests import (
    MANIFEST,
    GenerationFacts,
    candidate_problem,
    effect_fingerprint,
    manifest_digest,
    manifest_problem,
    release_manifest,
    same,
)
from .operations import (
    JOB_KIND,
    OPERATIONS_MAX,
    PAYLOAD_PREFIX,
    Action,
    Operation,
    ReleaseOperationHandler,
    Request,
    admit,
    has_open_operation,
    operation_id_of,
    read_operation,
    read_operations,
)
from .publication import Published, observe, publish
from .reading import (
    MARKS_MAX,
    Mark,
    Release,
    candidate_marks,
    cuts,
    manifest_ref,
    mark_of,
    may_be_told,
    read_releases,
    release_marks,
    release_may_be_told,
    release_ref,
    require_rows,
)
from .record_store import database_now
from .references import PublicationSources, ScopeViews, scope_vector
from .validation import Validation, last_validation, read_validation, validate

__all__ = [
    "COMPARISON",
    "DOMAIN",
    "JOB_KIND",
    "MANIFEST",
    "MARKS_MAX",
    "OPERATIONS_MAX",
    "PAYLOAD_PREFIX",
    "Action",
    "Difference",
    "GenerationFacts",
    "Head",
    "HeldNow",
    "Holds",
    "Mark",
    "Operation",
    "PublicationSources",
    "Published",
    "PublishedReleases",
    "Release",
    "ReleaseGates",
    "ReleaseOperationHandler",
    "Request",
    "ScopeViews",
    "Validation",
    "admit",
    "behind",
    "candidate_marks",
    "candidate_problem",
    "comparison_id_of",
    "cuts",
    "database_now",
    "differences",
    "effect_fingerprint",
    "has_open_operation",
    "last_validation",
    "manifest_digest",
    "manifest_problem",
    "manifest_ref",
    "mark_of",
    "may_be_told",
    "observe",
    "operation_id_of",
    "publish",
    "read_comparison",
    "read_comparisons",
    "read_head",
    "read_operation",
    "read_operations",
    "read_releases",
    "read_validation",
    "record_comparison",
    "release_manifest",
    "release_marks",
    "release_may_be_told",
    "release_ref",
    "require_rows",
    "same",
    "scope_vector",
    "validate",
]
