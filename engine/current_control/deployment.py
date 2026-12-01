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
   head to be the expected one, the deployment's mirrored inventory to be exactly the manifest,
   every scope's mirror to be at its context's expected revision (a stale scope refuses here,
   before anything is written), no intended nonce to be reused and no scope intent open; and a
   fresh direct read of the deployment head to be the expected head with another nonce. A
   deployment whose incarnation is under the **recovery fence** (``global_deny``'s evidence: lost
   context) refuses every mutation but RB7 readmission (``recovery_fenced``), and RB7 runs only
   from exactly the fence its reviewed decision read (``recovery_fence``: the direct head is that
   blocked head and its evidence is recorded) into an incarnation never fenced. Then commit the
   immutable ``G5.ControlMutation`` evidence of the deployment mutation and
   ``recovery_incarnation.blocked = true``. Nothing external is written before this commit, and
   from it on no scope of the deployment is released.
2. **Deployment pending write**: compare-and-set the expected deployment head to ``pending``
   (the intended envelope's own fingerprinted nonce), then record its revision and ETag; the
   deployment stays denied. A lost answer stays denied and is resumed in the same session: a
   fresh direct read that shows our head records it, one that shows the old head writes again,
   an unreadable head stays unknown; a lost record commit is resolved the same way.
3. **Scopes, in sorted order**: each through the whole per-scope protocol (``Mutation`` with
   ``hold=self``: T1 → pending → T2 → ready → T3), every per-scope step rechecking that this
   global deny is still the current one. A scope that does not complete stops the run; scopes
   that completed stay unreleased because the deployment is still denied.
4. **Coverage check and deployment ready write**: every scope settled to the manifest (mirror,
   completed intent, unchanged policy epoch); then compare-and-set only the matching pending
   deployment head to ``ready`` (resumed after a lost answer like the pending write).
5. **Deployment finalize** (one transaction, scope rows then the deployment row locked): the
   inventory is still exactly the manifest, every scope still matches it, and fresh direct
   reads show the ready deployment head and every scope's ready head; an RB7 readmission
   switches the active incarnation and every mirror's together (the deferred foreign key);
   ``blocked`` becomes the *intended* value (a restriction keeps the deployment denied). Only
   now can any scope of the deployment be released, and never a partial ready subset.

**RB7 reset and readmission** (``recover_incarnation``, ADR-116) retires the old incarnation
*and every old scope*, and readmits *new* scope IDs with a new baseline: G5 "do not reuse the old
order scope: retire it, readmit a new scope/baseline", and RB7 "do not restore old data for
service ... with explicit history/replay loss". Its request names the retired scopes and one
admission context and ``ScopeDefinition`` per new scope; its coverage manifest
(``readmission_manifest``) lists the new scopes, the retired ones, the definitions and the lost
history and replay. The retired scopes must cover the whole inventory at the global deny (every
non-retired scope mirrored for the deployment, except the controller's own budget scope, which
RB7 never retires: its original root budget runs every later recovery, and G5 forbids a fresh
budget) and may also name scopes an earlier RB7 that never completed already retired on the same
old incarnation; every one is (re)fenced by this RB7. So a later RB7 can always finish what an
aborted one started, whatever it retired or admitted (ADR-117 §1). The controller's own scope,
when the deployment mirrors it, is **kept**: RB7 refuses while it has an open intent and gives it
a fresh baseline in the same run (a ``ScopeDefinition`` citing current decisions, its policy
epoch advanced; ADR-118 §1), so the new incarnation never serves its pre-loss control state.
Every citation is current again at the ready write and the finalize (ADR-118 §3), and recorded
after the recovery fence this RB7 runs under (ADR-119 §4). The kept scope must be
**control-only** (ADR-119 §2): RB7 restores no old data for service, so the deny, the kept scope's
T1 (under its row lock) and the finalize (under the scope row locks) refuse
(``kept_scope_holds_data``) while it holds any servable row or a non-initial high-water mark; the
deployment then stays denied (offline), which G5 allows. After the deployment pending write
(step 2):

* **Retire**, in sorted order: commit the retirement evidence of the blocked head it is about to
  write (the scope is then retired for good: never released, mutated or counted again), then
  compare-and-set the scope's latest direct head to that blocked head (bounded 412 retries; a
  lost answer is resumed in the session by a fresh read), then record it in the mirror.
* **Admit and rebaseline**, in sorted order: each new scope through the per-scope protocol in
  admission mode (``Mutation(..., admit=)``: T1 inserts the scope and its headless mirror, the
  pending write is create-if-absent, then T2 → ready write → T3), and the kept controller scope
  in rebaseline mode (T1 resets its control row from its definition, then the ordinary writes
  over its current head).
* The finalize (step 5) also requires every retired scope still retired and fenced, moves every
  mirror of the deployment (retired ones included) to the new incarnation, records the
  readmission record (``record_readmission``) and each admitted and kept scope's ready head, and
  reopens the deployment only as intended. The release gate then serves only the new scopes and
  the rebaselined controller scope; the old ones and their data never again.

A refusal or unknown outcome at any step writes nothing further and leaves the deployment
denied. The deployment mutation's phase is not durable (only its evidence and the denial are):
a lost session or context leaves the deployment denied. A new cross-scope mutation from the
recorded head may follow (after fencing abandoned scope intents); when the direct head no longer
matches the record (a late write of the lost session landed), every new request is a
``revision_conflict`` and the exit is the recovery fence and RB7
(``request_context.loss_or_expiry``; fail-closed, ADR-115).

One order everywhere: scope IDs are sorted by code point (Python ``sorted``; SQL
``COLLATE "C"``), for the manifest, the inventory and the finalize's row locks.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final, Literal

from engine.codec import encode
from engine.execution import Claim, ExecutionRefusal, require_root_claim, scoped_ref

from .protocol import Controller, Mutation, record_document, record_evidence
from .readmission import (
    ADMITTED_KIND,
    KEPT_KIND,
    POLICY_EPOCH_STEP,
    ScopeDefinition,
    citation_problems,
    readmission_manifest,
    readmitted_scope_id,
    require_control_only,
    retired_sql,
    retirement_document_id,
    scope_retired,
)
from .recovery import (
    FENCE_ATTEMPTS,
    fence_evidence,
    fence_recorded,
    fence_recorded_at,
    record_readmission,
    recovery_fenced,
)
from .refusals import ControlRefusal
from .request import RequestContext, snapshot_digest
from .session import Connection, ControlSession
from .witness import ABSENT_HEAD, DEPLOYMENT_SCOPE, Envelope, HeadKey, NonceBook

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
    # RB7 only: the scopes it retires (the inventory), each scope's definition (admitted and
    # kept, in ``scope_ids`` order) and the existing scopes it keeps and rebaselines (only the
    # controller's own budget scope; checked at the global deny, which knows the controller).
    retired: tuple[str, ...] = ()
    definitions: tuple[ScopeDefinition, ...] = ()
    kept: tuple[str, ...] = ()

    @property
    def scope_ids(self) -> tuple[str, ...]:
        return tuple(c.mutation.scope_id for c in self.scopes)

    @property
    def readmission(self) -> bool:
        return self.deployment.mutation.operation == READMISSION

    @property
    def manifest(self) -> bytes:
        """The coverage manifest the deployment head's snapshot must be."""
        m, e = self.deployment.mutation, self.deployment.intended
        if self.readmission:
            return readmission_manifest(
                e.deployment_id,
                m.next_incarnation,
                self.scope_ids,
                old_incarnation=m.old_incarnation,
                retired=self.retired,
                definitions=self.definitions,
                kept=self.kept,
            )
        return coverage_manifest(e.deployment_id, m.next_incarnation, self.scope_ids)

    @property
    def manifest_digest(self) -> str:
        return snapshot_digest(self.manifest)

    def _readmission_problems(self) -> list[str]:
        found: list[str] = []
        ids, retired = self.scope_ids, self.retired
        if type(retired) is not tuple or not retired or list(retired) != sorted(set(retired)):
            found.append("retired_not_sorted_unique")
        elif set(retired) & set(ids):
            found.append("scope_reused")  # an old scope is retired, never readmitted
        kept = self.kept
        if type(kept) is not tuple or list(kept) != sorted(set(kept)) or not set(kept) <= set(ids):
            found.append("kept_not_sorted_subset")
            kept = ()
        definitions = self.definitions
        if (
            type(definitions) is not tuple
            or tuple(d.scope_id if type(d) is ScopeDefinition else None for d in definitions) != ids
        ):
            return [*found, "definitions_mismatch"]
        for context, definition in zip(self.scopes, definitions, strict=True):
            sm = context.mutation
            if sm.scope_id in kept:  # rebaselined over its current head, never a first head
                if sm.expected_etag == ABSENT_HEAD:
                    found.append(f"not_a_rebaseline:{sm.scope_id}")
            elif (sm.expected_etag, sm.expected_revision) != (ABSENT_HEAD, 0):
                found.append(f"not_an_admission:{sm.scope_id}")
            if definition.control_basis_ref != context.intended.snapshot_ref:
                found.append(f"definition_mismatch:{sm.scope_id}")
        return found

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
        if d.snapshot != self.manifest or e.coverage_manifest_digest != self.manifest_digest:
            found.append("coverage_manifest_mismatch")
        if (m.operation == READMISSION) == (m.next_incarnation == m.old_incarnation):
            found.append("incarnation_change_mismatch")  # only RB7 readmission changes it
        if self.readmission:
            found.extend(self._readmission_problems())
        elif (
            self.retired
            or self.definitions
            or self.kept
            or any(c.mutation.expected_etag == ABSENT_HEAD for c in self.scopes)
        ):
            found.append("retirement_outside_readmission")  # only RB7 retires or admits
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
        *,
        recovery_fence: str | None = None,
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
        self._recovery_fence = recovery_fence  # RB7 only: the fence nonce its decision read
        self._committing = False
        self._nonces = NonceBook()
        # Our pending deployment head landed but the commit recording it is unknown: the
        # recorded head may be either the expected one or this one (resolved by the next step).
        self._pending_candidate: str | None = None
        # RB7: the blocked head each retired scope is being fenced to, and those recorded.
        self._retiring: dict[str, Envelope] = {}
        self.retired_scopes: list[str] = []

    @property
    def recovery_fence(self) -> str | None:
        """RB7 only: the fence nonce its reviewed decision read; fixed at construction (only
        the workbench recovery owner names one, ADR-117 §8; no later assignment, ADR-118 §9)."""
        return self._recovery_fence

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

    def scope_context(self, scope_id: str) -> RequestContext | None:
        """This mutation's own live context of ``scope_id`` (the only one its hold runs)."""
        for context in self.request.scopes:
            if context.mutation.scope_id == scope_id:
                return context
        return None

    def admission(self, scope_id: str) -> ScopeDefinition | None:
        """RB7: this request's own definition of the new or kept scope ``scope_id`` (else
        ``None``)."""
        if not self.request.readmission:
            return None
        for definition in self.request.definitions:
            if definition.scope_id == scope_id:
                return definition
        return None

    def rebaselines(self, scope_id: str) -> bool:
        """RB7: whether ``scope_id`` is a kept scope this mutation rebaselines."""
        return self.request.readmission and scope_id in self.request.kept

    def citation_problems(self, conn: Connection, definition: ScopeDefinition) -> list[str]:
        """RB7: the decisions ``definition`` cites that are not current now or were not recorded
        after this RB7's recovery fence (plus the clock uncertainty); every one when the fence's
        recording time cannot be read (fail closed; ADR-119 §4)."""
        m = self.request.deployment.mutation
        fenced_at = None
        if self.recovery_fence is not None:
            fenced_at = fence_recorded_at(
                conn, self.key.deployment_id, m.old_incarnation, self.recovery_fence
            )
        if fenced_at is None:
            return [*definition.decision_refs]
        after = fenced_at + self.controller.clock_uncertainty
        return citation_problems(conn, definition, self.controller.clock(), recorded_after=after)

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
            " AND d.tenant_id IS NULL WHERE i.deployment_id = %s",
            self.evidence_id,
            self.key.deployment_id,
        )
        recorded = {(m.expected_revision, m.expected_etag)}
        if self.pending_etag is not None:
            recorded = {(e.revision, self.pending_etag)}
        elif self._pending_candidate is not None:
            recorded.add((e.revision, self._pending_candidate))
        if (
            row is None
            or (row[0], row[1], row[4]) != (m.old_incarnation, True, m.fingerprint)
            or (row[2], row[3]) not in recorded
        ):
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

    @property
    def _ledger(self) -> str:
        """The controller's own root budget ledger: the one ``_guard`` proves the controller's
        claim runs under (``require_root_claim``: its root job is the claim's), in the same
        transaction as every control-only check, which exempts only that root job's rows
        (ADR-121 §1)."""
        return self.request.deployment.mutation.budget_ledger_id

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

    @property
    def _before(self) -> tuple[str, ...]:
        """The inventory the global deny requires free of open intents: the scopes RB7 retires
        and keeps, else the manifest."""
        if self.request.readmission:
            return (*self.request.retired, *self.request.kept)
        return self.scope_ids

    def _inventory_ids(self, conn: Connection) -> tuple[str, ...]:
        found = _rows(
            conn,
            # Code-point order (``COLLATE "C"``), the one order of ``scope_ids`` (Python
            # ``sorted``), whatever the database collation. Retired scopes are not inventory.
            "SELECT scope_id FROM j1_contract.control_mirror m WHERE deployment_id=%s"
            f' AND NOT {retired_sql("m.scope_id")} ORDER BY scope_id COLLATE "C"',
            self.key.deployment_id,
        )
        return tuple(r[0] for r in found)

    def _inventory(self, conn: Connection, expected: tuple[str, ...]) -> None:
        if self._inventory_ids(conn) != expected:
            raise ControlRefusal("coverage_incomplete", "the manifest is not the scope inventory")

    def _retirable(self, conn: Connection) -> None:
        """RB7: the retired scopes cover the whole inventory except the controller's own budget
        scope (never retired: kept and rebaselined exactly when the deployment mirrors it), and
        any other is one already retired on the old incarnation."""
        retired = set(self.request.retired)
        own = self.controller.budget_scope_id
        if own in retired:
            raise ControlRefusal(
                "controller_scope", "RB7 never retires the controller's own budget scope"
            )
        inventory = set(self._inventory_ids(conn))
        if set(self.request.kept) != inventory & {own}:
            raise ControlRefusal(
                "coverage_incomplete", "RB7 keeps and rebaselines exactly the controller's scope"
            )
        if not inventory - {own} <= retired:
            raise ControlRefusal("coverage_incomplete", "RB7 must retire the whole inventory")
        old = (self.key.deployment_id, self.request.deployment.mutation.old_incarnation)
        for scope in sorted(retired - inventory):
            mirror = _one(
                conn,
                "SELECT deployment_id, incarnation FROM j1_contract.control_mirror"
                " WHERE scope_id=%s",
                scope,
            )
            if mirror != old or not scope_retired(conn, scope):
                raise ControlRefusal(
                    "coverage_incomplete", f"scope {scope} is not this inventory's"
                )

    def _admissions_new(self, conn: Connection) -> None:
        """RB7: every admitted scope ID is new (never an existing or retired scope), every kept
        scope is at its expected head, control-only, with its policy epoch advanced (by a bounded
        step) by its definition, and every decision a definition cites is current and new."""
        kept = set(self.request.kept)
        for definition in self.request.definitions:
            scope = definition.scope_id
            if scope in kept:
                epoch = _one(
                    conn, "SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s",
                    scope,
                )  # fmt: skip
                if epoch is None or not definition.policy_epoch > epoch[0]:
                    raise ControlRefusal(
                        "policy_epoch_not_advanced", f"scope {scope}'s new baseline epoch"
                    )
                if definition.policy_epoch - epoch[0] > POLICY_EPOCH_STEP:
                    raise ControlRefusal(
                        "policy_epoch_no_headroom", f"scope {scope}'s baseline step is unbounded"
                    )
                # RB7 restores no old data (ADR-119 §2; ADR-120 §1)
                require_control_only(conn, scope, ledger_id=self._ledger)
            elif _one(
                conn, "SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s", scope
            ) is not None or scope_retired(conn, scope):
                raise ControlRefusal("scope_reused", f"scope {scope} is not a new scope ID")
        self._citations_current(conn)
        self._scope_baselines(conn, tuple(c for c in self.request.scopes
                                          if c.mutation.scope_id in kept))  # fmt: skip

    def _citations_current(self, conn: Connection) -> None:
        """RB7: every decision every definition cites is current now and new (the deny, each
        admission T1, the ready write and the finalize: a citation superseded meanwhile stops the
        run)."""
        for definition in self.request.definitions:
            missing = self.citation_problems(conn, definition)
            if missing:
                raise ControlRefusal(
                    "citation_invalid", f"not a current decision: {', '.join(missing)}"
                )

    # --- the steps --------------------------------------------------------------------------

    def _fence_rules(self, conn: Connection, blocked: object, recorded_revision: int) -> bool:
        """The recovery fence (lost context) is lifted only by RB7 readmission, and RB7 runs only
        from exactly the fence its reviewed decision read, into an incarnation never fenced.
        Returns whether RB7's fence is a lost-context marker over the recorded deployment head
        (never written: the direct head must then still be that recorded head)."""
        m = self.request.deployment.mutation
        deployment = self.key.deployment_id
        fenced = recovery_fenced(conn, deployment, m.old_incarnation)
        if m.operation != READMISSION:
            if self.recovery_fence is not None:
                raise ControlRefusal("invalid_mutation", "only readmission names a fence")
            if fenced:
                raise ControlRefusal(
                    "recovery_fenced", "only RB7 readmission lifts the recovery fence"
                )
            return False
        if blocked is not True or not fenced:
            raise ControlRefusal(
                "recovery_fence_absent", "readmission starts from the recovery fence"
            )
        evidence = None
        if self.recovery_fence is not None and fence_recorded(
            conn, deployment, m.old_incarnation, self.recovery_fence
        ):
            evidence = fence_evidence(conn, deployment, m.old_incarnation, self.recovery_fence)
        if evidence is None:
            raise ControlRefusal("fence_differs", "not the fence the readmission decision read")
        if recovery_fenced(conn, deployment, m.next_incarnation):
            raise ControlRefusal("incarnation_reused", "the new incarnation was fenced before")
        return evidence.revision == recorded_revision + 1

    def _direct_expected(self, marker: bool) -> None:
        """A fresh direct deployment head is the expected one (and, for RB7, the fence: its
        written blocked head, or for a lost-context ``marker`` the recorded head it was taken
        over), and the intended nonce is not the current head's."""
        d = self.request.deployment
        fresh = self.controller.fresh_head(self.key, self._nonces)
        if fresh is None:
            raise ControlRefusal("witness_unavailable", "no fresh direct deployment head")
        head, etag = fresh
        if etag != d.mutation.expected_etag:
            raise ControlRefusal("revision_conflict", "the deployment head is not the expected one")
        if head.mutation_nonce == d.intended.mutation_nonce:
            raise ControlRefusal("nonce_reused", "the intended nonce is the current head's")
        written = (head.phase, head.mutation_nonce) == ("blocked", self.recovery_fence)
        if d.mutation.operation == READMISSION and not (written or marker):
            raise ControlRefusal("fence_differs", "the deployment head is not the fence")

    def _scope_baselines(self, conn: Connection, contexts: tuple[RequestContext, ...]) -> None:
        """Each scope's expected head is its mirror's, and no intended nonce is reused."""
        found = {
            r[0]: tuple(r[1:])
            for r in _rows(
                conn,
                "SELECT scope_id, deployment_id, incarnation, witness_revision, mutation_nonce"
                " FROM j1_contract.control_mirror WHERE scope_id = ANY(%s)",
                [c.mutation.scope_id for c in contexts],
            )
        }
        for context in contexts:
            sm = context.mutation
            mirror = found.get(sm.scope_id)
            if mirror is None or mirror[:3] != (
                self.key.deployment_id,
                sm.old_incarnation,
                sm.expected_revision,
            ):
                raise ControlRefusal(
                    "revision_conflict", f"scope {sm.scope_id} is not at its expected head"
                )
            if mirror[3] == context.intended.mutation_nonce:
                raise ControlRefusal("nonce_reused", f"scope {sm.scope_id} reuses its nonce")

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
                existing = _one(  # a tenant's document at this ID is never this evidence
                    conn,
                    "SELECT CASE WHEN tenant_id IS NULL THEN body->>'fingerprint' END"
                    " FROM j1_contract.document WHERE document_id=%s",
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
                marker = self._fence_rules(conn, row[1], int(row[2]))
                if self.request.readmission:
                    self._retirable(conn)
                else:
                    self._inventory(conn, self.scope_ids)
                if _one(
                    conn,
                    "SELECT 1 FROM j1_contract.control_intent WHERE scope_id = ANY(%s)"
                    " AND phase NOT IN ('completed','blocked')",
                    list(self._before),
                ):
                    raise ControlRefusal("open_intent", "fence or reconcile the open intents first")
                if self.request.readmission:
                    self._admissions_new(conn)
                else:
                    self._scope_baselines(conn, self.request.scopes)
                self._direct_expected(marker)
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
                self._inventory(conn, self.scope_ids)
                self._retirement_intact(conn)
                for context in self.request.scopes:
                    self._scope_settled(conn, context)
                self._citations_current(conn)

    def _write(
        self, phase: Literal["pending", "ready"], expected: str
    ) -> str | Literal["conflict"] | None:
        """Compare-and-set this mutation's ``phase`` head over ``expected``: its ETag when it is
        (now) the direct head, ``"conflict"`` when another head won, otherwise ``None``
        (unknown: a lost or delayed write, or no fresh read)."""
        d = self.request.deployment
        result = self.controller.cas(self.key, expected, d.head(phase, d.intended.mutation_nonce))
        if result.state == "written":
            return result.etag
        ours = self._ours(phase)
        if ours is None:
            return "conflict" if result.state == "precondition_failed" else None
        return ours or None

    def _resume(self, phase: Literal["pending", "ready"], expected: str) -> str | None:
        """After an unknown write: the direct head when it is ours; otherwise, when it is
        readable and not ours (our write never landed), the same write again (the per-scope
        protocol's resume). Still unknown when the head cannot be read."""
        ours = self._ours(phase)
        if ours is None:
            return self._write(phase, expected)
        return ours or None

    def write_pending(self) -> str:
        """The deployment pending write, then its revision and ETag recorded (still denied)."""
        if self.state not in ("denied", "pending_unknown"):
            raise ControlRefusal("invalid_step", f"no deployment pending write from {self.state}")
        self._recheck()
        expected = self.request.deployment.mutation.expected_etag
        if self._pending_candidate is not None:
            ours: str | None = self._pending_candidate
        elif self.state == "denied":
            ours = self._write("pending", expected)
        else:
            ours = self._resume("pending", expected)
        if ours == "conflict":
            self.state = "conflict"  # another head won: nothing of ours can land
            return self.state
        if not ours:  # unreadable, or a lost write that may still land: denied either way
            self.state = "pending_unknown"
            return self.state
        return self._record_pending(ours)

    def _record_pending(self, ours: str) -> str:
        """Record the landed pending head; a lost commit acknowledgement keeps it as the
        candidate the next step resolves (never a wedge, never assumed)."""
        d = self.request.deployment
        try:
            with self._session.transaction() as conn:
                self._guard(conn)
                self._pending_candidate = ours  # either recorded head is still this hold
                self.require_held(conn)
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
        self._pending_candidate = None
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
        """RB7's retirements, then every scope through the whole per-scope protocol (RB7: in
        admission mode), each in sorted order; stops at the first that does not finish (its
        state is returned; the deployment stays denied)."""
        if self.state != "deployment_pending":
            raise ControlRefusal("invalid_step", f"the scopes do not run from {self.state}")
        for scope in self.request.retired:
            self.require_direct_pending(self._nonces)  # still this hold's pending head
            if scope in self.retired_scopes:
                continue
            state = self._retire(scope)
            if state != "retired":
                return state
        definitions = self.request.definitions or (None,) * len(self.request.scopes)
        for context, definition in zip(self.request.scopes, definitions, strict=True):
            scope = context.mutation.scope_id
            # Before each scope starts: the direct deployment head is still this pending head
            # (each per-scope step then rechecks the database side of the hold).
            self.require_direct_pending(self._nonces)
            mutation = self.scope_mutations.get(scope)
            if mutation is None:
                mutation = Mutation(self._session, self.controller, context, self.claim,
                                    hold=self, admit=definition)  # fmt: skip
                self.scope_mutations[scope] = mutation
            if mutation.state == "completed":
                continue
            state = mutation.run()
            if state != "completed":
                return state
        self.state = "scopes_settled"
        return self.state

    # --- RB7 retirement ---------------------------------------------------------------------

    def _retire(self, scope: str) -> str:
        """Retire one old scope (module docstring): ``retired``, ``conflict`` (bounded 412s) or
        ``retire_unknown`` (a lost answer or no fresh read: resumed by the next step)."""
        key = HeadKey(self.key.deployment_id, scope)
        try:
            for _ in range(FENCE_ATTEMPTS):
                fresh = self.controller.fresh_head(key, self._nonces)
                if fresh is None:
                    return "retire_unknown"
                head, etag = fresh
                attempt = self._retiring.get(scope)
                if attempt is not None and head == attempt:  # our blocked head landed
                    return self._retired(scope, attempt)
                attempt = replace(
                    head, phase="blocked", mutation_nonce=self.controller.nonce(),
                    revision=head.revision + 1,
                    request_fingerprint=self.request.deployment.mutation.fingerprint,
                )  # fmt: skip
                if not self._commit_retirement(scope, attempt):  # durable before the write
                    return "retire_unknown"
                result = self.controller.cas(key, etag, attempt)
                if result.state == "written":
                    return self._retired(scope, attempt)
                if result.state == "unknown":
                    return "retire_unknown"
        except ControlRefusal:
            raise
        except Exception:
            return "retire_unknown"  # a lost commit acknowledgement: the next step reads again
        return "conflict"

    def _commit_retirement(self, scope: str, blocked: Envelope) -> bool:
        """Commit the retirement evidence of ``blocked``; a lost commit acknowledgement is
        resolved by reading whether that evidence exists (a committed retirement is reported,
        never omitted). ``False``: not committed, or unknown (nothing is written after it)."""
        try:
            self._record_retirement(scope, blocked)
        except ControlRefusal:
            raise
        except Exception:
            try:
                with self._session.transaction() as conn:
                    found = _one(
                        conn,
                        "SELECT 1 FROM j1_contract.document WHERE document_id=%s"
                        " AND record_type = 'G5.WitnessEnvelope' AND tenant_id IS NULL",
                        retirement_document_id(
                            self.key.deployment_id, scope, blocked.mutation_nonce
                        ),
                    )
            except Exception:
                return False  # unknown: the next step reads the head again
            if found is None:
                return False
        self._retiring[scope] = blocked
        return True

    @property
    def retirement_recorded(self) -> tuple[str, ...]:
        """The old scopes whose retirement evidence this mutation committed: retired for good,
        whether or not their blocked head's write was answered."""
        return tuple(s for s in self.request.retired if s in self._retiring)

    def _lock_retiring(self, conn: Connection, scope: str) -> None:
        conn.execute(
            b"SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE", (scope,)
        )
        self._guard(conn)
        self.require_held(conn)
        mirror = _one(
            conn,
            "SELECT deployment_id, incarnation FROM j1_contract.control_mirror WHERE scope_id=%s",
            scope,
        )
        if mirror != (self.key.deployment_id, self.request.deployment.mutation.old_incarnation):
            raise ControlRefusal("coverage_mismatch", f"scope {scope} is not the old inventory's")

    def _record_retirement(self, scope: str, blocked: Envelope) -> None:
        """The retirement evidence of the blocked head about to be written, the mirror pending
        and the scope denied, in one transaction. The blocked head advances past the mirrored
        revision (the head it fences is at least the mirrored one)."""
        with self._session.transaction() as conn:
            self._lock_retiring(conn, scope)
            mirrored = _one(
                conn, "SELECT witness_revision FROM j1_contract.control_mirror WHERE scope_id=%s",
                scope,
            )  # fmt: skip
            if mirrored is None or not blocked.revision > mirrored[0]:
                raise ControlRefusal(
                    "revision_conflict", f"scope {scope}'s blocked head does not advance it"
                )
            if _one(
                conn,
                "SELECT 1 FROM j1_contract.control_intent WHERE scope_id=%s"
                " AND phase NOT IN ('completed','blocked')",
                scope,
            ):
                raise ControlRefusal("open_intent", f"scope {scope} has an open intent")
            record_document(
                conn,
                self.controller,
                retirement_document_id(self.key.deployment_id, scope, blocked.mutation_nonce),
                "G5.WitnessEnvelope",
                blocked.to_json(),
                self.controller.clock(),
            )
            conn.execute(
                b"UPDATE j1_contract.control_mirror SET pending=true WHERE scope_id=%s", (scope,)
            )
            conn.execute(
                b"UPDATE g2_contract.control_scope SET control_available=false WHERE scope_id=%s",
                (scope,),
            )

    def _retired(self, scope: str, blocked: Envelope) -> str:
        """Record the landed blocked head of a retired scope in its mirror."""
        with self._session.transaction() as conn:
            self._lock_retiring(conn, scope)
            conn.execute(
                b"UPDATE j1_contract.control_mirror SET witness_revision=%s, mutation_nonce=%s"
                b" WHERE scope_id=%s",
                (blocked.revision, blocked.mutation_nonce, scope),
            )
        self.retired_scopes.append(scope)
        return "retired"

    def _retirement_intact(self, conn: Connection) -> None:
        """RB7: every retired scope is still retired, denied, pending and mirrored at exactly
        the blocked head this mutation wrote, on the old incarnation."""
        if [*self.retired_scopes] != [*self.request.retired]:
            raise ControlRefusal("coverage_mismatch", "not every old scope is retired")
        old = self.request.deployment.mutation.old_incarnation
        for scope in self.request.retired:
            blocked = self._retiring[scope]
            row = _one(
                conn,
                "SELECT m.deployment_id, m.incarnation, m.witness_revision, m.mutation_nonce,"
                f" m.pending, s.control_available, {retired_sql('m.scope_id')}"
                " FROM j1_contract.control_mirror m JOIN g2_contract.control_scope s"
                " USING (scope_id) WHERE m.scope_id=%s",
                scope,
            )
            if row != (self.key.deployment_id, old, blocked.revision, blocked.mutation_nonce,
                       True, False, True):  # fmt: skip
                raise ControlRefusal("coverage_mismatch", f"scope {scope} is not retired")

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
        assert self.pending_etag is not None
        if self.state == "scopes_settled":
            ours = self._write("ready", self.pending_etag)
        else:
            ours = self._resume("ready", self.pending_etag)
        if ours == "conflict":
            self.state = "conflict"
            return self.state
        if not ours:
            self.state = "ready_unknown"
            return self.state
        self.ready_etag = ours
        self.state = "deployment_ready"
        return self.state

    @property
    def blocked_after(self) -> bool:
        """``recovery_incarnation.blocked`` after the finalize: the intended denial."""
        return not self.request.deployment.intended_control_available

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
                # J1 order: the scope rows (RB7: retired and admitted) in code-point order, then
                # the deployment row.
                for scope in sorted({*self.request.retired, *self.scope_ids}):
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
                self._inventory(conn, self.scope_ids)
                for context in self.request.scopes:
                    self._scope_settled(conn, context)
                for scope in self.request.kept:  # under its row lock (ADR-119 §2)
                    require_control_only(conn, scope, ledger_id=self._ledger)
                self._retirement_intact(conn)
                self._citations_current(conn)
                self._require_direct_ready()
                if m.next_incarnation != m.old_incarnation:
                    conn.execute(
                        b"UPDATE j1_contract.recovery_incarnation SET active_incarnation=%s"
                        b" WHERE deployment_id=%s",
                        (m.next_incarnation, self.key.deployment_id),
                    )
                    # Every mirror of the deployment moves (the J1 foreign key names the active
                    # incarnation); retired ones stay retired, denied and pending.
                    conn.execute(
                        b"UPDATE j1_contract.control_mirror SET incarnation=%s"
                        b" WHERE deployment_id=%s",
                        (m.next_incarnation, self.key.deployment_id),
                    )
                if m.operation == READMISSION:  # the readmission record (ADR-116, ADR-118 §6)
                    record_readmission(conn, self.controller, d.head("ready", e.mutation_nonce))
                    self._record_scope_heads(conn)
                conn.execute(
                    b"UPDATE j1_contract.recovery_incarnation SET blocked=%s, revision=%s,"
                    b" witness_etag=%s WHERE deployment_id=%s",
                    (self.blocked_after, e.revision, self.ready_etag, self.key.deployment_id),
                )
        except ControlRefusal:
            raise
        except Exception:
            return self._resolve_finalize()
        self.state = "completed"
        return self.state

    def _record_scope_heads(self, conn: Connection) -> None:
        """RB7's finalize: the ready head of every scope it admitted or kept, as immutable
        documents (``readmission_record`` reads them; a later mirror rewrite changes nothing)."""
        kept = set(self.request.kept)
        for context in self.request.scopes:
            scope = context.mutation.scope_id
            head = context.head("ready", context.intended.mutation_nonce)
            kind = KEPT_KIND if scope in kept else ADMITTED_KIND
            record_document(
                conn,
                self.controller,
                readmitted_scope_id(kind, head.deployment_id, head.incarnation, scope),
                "G5.WitnessEnvelope",
                head.to_json(),
                self.controller.clock(),
            )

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
        done = (d.mutation.next_incarnation, self.blocked_after, d.intended.revision,
                self.ready_etag)  # fmt: skip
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
        for retired in self.request.retired:  # RB7: still the blocked head it was fenced to
            fresh = self.controller.fresh_head(
                HeadKey(self.key.deployment_id, retired), self._nonces
            )
            if fresh is None:
                raise ControlRefusal("witness_unavailable", "no fresh direct scope head")
            if fresh[0] != self._retiring[retired]:
                raise ControlRefusal("coverage_mismatch", "a retired head is not its blocked head")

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
