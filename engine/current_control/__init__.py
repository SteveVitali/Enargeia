"""The current-control controller: the one owner of G5 control mutation, the release gate, the
independent witness protocol, incarnation fencing and selective recovery or reset.

Modules by responsibility:

* ``witness``: the independent witness's typed heads (``Envelope``, ``FreshRead``,
  ``CasResult``), its two custody interfaces (``WitnessReader``, ``WitnessWriter``) and the one
  fresh-read acceptance check (``verify_fresh_read``: ≤ 2 s, single-use nonces);
* ``request``: ``ControlMutation`` evidence, the live ``RequestContext`` and the G5 request
  fingerprint;
* ``session``: the pinned ``ControlSession`` and its session advisory locks;
* ``protocol``: ``Mutation`` (T1 → pending write → T2 → ready write → T3, same-session resume)
  and the ``Controller`` capabilities;
* ``deployment``: ``DeploymentMutation``, the cross-scope (deployment-exclusive) mutation: the
  global deny first, every scope in sorted order through the per-scope protocol, and the
  deployment head reopened only when every scope matches one coverage manifest; RB7 reset and
  readmission into a new incarnation is its ``recover_incarnation`` form (ADR-114, ADR-116):
  every old scope retired, new scopes admitted (create-if-absent first heads) and the old
  history and replay recorded as lost;
* ``readmission``: retired scopes (``retired_sql``), new scope definitions
  (``ScopeDefinition``), the RB7 manifest and its record (``readmission_record``);
* ``release``: ``ReleaseGate``, the real ``engine.control.CurrentControl`` witness, and
  ``release_chunks`` (the gate before every ≤ 64 KiB chunk);
* ``recovery``: abandoned-intent fencing, the recovery fence, the intent frontier, the
  selective/reset decision and the RB1 cutover decision.

Lock order (J1 §3): deployment session lock (shared, or exclusive for recovery) → scope session
lock → control-scope row → G4 rows (the root budget through ``engine.execution``). The root budget
is the one ``engine.execution`` ledger; this package never keeps its own.

Disabled in the shipped runtime: no witness service, route, worker or grant is connected here, so
every consumer still answers through ``engine.control.CONTROL_UNAVAILABLE``. Fixture results are
not staging, live or human evidence (ADR-110; D-OPS01-1…6).
"""

from __future__ import annotations

from engine.execution import Claim  # the kernel's claim a Mutation runs under (ADR-113 §2)

from .deployment import (
    READMISSION,
    DeploymentMutation,
    DeploymentRequest,
    coverage_manifest,
    deployment_evidence_id,
)
from .protocol import OPEN_PHASES, Controller, Mutation, MutationAuthority, evidence_id
from .readmission import (
    CONTROL_PLANE_COLUMNS,
    HISTORY_LOSS,
    LEDGER_ROWS,
    POLICY_EPOCH_LIMIT,
    POLICY_EPOCH_STEP,
    Readmission,
    ScopeDefinition,
    kept_scope_data,
    readmission_manifest,
    readmission_record,
    require_control_only,
    retired_sql,
    scope_retired,
)
from .recovery import (
    FENCE_ATTEMPTS,
    IntentFrontier,
    RecoveryDecision,
    RecoveryRegistry,
    capture_frontier,
    cutover_permitted,
    database_identity,
    fence_abandoned,
    fence_document_id,
    fence_evidence,
    fence_recorded,
    fence_recorded_at,
    fenced_sql,
    global_deny,
    lost_context_fence,
    recovery_fenced,
    selective_recovery,
)
from .refusals import ControlRefusal
from .release import CHUNK_BYTES, ReleaseGate, release_chunks
from .request import (
    MAX_SNAPSHOT_BYTES,
    OPERATIONS,
    ControlMutation,
    RequestContext,
    request_fingerprint,
    snapshot_digest,
)
from .session import ControlSession, lock_key
from .witness import (
    ABSENT_HEAD,
    DEPLOYMENT_SCOPE,
    FRESHNESS,
    MAX_CLOCK_UNCERTAINTY,
    CasResult,
    Envelope,
    FreshRead,
    HeadKey,
    NonceBook,
    WitnessReader,
    WitnessWriter,
    envelope_from_json,
    verify_fresh_read,
)

__all__ = [
    "ABSENT_HEAD",
    "CHUNK_BYTES",
    "CONTROL_PLANE_COLUMNS",
    "DEPLOYMENT_SCOPE",
    "FENCE_ATTEMPTS",
    "FRESHNESS",
    "HISTORY_LOSS",
    "LEDGER_ROWS",
    "MAX_CLOCK_UNCERTAINTY",
    "MAX_SNAPSHOT_BYTES",
    "OPEN_PHASES",
    "OPERATIONS",
    "POLICY_EPOCH_LIMIT",
    "POLICY_EPOCH_STEP",
    "READMISSION",
    "CasResult",
    "Claim",
    "ControlMutation",
    "ControlRefusal",
    "ControlSession",
    "Controller",
    "DeploymentMutation",
    "DeploymentRequest",
    "Envelope",
    "FreshRead",
    "HeadKey",
    "IntentFrontier",
    "Mutation",
    "MutationAuthority",
    "NonceBook",
    "Readmission",
    "RecoveryDecision",
    "RecoveryRegistry",
    "ReleaseGate",
    "RequestContext",
    "ScopeDefinition",
    "WitnessReader",
    "WitnessWriter",
    "capture_frontier",
    "coverage_manifest",
    "cutover_permitted",
    "database_identity",
    "deployment_evidence_id",
    "envelope_from_json",
    "evidence_id",
    "fence_abandoned",
    "fence_document_id",
    "fence_evidence",
    "fence_recorded",
    "fence_recorded_at",
    "fenced_sql",
    "global_deny",
    "kept_scope_data",
    "lock_key",
    "lost_context_fence",
    "readmission_manifest",
    "readmission_record",
    "recovery_fenced",
    "release_chunks",
    "request_fingerprint",
    "require_control_only",
    "retired_sql",
    "scope_retired",
    "selective_recovery",
    "snapshot_digest",
    "verify_fresh_read",
]
