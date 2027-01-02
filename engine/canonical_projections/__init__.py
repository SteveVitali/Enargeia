"""Typed canonical projections (DATA03A; canonical §10.2, §11.1-§11.3; ADR-316 to ADR-321): what
the indexes hold of the accepted assertions, and the components of one generation.

* ``kinds``: the kinds of index and component, which of them nobody can build, and the components
  that each query capability needs;
* ``stored``: every accepted assertion at one vector with its index rows, within bounds;
* ``coverage``: what an index sees of them, per predicate and operator, and what it cannot;
* ``components``, ``generations``: the exact content of each component, and the one generation that
  the same work gives;
* ``accounts``: what that generation rests on in the registry, and its numbers;
* ``record_store``: how this package stores its records;
* ``operations``: rebuild and validate as a maintenance operation run by one job of the kernel;
* ``inspection``: the state of each index, and the lineage index as a proved reverse index.

What one index row can hold of one body is decided by ``engine.semantic_acceptance`` alone. No
Django, route, worker, grant or shipped construction; checkout-only. It publishes nothing, moves no
head and changes no accepted assertion. A generation is derived from accepted claims and adds no
truth to them.
"""

from engine.semantic_acceptance import PROJECTION_VERSION

from .accounts import epochs_at_build
from .coverage import STATES as COVERAGE_STATES
from .coverage import Coverage, PredicateCoverage
from .generations import (
    LIVE,
    MANIFEST_KIND,
    RELEASE_KIND,
    Built,
    Comparison,
    Generation,
    build,
    compare,
    current_generation,
    lock_tenant,
    read_generation,
    restore,
    served_generations,
    try_lock_tenant,
)
from .inspection import (
    OPERATIONS_MAX,
    STATES,
    GenerationCoverage,
    IndexState,
    Standing,
    coverage_at,
    index_state,
    standing,
)
from .kinds import (
    BUILT,
    CAPABILITIES,
    COMPILER,
    COMPONENTS,
    INDEXES,
    ROW_QUERY,
    UNBUILT,
    Unbuilt,
    require_buildable,
)
from .operations import (
    JOB_KIND,
    PAYLOAD_PREFIX,
    Action,
    IndexOperationHandler,
    Operation,
    Request,
    admit,
    last_attempts,
    operation_id_of,
    read_operation,
    read_operations,
    require_index,
)
from .record_store import RECORD_OCTETS, Builder, is_sealed, record_octets
from .stored import (
    Bounds,
    Row,
    Vector,
    latest_vector,
    read_rows,
    require_every_scope,
    require_vector,
)

__all__ = [
    "BUILT",
    "CAPABILITIES",
    "COMPILER",
    "COMPONENTS",
    "COVERAGE_STATES",
    "INDEXES",
    "JOB_KIND",
    "LIVE",
    "MANIFEST_KIND",
    "OPERATIONS_MAX",
    "PAYLOAD_PREFIX",
    "PROJECTION_VERSION",
    "RECORD_OCTETS",
    "RELEASE_KIND",
    "ROW_QUERY",
    "STATES",
    "UNBUILT",
    "Action",
    "Bounds",
    "Builder",
    "Built",
    "Comparison",
    "Coverage",
    "Generation",
    "GenerationCoverage",
    "IndexOperationHandler",
    "IndexState",
    "Operation",
    "PredicateCoverage",
    "Request",
    "Row",
    "Standing",
    "Unbuilt",
    "Vector",
    "admit",
    "build",
    "compare",
    "coverage_at",
    "current_generation",
    "epochs_at_build",
    "index_state",
    "is_sealed",
    "last_attempts",
    "latest_vector",
    "lock_tenant",
    "operation_id_of",
    "read_generation",
    "read_operation",
    "read_operations",
    "read_rows",
    "record_octets",
    "require_buildable",
    "require_every_scope",
    "require_index",
    "require_vector",
    "restore",
    "served_generations",
    "standing",
    "try_lock_tenant",
]
