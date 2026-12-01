"""``ControlState`` over PostgreSQL and the one current-control controller.

Reads run in one read-only REPEATABLE READ transaction of a fresh connection and see only the
scopes the grant covers (``visible``). ``control`` resolves the operator's live pinned request
(``LiveRequests``: the intended snapshot and the controller's G4 claim are never durable), opens
that scope's own ``ControlSession`` and drives ``engine.current_control.Mutation`` through T1 →
pending write → T2 → ready write → T3; an unknown outcome stays denied and is reported. The
session ends with the request, so an unknown outcome is not resumed by a later request (the
same-session resume across requests is D-OPS01-8): a request naming a scope's *open* intent
whose live context is gone runs the abandoned-intent fencing instead (``fence_abandoned``: the
blocked head, the intent ``blocked``, the scope still denied; ADR-113 §5).
A request naming a live *cross-scope* request (``DeploymentRequest``) runs
``engine.current_control.DeploymentMutation`` on the deployment-exclusive session instead: the
global deny first, every scope in sorted order, the deployment reopened only when every scope
matches one coverage manifest (every scope of the manifest must be visible to the grant).
``recovery_check`` reads the frontier of the still-held original under a deployment-exclusive
session; it never installs the recovery fence, so an unfenced deployment answers
``recovery_fence_absent``. A plan may name the registry's scopes and the scopes an earlier RB7 of
this deployment admitted from the registry's original incarnation (its durable admission
evidence) and never finished, so a later RB7 can retire them (ADR-118 §2); nothing else.
``readmit`` is RB7: the live readmission request of a reviewed plan
(``recover_incarnation`` into its new incarnation: it retires exactly the plan's scopes and
admits new scopes under their definitions, every one visible to the grant) on the same
cross-scope path, only from exactly the recovery fence the decision read (ADR-114 to ADR-116).
A retired scope is read as ``retired`` and the barrier list omits it. Every other cross-scope
request on a recovery-fenced incarnation is refused (``recovery_fenced``) before anything is
written.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final, Protocol

import psycopg

from engine.current_control import (
    ABSENT_HEAD,
    DEPLOYMENT_SCOPE,
    READMISSION,
    Claim,
    Controller,
    ControlRefusal,
    ControlSession,
    DeploymentMutation,
    DeploymentRequest,
    HeadKey,
    Mutation,
    NonceBook,
    RecoveryRegistry,
    RequestContext,
    capture_frontier,
    fence_abandoned,
    fenced_sql,
    lost_context_fence,
    retired_sql,
    selective_recovery,
)

from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from .control_state import (
    ControlEvent,
    ControlOutcome,
    Floor,
    PlanBinding,
    RecoveryCheck,
    ScopeControl,
)

CONTROL_REQUEST_KIND: Final = "G5.ControlMutation"
_UNKNOWN: Final = frozenset({"pending_unknown", "ready_unknown", "DB_apply_unknown", "DB_finalize"})
# Controller refusals that leave the outcome itself unknown (a lost answer, session or witness).
_UNKNOWN_REFUSALS: Final = frozenset(
    {"outcome_unknown", "session_lost", "witness_unavailable", "clock_unavailable"}
)
# A controller refusal before the durable denial (no effect yet) -> the closed Problem.
_REFUSALS: Final = {
    "authority_not_current": ("forbidden", 403),
    "budget_exhausted": ("budget_exhausted", 429),
    "open_intent": ("conflict", 409),
    "intent_changed": ("conflict", 409),
    "revision_conflict": ("conflict", 409),
    "mirror_mismatch": ("conflict", 409),
    "deployment_denied": ("conflict", 409),
    "scope_absent": ("absent", 404),
    "mirror_absent": ("absent", 404),
    "deployment_absent": ("absent", 404),
    "context_invalid": ("stale_version", 412),
    "invalid_mutation": ("invalid_semantics", 422),
    "scope_retired": ("conflict", 409),
    "invalid_claim": ("invalid_semantics", 422),
    "budget_root_absent": ("invalid_semantics", 422),
    "budget_root_scope": ("invalid_semantics", 422),
    "budget_root_job": ("invalid_semantics", 422),
    "nonce_reused": ("conflict", 409),
    "stale_fence": ("conflict", 409),
    "lease_expired": ("conflict", 409),
    "cancelled": ("conflict", 409),
    "reservation_absent": ("conflict", 409),
    "deadline": ("conflict", 409),
    # T1 failed inside its own transaction (e.g. its row lock timed out): it rolled back.
    "prepare_not_committed": ("current_authority_unknown", 503),
}
# A cross-scope refusal made before its global deny commits (nothing written) -> the Problem.
_DEPLOYMENT_REFUSALS: Final = {
    **_REFUSALS,
    "coverage_incomplete": ("conflict", 409),
    "recovery_fence_absent": ("conflict", 409),
    "already_prepared": ("conflict", 409),
    "fingerprint_conflict": ("conflict", 409),
    "invalid_session": ("invalid_semantics", 422),
    # The recovery fence is lifted only by RB7, from exactly its decision's fence (ADR-115).
    "recovery_fenced": ("conflict", 409),
    "fence_differs": ("conflict", 409),
    "incarnation_reused": ("conflict", 409),
    # RB7 admits only new scope IDs whose definitions cite installed decisions (ADR-116).
    "scope_reused": ("conflict", 409),
    "citation_invalid": ("invalid_semantics", 422),
    # RB7 never retires the controller's own budget scope; it keeps and rebaselines it with an
    # advanced policy epoch (ADR-117 §1, ADR-118 §1, §5).
    "controller_scope": ("conflict", 409),
    "policy_epoch_not_advanced": ("conflict", 409),
    # The kept scope is control-only and its baseline keeps epoch headroom (ADR-119 §§2, 3):
    # otherwise RB7 refuses before the deny and the deployment stays offline.
    "kept_scope_holds_data": ("conflict", 409),
    "kept_scope_unverifiable": ("current_authority_unknown", 503),
    "policy_epoch_no_headroom": ("conflict", 409),
    # The deny's fresh direct read failed before anything was written.
    "witness_unavailable": ("current_authority_unknown", 503),
}
# A session lock that is not granted within this bound refuses instead of waiting.
LOCK_TIMEOUT: Final = b"SET lock_timeout = '2s'"


class LiveRequests(Protocol):
    """The operator's live pinned control requests (one scope's, or a cross-scope request) and
    the controller's G4 claim for each, held only in memory; ``readmission`` names the live RB7
    request of a deployment's incarnation change."""

    def resolve(self, ref: Ref) -> RequestContext | DeploymentRequest | None: ...

    def claim(self, ref: Ref) -> Claim | None: ...

    def readmission(self, deployment_id: str, old: str, new: str) -> Ref | None: ...


Connection = Any


class DatabaseControlState:
    """The controller's state for the scopes ``visible`` grants (module docstring)."""

    def __init__(
        self,
        connect: Callable[[], Connection],
        controller: Controller,
        deployment_id: str,
        registry: RecoveryRegistry,
        requests: LiveRequests,
        visible: Callable[[GrantScope], frozenset[str]],
    ) -> None:
        self._connect = connect
        self._controller = controller
        self._deployment = deployment_id
        self._registry = registry
        self._requests = requests
        self._visible = visible

    # --- reads -----------------------------------------------------------------------------

    def _read(self, query: str, *params: object) -> list[tuple[Any, ...]]:
        """One read-only snapshot read; a database failure is unknown current state (503)."""
        try:
            conn = self._connect()
        except psycopg.Error:
            raise CommandRefusal("current_authority_unknown", 503, "control_database") from None
        try:
            conn.execute(b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            rows = conn.execute(query.encode(), params).fetchall()
            conn.rollback()
            return [tuple(row) for row in rows]
        except psycopg.Error:
            raise CommandRefusal("current_authority_unknown", 503, "control_database") from None
        finally:
            conn.close()

    def _session_connection(self) -> Connection:
        conn = self._connect()
        conn.execute(LOCK_TIMEOUT)
        conn.commit()
        return conn

    def scopes(self, grant: GrantScope) -> tuple[ScopeControl, ...]:
        visible = sorted(self._visible(grant))
        rows = self._read(
            "SELECT s.scope_id, m.deployment_id, m.incarnation, d.blocked, s.control_available,"
            " s.barrier_installed, m.pending, m.witness_revision, m.prepare_generation,"
            " m.settled_generation, (SELECT phase FROM j1_contract.control_intent c"
            "  WHERE c.scope_id = s.scope_id AND c.phase NOT IN ('completed','blocked')),"
            " s.review_at, f.incarnation, f.knowledge_ceiling, f.publication_ceiling,"
            " f.witness_id, w.body_sha256,"
            " (SELECT d2.created_at FROM j1_contract.control_intent c2"
            "  JOIN j1_contract.document d2 ON d2.document_id = c2.evidence_id"
            "  WHERE c2.scope_id = s.scope_id ORDER BY c2.prepare_generation DESC LIMIT 1),"
            f" {fenced_sql('d.deployment_id', 'd.active_incarnation')},"
            f" {retired_sql('s.scope_id')}"
            " FROM g2_contract.control_scope s"
            " JOIN j1_contract.control_mirror m USING (scope_id)"
            " JOIN j1_contract.recovery_incarnation d ON d.deployment_id = m.deployment_id"
            " LEFT JOIN j1_contract.recovery_floor f"
            "  ON f.scope_id = s.scope_id AND f.incarnation = m.incarnation"
            " LEFT JOIN j1_contract.document w ON w.document_id = f.witness_id"
            ' WHERE m.deployment_id = %s AND s.scope_id = ANY(%s) ORDER BY s.scope_id COLLATE "C"',
            self._deployment,
            visible,
        )
        return tuple(
            ScopeControl(
                scope_id=r[0],
                deployment_id=r[1],
                incarnation=r[2],
                deployment_blocked=r[3],
                control_available=r[4],
                barrier_installed=r[5],
                mirror_pending=r[6],
                witness_revision=int(r[7]),
                prepare_generation=int(r[8]),
                settled_generation=int(r[9]),
                open_phase=r[10],
                review_at=r[11],
                floor=None if r[12] is None else Floor(r[12], int(r[13]), int(r[14]), r[15], r[16]),
                installed_at=r[17],
                recovery_fenced=r[18],
                retired=r[19],
            )
            for r in rows
        )

    def events(self, grant: GrantScope, scope_id: str) -> tuple[ControlEvent, ...] | None:
        if scope_id not in self._visible(grant):
            return None
        rows = self._read(
            "SELECT c.prepare_generation, c.mutation_id, c.phase, d.body->>'operation',"
            " d.body->>'actor_id', d.created_at, c.evidence_id, d.body_sha256"
            " FROM j1_contract.control_intent c"
            " JOIN j1_contract.document d ON d.document_id = c.evidence_id"
            " JOIN j1_contract.control_mirror m ON m.scope_id = c.scope_id"
            " WHERE c.scope_id = %s AND m.deployment_id = %s ORDER BY c.prepare_generation",
            scope_id,
            self._deployment,
        )
        return tuple(
            ControlEvent(int(r[0]), r[1], r[2], r[3], r[4], r[5], r[6], r[7]) for r in rows
        )

    # --- the control mutation --------------------------------------------------------------

    def control(self, grant: GrantScope, request: Ref, budget_root_id: str) -> ControlOutcome:
        context = self._requests.resolve(request)
        if context is None:
            return self._fence(grant, request)
        if isinstance(context, DeploymentRequest):
            if context.deployment.mutation.operation == READMISSION:  # RB7: reviewed plans only
                raise CommandRefusal("invalid_semantics", 422, "readmission_through_recovery")
            return self._cross_scope(grant, request, context, budget_root_id)
        if context.mutation.scope_id not in self._visible(grant):
            raise CommandRefusal("absent", 404, "control_request_absent")
        claim = self._requests.claim(request)
        if claim is None:
            raise CommandRefusal("absent", 404, "control_claim_absent")
        body = context.mutation
        if (request.kind, request.id, request.version, request.digest) != (
            CONTROL_REQUEST_KIND,
            body.mutation_id,
            str(body.expected_revision + 1),
            body.fingerprint,
        ):
            raise CommandRefusal("conflict", 409, "control_request_differs")
        # The caller is the request's actor, and the admitted budget root is the one the
        # controller checks at every step: the receipt never names another (ADR-112 §2).
        if body.actor_id != grant.principal_id:
            raise CommandRefusal("forbidden", 403, "control_actor_differs")
        if body.budget_ledger_id != budget_root_id:
            raise CommandRefusal("conflict", 409, "control_budget_root_differs")
        scope_id = body.scope_id
        conn = self._session_connection()
        try:
            try:
                session = ControlSession(conn, self._deployment, scope_id=scope_id).open()
            except psycopg.errors.LockNotAvailable:  # not granted in time: nothing written
                raise CommandRefusal("current_authority_unknown", 503, "control_lock") from None
            try:
                mutation = Mutation(session, self._controller, context, claim)
                try:
                    state = mutation.run()
                except ControlRefusal as refusal:
                    known = _REFUSALS.get(refusal.code)
                    if mutation.state == "new" and known is not None:
                        # A listed refusal is made before T1 commits: nothing was written.
                        raise CommandRefusal(*known, f"control:{refusal.code}") from None
                    # T1 may have committed (or did): the scope stays durably denied. Never a
                    # typed refusal, which would release the command and hide the denial.
                    unknown = refusal.code in _UNKNOWN_REFUSALS or mutation.state == "new"
                    return ControlOutcome(
                        "outcome_unknown" if unknown else "blocked",
                        scope_id,
                        body.mutation_id,
                        mutation.prepare_generation,
                        refusal.code,
                        mutation.state,
                    )
                if state not in ("completed", "conflict") and state not in _UNKNOWN:
                    state = "outcome_unknown"
                return ControlOutcome(
                    state, scope_id, body.mutation_id, mutation.prepare_generation, None, state
                )
            finally:
                session.close()
        except ControlRefusal as refusal:  # the session could not be opened: nothing written
            raise CommandRefusal(
                "current_authority_unknown", 503, f"control:{refusal.code}"
            ) from None
        finally:
            conn.close()

    def _fence(self, grant: GrantScope, request: Ref) -> ControlOutcome:
        """The request names no live context: when it names exactly a visible scope's open
        intent (its ID, version and fingerprint), that intent's context is lost, so fence it
        (``fence_abandoned``); the scope stays denied. Anything else is absent."""
        visible = sorted(self._visible(grant))
        rows = self._read(
            "SELECT c.scope_id, c.prepare_generation FROM j1_contract.control_intent c"
            " JOIN j1_contract.document d ON d.document_id = c.evidence_id"
            "  AND d.tenant_id IS NULL"
            " JOIN j1_contract.control_mirror m ON m.scope_id = c.scope_id"
            " WHERE c.mutation_id = %s AND c.fingerprint = %s AND %s = 'G5.ControlMutation'"
            " AND (d.body->>'expected_revision')::bigint + 1 = %s::bigint"
            " AND c.phase NOT IN ('completed','blocked') AND m.deployment_id = %s"
            " AND c.scope_id = ANY(%s)",
            request.id,
            request.digest,
            request.kind,
            request.version if (request.version or "").isdecimal() else "-1",
            self._deployment,
            visible,
        )
        if len(rows) != 1:
            raise CommandRefusal("absent", 404, "control_request_absent")
        scope_id, generation = rows[0][0], int(rows[0][1])
        conn = self._session_connection()
        try:
            try:
                session = ControlSession(conn, self._deployment, scope_id=scope_id).open()
            except psycopg.errors.LockNotAvailable:  # its own session may still be running
                raise CommandRefusal("current_authority_unknown", 503, "control_lock") from None
            try:
                fenced = fence_abandoned(session, self._controller, scope_id)
            finally:
                session.close()
        except ControlRefusal as refusal:
            raise CommandRefusal(
                "current_authority_unknown", 503, f"control:{refusal.code}"
            ) from None
        finally:
            conn.close()
        if fenced == "none":  # reconciled meanwhile: nothing was written
            raise CommandRefusal("conflict", 409, "control_intent_not_open")
        state = {"blocked": "blocked", "conflict": "conflict"}.get(fenced, "outcome_unknown")
        return ControlOutcome(
            state, scope_id, request.id, generation, "abandoned_intent", "blocked"
        )

    def _cross_scope(
        self,
        grant: GrantScope,
        ref: Ref,
        request: DeploymentRequest,
        budget_root_id: str,
        recovery_fence: str | None = None,
    ) -> ControlOutcome:
        """One cross-scope mutation on the deployment-exclusive session (module docstring)."""
        if not {*request.scope_ids, *request.retired} <= self._visible(grant):
            raise CommandRefusal("absent", 404, "control_request_absent")  # never name a scope
        claim = self._requests.claim(ref)
        if claim is None:
            raise CommandRefusal("absent", 404, "control_claim_absent")
        body = request.deployment.mutation
        if (ref.kind, ref.id, ref.version, ref.digest) != (
            CONTROL_REQUEST_KIND,
            body.mutation_id,
            str(body.expected_revision + 1),
            body.fingerprint,
        ):
            raise CommandRefusal("conflict", 409, "control_request_differs")
        if body.actor_id != grant.principal_id:
            raise CommandRefusal("forbidden", 403, "control_actor_differs")
        if body.budget_ledger_id != budget_root_id:
            raise CommandRefusal("conflict", 409, "control_budget_root_differs")
        conn = self._session_connection()
        try:
            try:
                session = ControlSession(conn, self._deployment, exclusive=True).open()
            except psycopg.errors.LockNotAvailable:  # a mutator still runs: nothing written
                raise CommandRefusal("current_authority_unknown", 503, "control_lock") from None
            try:
                mutation = DeploymentMutation(
                    session, self._controller, request, claim, recovery_fence=recovery_fence
                )
                return self._drive(mutation)
            finally:
                session.close()
        except ControlRefusal as refusal:
            raise CommandRefusal(
                "current_authority_unknown", 503, f"control:{refusal.code}"
            ) from None
        finally:
            conn.close()

    @staticmethod
    def _drive(mutation: DeploymentMutation) -> ControlOutcome:
        """Run ``mutation``; once the global deny may have committed, every refusal is a receipt
        (``blocked`` or ``outcome_unknown``) and the deployment stays denied."""
        body = mutation.request.deployment.mutation

        def outcome(state: str, refusal: str | None) -> ControlOutcome:
            request, done = mutation.request, state == "completed"
            kept = request.kept if request.readmission and done else ()
            admitted = tuple(s for s in request.scope_ids if s not in request.kept)
            return ControlOutcome(state, DEPLOYMENT_SCOPE, body.mutation_id, None, refusal,
                                  mutation.state, mutation.evidence_id,
                                  mutation.retirement_recorded,
                                  admitted if request.readmission and done else (),
                                  kept)  # fmt: skip

        try:
            state = mutation.run()
        except ControlRefusal as refusal:
            known = _DEPLOYMENT_REFUSALS.get(refusal.code)
            if mutation.state == "new" and known is not None:
                raise CommandRefusal(*known, f"control:{refusal.code}") from None
            unknown = refusal.code in _UNKNOWN_REFUSALS or mutation.state == "new"
            return outcome("outcome_unknown" if unknown else "blocked", refusal.code)
        if state not in ("completed", "conflict"):
            state = "outcome_unknown"  # a lost write, or a scope that did not complete
        return outcome(state, None)

    def readmit(
        self, grant: GrantScope, plan: PlanBinding, budget_root_id: str, fence_nonce: str | None
    ) -> ControlOutcome:
        """RB7: the plan's live readmission request through the cross-scope path, only from
        exactly the recovery fence ``fence_nonce`` its decision read."""
        ref = self._requests.readmission(
            plan.deployment_id, plan.old_incarnation, plan.new_incarnation
        )
        request = None if ref is None else self._requests.resolve(ref)
        if ref is None or not isinstance(request, DeploymentRequest):
            raise CommandRefusal("absent", 404, "readmission_request_absent")
        body = request.deployment.mutation
        if (
            plan.deployment_id != self._deployment
            or body.operation != READMISSION
            or (body.old_incarnation, body.next_incarnation)
            != (plan.old_incarnation, plan.new_incarnation)
            or set(plan.scope_ids) != set(request.retired)  # RB7 retires exactly the plan's
        ):
            raise CommandRefusal("conflict", 409, "readmission_request_differs")
        return self._cross_scope(grant, ref, request, budget_root_id, fence_nonce)

    # --- the recovery decision -------------------------------------------------------------

    def _registered(self, plan: PlanBinding) -> frozenset[str]:
        """The scopes a plan may name: the registry's, and those an earlier RB7 of this
        deployment admitted from the registry's original incarnation (a T1 admission's durable
        ``G5.ControlMutation`` evidence: ``recover_incarnation`` over no head from that
        incarnation, mirrored for this deployment) whose run never finished, so they are still
        that incarnation's inventory or were retired on it. Read only when the plan names more
        than the registry."""
        registry = self._registry
        if set(plan.scope_ids) <= registry.scope_ids:
            return registry.scope_ids
        rows = self._read(
            "SELECT DISTINCT c.scope_id FROM j1_contract.control_intent c"
            " JOIN j1_contract.document d ON d.document_id = c.evidence_id"
            "  AND d.record_type = 'G5.ControlMutation' AND d.tenant_id IS NULL"
            " JOIN j1_contract.control_mirror m ON m.scope_id = c.scope_id"
            " WHERE m.deployment_id = %s AND m.incarnation = %s"
            " AND d.body->>'scope_id' = c.scope_id AND d.body->>'operation' = %s"
            " AND d.body->>'expected_etag' = %s AND d.body->>'old_incarnation' = %s",
            self._deployment,
            registry.original_incarnation,
            READMISSION,
            ABSENT_HEAD,
            registry.original_incarnation,
        )
        return registry.scope_ids | frozenset(r[0] for r in rows)

    def recovery_check(self, grant: GrantScope, plan: PlanBinding) -> RecoveryCheck:
        registry = self._registry
        reasons = [
            reason
            for ok, reason in (
                (plan.deployment_id == self._deployment, "deployment_mismatch"),
                (plan.old_incarnation == registry.original_incarnation, "incarnation_mismatch"),
                (plan.new_incarnation != plan.old_incarnation, "incarnation_not_new"),
                (set(plan.scope_ids) <= self._registered(plan), "scope_not_registered"),
                (set(plan.scope_ids) <= self._visible(grant), "scope_not_visible"),
            )
            if not ok
        ]
        if reasons:
            return RecoveryCheck(None, tuple(reasons), None)
        controller = self._controller
        # The fence first, before any lock: an unfenced deployment never has its mutators
        # stalled behind a validation's deployment-exclusive session (capture_frontier rechecks
        # the same fence under the lock).
        head = controller.fresh_head(HeadKey.deployment(self._deployment), NonceBook())
        if head is None:
            return RecoveryCheck(None, ("witness_unavailable",), None)
        conn = self._session_connection()
        try:
            if head[0].phase == "blocked":
                fence: str | None = head[0].mutation_nonce
            else:  # a lost-context marker over this very head (ADR-117 §3), never a guess
                with conn.transaction():
                    fence = lost_context_fence(conn, self._deployment, head[1])
            if fence is None:
                return RecoveryCheck(None, ("recovery_fence_absent",), None)
            request_nonce = controller.nonce()
            session = ControlSession(conn, self._deployment, exclusive=True).open()
            try:
                try:
                    frontier = capture_frontier(
                        session,
                        controller,
                        registry,
                        fence_nonce=fence,
                        request_nonce=request_nonce,
                    )
                except ControlRefusal as refusal:
                    # The fence read before the lock; RB7 rechecks that it is still current.
                    return RecoveryCheck("reset_only", (refusal.code,), None, fence)
                decision = selective_recovery(
                    frontier,
                    registry,
                    fence_nonce=fence,
                    request_nonce=request_nonce,
                    now=controller.clock(),
                    session=session,
                )
                return RecoveryCheck(decision.mode, decision.reasons, frontier.frontier_id, fence)
            finally:
                session.close()
        except ControlRefusal as refusal:
            return RecoveryCheck(None, (refusal.code,), None)
        except psycopg.errors.LockNotAvailable:
            return RecoveryCheck(None, ("recovery_session_busy",), None)
        finally:
            conn.close()
