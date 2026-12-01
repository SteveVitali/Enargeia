"""Abandoned-intent fencing, the recovery fence, the intent frontier and the cutover decision.

* ``fence_abandoned``: a new lock owner of a scope (its own session, or the deployment-exclusive
  recovery session on its already-held-exclusive path, always of the deployment that mirrors the
  scope: another deployment's locks do not serialize with its mutators) whose intent has no
  live context never
  finishes it. It compare-and-sets the latest direct head to ``blocked`` with a new nonce
  (rereading and retrying a bounded number of times when a 412 shows an earlier winner), and only
  then records the intent ``blocked`` with the mirror still pending and ``control_available``
  false. Old pending/ready writes are fenced by ETag. An unknown answer leaves it open. A fenced
  intent is never counted as settled: its lost context makes the deployment reset-only (G5 §3).
  A scope admitted by RB7 whose first (create-if-absent) write never answered has no readable
  head, and a negative read never proves absence (G5-OPS-03): its mirror is headless, so the
  fence is itself a create-if-absent of the blocked head. If the earlier create had landed, this
  write answers 412 and the landed head is read and fenced; if it lands later, it answers 412
  for good (ADR-117 §2).
* ``global_deny``: the recovery fence. On the deployment-exclusive session it reads the latest
  direct deployment head, then commits in one transaction the durable deployment denial
  (``recovery_incarnation.blocked``) and the immutable evidence of the blocked head it is about
  to write (a ``G5.WitnessEnvelope`` document, ``fence_document_id``: deployment, incarnation and
  fence nonce), and only then fences the deployment head to ``blocked`` with that new nonce. The
  evidence marks the incarnation as under the recovery fence (lost context) for good: the
  original is never reopened (G5 ``recovery_lock_ownership``). Only RB7 readmission into a new
  incarnation lifts it (``engine.current_control.deployment``), and the release gate denies every
  scope of a fenced incarnation whatever ``blocked`` says (ADR-115). When the head cannot be
  read, the same transaction records a **lost-context marker** instead: the coarse blocked head
  (no snapshot) one revision above the recorded deployment head, never written. It fences the
  incarnation exactly like written fence evidence, and RB7 may cite its nonce while the direct
  head is still the recorded head it was taken over (``lost_context_fence``; ADR-117 §3).
* ``capture_frontier``: the ``IntentFrontierEvidence`` read of the *still-live original
  primary* while the fence is held: its identity must equal the independently held
  ``RecoveryRegistry`` binding, the deployment head must be the fence, and it lists every
  registered scope, the cumulative prepare and settled counts and every open intent.
* ``selective_recovery``: ``selective`` only when that frontier is fresh (≤ 2 s), names the exact
  fence and request nonces, covers exactly the registered scopes, has equal counts and no open
  intent, and the original session still holds its exclusive lock; otherwise ``reset_only``
  (RB7: offline, then reset and readmission: every old scope retired, new scopes and a new
  baseline readmitted from current authority, the old history and replay lost; ADR-116).
* ``cutover_permitted``: the RB1 exit, an AND over a G5 ``RestoreReadiness``; unknown is not
  pass, and a completed restore may only return its prior diagnostic, never re-enable service.

The candidate database, its isolated output gate and its own final transaction are not built
here (ADR-110 §8; D-OPS01-3): this module refuses selective continuity it cannot prove.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Final, Literal

from engine.execution import scoped_ref

from .protocol import Controller, record_document
from .readmission import READMISSION_KIND, retired_sql
from .refusals import ControlRefusal
from .session import Connection, ControlSession
from .witness import (
    ABSENT_HEAD,
    DEPLOYMENT_SCOPE,
    FRESHNESS,
    MAX_CLOCK_UNCERTAINTY,
    Envelope,
    HeadKey,
    NonceBook,
    envelope_from_json,
)

FENCE_ATTEMPTS: Final = 3
FENCE_RECORD: Final = "G5.WitnessEnvelope"
_FENCE_KIND: Final = "recovery-fence"


def fenced_sql(deployment: str = "%s", incarnation: str = "%s") -> str:
    """The one spelling of "the deployment's incarnation is under the recovery fence" as an SQL
    predicate over two fixed SQL expressions (placeholders or column references; never caller
    text): some fence evidence names it (a blocked deployment head ``global_deny`` recorded).
    The release gate, the cross-scope protocol and the barrier reads use it. An RB7 readmission
    retires the old scopes and readmits new ones (ADR-116), so its record no longer fences the
    new incarnation (ADR-115 §5's in-place interim is replaced). G5 evidence is tenantless: a
    tenant's look-alike document never counts (ADR-120 §5)."""
    return (
        "EXISTS (SELECT 1 FROM j1_contract.document f"
        " WHERE f.record_type = 'G5.WitnessEnvelope' AND f.tenant_id IS NULL"
        " AND f.body->>'scope_id' = '@deployment'"
        " AND starts_with(f.document_id, 'recovery-fence:') AND f.body->>'phase' = 'blocked'"
        f" AND f.body->>'deployment_id' = {deployment} AND f.body->>'incarnation' = {incarnation})"
    )


def record_readmission(conn: Connection, controller: Controller, head: Envelope) -> None:
    """Record an RB7 readmission: its ready deployment head on the new incarnation, whose
    snapshot is the readmission manifest (``readmission.readmission_record`` reads it)."""
    record_document(
        conn,
        controller,
        scoped_ref(READMISSION_KIND, head.deployment_id, head.incarnation),
        FENCE_RECORD,
        head.to_json(),
        controller.clock(),
    )


def fence_document_id(deployment_id: str, incarnation: str, nonce: str) -> str:
    """The evidence of one recovery fence: the blocked deployment head with ``nonce``."""
    return scoped_ref(_FENCE_KIND, deployment_id, incarnation, nonce)


def recovery_fenced(conn: Connection, deployment_id: str, incarnation: str) -> bool:
    """Whether ``incarnation`` of the deployment is under the recovery fence (module docstring)."""
    row = conn.execute(f"SELECT {fenced_sql()}".encode(), (deployment_id, incarnation)).fetchone()
    return row is not None and row[0] is True


def fence_recorded(conn: Connection, deployment_id: str, incarnation: str, nonce: str) -> bool:
    """Whether exactly this fence (its blocked deployment head with ``nonce`` on
    ``incarnation``) has its evidence."""
    row = conn.execute(
        b"SELECT body->>'phase', body->>'deployment_id', body->>'incarnation',"
        b" body->>'mutation_nonce' FROM j1_contract.document WHERE document_id=%s"
        b" AND record_type='G5.WitnessEnvelope' AND tenant_id IS NULL",
        (fence_document_id(deployment_id, incarnation, nonce),),
    ).fetchone()
    return row is not None and tuple(row) == ("blocked", deployment_id, incarnation, nonce)


def _rows(conn: Connection, query: str, *params: object) -> list[tuple[Any, ...]]:
    return conn.execute(query.encode(), params or None).fetchall()


def fence_evidence(
    conn: Connection, deployment_id: str, incarnation: str, nonce: str
) -> Envelope | None:
    """The recorded fence (written fence evidence or lost-context marker) with ``nonce``."""
    row = conn.execute(
        b"SELECT body FROM j1_contract.document WHERE document_id=%s"
        b" AND record_type='G5.WitnessEnvelope' AND tenant_id IS NULL",
        (fence_document_id(deployment_id, incarnation, nonce),),
    ).fetchone()
    if row is None:
        return None
    fence = envelope_from_json(row[0])
    expected = (DEPLOYMENT_SCOPE, "blocked", deployment_id, incarnation, nonce)
    found = (fence.scope_id, fence.phase, fence.deployment_id, fence.incarnation,
             fence.mutation_nonce)  # fmt: skip
    return fence if found == expected else None


def fence_recorded_at(
    conn: Connection, deployment_id: str, incarnation: str, nonce: str
) -> datetime | None:
    """When exactly this fence's evidence was recorded (its document's ``created_at``), or
    ``None`` when it has none (an RB7's citations are recorded after it, ADR-119 §4)."""
    if fence_evidence(conn, deployment_id, incarnation, nonce) is None:
        return None
    row = conn.execute(
        b"SELECT created_at FROM j1_contract.document WHERE document_id=%s",
        (fence_document_id(deployment_id, incarnation, nonce),),
    ).fetchone()
    return None if row is None else row[0]


def lost_context_fence(conn: Connection, deployment_id: str, direct_etag: str) -> str | None:
    """The nonce of a lost-context marker that binds the deployment's current recorded head, when
    the direct head is still that recorded head (``direct_etag``): one revision above it on the
    active incarnation, never written. ``None`` when there is none."""
    row = conn.execute(
        (
            # The fence evidence ``fenced_sql`` matches, on the active incarnation.
            "SELECT f.body->>'mutation_nonce' FROM j1_contract.recovery_incarnation i"
            " JOIN j1_contract.document f ON f.record_type = 'G5.WitnessEnvelope'"
            " AND f.tenant_id IS NULL"
            " AND f.body->>'scope_id' = '@deployment' AND f.body->>'phase' = 'blocked'"
            f" AND starts_with(f.document_id, '{_FENCE_KIND}:')"
            " AND f.body->>'deployment_id' = i.deployment_id"
            " AND f.body->>'incarnation' = i.active_incarnation"
            " WHERE i.deployment_id = %s AND i.witness_etag = %s"
            " AND (f.body->>'revision')::bigint = i.revision + 1"
            " ORDER BY f.created_at DESC, f.body->>'mutation_nonce' COLLATE \"C\" LIMIT 1"
        ).encode(),
        (deployment_id, direct_etag),
    ).fetchone()
    return None if row is None else str(row[0])


def _first_blocked(
    controller: Controller, key: HeadKey, incarnation: str, fingerprint: str
) -> Envelope:
    """The blocked first head of a headless (admitted, never-written) scope: a coarse stop."""
    now = controller.clock()
    return Envelope(key.deployment_id, key.scope_id, incarnation, 1, controller.nonce(),
                    "blocked", None, None, None, False, now, now, "coarse_only", fingerprint,
                    0, 0)  # fmt: skip


def _fence_head(
    controller: Controller,
    key: HeadKey,
    fingerprint: str | None,
    nonces: NonceBook,
    first: Envelope | None = None,
) -> tuple[Envelope, str] | Literal["unknown", "conflict"]:
    """CAS the latest direct head of ``key`` to a new ``blocked`` head (bounded 412 retries).
    With ``first`` (a headless scope, module docstring) an unreadable head is fenced by the
    create-if-absent of ``first`` (a new nonce each attempt); a 412 means a head exists now."""
    for _ in range(FENCE_ATTEMPTS):
        fresh = controller.fresh_head(key, nonces)
        if fresh is None:
            if first is None:
                return "unknown"
            created = replace(first, mutation_nonce=controller.nonce())
            result = controller.cas(key, ABSENT_HEAD, created)
            if result.state == "written":
                assert result.etag is not None
                return created, result.etag
            if result.state == "unknown":
                return "unknown"
            continue  # 412: a late create of the lost session landed; read it and fence it
        head, etag = fresh
        blocked = replace(
            head,
            phase="blocked",
            mutation_nonce=controller.nonce(),
            revision=head.revision + 1,
            request_fingerprint=fingerprint or head.request_fingerprint,
        )
        result = controller.cas(key, etag, blocked)
        if result.state == "written":
            assert result.etag is not None
            return blocked, result.etag
        if result.state == "unknown":
            return "unknown"
    return "conflict"


def _require_owner(session: ControlSession, scope_id: str) -> None:
    session.require_alive()
    if not (session.exclusive or session.scope_id == scope_id):
        raise ControlRefusal("invalid_session", "only the scope's lock owner fences it")


def fence_abandoned(
    session: ControlSession, controller: Controller, scope_id: str
) -> Literal["none", "blocked", "unknown", "conflict"]:
    """Fence the scope's abandoned open intent (module docstring)."""
    _require_owner(session, scope_id)
    with session.transaction() as conn:
        mirrored = _rows(
            conn,
            "SELECT deployment_id, witness_revision, mutation_nonce, incarnation"
            " FROM j1_contract.control_mirror WHERE scope_id=%s",
            scope_id,
        )
        if [r[:1] for r in mirrored] != [(session.deployment_id,)]:
            # another deployment's lock never fences it
            raise ControlRefusal("foreign_deployment", "the scope is not this deployment's")
        headless = tuple(mirrored[0][1:3]) == (0, ABSENT_HEAD)
        rows = _rows(
            conn,
            "SELECT mutation_id, fingerprint FROM j1_contract.control_intent WHERE scope_id=%s"
            " AND phase NOT IN ('completed','blocked') FOR UPDATE",
            scope_id,
        )
    if not rows:
        return "none"
    mutation_id, fingerprint = rows[0]
    key = HeadKey(session.deployment_id, scope_id)
    first = _first_blocked(controller, key, mirrored[0][3], fingerprint) if headless else None
    fenced = _fence_head(controller, key, fingerprint, NonceBook(), first)
    if not isinstance(fenced, tuple):
        return fenced
    head, _etag = fenced
    with session.transaction() as conn:
        conn.execute(
            b"SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE", (scope_id,)
        )
        conn.execute(
            b"UPDATE j1_contract.control_intent SET phase='blocked' WHERE scope_id=%s"
            b" AND mutation_id=%s",
            (scope_id, mutation_id),
        )
        conn.execute(
            b"UPDATE j1_contract.control_mirror SET witness_revision=%s, mutation_nonce=%s,"
            b" pending=true WHERE scope_id=%s",
            (head.revision, head.mutation_nonce, scope_id),
        )
        conn.execute(
            b"UPDATE g2_contract.control_scope SET control_available=false WHERE scope_id=%s",
            (scope_id,),
        )
    return "blocked"


def _fence_envelope(controller: Controller, head: Envelope, incarnation: str) -> Envelope:
    return replace(
        head,
        phase="blocked",
        incarnation=incarnation,
        mutation_nonce=controller.nonce(),
        revision=head.revision + 1,
    )


def _record_fence(session: ControlSession, controller: Controller, fence: Envelope) -> None:
    with session.transaction() as conn:
        _record_fence_in(conn, controller, fence)


def _record_fence_in(conn: Connection, controller: Controller, fence: Envelope) -> None:
    record_document(
        conn,
        controller,
        fence_document_id(fence.deployment_id, fence.incarnation, fence.mutation_nonce),
        FENCE_RECORD,
        fence.to_json(),
        controller.clock(),
    )


def _lost_context_marker(
    controller: Controller, deployment_id: str, incarnation: str, recorded_revision: int
) -> Envelope:
    """The lost-context marker (module docstring): the coarse blocked deployment head one
    revision above the recorded head, with a new nonce; recorded, never written."""
    now = controller.clock()
    return Envelope(deployment_id, DEPLOYMENT_SCOPE, incarnation, recorded_revision + 1,
                    controller.nonce(), "blocked", None, None, None, False, now, now,
                    "coarse_only", "0" * 64, 0, 0)  # fmt: skip


def global_deny(session: ControlSession, controller: Controller) -> str | None:
    """The recovery fence (module docstring): durable deployment denial and the fence evidence
    in one transaction, then the blocked deployment head. Returns the written fence's nonce, or
    ``None`` when the head could not be read (a lost-context marker is recorded instead) or its
    write is unknown (the denial stays, and the incarnation stays under the recovery fence)."""
    if not session.exclusive:
        raise ControlRefusal("invalid_session", "the recovery fence is deployment-exclusive")
    key = HeadKey.deployment(session.deployment_id)
    nonces = NonceBook()
    fresh = controller.fresh_head(key, nonces)  # a read only: nothing is written before the deny
    with session.transaction() as conn:
        found = _rows(
            conn,
            "SELECT active_incarnation, revision FROM j1_contract.recovery_incarnation"
            " WHERE deployment_id=%s FOR UPDATE",
            session.deployment_id,
        )
        if not found:
            raise ControlRefusal("deployment_absent", "no such deployment")
        incarnation = str(found[0][0])
        conn.execute(
            b"UPDATE j1_contract.recovery_incarnation SET blocked=true WHERE deployment_id=%s",
            (session.deployment_id,),
        )
        fence = None if fresh is None else _fence_envelope(controller, fresh[0], incarnation)
        # Lost context is fenced whether or not the head can be read (G5 loss_or_expiry): the
        # marker needs no head, so only RB7 lifts this denial (ADR-117 §3).
        _record_fence_in(conn, controller, fence or _lost_context_marker(
            controller, session.deployment_id, incarnation, int(found[0][1])))  # fmt: skip
    for attempt in range(FENCE_ATTEMPTS):
        if fresh is None or fence is None:
            return None  # no fresh head: the denial stays, the fence is not written
        if attempt:  # a 412 showed an earlier winner: record the next fence, then try it
            _record_fence(session, controller, fence)
        result = controller.cas(key, fresh[1], fence)
        if result.state == "written":
            assert result.etag is not None
            with session.transaction() as conn:
                conn.execute(
                    b"UPDATE j1_contract.recovery_incarnation SET revision=%s, witness_etag=%s"
                    b" WHERE deployment_id=%s",
                    (fence.revision, result.etag, session.deployment_id),
                )
            return fence.mutation_nonce
        if result.state == "unknown":
            return None
        fresh = controller.fresh_head(key, nonces)
        fence = None if fresh is None else _fence_envelope(controller, fresh[0], incarnation)
    return None


@dataclass(frozen=True, slots=True)
class RecoveryRegistry:
    """The operator-custodied recovery manifest, held outside application and database backups:
    the original database identity, its endpoint, original incarnation and the complete
    registered scope inventory. The candidate can never mint one."""

    provider_database_id: str
    endpoint: str
    original_incarnation: str
    scope_ids: frozenset[str]
    binding_ref: str


@dataclass(frozen=True, slots=True)
class IntentFrontier:
    """G5 ``IntentFrontierEvidence`` (``origin_kind`` live original primary, fresh committed)."""

    frontier_id: str
    origin_database_id: str
    origin_incarnation: str
    request_nonce: str
    response_nonce: str
    global_fence_nonce: str
    observed_at: datetime
    scope_ids: tuple[str, ...]
    prepare_generation: int
    settled_generation: int
    open_intent_ids: tuple[str, ...]
    provider_binding_ref: str
    origin_kind: str = "live_original_primary"
    snapshot_mode: str = "fresh_committed"


def database_identity(conn: Connection) -> str:
    """The connected database's identity as the fixture registry binds it (name and oid).
    Provider control-plane authentication of this identity is I2/I4 work (D-OPS01-3)."""
    row = conn.execute(
        b"SELECT current_database() || ':' || oid::text FROM pg_database"
        b" WHERE datname = current_database()"
    ).fetchone()
    if row is None:
        raise ControlRefusal("identity_unavailable", "the database identity did not answer")
    return str(row[0])


def capture_frontier(
    session: ControlSession,
    controller: Controller,
    registry: RecoveryRegistry,
    *,
    fence_nonce: str,
    request_nonce: str,
) -> IntentFrontier:
    """Read the intent frontier of the original primary under the held recovery fence."""
    if not session.exclusive:
        raise ControlRefusal("invalid_session", "the frontier is read under the exclusive fence")
    observed_at = controller.clock()  # conservative: the age counts from before the read
    fresh = controller.fresh_head(HeadKey.deployment(session.deployment_id), NonceBook())
    if fresh is None or fresh[0].phase != "blocked" or fresh[0].mutation_nonce != fence_nonce:
        raise ControlRefusal("fence_not_current", "the deployment head is not this fence")
    with session.transaction() as conn:
        conn.execute(b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        if database_identity(conn) != registry.provider_database_id:
            raise ControlRefusal("not_original_primary", "this is not the registered original")
        incarnation = _rows(
            conn,
            "SELECT active_incarnation, blocked FROM j1_contract.recovery_incarnation"
            " WHERE deployment_id=%s",
            session.deployment_id,
        )
        if incarnation != [(registry.original_incarnation, True)] or not fence_recorded(
            conn, session.deployment_id, registry.original_incarnation, fence_nonce
        ):
            raise ControlRefusal("fence_not_current", "the original is not fenced and denied")
        # The generations are counted on the incarnation being recovered (ADR-115 §7): every
        # intent prepared on it (its evidence names it as the next incarnation) and those of
        # them that completed. An RB7 readmission starts a new incarnation, so intents fenced on
        # the old one (lost context, never settled) are not this incarnation's prepares; no
        # open intent is ever excluded (``open_ids`` below is unfiltered).
        scopes = _rows(
            conn,
            "SELECT s.scope_id, m.deployment_id, m.prepare_generation,"
            " (SELECT count(*) FROM j1_contract.control_intent c JOIN j1_contract.document d"
            "  ON d.document_id = c.evidence_id WHERE c.scope_id = s.scope_id"
            "  AND d.body->>'next_incarnation' = %s),"
            " (SELECT count(*) FROM j1_contract.control_intent c JOIN j1_contract.document d"
            "  ON d.document_id = c.evidence_id WHERE c.scope_id = s.scope_id"
            "  AND d.body->>'next_incarnation' = %s AND c.phase = 'completed')"
            " FROM g2_contract.control_scope s LEFT JOIN j1_contract.control_mirror m"
            # Retired scopes (RB7) are no longer registered: never listed or counted.
            f" USING (scope_id) WHERE NOT {retired_sql('s.scope_id')}"
            ' ORDER BY s.scope_id COLLATE "C"',
            registry.original_incarnation,
            registry.original_incarnation,
        )
        if any(row[2] is None for row in scopes):
            raise ControlRefusal("incomplete_inventory", "a scope has no control mirror")
        if any(row[1] != session.deployment_id for row in scopes):
            raise ControlRefusal("foreign_deployment", "a scope is mirrored for another deployment")
        open_ids = _rows(
            conn,
            "SELECT scope_id || '/' || mutation_id FROM j1_contract.control_intent"
            " WHERE phase NOT IN ('completed','blocked')"
            " ORDER BY (scope_id || '/' || mutation_id) COLLATE \"C\"",
        )
    return IntentFrontier(
        frontier_id=f"frontier:{session.token}:{controller.nonce()}",
        origin_database_id=registry.provider_database_id,
        origin_incarnation=registry.original_incarnation,
        request_nonce=request_nonce,
        response_nonce=controller.nonce(),
        global_fence_nonce=fence_nonce,
        observed_at=observed_at,
        scope_ids=tuple(row[0] for row in scopes),
        prepare_generation=sum(int(row[3]) for row in scopes),
        settled_generation=sum(int(row[4]) for row in scopes),
        open_intent_ids=tuple(row[0] for row in open_ids),
        provider_binding_ref=registry.binding_ref,
    )


@dataclass(frozen=True, slots=True)
class RecoveryDecision:
    mode: Literal["selective", "reset_only"]
    reasons: tuple[str, ...]


def selective_recovery(
    frontier: object,
    registry: RecoveryRegistry,
    *,
    fence_nonce: str,
    request_nonce: str,
    now: datetime,
    session: ControlSession,
) -> RecoveryDecision:
    """``selective`` only on a complete current frontier from the still-held original."""
    if type(frontier) is not IntentFrontier:
        return RecoveryDecision("reset_only", ("frontier_missing",))
    f = frontier
    checks = (
        (f.origin_kind == "live_original_primary", "not_live_original"),
        (f.snapshot_mode == "fresh_committed", "not_fresh_committed"),
        (f.origin_database_id == registry.provider_database_id, "database_mismatch"),
        (f.origin_incarnation == registry.original_incarnation, "incarnation_mismatch"),
        (f.provider_binding_ref == registry.binding_ref, "binding_mismatch"),
        (f.global_fence_nonce == fence_nonce, "fence_nonce_mismatch"),
        (f.request_nonce == request_nonce, "request_nonce_mismatch"),
        (timedelta(0) <= now - f.observed_at <= FRESHNESS, "frontier_stale"),
        (set(f.scope_ids) == registry.scope_ids and len(set(f.scope_ids)) == len(f.scope_ids),
         "scope_inventory_mismatch"),
        (f.prepare_generation == f.settled_generation, "unsettled_prepare"),
        (not f.open_intent_ids, "open_intents"),
        (session.exclusive and session.alive()
         and session.token is not None
         and f.frontier_id.startswith(f"frontier:{session.token}:"),
         "original_session_lost"),
    )  # fmt: skip
    reasons = tuple(reason for ok, reason in checks if not ok)
    return RecoveryDecision("reset_only" if reasons else "selective", reasons)


_READINESS_TRUE: Final = (
    "actor_active", "actor_authenticated", "approval_active", "witness_trusted",
    "witness_direct", "witness_complete", "deployment_match", "snapshot_digest_match",
    "response_nonce_match", "policy_allowed", "retention_allowed", "not_expired",
    "cleanup_complete", "credentials_current", "leases_fenced", "cursors_invalidated",
    "effects_reconciled", "usage_reconciled", "provider_reconciled", "notices_reconciled",
    "network_isolated_until_canary", "integrity_verified",
)  # fmt: skip


def cutover_permitted(
    readiness: Mapping[str, Any], decision: RecoveryDecision
) -> tuple[bool, tuple[str, ...]]:
    """The RB1 exit over a G5 ``RestoreReadiness`` (module docstring): ``(allowed, reasons)``.

    ``result_state == "completed"`` never allows: an identical completed restore may only return
    its prior diagnostic, and a changed fingerprint is a conflict."""
    reasons: list[str] = []
    if decision.mode != "selective":
        reasons.append("intent_frontier_incomplete")
    for name in _READINESS_TRUE:
        if readiness.get(name) is not True:
            reasons.append(name)

    def number(name: str) -> float | None:
        value = readiness.get(name)
        return float(value) if type(value) is int or type(value) is float else None

    age, uncertainty = number("read_age_seconds"), number("clock_uncertainty_seconds")
    if age is None or not 0 <= age <= FRESHNESS.total_seconds():
        reasons.append("read_age_seconds")
    if uncertainty is None or not 0 <= uncertainty <= MAX_CLOCK_UNCERTAINTY.total_seconds():
        reasons.append("clock_uncertainty_seconds")
    if readiness.get("operation") != "restore.cutover" or readiness.get("permission") != (
        "backup.restore"
    ):
        reasons.append("operation_permission")
    if readiness.get("witness_phase") != "ready":
        reasons.append("witness_phase")
    if type(readiness.get("witness_revision")) is not int or readiness.get(
        "witness_revision"
    ) != readiness.get("mirror_revision"):
        reasons.append("witness_revision")
    if readiness.get("witness_incarnation") != readiness.get("candidate_incarnation") or not (
        readiness.get("witness_incarnation")
    ):
        reasons.append("incarnation")
    if type(readiness.get("actor_generation")) is not int or readiness.get(
        "actor_generation"
    ) != readiness.get("required_actor_generation"):
        reasons.append("actor_generation")
    budget = readiness.get("budget_remaining")
    if type(budget) is not int or budget <= 0:
        reasons.append("budget_remaining")
    state = readiness.get("result_state")
    if state == "completed":
        same = readiness.get("existing_fingerprint") == readiness.get("fingerprint")
        reasons.append("completed_diagnostic_only" if same else "fingerprint_conflict")
    elif state != "new" or readiness.get("existing_fingerprint") is not None:
        reasons.append("result_state")
    return (not reasons, tuple(reasons))


__all__ = [
    "FENCE_ATTEMPTS",
    "IntentFrontier",
    "RecoveryDecision",
    "RecoveryRegistry",
    "capture_frontier",
    "cutover_permitted",
    "database_identity",
    "fence_abandoned",
    "fence_document_id",
    "fence_evidence",
    "fence_recorded",
    "fence_recorded_at",
    "fenced_sql",
    "global_deny",
    "lost_context_fence",
    "record_readmission",
    "recovery_fenced",
    "selective_recovery",
]
