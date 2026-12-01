"""Current-control test support: an isolated in-process witness, a settable clock and a world.

``InProcessWitness`` stands in for the independent witness store in isolated fixtures only (no
production code has one). It keeps reader and writer custody apart (``reader()`` has no write
method), gives every write a new ETag, honours compare-and-set exactly and can inject the G5
faults (to compare-and-set and create-if-absent writes alike): a write whose answer is lost
(``lose_next``: applied, answer unknown), a write that times out without landing yet and lands
later (``delay_next`` + ``land_delayed``), and a dropped write
(``drop_next``: not applied, answer unknown). Reads are stamped with the world clock.

``ControlWorld`` seeds one deployment (its incarnation row, ready deployment head) and scopes
(control-scope row, mirror, ready head) in a committed core-contract database, registers a G4
root ledger in the controller's own operations scope through ``engine.execution`` and claims its
root job (``claim``: the controller's own G4 claim, fence and attempt reservation every protocol
step rechecks), and builds consistent ``RequestContext`` values (each with a fresh intended
nonce), cross-scope ``DeploymentRequest`` values over the deployment's mirrored inventory
(``deployment_request``: one coverage manifest; RB7 readmission with ``next_incarnation``
retires the inventory and admits new scope IDs, ``admission_context``/``definition``) and
controllers. ``released`` asks the real release gate inside a transaction.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from psycopg import sql

from engine.current_control import (
    ABSENT_HEAD,
    READMISSION,
    CasResult,
    Controller,
    ControlMutation,
    ControlRefusal,
    ControlSession,
    DeploymentRequest,
    Envelope,
    FreshRead,
    HeadKey,
    ReleaseGate,
    RequestContext,
    ScopeDefinition,
    coverage_manifest,
    readmission_manifest,
    request_fingerprint,
    retired_sql,
    snapshot_digest,
)
from engine.current_control.witness import DEPLOYMENT_SCOPE, Phase
from engine.execution import Claim, RecordAuthority, claim, register_job

from .database.contract_rows import CoreContractRows
from .execution import AvailableWitness, attempt, context, plan
from .postgres import PgCluster, RowSecurityDb

Connection = psycopg.Connection[Any]
IDENTITY = "controller:fixture"
INCARNATION = "inc-1"
COVERAGE = hashlib.sha256(b"synthetic complete coverage manifest").hexdigest()
OPS_SCOPE = "ops"
RECORDS = RecordAuthority("vr-policy", "vr-retention")
# Current decision records (ADR-117 §4): an F1 use evaluation that permits and is still valid,
# and an F6 retention disposition that retains, each the semantic head of its object in scope s1
# (``seed_control_database``). They are recorded when the database is seeded, before any world's
# recovery fence, so an RB7 may not cite them (ADR-119 §4: a citation is recorded after the
# fence); a world's definitions cite its own fresh decisions (``ControlWorld.citations``).
CITED_USE = "decision-use"
CITED_RETENTION = "decision-retention"
CITED = (CITED_RETENTION, CITED_USE)


class Clock:
    """A settable wall clock (fixture instant: the real time at construction)."""

    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@dataclass
class InProcessWitness:
    clock: Clock
    identity: str = IDENTITY
    heads: dict[HeadKey, tuple[str, Envelope]] = field(default_factory=dict)
    writes: list[tuple[HeadKey, str, Envelope]] = field(default_factory=list)
    reads: int = 0
    _lose: int = 0
    _drop: int = 0
    _delay: int = 0
    _delayed: list[tuple[HeadKey, str, Envelope]] = field(default_factory=list)
    read_age: timedelta = timedelta(0)
    read_fault: Callable[[HeadKey, str], FreshRead | None] | None = None

    def put(self, envelope: Envelope) -> str:
        etag = secrets.token_hex(8)
        self.heads[envelope.key] = (etag, envelope)
        return etag

    def head(self, key: HeadKey) -> tuple[str, Envelope]:
        return self.heads[key]

    # --- custody ------------------------------------------------------------------------

    def reader(self) -> _Reader:
        return _Reader(self)

    def writer(self) -> _Writer:
        return _Writer(self)

    # --- faults -------------------------------------------------------------------------

    def lose_next(self, n: int = 1) -> None:
        self._lose += n

    def drop_next(self, n: int = 1) -> None:
        self._drop += n

    def delay_next(self, n: int = 1) -> None:
        self._delay += n

    def land_delayed(self) -> None:
        for key, expected, envelope in self._delayed:
            self._apply(key, expected, envelope)
        self._delayed.clear()

    def _apply(self, key: HeadKey, expected: str, envelope: Envelope) -> CasResult:
        current = self.heads.get(key)
        if expected == ABSENT_HEAD:  # create-if-absent: only while the key has no head
            if current is not None:
                return CasResult("precondition_failed")
        elif current is None or current[0] != expected:
            return CasResult("precondition_failed")
        etag = secrets.token_hex(8)
        self.heads[key] = (etag, envelope)
        self.writes.append((key, etag, envelope))
        return CasResult("written", etag)

    def cas(self, key: HeadKey, expected: str, envelope: Envelope) -> CasResult:
        if self._drop:
            self._drop -= 1
            return CasResult("unknown")
        if self._delay:
            self._delay -= 1
            self._delayed.append((key, expected, envelope))
            return CasResult("unknown")
        result = self._apply(key, expected, envelope)
        if self._lose:
            self._lose -= 1
            return CasResult("unknown")
        return result

    def read(self, key: HeadKey, request_nonce: str) -> FreshRead | None:
        self.reads += 1
        if self.read_fault is not None:
            return self.read_fault(key, request_nonce)
        current = self.heads.get(key)
        if current is None:
            return None
        at = self.clock() - self.read_age
        return FreshRead(request_nonce, secrets.token_hex(8), True, True, self.identity, at, at,
                         current[0], current[1])  # fmt: skip


@dataclass(frozen=True)
class _Reader:
    store: InProcessWitness

    def read(self, key: HeadKey, request_nonce: str) -> FreshRead | None:
        return self.store.read(key, request_nonce)


@dataclass(frozen=True)
class _Writer:
    store: InProcessWitness

    def compare_and_set(self, key: HeadKey, expected_etag: str, envelope: Envelope) -> CasResult:
        if expected_etag == ABSENT_HEAD:  # no real ETag is the absent marker: never a create
            return CasResult("precondition_failed")
        return self.store.cas(key, expected_etag, envelope)

    def create_if_absent(self, key: HeadKey, envelope: Envelope) -> CasResult:
        return self.store.cas(key, ABSENT_HEAD, envelope)


class Authority:
    """The fixture's current-authority answer (actor/approval current), switchable."""

    def __init__(self) -> None:
        self.answer: object = True

    def current(self, mutation: ControlMutation, now: datetime) -> bool:
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer  # type: ignore[return-value]


def _x(conn: Connection, query: str, *params: object) -> None:
    conn.execute(query.encode(), params or None)


class ControlWorld:
    """One deployment and its scopes in a committed database (module docstring)."""

    def __init__(self, conn: Connection, *scopes: str) -> None:
        self.conn = conn
        self.uid = secrets.token_hex(4)
        self.deployment = f"dep-{self.uid}"
        self.clock = Clock()
        self.witness = InProcessWitness(self.clock)
        self.authority = Authority()
        self.scopes = tuple(f"{s}-{self.uid}" for s in scopes)
        self.ledger = f"ledger-ctl-{self.uid}"
        self._citations: dict[datetime, tuple[str, ...]] = {}
        until = self.clock() + timedelta(days=30)
        self.deployment_etag = self.witness.put(self._envelope(
            HeadKey.deployment(self.deployment), 0, "ready", until))  # fmt: skip
        _x(conn, "INSERT INTO j1_contract.recovery_incarnation VALUES (%s, %s, false, 0, %s)",
           self.deployment, INCARNATION, self.deployment_etag)  # fmt: skip
        for scope in self.scopes:
            _x(conn, "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch,"
               " control_basis_ref, review_at, barrier_installed) VALUES (%s, 0, 'basis', now(),"
               " false)", scope)  # fmt: skip
            head = self._envelope(HeadKey(self.deployment, scope), 0, "ready", until)
            self.witness.put(head)
            _x(conn, "INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, 0, %s, %s, %s,"
               " false, 0, 0)", scope, self.deployment, INCARNATION, head.mutation_nonce,
               head.snapshot_digest, COVERAGE)  # fmt: skip
        root = plan(f"ctl-{self.uid}", scope_id=OPS_SCOPE, ledger_id=self.ledger,
                    lease_key=f"lease-{self.uid}")  # fmt: skip
        # The operations scope's current epoch (an RB7 rebaseline advances it, ADR-118 §1).
        found = conn.execute(
            b"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s", (OPS_SCOPE,)
        ).fetchone()
        ops = context(OPS_SCOPE, 0 if found is None else int(found[0]))
        register_job(conn, root, RECORDS, ops)
        conn.commit()
        self.root_job = root.job_id
        self.claim: Claim = claim(conn, root.job_id, f"attempt-{self.uid}", attempt(), ops)
        conn.commit()

    @staticmethod
    def _envelope(key: HeadKey, revision: int, phase: Phase, until: datetime) -> Envelope:
        snapshot = f"snapshot {key.scope_id} {revision}".encode()
        return Envelope(
            key.deployment_id, key.scope_id, INCARNATION, revision, secrets.token_hex(8),
            phase, f"snap:{key.scope_id}:{revision}", snapshot_digest(snapshot), COVERAGE, True,
            until, until, "permitted", "0" * 64, 0, 0,
        )  # fmt: skip

    def controller(self, **changes: Any) -> Controller:
        base = Controller(
            writer=self.witness.writer(), reader=self.witness.reader(),
            controller_identity=IDENTITY, authority=self.authority, records=RECORDS,
            budget_scope_id=OPS_SCOPE, clock=self.clock, clock_uncertainty=timedelta(0),
        )  # fmt: skip
        return replace(base, **changes)

    def context(
        self,
        scope: str,
        *,
        operation: str = "unblock",
        available: bool = True,
        mutation_id: str | None = None,
        snapshot: bytes | None = None,
        valid_for: timedelta = timedelta(days=1),
        ledger: str | None = None,
        actor: str = "actor-1",
        nonce: str | None = None,
        old_incarnation: str = INCARNATION,
        next_incarnation: str | None = None,
        coverage: str | None = None,
    ) -> RequestContext:
        etag, head = self.witness.head(HeadKey(self.deployment, scope))
        data = snapshot or f"complete permitted snapshot {scope} {head.revision + 1}".encode()
        until = self.clock() + valid_for
        upcoming = next_incarnation or old_incarnation
        intended = replace(
            head, revision=head.revision + 1, phase="ready",
            mutation_nonce=nonce or secrets.token_hex(8), incarnation=upcoming,
            snapshot_ref=f"snap:{scope}:{head.revision + 1}", snapshot_digest=snapshot_digest(data),
            coverage_manifest_digest=coverage or head.coverage_manifest_digest,
            coverage_complete=True, record_permission="permitted",
            valid_until=until, retention_until=until,
        )  # fmt: skip
        mutation = ControlMutation(
            mutation_id or f"m-{secrets.token_hex(4)}", scope, actor, 0, operation,  # type: ignore[arg-type]
            "0" * 64, head.revision, etag, old_incarnation, upcoming, "approval-1",
            ledger or self.ledger,
        )  # fmt: skip
        fingerprint = request_fingerprint(mutation, intended, available)
        return RequestContext(
            replace(mutation, fingerprint=fingerprint),
            replace(intended, request_fingerprint=fingerprint), data, available,
        )  # fmt: skip

    def inventory(self) -> tuple[str, ...]:
        """The deployment's mirrored scope inventory, sorted (its complete coverage; retired
        scopes are not inventory)."""
        rows = self.conn.execute(
            (
                "SELECT scope_id FROM j1_contract.control_mirror m WHERE deployment_id=%s"
                f" AND NOT {retired_sql('m.scope_id')}"
                ' ORDER BY scope_id COLLATE "C"'  # code-point order, the controller's one order
            ).encode(),
            (self.deployment,),
        ).fetchall()
        self.conn.rollback()
        return tuple(r[0] for r in rows)

    def citations(self) -> tuple[str, ...]:
        """This world's fresh current F1/F6 decisions (a permitting use evaluation and a
        retaining disposition, each its object's semantic head in scope s1), recorded one
        millisecond after the world clock's current instant, so after a recovery fence taken at
        that instant (ADR-119 §4). Seeded once per clock instant; sorted refs."""
        now = self.clock()
        if now not in self._citations:
            at = now + timedelta(milliseconds=1)
            n = len(self._citations)
            use, keep = f"use-{self.uid}-{n}", f"retain-{self.uid}-{n}"
            far = "2999-01-01T00:00:00Z"
            for storage, kind, body in (
                (use, "F1.UseEvaluation", {"id": use, "result": "permit", "valid_until": far}),
                (keep, "F6.RetentionDisposition", {"kind": "RetentionDisposition",
                                                   "decision": "retain", "hard_expiry": None}),
            ):  # fmt: skip
                _x(self.conn, "INSERT INTO g2_contract.validated_record (storage_id, record_type,"
                   " object_id, version_key, storage_revision, tenant_id, scope_id,"
                   " knowledge_sequence, body, body_sha256, validator_contract_sha256,"
                   " validated_at, retention_disposition_ref) VALUES (%s, %s, %s, '', 0, 't1',"
                   " 's1', 1, %s::jsonb, repeat('a', 64), repeat('b', 64), %s, 'retention')",
                   storage, kind, storage, json.dumps(body), at)  # fmt: skip
                _x(self.conn, "INSERT INTO g2_contract.semantic_head VALUES ('s1', %s, %s, '',"
                   " %s)", kind, storage, storage)  # fmt: skip
            self.conn.commit()
            self._citations[now] = tuple(sorted((use, keep)))
        return self._citations[now]

    def definition(
        self, scope: str, *, refs: tuple[str, ...] | None = None,
        barrier: bool = False, policy_epoch: int = 0, revision: int = 1,
    ) -> ScopeDefinition:  # fmt: skip
        """An operator-supplied scope definition citing ``refs`` (default: this world's fresh
        current F1/F6 decisions, ``citations``); its control basis is the snapshot of the
        scope's head at ``revision`` (a new scope's first head, or a kept scope's next head)."""
        cited = self.citations() if refs is None else refs
        return ScopeDefinition(scope, policy_epoch, f"snap:{scope}:{revision}",
                               self.clock() + timedelta(days=30), barrier, cited)  # fmt: skip

    def kept_definition(self, scope: str, **changes: Any) -> ScopeDefinition:
        """The fresh baseline of a scope RB7 keeps (the controller's own): its next head's
        basis and a policy epoch one past the current one (ADR-118 §1)."""
        epoch = self.conn.execute(
            b"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s", (scope,)
        ).fetchone()
        self.conn.rollback()
        assert epoch is not None
        revision = self.witness.head(HeadKey(self.deployment, scope))[1].revision + 1
        changes.setdefault("policy_epoch", int(epoch[0]) + 1)
        return self.definition(scope, revision=revision, **changes)

    def admission_context(
        self,
        scope: str,
        *,
        coverage: str,
        old_incarnation: str,
        next_incarnation: str,
        operation: str = READMISSION,
        available: bool = True,
        actor: str = "actor-1",
        valid_for: timedelta = timedelta(days=1),
    ) -> RequestContext:
        """A new scope's admission context: no head yet (``ABSENT_HEAD``, revision 0)."""
        data = f"complete permitted snapshot {scope} 1".encode()
        until = self.clock() + valid_for
        intended = Envelope(
            self.deployment, scope, next_incarnation, 1, secrets.token_hex(8), "ready",
            f"snap:{scope}:1", snapshot_digest(data), coverage, True, until, until, "permitted",
            "0" * 64, 0, 0,
        )  # fmt: skip
        mutation = ControlMutation(
            f"m-{secrets.token_hex(4)}", scope, actor, 0, operation,  # type: ignore[arg-type]
            "0" * 64, 0, ABSENT_HEAD, old_incarnation, next_incarnation, "approval-1",
            self.ledger,
        )  # fmt: skip
        fingerprint = request_fingerprint(mutation, intended, available)
        return RequestContext(
            replace(mutation, fingerprint=fingerprint),
            replace(intended, request_fingerprint=fingerprint), data, available,
        )  # fmt: skip

    def deployment_request(
        self,
        *,
        operation: str = "unblock",
        available: bool = True,
        scopes: tuple[str, ...] | None = None,
        old_incarnation: str = INCARNATION,
        next_incarnation: str | None = None,
        actor: str = "actor-1",
        mutation_id: str | None = None,
        valid_for: timedelta = timedelta(days=1),
        retired: tuple[str, ...] | None = None,
        definitions: tuple[ScopeDefinition, ...] | None = None,
        kept: tuple[str, ...] | None = None,
    ) -> DeploymentRequest:
        """One cross-scope request over ``scopes`` (default: the whole inventory) under one
        coverage manifest, each scope's context and the deployment head's built from the
        current direct heads. An RB7 readmission (``recover_incarnation``) retires ``retired``
        (default: the inventory without the controller's own scope, which RB7 never retires),
        admits ``scopes`` (default: one new ID per retired scope, ``<old>.<new incarnation>``)
        under fixture ``definitions`` and keeps and rebaselines ``kept`` (default: the
        controller's own scope when the deployment mirrors it; ``kept_definition``), ADR-118 §1."""
        upcoming = next_incarnation or old_incarnation
        rb7 = operation == READMISSION
        gone: tuple[str, ...] = ()
        defs: tuple[ScopeDefinition, ...] = ()
        keep: tuple[str, ...] = ()
        if rb7:
            # Never the controller's own budget scope (ADR-117 §1): it is kept (ADR-118 §1).
            inventory = tuple(s for s in self.inventory() if s != OPS_SCOPE)
            keep = tuple(s for s in self.inventory() if s == OPS_SCOPE) if kept is None else kept
            gone = inventory if retired is None else retired
            new = tuple(sorted(f"{s}.{upcoming}" for s in gone)) if scopes is None else scopes
            defs = tuple(self.definition(s) for s in new) if definitions is None else definitions
            ids = new
            if keep:  # the kept scopes join the new inventory, each with its fresh baseline;
                # given ``definitions`` replace the defaults of the scopes they name
                ids = tuple(sorted({*new, *keep}))
                fresh = {s: self.definition(s) for s in new}
                fresh.update({k: self.kept_definition(k) for k in keep})
                fresh.update({d.scope_id: d for d in definitions or ()})
                defs = tuple(fresh[s] for s in ids)
            manifest = readmission_manifest(self.deployment, upcoming, ids,
                                            old_incarnation=old_incarnation, retired=gone,
                                            definitions=defs, kept=keep)  # fmt: skip
        else:
            ids = self.inventory() if scopes is None else scopes
            manifest = coverage_manifest(self.deployment, upcoming, ids)
        digest = snapshot_digest(manifest)
        contexts = tuple(
            (self.admission_context if rb7 and s not in keep else self.context)(
                s,
                operation=operation,
                available=available,
                actor=actor,
                old_incarnation=old_incarnation,
                next_incarnation=upcoming,
                coverage=digest,
                valid_for=valid_for,
            )
            for s in ids
        )
        etag, head = self.witness.head(HeadKey.deployment(self.deployment))
        until = self.clock() + valid_for
        intended = replace(
            head, revision=head.revision + 1, phase="ready", incarnation=upcoming,
            mutation_nonce=secrets.token_hex(8), snapshot_ref=f"manifest:{digest}",
            snapshot_digest=digest, coverage_manifest_digest=digest, coverage_complete=True,
            record_permission="permitted", valid_until=until, retention_until=until,
        )  # fmt: skip
        mutation = ControlMutation(
            mutation_id or f"dm-{secrets.token_hex(4)}", DEPLOYMENT_SCOPE, actor, 0, operation,  # type: ignore[arg-type]
            "0" * 64, head.revision, etag, old_incarnation, upcoming, "approval-1", self.ledger,
        )  # fmt: skip
        fingerprint = request_fingerprint(mutation, intended, available)
        deployment = RequestContext(
            replace(mutation, fingerprint=fingerprint),
            replace(intended, request_fingerprint=fingerprint), manifest, available,
        )  # fmt: skip
        return DeploymentRequest(deployment, contexts, gone, defs, keep)

    def exclusive(self, conn: Connection) -> ControlSession:
        return ControlSession(conn, self.deployment, exclusive=True).open()

    def released(self, conn: Connection, scope: str) -> bool:
        """Whether the real release gate releases ``scope`` now (inside a transaction)."""
        gate = self.gate(conn, scope)
        with conn.transaction():
            return gate.available("t1", self.clock())

    def session(self, conn: Connection, scope: str) -> ControlSession:
        return ControlSession(conn, self.deployment, scope_id=scope).open()

    def gate(self, conn: Connection, scope: str, **changes: Any) -> ReleaseGate:
        args: dict[str, Any] = {
            "deployment_id": self.deployment, "scope_id": scope, "controller_identity": IDENTITY,
            "clock": self.clock, "clock_uncertainty": timedelta(seconds=1),
        }  # fmt: skip
        args.update(changes)
        return ReleaseGate(conn, self.witness.reader(), **args)


def row(conn: Connection, query: str, *params: object) -> Any:
    found = conn.execute(query.encode(), params or None).fetchone()
    conn.rollback()
    return None if found is None else (found[0] if len(found) == 1 else tuple(found))


def scope_state(conn: Connection, scope: str) -> Any:
    """(control_available, mirror pending, prepare, settled, open intent phase or None)."""
    return row(
        conn,
        "SELECT s.control_available, m.pending, m.prepare_generation, m.settled_generation,"
        " (SELECT phase FROM j1_contract.control_intent c WHERE c.scope_id=s.scope_id"
        "  AND c.phase NOT IN ('completed','blocked'))"
        " FROM g2_contract.control_scope s JOIN j1_contract.control_mirror m USING (scope_id)"
        " WHERE s.scope_id=%s",
        scope,
    )


# The test controller role of each seeded database (``controller_role``).
_CONTROLLER_ROLES: dict[str, str] = {}


def controller_role(database: RowSecurityDb) -> str:
    """The role the controller's connections act as on a database ``seed_control_database``
    seeded: a member of the bound writer (its fixture grants) with BYPASSRLS and never a
    superuser, so RB7's control-only check sees every row of every row-security table and can
    prove the kept scope control-only (ADR-119 §7; the operational role's grant is D-OPS01-7)."""
    return _CONTROLLER_ROLES[database.name]


def seed_control_database(pg_cluster: PgCluster, database: RowSecurityDb) -> RowSecurityDb:
    """Fixture grants for the bound writer on a throwaway row-security database (production
    grants stay with the operational owner, D-AMEND01-2), tenant t1, the operations scope and
    the test controller role (``controller_role``)."""
    writer = sql.Identifier(database.binding.role("validated_writer"))
    controller = pg_cluster.role("ops01_controller", attributes="NOLOGIN NOSUPERUSER BYPASSRLS")
    pg_cluster.admin_execute(sql.SQL("GRANT {} TO {}").format(writer, sql.Identifier(controller)))
    _CONTROLLER_ROLES[database.name] = controller
    with pg_cluster.role_conn(database.name, None) as admin:
        admin.execute(
            sql.SQL("GRANT USAGE ON SCHEMA g2_contract, j1_contract TO {}").format(writer)
        )
        admin.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA"
                " g2_contract, j1_contract TO {}"
            ).format(writer)
        )
        # Read-only on every other installed schema: RB7 proves the kept scope control-only
        # over every scope-keyed column it can read (ADR-119 §2; an unreadable one refuses).
        others = admin.execute(
            b"SELECT nspname FROM pg_namespace WHERE nspname <> 'information_schema'"
            b" AND nspname NOT LIKE 'pg\\_%' AND nspname NOT IN ('g2_contract', 'j1_contract')"
            b" ORDER BY nspname"
        ).fetchall()
        for (schema,) in others:
            name = sql.Identifier(schema)
            admin.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(name, writer))
            admin.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(name, writer)
            )
        admin.commit()
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        rows = CoreContractRows(conn, integrated=True)
        rows.scope(OPS_SCOPE)
        far = "2999-01-01T00:00:00Z"
        cited: tuple[tuple[str, str, dict[str, object]], ...] = (
            (CITED_USE, "F1.UseEvaluation", {"id": CITED_USE, "result": "permit",
                                             "valid_until": far}),
            (CITED_RETENTION, "F6.RetentionDisposition", {"kind": "RetentionDisposition",
                                                          "decision": "retain",
                                                          "hard_expiry": None}),
        )  # fmt: skip
        for storage, kind, body in cited:
            rows.validated_record(storage, kind, body=body)
            conn.execute(
                b"INSERT INTO g2_contract.semantic_head VALUES (%s, %s, %s, '', %s)",
                (rows.SCOPE, kind, storage, storage),
            )
        conn.execute(
            b"UPDATE g2_contract.control_scope SET control_available=true,"
            b" barrier_installed=false WHERE scope_id=%s",
            (OPS_SCOPE,),
        )
        conn.commit()
    return database


def mirror_controller_scope(w: ControlWorld, conn: Connection) -> None:
    """Make the controller's own scope part of ``w``'s inventory with a ready head (RB7 then
    keeps and rebaselines it); one deployment per database mirrors it."""
    head = w.witness.head(HeadKey(w.deployment, w.scopes[0]))[1]
    w.witness.put(replace(head, scope_id=OPS_SCOPE, mutation_nonce="n-ops"))
    conn.execute(
        b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, %s, 'n-ops', %s, %s, false,"
        b" 0, 0)",
        (OPS_SCOPE, w.deployment, INCARNATION, head.revision, head.snapshot_digest,
         head.coverage_manifest_digest),
    )  # fmt: skip
    conn.commit()


def refusal_code(run: Callable[[], object]) -> str:
    """``ok:<result>`` or the controller's refusal code (anything else propagates)."""
    try:
        return f"ok:{run()}"
    except ControlRefusal as refusal:
        return refusal.code


__all__ = [
    "CITED",
    "CITED_RETENTION",
    "CITED_USE",
    "AvailableWitness",
    "Clock",
    "ControlWorld",
    "InProcessWitness",
    "controller_role",
    "mirror_controller_scope",
    "refusal_code",
    "row",
    "scope_state",
    "seed_control_database",
]
