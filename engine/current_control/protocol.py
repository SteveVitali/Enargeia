"""The G5 control-mutation protocol: T1 → pending write → T2 → ready write → T3.

One ``Mutation`` drives one control change of one scope on one pinned ``ControlSession`` with
its live ``RequestContext``:

1. **T1** (one transaction, scope row locked): authenticate the current actor and approval,
   check the original root budget, refuse a globally denied deployment (outside the cross-scope
   path: its T3 could never finalize), a second open intent or a changed fingerprint, then
   commit the immutable ``G5.ControlMutation`` evidence, the ``control_intent`` row
   (``DB_prepare_denied``), the cumulative prepare count, ``control_mirror.pending`` and
   ``control_available = false``. Nothing external is written before this commit.
2. **Pending write**: durably mark ``pending_unknown``, then compare-and-set the exact expected
   head to ``pending`` with a new nonce. A lost answer stays ``pending_unknown`` (denied).
3. **T2**: with the same open intent and generation, apply the intended controls and the
   pending mirror while ``control_available`` stays false (``DB_applied_denied``).
4. **Ready write**: durably mark ``ready_unknown``, then compare-and-set only the matching
   pending ETag to ``ready``. A lost answer stays denied.
5. **T3**: a fresh direct read of the scope head must equal the intended ready head of this
   live context; the mirror, intent, actor, approval, budget and expiry are rechecked; then the
   intent completes, the settled count advances once and ``control_available`` becomes the
   *intended* value (the semantic barrier ``barrier_installed`` is never touched).

Every step first rechecks, inside its transaction and after the scope row lock: the pinned
session, the live context (including that a ``restrict``/``revoke`` never intends availability),
the current authority, the scope's ``policy_epoch`` (the baseline T1 reads under its row lock; a
changed epoch is ``policy_epoch_changed``), the mirror the step expects (T1's prepared state
before T2, the intended pending head after it), and the controller's own G4 claim of the original
root job with its fence, lease, cancellation generation, attempt reservation and remaining root
capacity (``engine.execution.require_root_claim``, the one kernel and budget ledger). The pending
and ready heads carry the intended envelope's own fingerprinted ``mutation_nonce``. An
unknown outcome is resumed only inside the same session and context, by inspecting the direct
head and the database phase (``resume``), never by repeating T1, counting twice or reusing a
stale ETag. A repeated finalization returns the prior result only after every current check and
writes nothing. A lost session or context leaves the intent open and the scope denied: a later
lock owner runs ``fence_abandoned`` (blocked-head fencing), never this class.

On the cross-scope path (``hold``: exactly an ``engine.current_control.deployment``
``DeploymentMutation``, checked by type identity, never any object of the ``DeploymentHold``
shape; it must run the hold's own context of the scope) the same steps run on the
deployment-exclusive session (the G5 already-held-exclusive path): every
step also rechecks that the hold's global deny is still current, T3 requires the direct
deployment head to be the hold's pending head instead of an open deployment, and an incarnation
change is allowed only when the hold makes it. The mirror's incarnation never moves here: T2
writes the mirror's current incarnation (``old_incarnation``), and only the deployment finalize
switches every mirror and the active incarnation together (one transaction under the deferred
foreign key).

**Admission** (``admit``, a ``ScopeDefinition``; only on an RB7 hold, and only that hold's own
definition of the scope): the scope is new. T1 first authenticates (context, actor and approval,
the hold; no lock taken), then inserts its ``control_scope`` row from the definition (denied,
the definition's semantic barrier) and its mirror at revision 0 with no head (``ABSENT_HEAD``
/ ``ABSENT_SNAPSHOT``), refusing an ID that exists or was retired (``scope_reused``) and a
citation that is not a current decision (``citation_invalid``); the pending write is then the
create-if-absent write of the scope's first head (``Controller.cas`` over ``ABSENT_HEAD``), and
every later step is the ordinary protocol. A retired scope never runs T1 again
(``scope_retired``; ADR-116).

**Rebaseline** (``admit`` on an existing scope; only the scope an RB7 hold keeps, the
controller's own budget scope, with that hold's own definition): T1 first authenticates, then
locks the scope row and, refusing an unadvanced policy epoch (``policy_epoch_not_advanced``), an
advance without headroom (``policy_epoch_no_headroom``), a scope that is not control-only
(``kept_scope_holds_data``/``kept_scope_unverifiable``: under the row lock, so no FK-bound row
lands meanwhile) and a citation that is not current and new, resets its control row from the
definition (policy epoch, control basis, review time; denied). The semantic barrier is raised
when the definition installs one and never lowered: an installed barrier stays (ADR-119 §1). The
rest of T1 is the ordinary one (a retired scope is refused and the reset rolls back), and every
later step is the ordinary protocol over the scope's current head (ADR-118 §1).

``DB_apply_unknown`` and ``DB_finalize`` are the in-session names of a T2 or T3 commit whose
acknowledgement was lost; the durable row then still says ``witness_pending`` or
``ready_unknown`` (or already the next phase), and ``resume`` reads which.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal, Protocol

from engine.codec import encode
from engine.execution import (
    Claim,
    ExecutionRefusal,
    RecordAuthority,
    canonical_digest,
    require_root_claim,
    scoped_ref,
)

from .readmission import (
    ABSENT_SNAPSHOT,
    POLICY_EPOCH_STEP,
    ScopeDefinition,
    require_control_only,
    scope_retired,
)
from .refusals import ControlRefusal
from .request import ControlMutation, RequestContext
from .session import Connection, ControlSession
from .witness import (
    ABSENT_HEAD,
    CasResult,
    Envelope,
    HeadKey,
    NonceBook,
    WitnessReader,
    WitnessWriter,
    verify_fresh_read,
)

OPEN_PHASES: Final = frozenset(
    {"DB_prepare_denied", "pending_unknown", "witness_pending", "DB_apply_unknown",
     "DB_applied_denied", "ready_unknown", "DB_finalize"}
)  # fmt: skip
UNKNOWN_STATES: Final = frozenset(
    {"pending_unknown", "ready_unknown", "DB_apply_unknown", "DB_finalize"}
)
_APPLIED: Final = frozenset({"DB_applied_denied", "ready_unknown", "DB_finalize", "completed"})


class DeploymentHold(Protocol):
    """A cross-scope mutation's global deny, as each of its per-scope steps rechecks it. Only a
    ``DeploymentMutation`` is accepted as one (``Mutation`` checks the exact type)."""

    @property
    def session(self) -> ControlSession: ...

    @property
    def scope_ids(self) -> tuple[str, ...]: ...

    @property
    def incarnations(self) -> tuple[str, str]: ...

    def scope_context(self, scope_id: str) -> RequestContext | None: ...

    def admission(self, scope_id: str) -> ScopeDefinition | None: ...

    def rebaselines(self, scope_id: str) -> bool: ...

    def citation_problems(self, conn: Connection, definition: ScopeDefinition) -> list[str]: ...

    def require_held(self, conn: Connection) -> None: ...

    def require_direct_pending(self, nonces: NonceBook) -> None: ...


def _sealed(hold: object) -> bool:
    """Whether ``hold`` is exactly a ``DeploymentMutation`` (no duck-typed or subclassed hold)."""
    from .deployment import DeploymentMutation  # the one hold type; imported late (cycle)

    return type(hold) is DeploymentMutation


class MutationAuthority(Protocol):
    """Whether the mutation's actor, generation, operation and approval are current now."""

    def current(self, mutation: ControlMutation, now: datetime) -> bool: ...


@dataclass(frozen=True, slots=True)
class Controller:
    """The controller's fixed capabilities: the witness writer and reader (separate custody),
    its authenticated identity, the current-authority check, the F1/F6 records its evidence
    cites, the scope its own budget roots live in and its clock."""

    writer: WitnessWriter
    reader: WitnessReader
    controller_identity: str
    authority: MutationAuthority
    records: RecordAuthority
    budget_scope_id: str
    clock: Callable[[], datetime]
    clock_uncertainty: timedelta
    nonce: Callable[[], str] = lambda: secrets.token_hex(16)

    def authority_current(self, mutation: ControlMutation, now: datetime) -> bool:
        try:
            return self.authority.current(mutation, now) is True
        except Exception:
            return False

    def fresh_head(self, key: HeadKey, nonces: NonceBook) -> tuple[Envelope, str] | None:
        """A verified fresh direct read of ``key`` (envelope and ETag), or ``None``."""
        request_nonce = self.nonce()
        try:
            read = self.reader.read(key, request_nonce)
        except Exception:
            return None
        envelope = verify_fresh_read(
            read,
            key,
            request_nonce,
            controller_identity=self.controller_identity,
            now=self.clock(),
            clock_uncertainty=self.clock_uncertainty,
            nonces=nonces,
        )
        if envelope is None:
            return None
        assert read is not None
        return envelope, read.etag

    def cas(self, key: HeadKey, expected_etag: str, envelope: Envelope) -> CasResult:
        """A conditional write over ``expected_etag``; over ``ABSENT_HEAD`` it is the
        create-if-absent write of a key's first head (ADR-116 §3)."""
        try:
            if expected_etag == ABSENT_HEAD:
                result = self.writer.create_if_absent(key, envelope)
            else:
                result = self.writer.compare_and_set(key, expected_etag, envelope)
        except Exception:
            return CasResult("unknown")
        if type(result) is not CasResult or (
            result.state == "written" and (not result.etag or result.etag == ABSENT_HEAD)
        ):
            return CasResult("unknown")
        return result


def _one(conn: Connection, query: str, *params: object) -> tuple[Any, ...] | None:
    return conn.execute(query.encode(), params or None).fetchone()


def _x(conn: Connection, query: str, *params: object) -> None:
    conn.execute(query.encode(), params or None)


def _now(conn: Connection) -> datetime:
    row = _one(conn, "SELECT clock_timestamp()")
    if row is None:
        raise ControlRefusal("clock_unavailable", "the database clock did not answer")
    value: datetime = row[0]
    return value


def evidence_id(scope_id: str, mutation_id: str) -> str:
    return scoped_ref("control-mutation", scope_id, mutation_id)


def record_document(
    conn: Connection,
    controller: Controller,
    document: str,
    record_type: str,
    body: dict[str, Any],
    now: datetime,
) -> None:
    """Insert one immutable catalogued G5 evidence ``body`` as ``document``."""
    uri = _one(
        conn, "SELECT schema_uri FROM j1_contract.schema_catalog WHERE record_type=%s", record_type
    )
    if uri is None:
        raise ControlRefusal("uncatalogued", f"{record_type} is not catalogued")
    _x(
        conn,
        "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        " body_sha256, tenant_id, policy_binding_id, retention_disposition_id,"
        " created_at) VALUES (%s, %s, %s, %s::jsonb, %s, NULL, %s, %s, %s)",
        document,
        record_type,
        uri[0],
        encode(body).decode("utf-8"),
        canonical_digest(body),
        controller.records.policy_binding_id,
        controller.records.retention_disposition_id,
        now,
    )


def record_evidence(
    conn: Connection,
    controller: Controller,
    document: str,
    mutation: ControlMutation,
    now: datetime,
) -> None:
    """Insert the immutable ``G5.ControlMutation`` evidence of ``mutation`` as ``document``."""
    record_document(conn, controller, document, "G5.ControlMutation", mutation.to_json(), now)


class Mutation:
    """One control mutation on one pinned session with its live context (module docstring)."""

    def __init__(
        self,
        session: ControlSession,
        controller: Controller,
        context: RequestContext,
        claim: Claim,
        *,
        hold: DeploymentHold | None = None,
        admit: ScopeDefinition | None = None,
    ) -> None:
        if type(claim) is not Claim:
            raise ControlRefusal("invalid_claim", "the mutation runs under the kernel's own claim")
        m = context.mutation
        if hold is not None and not _sealed(hold):
            raise ControlRefusal("invalid_hold", "only the cross-scope mutation itself holds")
        if admit is not None and (
            hold is None
            or type(admit) is not ScopeDefinition
            or admit.scope_id != m.scope_id
            or hold.admission(m.scope_id) is not admit
            or hold.incarnations[0] == hold.incarnations[1]
        ):
            raise ControlRefusal("invalid_mutation", "a new scope is admitted only by RB7")
        rebaseline = admit is not None and m.expected_etag != ABSENT_HEAD
        if (m.expected_etag == ABSENT_HEAD and admit is None) or (
            admit is not None and not rebaseline and m.expected_revision != 0
        ):
            raise ControlRefusal("invalid_mutation", "only an admission writes a first head")
        if rebaseline and (hold is None or not hold.rebaselines(m.scope_id)):
            raise ControlRefusal("invalid_mutation", "only RB7 rebaselines the scope it keeps")
        if hold is None:
            if session.exclusive or session.scope_id != m.scope_id:
                raise ControlRefusal("invalid_session", "the session is this scope's own session")
            if m.next_incarnation != m.old_incarnation:
                raise ControlRefusal(
                    "invalid_mutation", "an incarnation change runs only on the recovery path"
                )
        else:
            if (
                session is not hold.session
                or not session.exclusive
                or (m.scope_id not in hold.scope_ids)
            ):
                raise ControlRefusal(
                    "invalid_session", "a cross-scope step runs on its deployment-exclusive session"
                )
            if (m.old_incarnation, m.next_incarnation) != hold.incarnations:
                raise ControlRefusal("invalid_mutation", "the incarnation change is not the hold's")
            if hold.scope_context(m.scope_id) is not context:
                raise ControlRefusal("invalid_hold", "a cross-scope step runs its hold's context")
        if session.deployment_id != context.intended.deployment_id:
            raise ControlRefusal("invalid_session", "the session is this deployment's")
        self.hold = hold
        self.admit = admit
        self.rebaseline = rebaseline  # ``admit`` resets an existing (kept) scope's control row
        self.session = session
        self.controller = controller
        self.context = context
        self.claim = claim
        self.state = "new"
        self.policy_epoch: int | None = None  # read under T1's row lock; never changes after
        self._prepared_mirror: tuple[Any, ...] = ()  # T1's mirror nonce, snapshot and coverage
        self._committing = False  # T1's body ran to its commit (only the commit is unknown)
        self.pending_nonce: str | None = None
        self.pending_etag: str | None = None
        self.ready_etag: str | None = None
        self.prepare_generation: int | None = None
        self._nonces = NonceBook()

    # --- guards ---------------------------------------------------------------------------

    @property
    def applied(self) -> bool:
        """Whether T2 has committed (the mirror holds the intended pending head)."""
        return self.state in _APPLIED

    @property
    def key(self) -> HeadKey:
        return HeadKey(self.context.intended.deployment_id, self.context.mutation.scope_id)

    def _authenticate(self, conn: Connection) -> datetime:
        """The live context, the actor and approval and (cross-scope) the hold; no lock taken."""
        now = self.controller.clock()
        problems = self.context.problems(now)
        if problems:
            raise ControlRefusal("context_invalid", ", ".join(problems))
        if not self.controller.authority_current(self.context.mutation, now):
            raise ControlRefusal("authority_not_current", "actor or approval is not current")
        if self.hold is not None:
            self.hold.require_held(conn)  # the cross-scope global deny is still this one
        return now

    def _guard(self, conn: Connection) -> datetime:
        """The current checks before every step, inside the step's transaction, after the scope
        row lock (G4 rows come last: J1 §3 lock order)."""
        now = self._authenticate(conn)
        try:
            require_root_claim(
                conn,
                self.context.mutation.budget_ledger_id,
                self.controller.budget_scope_id,
                self.claim,
            )
        except ExecutionRefusal as refusal:
            raise ControlRefusal(refusal.code, refusal.detail) from refusal
        return now

    def _lock_scope(self, conn: Connection) -> tuple[Any, ...]:
        """Lock the scope row; after T1, its policy epoch must still be T1's."""
        row = _one(
            conn,
            "SELECT control_available, barrier_installed, policy_epoch"
            " FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE",
            self.context.mutation.scope_id,
        )
        if row is None:
            raise ControlRefusal("scope_absent", "no such control scope")
        if self.policy_epoch is not None and row[2] != self.policy_epoch:
            raise ControlRefusal("policy_epoch_changed", "the scope's policy epoch changed")
        return row

    def _expect_mirror(self, conn: Connection) -> tuple[Any, ...]:
        """The mirror this step expects: T1's prepared state until T2 applied, then exactly the
        intended pending head (a changed current snapshot or head is ``mirror_mismatch``)."""
        m, e = self.context.mutation, self.context.intended
        mirror = self._mirror(conn)
        expected: tuple[Any, ...]
        if self.applied:
            # The mirror's incarnation moves only in a deployment finalize (module docstring).
            expected = (e.deployment_id, m.old_incarnation, e.revision, self.pending_nonce,
                        e.snapshot_digest, e.coverage_manifest_digest)  # fmt: skip
        else:
            expected = (e.deployment_id, m.old_incarnation, m.expected_revision,
                        *self._prepared_mirror)  # fmt: skip
        if tuple(mirror[:6]) != expected or (mirror[6], mirror[7]) != (
            True,
            self.prepare_generation,
        ):
            raise ControlRefusal("mirror_mismatch", "the mirror is not the state this step expects")
        return mirror

    def _require_deployment_open(self, conn: Connection) -> None:
        if self.hold is not None:
            return  # denied by the hold on purpose; ``_guard`` rechecked it is still the hold
        blocked = _one(
            conn,
            "SELECT blocked FROM j1_contract.recovery_incarnation WHERE deployment_id=%s",
            self.key.deployment_id,
        )
        if blocked is None or blocked[0] is not False:
            raise ControlRefusal("deployment_denied", "the deployment is globally denied")

    def _intent(self, conn: Connection, *, phase: str) -> None:
        m = self.context.mutation
        row = _one(
            conn,
            "SELECT fingerprint, prepare_generation, phase, evidence_id FROM"
            " j1_contract.control_intent WHERE scope_id=%s AND mutation_id=%s FOR UPDATE",
            m.scope_id,
            m.mutation_id,
        )
        expected = (m.fingerprint, self.prepare_generation, phase,
                    evidence_id(m.scope_id, m.mutation_id))  # fmt: skip
        if row is None or tuple(row) != expected:
            raise ControlRefusal("intent_changed", "the open intent is not this mutation's")

    def _mirror(self, conn: Connection) -> tuple[Any, ...]:
        row = _one(
            conn,
            "SELECT deployment_id, incarnation, witness_revision, mutation_nonce, snapshot_digest,"
            " coverage_digest, pending, prepare_generation, settled_generation"
            " FROM j1_contract.control_mirror WHERE scope_id=%s FOR UPDATE",
            self.context.mutation.scope_id,
        )
        if row is None:
            raise ControlRefusal("mirror_absent", "the scope has no control mirror")
        return row

    def _mark(self, phase: str, *, before: str) -> None:
        """Durably move the intent from ``before`` to ``phase``; a lost acknowledgement is
        resolved by reading the durable phase, never by assuming either side."""
        try:
            with self.session.transaction() as conn:
                self._lock_scope(conn)
                self._intent(conn, phase=before)
                self._expect_mirror(conn)
                self._guard(conn)
                _x(
                    conn,
                    "UPDATE j1_contract.control_intent SET phase=%s WHERE scope_id=%s"
                    " AND mutation_id=%s",
                    phase,
                    self.context.mutation.scope_id,
                    self.context.mutation.mutation_id,
                )
        except ControlRefusal:
            raise
        except Exception as error:
            if self._resolve_commit(before, phase, "outcome_unknown") != phase:
                self.state = before
                raise ControlRefusal("outcome_unknown", "the phase commit is unknown") from error
        self.state = phase

    # --- the protocol steps ----------------------------------------------------------------

    def prepare(self) -> str:
        """T1: durable denial and intent, committed before any external write."""
        if self.state != "new":
            raise ControlRefusal("invalid_step", f"T1 runs once, not from {self.state}")
        self._committing = False
        try:
            return self._prepare()
        except ControlRefusal:
            raise
        except Exception as error:
            if not self._committing:  # failed inside the transaction: it rolled back
                raise ControlRefusal(
                    "prepare_not_committed", f"T1 rolled back: {type(error).__name__}"
                ) from error
            m = self.context.mutation
            with self.session.transaction() as conn:
                row = _one(
                    conn,
                    "SELECT c.fingerprint, c.prepare_generation, c.phase, c.evidence_id,"
                    " s.policy_epoch, m.mutation_nonce, m.snapshot_digest, m.coverage_digest"
                    " FROM j1_contract.control_intent c"
                    " JOIN g2_contract.control_scope s ON s.scope_id = c.scope_id"
                    " JOIN j1_contract.control_mirror m ON m.scope_id = c.scope_id"
                    " WHERE c.scope_id=%s AND c.mutation_id=%s",
                    m.scope_id,
                    m.mutation_id,
                )
            if row is None or (row[0], row[2], row[3]) != (
                m.fingerprint,
                "DB_prepare_denied",
                evidence_id(m.scope_id, m.mutation_id),
            ):
                raise ControlRefusal("outcome_unknown", "T1 may not have committed") from error
            # T1 never changed the mirror's nonce, snapshot or coverage. An ordinary T1 left the
            # epoch as it read it; a rebaseline T1 set it to its definition's, which is then the
            # epoch every later step must still find (the durable row is read either way).
            self.policy_epoch = int(row[4])
            self._prepared_mirror = (row[5], row[6], row[7])
            self.prepare_generation = int(row[1])
            self.state = "DB_prepare_denied"
            return self.state

    def _prepare(self) -> str:
        m, c = self.context.mutation, self.controller
        with self.session.transaction() as conn:
            if self.admit is not None:
                self._authenticate(conn)  # authenticated before any admission answer (G5)
                if self.rebaseline:
                    self._rebaseline_row(conn)  # the kept scope's fresh baseline (ADR-118 §1)
                else:
                    self._admit_rows(conn)  # the new scope's rows, before its row lock (J1)
            row = self._lock_scope(conn)
            epoch = int(row[2])
            now = self._guard(conn)  # authenticate before any intent answer (G5 order)
            # A denied deployment refuses here, before any witness write: its T3 could never
            # finalize, so a T1 would only leave an open intent and a ready head behind.
            self._require_deployment_open(conn)
            if scope_retired(conn, m.scope_id):  # RB7 retired it: never mutated or served again
                raise ControlRefusal("scope_retired", "the scope was retired by RB7")
            existing = _one(
                conn,
                "SELECT fingerprint FROM j1_contract.control_intent WHERE scope_id=%s"
                " AND mutation_id=%s",
                m.scope_id,
                m.mutation_id,
            )
            if existing is not None:
                code = (
                    "already_prepared" if existing[0] == m.fingerprint else "fingerprint_conflict"
                )
                raise ControlRefusal(code, "this mutation identity already has an intent")
            if _one(
                conn,
                "SELECT 1 FROM j1_contract.control_intent WHERE scope_id=%s"
                " AND phase NOT IN ('completed','blocked')",
                m.scope_id,
            ):
                raise ControlRefusal("open_intent", "reconcile the open intent first")
            mirror = self._mirror(conn)
            if (mirror[0], mirror[1], mirror[2]) != (
                self.context.intended.deployment_id,
                m.old_incarnation,
                m.expected_revision,
            ):
                raise ControlRefusal("revision_conflict", "the mirror is not the expected head")
            if self.context.intended.mutation_nonce == mirror[3]:
                raise ControlRefusal("nonce_reused", "the intended nonce is the current head's")
            generation = int(mirror[7]) + 1
            document = evidence_id(m.scope_id, m.mutation_id)
            record_evidence(conn, c, document, m, now)
            _x(
                conn,
                "INSERT INTO j1_contract.control_intent (scope_id, mutation_id, fingerprint,"
                " prepare_generation, evidence_id, phase) VALUES (%s, %s, %s, %s, %s,"
                " 'DB_prepare_denied')",
                m.scope_id,
                m.mutation_id,
                m.fingerprint,
                generation,
                document,
            )
            _x(
                conn,
                "UPDATE j1_contract.control_mirror SET pending=true, prepare_generation=%s"
                " WHERE scope_id=%s",
                generation,
                m.scope_id,
            )
            _x(
                conn,
                "UPDATE g2_contract.control_scope SET control_available=false WHERE scope_id=%s",
                m.scope_id,
            )
            self._committing = True  # the body ran: only the commit itself can now be unknown
        self.policy_epoch = epoch
        self._prepared_mirror = (mirror[3], mirror[4], mirror[5])
        self.prepare_generation = generation
        self.state = "DB_prepare_denied"
        return self.state

    def _rebaseline_row(self, conn: Connection) -> None:
        """A kept scope's T1 reset (module docstring): its control row from the definition,
        under its row lock; the rest of T1 (intent, mirror head, nonce) is the ordinary one."""
        assert self.admit is not None
        d, m = self.admit, self.context.mutation
        row = _one(
            conn,
            "SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE",
            m.scope_id,
        )
        if row is None:
            raise ControlRefusal("scope_absent", "no such control scope")
        # A retired scope is refused by the ordinary T1 check below (the transaction rolls back).
        if not d.policy_epoch > row[0]:
            raise ControlRefusal("policy_epoch_not_advanced", "a new baseline advances the epoch")
        if d.policy_epoch - row[0] > POLICY_EPOCH_STEP:
            raise ControlRefusal("policy_epoch_no_headroom", "a baseline advances a bounded step")
        # RB7 restores no old data (ADR-119 §2); the controller's own root budget's G4 rows are
        # not data (ADR-120 §1).
        require_control_only(conn, m.scope_id, ledger_id=m.budget_ledger_id)
        assert self.hold is not None  # an admission always runs on its RB7 hold
        missing = self.hold.citation_problems(conn, d)
        if missing:
            raise ControlRefusal(
                "citation_invalid", f"not a current decision: {', '.join(missing)}"
            )
        _x(
            conn,
            # The semantic barrier is never lowered here (module docstring; ADR-119 §1).
            "UPDATE g2_contract.control_scope SET policy_epoch=%s, control_basis_ref=%s,"
            " review_at=%s, control_available=false,"
            " barrier_installed=barrier_installed OR %s WHERE scope_id=%s",
            d.policy_epoch,
            d.control_basis_ref,
            d.review_at,
            d.barrier_installed,
            m.scope_id,
        )

    def _admit_rows(self, conn: Connection) -> None:
        """An admission's T1 rows (module docstring): the new scope and its headless mirror."""
        assert self.admit is not None
        d, m, e = self.admit, self.context.mutation, self.context.intended
        if _one(
            conn, "SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s", m.scope_id
        ) is not None or scope_retired(conn, m.scope_id):
            raise ControlRefusal("scope_reused", "an admitted scope ID is new, never an old one")
        assert self.hold is not None  # an admission always runs on its RB7 hold
        missing = self.hold.citation_problems(conn, d)
        if missing:
            raise ControlRefusal(
                "citation_invalid", f"not a current decision: {', '.join(missing)}"
            )
        _x(
            conn,
            "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
            " review_at, control_available, barrier_installed) VALUES (%s, %s, %s, %s, false, %s)",
            m.scope_id,
            d.policy_epoch,
            d.control_basis_ref,
            d.review_at,
            d.barrier_installed,
        )
        _x(
            conn,
            "INSERT INTO j1_contract.control_mirror (scope_id, deployment_id, incarnation,"
            " witness_revision, mutation_nonce, snapshot_digest, coverage_digest, pending,"
            " prepare_generation, settled_generation) VALUES (%s, %s, %s, 0, %s, %s, %s, true,"
            " 0, 0)",
            m.scope_id,
            e.deployment_id,
            m.old_incarnation,  # the mirror's incarnation moves only in the deployment finalize
            ABSENT_HEAD,
            ABSENT_SNAPSHOT,
            e.coverage_manifest_digest,
        )

    def write_pending(self) -> str:
        """The pending compare-and-set, after durably recording that it may be in flight."""
        if self.state == "DB_prepare_denied":
            self.pending_nonce = self.context.intended.mutation_nonce  # fingerprinted, unique
            self._mark("pending_unknown", before="DB_prepare_denied")
        elif self.state != "pending_unknown" or self.pending_nonce is None:
            raise ControlRefusal("invalid_step", f"no pending write from {self.state}")
        else:
            self._recheck_only("pending_unknown")
            ours = self._ours("pending")
            if ours == "" and self.admit is None:
                return self.state  # the head cannot be read now: stay unknown
            # With ``admit`` (an admission or a rebaseline) an unreadable head does not stop the
            # resume: an admission's head may not exist yet, so no read can show it, and a
            # rebaseline's is read the same way. Either issues the same conditional write again
            # (create-if-absent, or compare-and-set over the scope's expected head): a landed
            # earlier write answers 412 and is then read as ours below, a still-unreadable head
            # stays unknown, and nothing is inferred from a missing or unread head.
            if ours:
                return self._pending_written(ours)
        assert self.pending_nonce is not None
        head = self.context.head("pending", self.pending_nonce)
        result = self.controller.cas(self.key, self.context.mutation.expected_etag, head)
        if result.state == "written":
            assert result.etag is not None
            return self._pending_written(result.etag)
        if result.state == "precondition_failed":
            ours = self._ours("pending")  # an earlier attempt of ours may have landed late
            if ours == "":
                return self.state
            if ours is not None:
                return self._pending_written(ours)
            self.state = "conflict"
        return self.state

    def _pending_written(self, etag: str) -> str:
        self.pending_etag = etag
        self._mark("witness_pending", before="pending_unknown")
        return self.state

    def _ours(self, phase: Literal["pending", "ready"]) -> str | None:
        """The direct head's ETag when it is exactly this mutation's ``phase`` head; ``""`` when
        no fresh direct read is available (unknown, never "not ours")."""
        assert self.pending_nonce is not None
        fresh = self.controller.fresh_head(self.key, self._nonces)
        if fresh is None:
            return ""
        envelope, etag = fresh
        expected = self.context.head(phase, self.pending_nonce)
        return etag if envelope == expected else None

    def _recheck_only(self, phase: str) -> None:
        with self.session.transaction() as conn:
            self._lock_scope(conn)
            self._intent(conn, phase=phase)
            self._expect_mirror(conn)
            self._guard(conn)

    def apply(self) -> str:
        """T2: apply the intended controls and the pending mirror; the scope stays denied."""
        if self.state not in ("witness_pending", "DB_apply_unknown"):
            raise ControlRefusal("invalid_step", f"T2 does not run from {self.state}")
        if self.state == "DB_apply_unknown":
            return self._resolve_commit("witness_pending", "DB_applied_denied", "DB_apply_unknown")
        m, e = self.context.mutation, self.context.intended
        self.state = "DB_apply_unknown"
        try:
            with self.session.transaction() as conn:
                self._lock_scope(conn)
                self._intent(conn, phase="witness_pending")
                self._expect_mirror(conn)
                self._guard(conn)
                _x(
                    conn,
                    "UPDATE j1_contract.control_mirror SET incarnation=%s, witness_revision=%s,"
                    " mutation_nonce=%s, snapshot_digest=%s, coverage_digest=%s, pending=true"
                    " WHERE scope_id=%s",
                    m.old_incarnation,  # the mirror's incarnation moves only in a finalize
                    e.revision,
                    self.pending_nonce,
                    e.snapshot_digest,
                    e.coverage_manifest_digest,
                    m.scope_id,
                )
                _x(
                    conn,
                    "UPDATE g2_contract.control_scope SET control_basis_ref=%s,"
                    " control_available=false WHERE scope_id=%s",
                    e.snapshot_ref,
                    m.scope_id,
                )
                _x(
                    conn,
                    "UPDATE j1_contract.control_intent SET phase='DB_applied_denied'"
                    " WHERE scope_id=%s AND mutation_id=%s",
                    m.scope_id,
                    m.mutation_id,
                )
        except ControlRefusal:
            self.state = "witness_pending"
            raise
        except Exception:
            return self.state  # the commit acknowledgement is unknown
        self.state = "DB_applied_denied"
        return self.state

    def _resolve_commit(self, before: str, after: str, unknown: str) -> str:
        """Which side of a lost commit acknowledgement the durable intent is on."""
        m = self.context.mutation
        with self.session.transaction() as conn:
            row = _one(
                conn,
                "SELECT phase FROM j1_contract.control_intent WHERE scope_id=%s AND mutation_id=%s",
                m.scope_id,
                m.mutation_id,
            )
        phase = None if row is None else row[0]
        if phase == after:
            self.state = after
        elif phase == before:
            self.state = before
        else:
            self.state = unknown
        return self.state

    def write_ready(self) -> str:
        """The ready compare-and-set of exactly the matching pending head."""
        if self.state == "DB_applied_denied":
            self._mark("ready_unknown", before="DB_applied_denied")
        elif self.state != "ready_unknown":
            raise ControlRefusal("invalid_step", f"no ready write from {self.state}")
        else:
            self._recheck_only("ready_unknown")
            ours = self._ours("ready")
            if ours == "":
                return self.state
            if ours is not None:
                self.ready_etag = ours
                return self.state
        assert self.pending_etag is not None and self.pending_nonce is not None
        result = self.controller.cas(
            self.key, self.pending_etag, self.context.head("ready", self.pending_nonce)
        )
        if result.state == "written":
            self.ready_etag = result.etag
        elif result.state == "precondition_failed":
            ours = self._ours("ready")
            if ours == "":
                return self.state
            if ours is not None:
                self.ready_etag = ours
            else:
                self.state = "conflict"
        return self.state

    def finalize(self) -> str:
        """T3: a fresh direct ready head of this context; availability becomes the intended
        value. A repeat in the same session rechecks everything and writes nothing."""
        if self.state == "completed":
            return self._recheck_completed()
        if self.state == "DB_finalize":
            if self._resolve_commit("ready_unknown", "completed", "DB_finalize") == "completed":
                return self._recheck_completed()
            return self.state
        if self.state != "ready_unknown" or self.ready_etag is None:
            raise ControlRefusal("invalid_step", f"T3 does not run from {self.state}")
        m = self.context.mutation
        self.state = "DB_finalize"
        try:
            with self.session.transaction() as conn:
                self._lock_scope(conn)
                self._intent(conn, phase="ready_unknown")
                self._expect_mirror(conn)
                self._guard(conn)
                self._require_deployment_open(conn)
                self._require_direct_ready()
                _x(
                    conn,
                    "UPDATE j1_contract.control_mirror SET pending=false,"
                    " settled_generation=settled_generation+1 WHERE scope_id=%s",
                    m.scope_id,
                )
                _x(
                    conn,
                    "UPDATE g2_contract.control_scope SET control_available=%s WHERE scope_id=%s",
                    self.context.intended_control_available,
                    m.scope_id,
                )
                _x(
                    conn,
                    "UPDATE j1_contract.control_intent SET phase='completed'"
                    " WHERE scope_id=%s AND mutation_id=%s",
                    m.scope_id,
                    m.mutation_id,
                )
        except ControlRefusal:
            self.state = "ready_unknown"
            raise
        except Exception:
            return self.state
        self.state = "completed"
        return self.state

    def _require_direct_ready(self) -> None:
        assert self.pending_nonce is not None
        if self.hold is not None:
            self.hold.require_direct_pending(self._nonces)  # the hold's own pending head
        else:
            self._require_direct_deployment_ready()
        fresh = self.controller.fresh_head(self.key, self._nonces)
        if fresh is None:
            raise ControlRefusal("witness_unavailable", "no fresh direct scope head")
        if fresh != (self.context.head("ready", self.pending_nonce),
                                      self.ready_etag):  # fmt: skip
            raise ControlRefusal("witness_not_ready", "the direct head is not this ready head")

    def _require_direct_deployment_ready(self) -> None:
        deployment = self.controller.fresh_head(
            HeadKey.deployment(self.key.deployment_id), self._nonces
        )
        if deployment is None:
            raise ControlRefusal("witness_unavailable", "no fresh direct deployment head")
        head = deployment[0]
        if head.phase != "ready" or not head.unexpired(self.controller.clock()):
            raise ControlRefusal("deployment_denied", "the deployment head is not ready")
        if head.incarnation != self.context.intended.incarnation:
            raise ControlRefusal(
                "incarnation_fenced", "the deployment head names another incarnation"
            )

    def _recheck_completed(self) -> str:
        e, m = self.context.intended, self.context.mutation
        with self.session.transaction() as conn:
            self._lock_scope(conn)
            self._intent(conn, phase="completed")
            mirror = self._mirror(conn)
            if tuple(mirror[:7]) != (e.deployment_id, m.old_incarnation, e.revision,
                                     self.pending_nonce, e.snapshot_digest,
                                     e.coverage_manifest_digest, False):  # fmt: skip
                raise ControlRefusal("mirror_mismatch", "the mirror moved after completion")
            self._guard(conn)
            self._require_deployment_open(conn)
            self._require_direct_ready()
        return self.state

    def step(self) -> str:
        """The next justified step from the current known state."""
        if self.state == "new":
            return self.prepare()
        if self.state in ("DB_prepare_denied", "pending_unknown"):
            return self.write_pending()
        if self.state in ("witness_pending", "DB_apply_unknown"):
            return self.apply()
        if self.state == "DB_applied_denied":
            return self.write_ready()
        if self.state == "ready_unknown" and self.ready_etag is None:
            return self.write_ready()
        if self.state in ("ready_unknown", "DB_finalize", "completed"):
            return self.finalize()
        raise ControlRefusal("invalid_step", f"no step from {self.state}")

    def run(self, max_steps: int = 16) -> str:
        """Drive until ``completed``, ``conflict`` or an unknown outcome that needs a later
        ``step`` in this same session (``pending_unknown``, ``DB_apply_unknown``, a ready write
        whose answer was lost, ``DB_finalize``)."""
        for _ in range(max_steps):
            state = self.step()
            written = state == "ready_unknown" and self.ready_etag is not None
            if state in ("completed", "conflict") or (state in UNKNOWN_STATES and not written):
                return state
        return self.state


__all__ = [
    "OPEN_PHASES",
    "Controller",
    "DeploymentHold",
    "Mutation",
    "MutationAuthority",
    "evidence_id",
    "record_document",
    "record_evidence",
]
