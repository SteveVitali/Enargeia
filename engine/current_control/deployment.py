"""The cross-scope (deployment-exclusive) control mutation and RB7 readmission (G5 §3).

A mutation spanning scopes (a tenant revoke or an unblock over all of a deployment's scopes, or
RB7 readmission into a new incarnation) runs on the deployment-exclusive ``ControlSession``, so
no single-scope mutator or release of the deployment runs meanwhile. A ``DeploymentRequest`` is
the live context of the whole mutation: the deployment head's ``RequestContext`` (its intended
ready head, whose snapshot is the deployment's *coverage manifest*: the sorted complete scope
inventory, ``coverage_manifest``) and one ``RequestContext`` per scope, each naming that same
manifest digest. ``DeploymentMutation`` drives it, one ``step`` at a time:

1. **Global deny** (one transaction, the deployment row locked): authenticate the deployment and
   every scope context, the actor and the controller's G4 claim; require the recorded deployment
   head to be the expected one, the deployment's mirrored inventory to be exactly the manifest
   and no scope intent open (RB7 readmission also needs the deployment already denied: the
   recovery fence); then commit the immutable ``G5.ControlMutation`` evidence of the deployment
   mutation and ``recovery_incarnation.blocked = true``. Nothing external is written before this
   commit, and from it on no scope of the deployment is released.
2. **Deployment pending write**: compare-and-set the expected deployment head to ``pending``
   (the intended envelope's own fingerprinted nonce), then record its revision and ETag; the
   deployment stays denied. A lost answer stays denied (resolved only by a fresh direct read).
3. **Scopes, in sorted order**: each through the whole per-scope protocol (``Mutation`` with
   ``hold=self``: T1 → pending → T2 → ready → T3), every per-scope step rechecking that this
   global deny is still the current one. A scope that does not complete stops the run; scopes
   that completed stay unreleased because the deployment is still denied.
4. **Coverage check and deployment ready write**: every scope settled to the manifest (mirror,
   completed intent, unchanged policy epoch); then compare-and-set only the matching pending
   deployment head to ``ready``.
5. **Deployment finalize** (one transaction, scope rows then the deployment row locked): the
   inventory is still exactly the manifest, every scope still matches it, and fresh direct
   reads show the ready deployment head and every scope's ready head; an RB7 readmission
   switches the active incarnation and every mirror's together (the deferred foreign key);
   ``blocked`` becomes the *intended* value (a restriction keeps the deployment denied). Only
   now can any scope of the deployment be released, and never a partial ready subset.

A refusal or unknown outcome at any step writes nothing further and leaves the deployment
denied. The deployment mutation's phase is not durable (only its evidence and the denial are):
a lost session or context leaves the deployment denied, and only a new cross-scope mutation
(after fencing abandoned scope intents) readmits it (``request_context.loss_or_expiry``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal

from engine.codec import encode
from engine.execution import Claim, ExecutionRefusal, require_root_claim, scoped_ref

from .protocol import Controller, Mutation, record_evidence
from .refusals import ControlRefusal
from .request import RequestContext, snapshot_digest
from .session import Connection, ControlSession
from .witness import DEPLOYMENT_SCOPE, HeadKey, NonceBook

READMISSION: Final = "recover_incarnation"


def coverage_manifest(deployment_id: str, incarnation: str, scope_ids: tuple[str, ...]) -> bytes:
    """The canonical coverage manifest of a deployment: its complete sorted scope inventory on
    one incarnation (the engine codec's canonical bytes; their digest is every head's coverage
    digest)."""
    body = {"deployment_id": deployment_id, "incarnation": incarnation, "scope_ids": [*scope_ids]}
    return encode(body)


def deployment_evidence_id(deployment_id: str, mutation_id: str) -> str:
    return scoped_ref("deployment-control-mutation", deployment_id, mutation_id)


@dataclass(frozen=True, slots=True, eq=False)
class DeploymentRequest:
    """The live context of one cross-scope mutation (never persisted; module docstring)."""

    deployment: RequestContext
    scopes: tuple[RequestContext, ...]

    @property
    def scope_ids(self) -> tuple[str, ...]:
        return tuple(c.mutation.scope_id for c in self.scopes)

    @property
    def manifest_digest(self) -> str:
        m, e = self.deployment.mutation, self.deployment.intended
        return snapshot_digest(
            coverage_manifest(e.deployment_id, m.next_incarnation, self.scope_ids)
        )

    def problems(self, now: datetime) -> list[str]:
        """Why this request cannot authorize a step at ``now`` (empty: it can)."""
        d = self.deployment
        m, e = d.mutation, d.intended
        found = list(d.problems(now))
        if m.scope_id != DEPLOYMENT_SCOPE or e.scope_id != DEPLOYMENT_SCOPE:
            found.append("not_a_deployment_request")
        ids = self.scope_ids
        if not ids or list(ids) != sorted(set(ids)):
            found.append("scopes_not_sorted_unique")
        manifest = coverage_manifest(e.deployment_id, m.next_incarnation, ids)
        if d.snapshot != manifest or e.coverage_manifest_digest != self.manifest_digest:
            found.append("coverage_manifest_mismatch")
        if (m.operation == READMISSION) == (m.next_incarnation == m.old_incarnation):
            found.append("incarnation_change_mismatch")  # only RB7 readmission changes it
        same = (e.deployment_id, self.manifest_digest, m.operation, m.actor_id,
                m.budget_ledger_id, m.old_incarnation, m.next_incarnation)  # fmt: skip
        for c in self.scopes:
            sm, se = c.mutation, c.intended
            if c.problems(now):
                found.append(f"scope_context_invalid:{sm.scope_id}")
            mine = (se.deployment_id, se.coverage_manifest_digest, sm.operation, sm.actor_id,
                    sm.budget_ledger_id, sm.old_incarnation, sm.next_incarnation)  # fmt: skip
            if mine != same:
                found.append(f"scope_request_mismatch:{sm.scope_id}")
        return found


def _one(conn: Connection, query: str, *params: object) -> tuple[Any, ...] | None:
    return conn.execute(query.encode(), params or None).fetchone()


def _rows(conn: Connection, query: str, *params: object) -> list[tuple[Any, ...]]:
    return conn.execute(query.encode(), params or None).fetchall()


State = Literal[
    "new", "denied", "pending_unknown", "deployment_pending", "scopes_settled", "ready_unknown",
    "deployment_ready", "completed", "conflict",
]  # fmt: skip


class DeploymentMutation:
    """One cross-scope mutation on the deployment-exclusive session (module docstring). It is
    also the ``DeploymentHold`` every one of its per-scope steps rechecks."""

    def __init__(
        self,
        session: ControlSession,
        controller: Controller,
        request: DeploymentRequest,
        claim: Claim,
    ) -> None:
        if type(claim) is not Claim:
            raise ControlRefusal("invalid_claim", "the mutation runs under the kernel's own claim")
        if type(request) is not DeploymentRequest:
            raise ControlRefusal("invalid_mutation", "a cross-scope mutation takes its request")
        if (
            not session.exclusive
            or session.deployment_id != request.deployment.intended.deployment_id
        ):
            raise ControlRefusal(
                "invalid_session", "a cross-scope mutation runs on its deployment-exclusive session"
            )
        self._session = session
        self.controller = controller
        self.request = request
        self.claim = claim
        self.state: State = "new"
        self.pending_etag: str | None = None
        self.ready_etag: str | None = None
        self.scope_mutations: dict[str, Mutation] = {}
        self._committing = False
        self._nonces = NonceBook()

    # --- the hold its per-scope steps recheck ------------------------------------------------

    @property
    def session(self) -> ControlSession:
        return self._session

    @property
    def scope_ids(self) -> tuple[str, ...]:
        return self.request.scope_ids

    @property
    def incarnations(self) -> tuple[str, str]:
        m = self.request.deployment.mutation
        return m.old_incarnation, m.next_incarnation

    @property
    def key(self) -> HeadKey:
        return HeadKey.deployment(self.request.deployment.intended.deployment_id)

    @property
    def evidence_id(self) -> str:
        return deployment_evidence_id(
            self.key.deployment_id, self.request.deployment.mutation.mutation_id
        )

    def require_held(self, conn: Connection) -> None:
        """The deployment is still denied by exactly this mutation: blocked, on the old
        incarnation, its recorded head the one this mutation last wrote (or expected), and its
        evidence present."""
        m, e = self.request.deployment.mutation, self.request.deployment.intended
        row = _one(
            conn,
            "SELECT i.active_incarnation, i.blocked, i.revision, i.witness_etag,"
            " d.body->>'fingerprint'"
            " FROM j1_contract.recovery_incarnation i LEFT JOIN j1_contract.document d"
            " ON d.document_id = %s AND d.record_type = 'G5.ControlMutation'"
            " WHERE i.deployment_id = %s",
            self.evidence_id,
            self.key.deployment_id,
        )
        recorded = (m.expected_revision, m.expected_etag)
        if self.pending_etag is not None:
            recorded = (e.revision, self.pending_etag)
        if row is None or tuple(row) != (m.old_incarnation, True, *recorded, m.fingerprint):
            raise ControlRefusal("deployment_not_held", "the global deny is not this mutation's")

    def require_direct_pending(self, nonces: NonceBook) -> None:
        """A fresh direct deployment head is exactly this mutation's pending head."""
        if self.pending_etag is None:
            raise ControlRefusal("deployment_not_held", "the deployment head is not pending yet")
        fresh = self.controller.fresh_head(self.key, nonces)
        if fresh is None:
            raise ControlRefusal("witness_unavailable", "no fresh direct deployment head")
        expected = self.request.deployment.head(
            "pending", self.request.deployment.intended.mutation_nonce
        )
        if fresh != (expected, self.pending_etag):
            raise ControlRefusal(
                "deployment_head_changed", "the deployment head is not this pending head"
            )

    # --- guards -----------------------------------------------------------------------------

    def _guard(self, conn: Connection) -> datetime:
        now = self.controller.clock()
        problems = self.request.problems(now)
        if problems:
            raise ControlRefusal("context_invalid", ", ".join(problems))
        m = self.request.deployment.mutation
        if not self.controller.authority_current(m, now):
            raise ControlRefusal("authority_not_current", "actor or approval is not current")
        try:
            require_root_claim(
                conn, m.budget_ledger_id, self.controller.budget_scope_id, self.claim
            )
        except ExecutionRefusal as refusal:
            raise ControlRefusal(refusal.code, refusal.detail) from refusal
        return now

    def _inventory(self, conn: Connection) -> None:
        found = _rows(
            conn,
            "SELECT scope_id FROM j1_contract.control_mirror WHERE deployment_id=%s ORDER BY 1",
            self.key.deployment_id,
        )
        if tuple(r[0] for r in found) != self.scope_ids:
            raise ControlRefusal("coverage_incomplete", "the manifest is not the scope inventory")

    # --- the steps --------------------------------------------------------------------------

    def deny(self) -> str:
        """The global deny: evidence and ``blocked`` committed before any external write."""
        if self.state != "new":
            raise ControlRefusal(
                "invalid_step", f"the global deny runs once, not from {self.state}"
            )
        m = self.request.deployment.mutation
        self._committing = False
        try:
            with self._session.transaction() as conn:
                row = _one(
                    conn,
                    "SELECT active_incarnation, blocked, revision, witness_etag FROM"
                    " j1_contract.recovery_incarnation WHERE deployment_id=%s FOR UPDATE",
                    self.key.deployment_id,
                )
                if row is None:
                    raise ControlRefusal("deployment_absent", "no such deployment")
                now = self._guard(conn)
                existing = _one(
                    conn,
                    "SELECT body->>'fingerprint' FROM j1_contract.document WHERE document_id=%s",
                    self.evidence_id,
                )
                if existing is not None:
                    code = (
                        "already_prepared"
                        if existing[0] == m.fingerprint
                        else "fingerprint_conflict"
                    )
                    raise ControlRefusal(code, "this mutation identity already has evidence")
                if (row[0], row[2], row[3]) != (
                    m.old_incarnation,
                    m.expected_revision,
                    m.expected_etag,
                ):
                    raise ControlRefusal(
                        "revision_conflict", "the deployment is not the expected head"
                    )
                if m.operation == READMISSION and row[1] is not True:
                    raise ControlRefusal(
                        "recovery_fence_absent", "readmission starts from a denied deployment"
                    )
                self._inventory(conn)
                if _one(
                    conn,
                    "SELECT 1 FROM j1_contract.control_intent WHERE scope_id = ANY(%s)"
                    " AND phase NOT IN ('completed','blocked')",
                    list(self.scope_ids),
                ):
                    raise ControlRefusal("open_intent", "fence or reconcile the open intents first")
                record_evidence(conn, self.controller, self.evidence_id, m, now)
                conn.execute(
                    b"UPDATE j1_contract.recovery_incarnation SET blocked=true"
                    b" WHERE deployment_id=%s",
                    (self.key.deployment_id,),
                )
                self._committing = True
        except ControlRefusal:
            raise
        except Exception as error:
            if not self._committing:
                raise ControlRefusal(
                    "prepare_not_committed", f"the global deny rolled back: {type(error).__name__}"
                ) from error
            try:
                with self._session.transaction() as conn:
                    self.require_held(conn)
            except ControlRefusal:
                raise ControlRefusal(
                    "outcome_unknown", "the global deny may not have committed"
                ) from error
        self.state = "denied"
        return self.state

    def _ours(self, phase: Literal["pending", "ready"]) -> str | None:
        """The direct deployment head's ETag when it is this mutation's ``phase`` head; ``""``
        when no fresh read is available (unknown, never "not ours")."""
        fresh = self.controller.fresh_head(self.key, self._nonces)
        if fresh is None:
            return ""
        d = self.request.deployment
        return fresh[1] if fresh[0] == d.head(phase, d.intended.mutation_nonce) else None

    def _recheck(self, *, settled: bool = False) -> None:
        with self._session.transaction() as conn:
            self._guard(conn)
            self.require_held(conn)
            if settled:
                self._inventory(conn)
                for context in self.request.scopes:
                    self._scope_settled(conn, context)

    def write_pending(self) -> str:
        """The deployment pending write, then its revision and ETag recorded (still denied)."""
        if self.state not in ("denied", "pending_unknown"):
            raise ControlRefusal("invalid_step", f"no deployment pending write from {self.state}")
        self._recheck()
        d = self.request.deployment
        if self.state == "denied":
            head = d.head("pending", d.intended.mutation_nonce)
            result = self.controller.cas(self.key, d.mutation.expected_etag, head)
            ours = result.etag if result.state == "written" else self._ours("pending")
            if ours is None and result.state == "precondition_failed":
                self.state = "conflict"  # another head won: nothing of ours can land
                return self.state
        else:
            ours = self._ours("pending")
        if not ours:  # unreadable, or a lost write that may still land: denied either way
            self.state = "pending_unknown"
            return self.state
        try:
            with self._session.transaction() as conn:
                self._guard(conn)
                self.require_held(conn)  # still the expected recorded head
                conn.execute(
                    b"UPDATE j1_contract.recovery_incarnation SET revision=%s, witness_etag=%s"
                    b" WHERE deployment_id=%s",
                    (d.intended.revision, ours, self.key.deployment_id),
                )
        except ControlRefusal:
            raise
        except Exception:
            if self._recorded() != (d.intended.revision, ours):
                self.state = "pending_unknown"  # the record's commit is unknown: still denied
                return self.state
        self.pending_etag = ours
        self.state = "deployment_pending"
        return self.state

    def _recorded(self) -> tuple[Any, ...] | None:
        """The deployment head the database records (``None``: it could not be read)."""
        try:
            with self._session.transaction() as conn:
                row = _one(
                    conn,
                    "SELECT revision, witness_etag FROM j1_contract.recovery_incarnation"
                    " WHERE deployment_id=%s",
                    self.key.deployment_id,
                )
        except Exception:
            return None
        return None if row is None else tuple(row)

    def run_scopes(self) -> str:
        """Every scope through the whole per-scope protocol, in sorted order; stops at the
        first that does not complete (its state is returned; the deployment stays denied)."""
        if self.state != "deployment_pending":
            raise ControlRefusal("invalid_step", f"the scopes do not run from {self.state}")
        for context in self.request.scopes:
            scope = context.mutation.scope_id
            # Before each scope starts: the direct deployment head is still this pending head
            # (each per-scope step then rechecks the database side of the hold).
            self.require_direct_pending(self._nonces)
            mutation = self.scope_mutations.get(scope)
            if mutation is None:
                mutation = Mutation(self._session, self.controller, context, self.claim, hold=self)
                self.scope_mutations[scope] = mutation
            if mutation.state == "completed":
                continue
            state = mutation.run()
            if state != "completed":
                return state
        self.state = "scopes_settled"
        return self.state

    def _scope_settled(self, conn: Connection, context: RequestContext) -> None:
        """One scope matches the manifest: its own mutation completed, its mirror the intended
        settled head on the (old) mirror incarnation, its epoch unchanged, its control the
        intended value."""
        m, e = context.mutation, context.intended
        mutation = self.scope_mutations.get(m.scope_id)
        row = _one(
            conn,
            "SELECT mi.deployment_id, mi.incarnation, mi.witness_revision, mi.mutation_nonce,"
            " mi.snapshot_digest, mi.coverage_digest, mi.pending, s.policy_epoch,"
            " s.control_available, c.phase FROM j1_contract.control_mirror mi"
            " JOIN g2_contract.control_scope s USING (scope_id)"
            " LEFT JOIN j1_contract.control_intent c ON c.scope_id = mi.scope_id"
            "  AND c.mutation_id = %s AND c.fingerprint = %s"
            " WHERE mi.scope_id = %s",
            m.mutation_id,
            m.fingerprint,
            m.scope_id,
        )
        expected = None
        if mutation is not None and mutation.state == "completed":
            expected = (e.deployment_id, m.old_incarnation, e.revision, e.mutation_nonce,
                        e.snapshot_digest, self.manifest_digest, False, mutation.policy_epoch,
                        context.intended_control_available, "completed")  # fmt: skip
        if row is None or tuple(row) != expected:
            raise ControlRefusal(
                "coverage_mismatch", f"scope {m.scope_id} does not match the manifest"
            )

    @property
    def manifest_digest(self) -> str:
        return self.request.manifest_digest

    def write_ready(self) -> str:
        """The deployment ready write of exactly the matching pending head, after every scope
        was checked against the manifest."""
        if self.state not in ("scopes_settled", "ready_unknown"):
            raise ControlRefusal("invalid_step", f"no deployment ready write from {self.state}")
        self._recheck(settled=True)
        d = self.request.deployment
        if self.state == "scopes_settled":
            assert self.pending_etag is not None
            head = d.head("ready", d.intended.mutation_nonce)
            result = self.controller.cas(self.key, self.pending_etag, head)
            ours = result.etag if result.state == "written" else self._ours("ready")
            if ours is None and result.state == "precondition_failed":
                self.state = "conflict"
                return self.state
        else:
            ours = self._ours("ready")
        if not ours:
            self.state = "ready_unknown"
            return self.state
        self.ready_etag = ours
        self.state = "deployment_ready"
        return self.state

    def finalize(self) -> str:
        """The deployment finalize (module docstring, step 5)."""
        if self.state != "deployment_ready" or self.ready_etag is None:
            raise ControlRefusal(
                "invalid_step", f"the deployment finalize does not run from {self.state}"
            )
        d = self.request.deployment
        m, e = d.mutation, d.intended
        try:
            with self._session.transaction() as conn:
                for scope in self.scope_ids:  # J1 order: ordered scope rows, then deployment
                    conn.execute(
                        b"SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE",
                        (scope,),
                    )
                conn.execute(
                    b"SELECT 1 FROM j1_contract.recovery_incarnation WHERE deployment_id=%s"
                    b" FOR UPDATE",
                    (self.key.deployment_id,),
                )
                self._guard(conn)
                self.require_held(conn)
                self._inventory(conn)
                for context in self.request.scopes:
                    self._scope_settled(conn, context)
                self._require_direct_ready()
                if m.next_incarnation != m.old_incarnation:
                    conn.execute(
                        b"UPDATE j1_contract.recovery_incarnation SET active_incarnation=%s"
                        b" WHERE deployment_id=%s",
                        (m.next_incarnation, self.key.deployment_id),
                    )
                    conn.execute(
                        b"UPDATE j1_contract.control_mirror SET incarnation=%s"
                        b" WHERE deployment_id=%s AND scope_id = ANY(%s)",
                        (m.next_incarnation, self.key.deployment_id, list(self.scope_ids)),
                    )
                conn.execute(
                    b"UPDATE j1_contract.recovery_incarnation SET blocked=%s, revision=%s,"
                    b" witness_etag=%s WHERE deployment_id=%s",
                    (
                        not d.intended_control_available,
                        e.revision,
                        self.ready_etag,
                        self.key.deployment_id,
                    ),
                )
        except ControlRefusal:
            raise
        except Exception:
            return self._resolve_finalize()
        self.state = "completed"
        return self.state

    def _resolve_finalize(self) -> str:
        """Which side of a lost finalize acknowledgement the deployment row is on."""
        d = self.request.deployment
        try:
            with self._session.transaction() as conn:
                row = _one(
                    conn,
                    "SELECT active_incarnation, blocked, revision, witness_etag FROM"
                    " j1_contract.recovery_incarnation WHERE deployment_id=%s",
                    self.key.deployment_id,
                )
        except Exception:
            return self.state  # unknown: still denied unless a later read shows the commit
        done = (d.mutation.next_incarnation, not d.intended_control_available,
                d.intended.revision, self.ready_etag)  # fmt: skip
        if row is not None and tuple(row) == done:
            self.state = "completed"
        return self.state

    def _require_direct_ready(self) -> None:
        d = self.request.deployment
        fresh = self.controller.fresh_head(self.key, self._nonces)
        if fresh is None:
            raise ControlRefusal("witness_unavailable", "no fresh direct deployment head")
        if fresh != (d.head("ready", d.intended.mutation_nonce), self.ready_etag):
            raise ControlRefusal("witness_not_ready", "the deployment head is not this ready head")
        for context in self.request.scopes:
            mutation = self.scope_mutations[context.mutation.scope_id]
            key = HeadKey(self.key.deployment_id, context.mutation.scope_id)
            scope = self.controller.fresh_head(key, self._nonces)
            if scope is None:
                raise ControlRefusal("witness_unavailable", "no fresh direct scope head")
            if scope != (
                context.head("ready", context.intended.mutation_nonce),
                mutation.ready_etag,
            ):
                raise ControlRefusal("coverage_mismatch", "a scope head is not its ready head")

    def step(self) -> str:
        """The next justified step from the current known state."""
        if self.state == "new":
            return self.deny()
        if self.state in ("denied", "pending_unknown"):
            return self.write_pending()
        if self.state == "deployment_pending":
            return self.run_scopes()
        if self.state in ("scopes_settled", "ready_unknown"):
            return self.write_ready()
        if self.state == "deployment_ready":
            return self.finalize()
        raise ControlRefusal("invalid_step", f"no step from {self.state}")

    def run(self, max_steps: int = 8) -> str:
        """Drive until ``completed``, ``conflict`` or a state that needs a later ``step`` in this
        same session (an unknown deployment write, or a scope that did not complete: then the
        scope's own state is returned)."""
        for _ in range(max_steps):
            before = self.state
            state = self.step()
            if state in ("completed", "conflict", "pending_unknown", "ready_unknown"):
                return state
            if before == "deployment_pending" and state != "scopes_settled":
                return state
            if before == "deployment_ready" and state != "completed":
                return state  # the finalize's commit is unknown
        return self.state


__all__ = [
    "READMISSION",
    "DeploymentMutation",
    "DeploymentRequest",
    "coverage_manifest",
    "deployment_evidence_id",
]
