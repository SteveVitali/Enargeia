"""The single canonical transaction, effect and frontier kernel (D201 TX-A).

The sole writer of canonical commit groups, their members, change sets, the
``canonical_change`` operation effects and outcomes, the accepted content manifests, canonical
heads and the cumulative dependency frontiers (``engine_p2`` tables installed by the storage
schema). Modules by responsibility:

* ``proposal``: the D201 ``CanonicalChangeProposal`` v2 decoder (schema, canonical order,
  stable effect fingerprint, exact participant set, before any lock);
* ``frontier``: cumulative frontiers and knowledge-vector validation (future dependencies and
  torn atomic groups are inconsistent; a missing retained frontier is unavailable);
* ``subtypes``: the one registered subtype-validator dispatch port (a change with no installed
  validator is refused, never executed);
* ``allocations``: the one reading of the stored D201 allocation manifest and its partitions;
* ``artifacts``: exact artifact resolution and the one sealing/insert path of logical artifacts
  (``seal_artifact``, ``store_artifact``: the transaction's own and a subtype owner's, with
  producer provenance; ``accept_artifact``: a phase's acceptance of its own artifact);
* ``phase_guard``: the kernel write guard of a subtype's phases, a detector among cooperating
  owners, not a sandbox (``KERNEL_TABLES``, ``kernel_writes``; ADR-194 §1, ADR-197);
* ``acceptance``: ``accept_change``/``commit_change``, the TX-A transaction (with a subtype
  owner's post-assignment ``then`` phase, ADR-165), and same-effect reconciliation;
* ``inspection``: read-only snapshots of commit groups, their history and dependencies;
* ``use_parts``: the resources and field policies that a use is of, and whether uses cover them.

Library only and Django-free: it takes the caller's connection and transaction, consumes the
execution kernel's effect guard (``require_effect_authority``), the current-control witness, the
one codec and the one schema validator, and grants nothing. With the shipped witness
``engine.control.CONTROL_UNAVAILABLE``, no current-use gate and no installed subtype validator,
every change is refused. See ADR-162.
"""

from .acceptance import (
    ACCEPTED_OUTCOME,
    OPERATION_KIND,
    OUTBOX_KIND,
    RECEIPT_KIND,
    Acceptance,
    CommitOutcomeUnknown,
    CurrentGates,
    SubtypeWrites,
    UseGate,
    Witness,
    accept_change,
    commit_change,
)
from .allocations import (
    ALLOCATION_KIND,
    ALLOCATION_PARTITION_KIND,
    AllocationDocument,
    AllocationEntry,
    AllocationPartitionBody,
    conforms,
    decode_allocation,
    decode_allocation_partition,
    plain_copy,
    read_allocation,
)
from .artifacts import (
    ARTIFACT_KIND_PRODUCERS,
    D201_SCHEMA_VERSION,
    ProducerSeal,
    accept_artifact,
    bind_producer_validator,
    exact_digest,
    producer_seal,
    require_schema_revision,
    resolve,
    seal_artifact,
    store_artifact,
    store_exact_record,
)
from .frontier import (
    Cut,
    VectorCheck,
    check_vector,
    member_frontier,
    merge,
    stored_frontier,
    validate_vector,
)
from .inspection import (
    GroupView,
    group_dependencies,
    group_history,
    list_groups,
    read_group,
    visible_group,
)
from .phase_guard import KERNEL_TABLES, PhaseView, kernel_writes
from .phase_guard import active as active_phase
from .proposal import (
    FINGERPRINT_PROFILE,
    REFERENCE_ROLES,
    ChangeProposal,
    ExpectedHead,
    Participant,
    allocation_key,
    decode_proposal,
)
from .refusals import DISPOSITIONS, CommitRefusal, Disposition
from .subtypes import (
    F1_ACTS,
    MANIFEST_KINDS,
    NO_VALIDATORS,
    OPERATIONS,
    Allocation,
    Dispatched,
    HeadChange,
    HeadState,
    PendingChange,
    StoredArtifact,
    SubtypeValidator,
    SubtypeValidators,
    ValidatedChange,
    ValidatorIdentity,
)
from .use_parts import Part, parts_of, require_parts_covered

__all__ = [
    "ACCEPTED_OUTCOME",
    "ALLOCATION_KIND",
    "ALLOCATION_PARTITION_KIND",
    "ARTIFACT_KIND_PRODUCERS",
    "D201_SCHEMA_VERSION",
    "DISPOSITIONS",
    "F1_ACTS",
    "FINGERPRINT_PROFILE",
    "KERNEL_TABLES",
    "MANIFEST_KINDS",
    "NO_VALIDATORS",
    "OPERATIONS",
    "OPERATION_KIND",
    "OUTBOX_KIND",
    "RECEIPT_KIND",
    "REFERENCE_ROLES",
    "Acceptance",
    "Allocation",
    "AllocationDocument",
    "AllocationEntry",
    "AllocationPartitionBody",
    "ChangeProposal",
    "CommitOutcomeUnknown",
    "CommitRefusal",
    "CurrentGates",
    "Cut",
    "Dispatched",
    "Disposition",
    "ExpectedHead",
    "GroupView",
    "HeadChange",
    "HeadState",
    "Part",
    "Participant",
    "PendingChange",
    "PhaseView",
    "ProducerSeal",
    "StoredArtifact",
    "SubtypeValidator",
    "SubtypeValidators",
    "SubtypeWrites",
    "UseGate",
    "ValidatedChange",
    "ValidatorIdentity",
    "VectorCheck",
    "Witness",
    "accept_artifact",
    "accept_change",
    "active_phase",
    "allocation_key",
    "bind_producer_validator",
    "check_vector",
    "commit_change",
    "conforms",
    "decode_allocation",
    "decode_allocation_partition",
    "decode_proposal",
    "exact_digest",
    "group_dependencies",
    "group_history",
    "kernel_writes",
    "list_groups",
    "member_frontier",
    "merge",
    "parts_of",
    "plain_copy",
    "producer_seal",
    "read_allocation",
    "read_group",
    "require_parts_covered",
    "require_schema_revision",
    "resolve",
    "seal_artifact",
    "store_artifact",
    "store_exact_record",
    "stored_frontier",
    "validate_vector",
    "visible_group",
]
