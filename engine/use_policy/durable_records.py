"""The durable policy records: every registry write, restart-safe and never forked.

DEFERRALS D-FUND04-2 asks for the policy registry's records in PostgreSQL behind the same
``PolicyRegistry`` API. The installed J1/G2 schema holds four of the F1 record types as
``g2_contract.validated_record`` rows (core_base.sql:502-505): ``F1.SourceResource``,
``F1.FieldPolicy``, ``F1.AdmissionDecision`` (identity ``id+version``) and ``F1.UseEvaluation``
(identity ``id``, version key ``''``, core_base.sql:75) (ADR-132). It holds no
``F1.LifecycleTransition``, ``F1.ExceptionCase``, delegation, hold, entitlement or source
identity and no column for the registry's own facts about a record, so operator decision B71
gave those a separate home: the policy-registry schema's append-only journal
(``engine.database.policy_registry``, ADR-219), one row per accepted write holding the write's
``RegistryFact``. The registry is rebuilt from the journal (``PolicyRegistry.load``);
``UNSTORED_WRITES`` is now empty.

A ``RecordStore`` receives each accepted registry write as a ``PolicyWrite``: its fact and epoch
and the records the write created that have a core home, in the order the write created them.
The registry commits its in-process state only after ``persist`` returns, so a write the database
refuses is refused whole. ``IN_PROCESS`` persists nothing (the fixture backend).
``DatabaseRecordStore`` checks each record's body against its F1 type and identity and the fact
against its records, then writes, in one transaction:

* one ``g2_contract.commit_point`` per write that stores a core record, its ``sequence``
  allocated by advancing the registry control scope's ``knowledge_high_water`` (the row lock
  serializes every writer of the scope), so the commit order of those writes (decisions and
  evaluations included) is the sequence order whatever the records' own timestamps say;
* one ``policy_registry.registry_write`` row: the fact at the write's epoch, naming the previous
  epoch (so the journal is contiguous) and, for a record with a core home, its storage id and
  commit point (the journal's epoch orders every write, journal-only ones included). The
  epoch is the journal's primary key with the scope, so a registry that is behind the journal
  (another process wrote) is refused: it ``refresh``es and judges again;
* one tenantless ``validated_record`` row per record (an evaluation keeps its own tenant): the
  exact original body, ``storage_revision`` 0, ``validated_at`` the recording clock, the body's
  SHA-256 over its canonical codec bytes and the F1 schema source digest as validator contract;
* a ``record_edge`` ``supersedes`` row from a decision version to the version it supersedes;
* the object's ``semantic_head`` (its current-version index), moved by compare-and-set from the
  head the registry expected: a write whose expected head is not the stored one is refused, so a
  second registry (another process, or this one after a restart) never forks a stored history.
  Record identity is database-wide while the head table is keyed per scope, so the head is
  looked up across every scope under a transaction advisory lock on the object's identity
  (``HEAD_LOCK_CLASS``): an object current in another registry scope is refused, never given a
  second current version (ADR-133 §7).

Rows are only inserted; the store never updates or deletes a record, an edge, a commit point or a
journal row (the head is the one mutable index F1 permits; the scope's high-water mark only
advances). ``writes_after(epoch)`` reads the journal back in epoch order, re-checking each row's
body digest and, for a core record, that the stored record has the same body.
Tenantless rows are writable only on the AM-02 writer path (``validated_writer``, ADR-014); the
store adds no grant, role or policy, and refuses to write tenantless records under a tenant
context.

Outcomes: a write the database refuses before its commit is a ``StoreConflict`` (a history or
identity conflict, or a deadlock abort between two scopes' writers: ADR-134 §6) or a
``StoreUnavailable`` (anything else, a lock not granted within ``LOCK_WAIT`` included: the caller
may make the same write again), and nothing is stored. A write whose commit outcome is
unknown (an error after the last statement) is a ``StoreUnavailable`` with ``unknown`` set: the
store refuses every later write, and the registry stops serving policy. Any other interruption
propagates unchanged; ``last_outcome_unknown`` says whether it came after the last statement (a
``KeyboardInterrupt`` at COMMIT: the store is broken and the registry fails closed) or before
any write could be stored (nothing stored: the registry keeps serving, ADR-134 §6).
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final, Protocol

from engine.codec import encode

from .gate import Evaluation
from .record_schemas import F1_URI, SOURCE_SHA256
from .records import AdmissionDecision, FieldPolicy, SourceResource, aware, parse_time, thaw
from .registry_facts import RegistryFact

if TYPE_CHECKING:
    import psycopg

    Connection = psycopg.Connection[Any]

# The advisory lock class of an object's head (the two-key form; the second key is the object's
# identity hash): serializes head moves of one object across every registry scope (ADR-133 §7).
HEAD_LOCK_CLASS: Final = 0x504F4C48  # "POLH"
# How long a write waits for any one lock before it is refused, unless its connection sets a bound
# of its own. A write may wait for more than one, and queued writes each have it (ADR-269 §2). The
# registry's lock is held meanwhile, and a caller that holds the scope's row may be waiting for that
# lock: PostgreSQL sees one of the two waits (ADR-268 §1).
LOCK_WAIT: Final = "5s"

# The F1 record types the installed schema holds as validated records (core_base.sql:502-505).
DURABLE_TYPES: Final = frozenset(
    {"F1.SourceResource", "F1.FieldPolicy", "F1.AdmissionDecision", "F1.UseEvaluation"}
)
# Registry writes with no durable home: none since the policy-registry journal (B71, ADR-219).
UNSTORED_WRITES: Final[tuple[tuple[str, str], ...]] = ()
# The journal every registry write is kept in (``engine.database.policy_registry``).
JOURNAL: Final = "policy_registry.registry_write"
# The F1 view that checks a versioned record's body (the evaluation row comes only from a seal).
_VIEWS: Final[
    Mapping[str, Callable[[Mapping[str, Any]], SourceResource | FieldPolicy | AdmissionDecision]]
] = MappingProxyType(
    {
        "F1.SourceResource": SourceResource.from_json,
        "F1.FieldPolicy": FieldPolicy.from_json,
        "F1.AdmissionDecision": AdmissionDecision.from_json,
    }
)


class StoreConflict(ValueError):
    """The database already holds a conflicting history, or the record is not what it claims
    (nothing is recorded)."""


class StoreUnavailable(RuntimeError):
    """The store could not write. ``unknown``: the commit outcome is unknown (the write may be
    stored), so the store refuses every later write."""

    def __init__(self, message: str, *, unknown: bool) -> None:
        super().__init__(message)
        self.unknown = unknown


class TenantContextRefused(StoreUnavailable):
    """The journal is read only outside a tenant context: its row security shows a tenant
    context no rows, so a read there would be an empty journal (ADR-222 §2). Nothing is read."""

    def __init__(self, context: str) -> None:
        super().__init__(
            f"the policy-registry journal is not read under tenant context {context!r}",
            unknown=False,
        )
        self.context = context


class JournalReaderRefused(StoreUnavailable):
    """The connection's role is not one row security lets read the whole journal: the
    journal's own SELECT policy names the validated writer, so any other role that is neither a
    superuser nor ``BYPASSRLS`` (the table owner under forced row security, a tenant role) sees
    no rows, and a read there would be an empty journal (ADR-223 §4). Nothing is read."""

    def __init__(self, current_user: str, session_user: str) -> None:
        super().__init__(
            f"the policy-registry journal is not read as {current_user!r} (session"
            f" {session_user!r}): row security shows that role none of it",
            unknown=False,
        )
        self.current_user, self.session_user = current_user, session_user


@dataclass(frozen=True, slots=True)
class StoredRecord:
    """One record a registry write created, as the store keeps it.

    ``head`` says whether the record becomes its object's current version; ``expected_head`` is
    the version key the registry holds current for that object before the write (``None``: no
    current version). ``supersedes`` is the version key the record supersedes, if any.
    """

    record_type: str
    object_id: str
    version_key: str
    body: Mapping[str, Any]
    head: bool = False
    expected_head: str | None = None
    supersedes: str | None = None

    def __post_init__(self) -> None:
        if self.record_type not in DURABLE_TYPES:
            raise ValueError(f"{self.record_type!r} has no installed record home")
        if self.record_type == "F1.UseEvaluation" and self.version_key != "":
            raise ValueError("an F1.UseEvaluation row is unversioned (version key '')")
        if self.record_type != "F1.UseEvaluation" and self.version_key == "":
            raise ValueError(f"{self.record_type} is versioned (id+version)")


@dataclass(frozen=True, slots=True)
class PolicyWrite:
    """One accepted registry write at its recording clock: its fact and the epoch it commits
    (every registry write has both), and the records it created that have a core home. A write
    without a fact stores only its records (no registry epoch; a direct store use)."""

    records: tuple[StoredRecord, ...]
    recorded_at: datetime
    fact: RegistryFact | None = None
    epoch: int | None = None

    def __post_init__(self) -> None:
        if (self.fact is None) != (self.epoch is None):
            raise ValueError("a registry write carries both its fact and its epoch")
        if self.epoch is not None and (type(self.epoch) is not int or self.epoch < 1):
            raise ValueError("a registry write's epoch is a positive integer")


class RecordStore(Protocol):
    """Where the registry keeps the records of each accepted write (see the module docstring).

    ``last_outcome_unknown`` is ``False`` only when the store knows its last ``persist`` that
    raised stored nothing; a store that cannot say so leaves it ``True`` (or omits it), and the
    registry then fails closed on any exception that is not a store refusal."""

    last_outcome_unknown: bool

    def persist(self, write: PolicyWrite) -> None: ...


class _InProcess:
    last_outcome_unknown = False

    def persist(self, write: PolicyWrite) -> None:
        return None


IN_PROCESS: Final[RecordStore] = _InProcess()


def storage_id(record_type: str, object_id: str, version_key: str) -> str:
    """The deterministic storage id of one record version: a second write of the same version
    meets the primary key."""
    subject = encode([record_type, object_id, version_key])
    return "policy-record:" + hashlib.sha256(subject).hexdigest()


def body_sha256(body: Mapping[str, Any]) -> str:
    """SHA-256 of the body's canonical codec bytes (the bytes stored as ``body``)."""
    return hashlib.sha256(encode(thaw(body))).hexdigest()


@dataclass(frozen=True, slots=True)
class PersistedRecord:
    """One stored record as a later reader sees it (``sequence``: its write's commit order)."""

    record_type: str
    object_id: str
    version_key: str
    tenant_id: str | None
    body: Mapping[str, Any]
    sequence: int
    validated_at: datetime
    supersedes: str | None
    current: bool


class DatabaseRecordStore:
    """The PostgreSQL sink (see the module docstring).

    ``conn`` is a psycopg connection acting as the validated writer; ``scope_id`` names the
    registry's existing ``g2_contract.control_scope``; ``retention_disposition_ref`` is the
    caller-supplied F6 disposition reference every policy record row carries (the store infers
    no retention basis). Each write is its own committed transaction, so the connection must be
    idle when a write starts; ``nested=True`` instead makes each write a savepoint of the caller's
    open transaction, which the caller commits or rolls back (the tests roll back) and the
    registry cannot see.
    """

    def __init__(
        self,
        conn: Connection,
        *,
        scope_id: str,
        retention_disposition_ref: str,
        nested: bool = False,
    ) -> None:
        if not scope_id or not retention_disposition_ref:
            raise ValueError("a scope id and a retention disposition reference are required")
        self._conn: Final = conn
        self.scope_id: Final = scope_id
        self.retention_disposition_ref: Final = retention_disposition_ref
        self._nested: Final = nested
        self._broken = False
        self.last_outcome_unknown = False
        # One transaction at a time on the one connection, whichever thread calls (ADR-223 §1).
        self._lock = threading.RLock()

    @property
    def connection(self) -> Connection:
        """The connection this store writes and reads through."""
        return self._conn

    # -- writes ----------------------------------------------------------------------------
    def persist(self, write: PolicyWrite) -> None:
        self.last_outcome_unknown = False
        if not write.records and write.fact is None:
            return
        for record in write.records:
            _check(record)
        journal = None
        if write.fact is not None:
            assert write.epoch is not None  # PolicyWrite requires both
            journal = (write.fact, write.epoch, _fact_record(write.fact, write.records))
        self._write(write.records, aware(write.recorded_at), tenant_id=None, journal=journal)

    def record_evaluation(
        self, evaluation: Evaluation, *, retention_disposition_ref: str | None = None
    ) -> str:
        """Store one sealed evaluation as its unversioned ``F1.UseEvaluation`` row (the row's
        tenant is the evaluation's; a tenant row needs that tenant's context; ``validated_at`` is
        its ``evaluated_at``) and return its storage id. Only the exact object the evaluator
        sealed is stored."""
        if type(evaluation) is not Evaluation or not evaluation.sealed:
            raise ValueError("only a sealed evaluation from evaluate_use is stored")
        body = evaluation.to_json()
        record = StoredRecord("F1.UseEvaluation", evaluation.id, "", body, head=True)
        self._write(
            (record,),
            parse_time(str(body["evaluated_at"])),
            tenant_id=evaluation.tenant_id,
            retention=retention_disposition_ref or self.retention_disposition_ref,
        )
        return storage_id(record.record_type, record.object_id, "")

    def _write(
        self,
        records: tuple[StoredRecord, ...],
        recorded_at: datetime,
        *,
        tenant_id: str | None,
        retention: str | None = None,
        journal: tuple[RegistryFact, int, StoredRecord | None] | None = None,
    ) -> None:
        with self._lock:
            self._write_held(records, recorded_at, tenant_id, retention, journal)

    def _write_held(
        self,
        records: tuple[StoredRecord, ...],
        recorded_at: datetime,
        tenant_id: str | None,
        retention: str | None,
        journal: tuple[RegistryFact, int, StoredRecord | None] | None,
    ) -> None:
        import psycopg
        from psycopg.pq import TransactionStatus

        if self._broken:
            raise StoreUnavailable("an earlier write's outcome is unknown", unknown=True)
        conn = self._conn
        idle = conn.info.transaction_status == TransactionStatus.IDLE
        if idle == self._nested:
            state = "idle" if idle else "inside a transaction"
            raise StoreUnavailable(f"the connection is {state}", unknown=False)
        written = False
        self.last_outcome_unknown = False
        try:
            with conn.transaction():
                bound = self._bound_lock_waits()
                setting = conn.execute(
                    "SELECT nullif(current_setting('app.tenant_id', true), '')"
                ).fetchone()
                context = None if setting is None else setting[0]
                if context != tenant_id:
                    raise StoreConflict(
                        f"records of tenant {tenant_id!r} are not written under context {context!r}"
                    )
                if journal is not None:
                    self._require_journal_epoch(journal[1])
                # A commit point orders the core records; a journal-only write has none (the
                # journal's epoch orders every write).
                sequence = self._commit_point(records, journal) if records else None
                for record in records:
                    assert sequence is not None
                    self._insert(record, sequence, recorded_at, tenant_id, retention)
                if journal is not None:
                    self._journal(*journal, sequence)
                # The caller's own bound again: a nested write shares the caller's transaction.
                conn.execute("SELECT set_config('lock_timeout', %s, true)", (bound,))
                written = True
        except StoreConflict:
            raise
        except psycopg.errors.IntegrityError as error:
            # Refused by a constraint, at a statement or at the commit: nothing is stored.
            raise StoreConflict(f"the database refuses the write: {error}") from error
        except psycopg.Error as error:
            if written and not self._nested:
                self._broken = True
                self.last_outcome_unknown = True
                raise StoreUnavailable(f"commit outcome unknown: {error}", unknown=True) from error
            if isinstance(error, psycopg.errors.DeadlockDetected):
                # Two scopes' writers took two objects' locks in opposite order; this one was
                # aborted and rolled back, so nothing is stored (ADR-134 §6).
                raise StoreConflict(f"a concurrent write conflicts: {error}") from error
            raise StoreUnavailable(f"the write failed: {error}", unknown=False) from error
        except BaseException:
            # Interrupted after the last statement (at COMMIT, or a savepoint the caller's
            # transaction may still commit): the outcome is unknown. Before it nothing is stored.
            self.last_outcome_unknown = written
            if written and not self._nested:
                self._broken = True
            raise

    def _bound_lock_waits(self) -> str:
        """Bound this transaction's lock waits by ``LOCK_WAIT`` where its connection sets no
        bound, and return the setting found."""
        row = self._conn.execute("SELECT current_setting('lock_timeout')").fetchone()
        found = "0" if row is None else str(row[0])
        if found == "0":
            self._conn.execute("SELECT set_config('lock_timeout', %s, true)", (LOCK_WAIT,))
        return found

    def _commit_point(
        self,
        records: tuple[StoredRecord, ...],
        journal: tuple[RegistryFact, int, StoredRecord | None] | None,
    ) -> int:
        conn = self._conn
        row = conn.execute(
            "UPDATE g2_contract.control_scope SET knowledge_high_water = knowledge_high_water + 1"
            " WHERE scope_id = %s RETURNING knowledge_high_water",
            (self.scope_id,),
        ).fetchone()
        if row is None:
            raise StoreConflict(f"no control scope {self.scope_id!r}")
        sequence = int(row[0])
        written: list[Any] = [[r.record_type, r.object_id, r.version_key] for r in records]
        if journal is not None:
            fact, epoch, _ = journal
            written.append(["epoch", epoch, fact.kind, fact.object_id, fact.version_key])
        key = hashlib.sha256(encode([self.scope_id, written])).hexdigest()
        conn.execute(
            "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            " clock_basis, transaction_acknowledged_at, visibility_observed_at,"
            " visibility_evidence, acknowledgement_state, effect_key)"
            " VALUES (%s, %s, %s, clock_timestamp(),"
            " 'measured_acceptance_point_inside_successful_transaction', NULL, NULL,"
            " 'unresolved', 'unknown', %s)",
            (self.scope_id, sequence, f"policy-commit:{key}", f"policy-write:{key}"),
        )
        return sequence

    def _insert(
        self,
        record: StoredRecord,
        sequence: int,
        recorded_at: datetime,
        tenant_id: str | None,
        retention: str | None,
    ) -> None:
        conn = self._conn
        sid = storage_id(record.record_type, record.object_id, record.version_key)
        body = thaw(record.body)
        conn.execute(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " VALUES (%s, %s, %s, %s, 0, %s, %s, %s, %s::jsonb, %s, %s, %s, %s)",
            (
                sid, record.record_type, record.object_id, record.version_key, tenant_id,
                self.scope_id, sequence, encode(body).decode(), body_sha256(record.body),
                SOURCE_SHA256[F1_URI], recorded_at, retention or self.retention_disposition_ref,
            ),
        )  # fmt: skip
        if record.supersedes is not None:
            parent = storage_id(record.record_type, record.object_id, record.supersedes)
            conn.execute(
                "INSERT INTO g2_contract.record_edge (child_storage_id, parent_storage_id, role)"
                " VALUES (%s, %s, 'supersedes')",
                (sid, parent),
            )
        if record.head:
            self._move_head(record, sid)

    def _require_journal_epoch(self, epoch: int) -> None:
        """Serialize the scope's writers (the control scope's row lock, held to the end of the
        write) and refuse a write whose epoch is not the journal's next: the registry is behind
        the store (another registry wrote) and must ``refresh`` before it judges again."""
        conn = self._conn
        row = conn.execute(
            "SELECT 1 FROM g2_contract.control_scope WHERE scope_id = %s FOR UPDATE",
            (self.scope_id,),
        ).fetchone()
        if row is None:
            raise StoreConflict(f"no control scope {self.scope_id!r}")
        (last,) = conn.execute(
            f"SELECT coalesce(max(epoch), 0) FROM {JOURNAL} WHERE scope_id = %s",
            (self.scope_id,),
        ).fetchone() or (0,)
        if int(last) != epoch - 1:
            raise StoreConflict(
                f"the registry writes epoch {epoch} but the journal of scope {self.scope_id!r}"
                f" is at epoch {last}: refresh the registry from the store"
            )

    def _journal(
        self, fact: RegistryFact, epoch: int, record: StoredRecord | None, sequence: int | None
    ) -> None:
        sid = None if record is None else storage_id(record.record_type, record.object_id,
                                                     record.version_key)  # fmt: skip
        self._conn.execute(
            f"INSERT INTO {JOURNAL} (scope_id, epoch, previous_epoch, record_kind, object_id,"
            " version_key, body, body_sha256, storage_id, knowledge_sequence, actor,"
            " purpose_class, reviewer, recorded_at)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s)",
            (
                self.scope_id, epoch, None if epoch == 1 else epoch - 1, fact.kind,
                fact.object_id, fact.version_key, encode(thaw(fact.body)).decode(),
                body_sha256(fact.body), sid, sequence, fact.actor, fact.purpose_class,
                fact.reviewer, fact.recorded_at,
            ),
        )  # fmt: skip

    def _move_head(self, record: StoredRecord, sid: str) -> None:
        conn = self._conn
        conn.execute(
            "SELECT pg_advisory_xact_lock(%s, hashtext(%s))",
            (HEAD_LOCK_CLASS, f"{record.record_type}\n{record.object_id}"),
        )
        rows = conn.execute(
            "SELECT scope_id, version_key FROM g2_contract.semantic_head WHERE"
            " record_type = %s AND object_id = %s FOR UPDATE",
            (record.record_type, record.object_id),
        ).fetchall()
        elsewhere = sorted(str(r[0]) for r in rows if r[0] != self.scope_id)
        if elsewhere:
            raise StoreConflict(
                f"{record.record_type} {record.object_id!r} is current in another registry"
                f" scope ({', '.join(elsewhere)}); one object has one current version"
            )
        row = next((r for r in rows if r[0] == self.scope_id), None)
        stored = None if row is None else row[1]
        if stored != record.expected_head:
            raise StoreConflict(
                f"{record.record_type} {record.object_id!r}: the stored current version is "
                f"{stored!r}, the write expected {record.expected_head!r}"
            )
        if row is None:
            conn.execute(
                "INSERT INTO g2_contract.semantic_head (scope_id, record_type, object_id,"
                " version_key, storage_id) VALUES (%s, %s, %s, %s, %s)",
                (self.scope_id, record.record_type, record.object_id, record.version_key, sid),
            )
        else:
            conn.execute(
                "UPDATE g2_contract.semantic_head SET version_key = %s, storage_id = %s"
                " WHERE scope_id = %s AND record_type = %s AND object_id = %s",
                (record.version_key, sid, self.scope_id, record.record_type, record.object_id),
            )

    # -- reads -----------------------------------------------------------------------------
    def _refuse_tenant_context(self) -> None:
        row = self._conn.execute(
            "SELECT nullif(current_setting('app.tenant_id', true), '')"
        ).fetchone()
        if row is not None and row[0] is not None:
            raise TenantContextRefused(str(row[0]))

    def _refuse_partial_reader(self) -> None:
        """Refuse a role row security does not let read the whole journal (``JournalReader
        Refused``): the role must be named by a permissive SELECT policy of the journal (the
        installer generates exactly one, for the binding's validated writer) or be a superuser
        or ``BYPASSRLS`` role. ``current_user`` is the role row security judges."""
        row = self._conn.execute(
            "SELECT current_user::text, session_user::text,"
            " coalesce((SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r"
            "  WHERE r.rolname = current_user), false),"
            " EXISTS (SELECT 1 FROM pg_catalog.pg_policies p"
            "  WHERE p.schemaname = 'policy_registry' AND p.tablename = 'registry_write'"
            "  AND p.cmd = 'SELECT' AND p.permissive = 'PERMISSIVE'"
            "  AND current_user = ANY (p.roles))"
        ).fetchone()
        if row is None or not (row[2] is True or row[3] is True):
            current, session = (row[0], row[1]) if row is not None else ("?", "?")
            raise JournalReaderRefused(str(current), str(session))

    def _refuse_unreadable(self) -> None:
        self._refuse_tenant_context()
        self._refuse_partial_reader()

    def journal_head(self) -> int:
        """The journal's last epoch for this scope (0: empty); ``TenantContextRefused`` under a
        tenant context (the registry's freshness check, ADR-222 §2)."""
        if self._broken:
            raise StoreUnavailable("an earlier write's outcome is unknown", unknown=True)
        with self._lock, self._conn.transaction():
            self._refuse_unreadable()
            (last,) = self._conn.execute(
                f"SELECT coalesce(max(epoch), 0) FROM {JOURNAL} WHERE scope_id = %s",
                (self.scope_id,),
            ).fetchone() or (0,)
        return int(last)

    def writes_after(self, epoch: int) -> tuple[tuple[int, RegistryFact], ...]:
        """Every registry write this scope's journal keeps after ``epoch``, in epoch order.

        Each row's body must hash to its recorded digest and, for a record with a core home, the
        stored validated record must hold the same body; otherwise ``StoreConflict`` (the
        journal is not what was written) and nothing is returned. Under a tenant context it
        refuses (``TenantContextRefused``), never answering an empty journal."""
        with self._lock, self._conn.transaction():
            self._refuse_unreadable()
            rows = self._conn.execute(
                "SELECT w.epoch, w.record_kind, w.object_id, w.version_key, w.body,"
                " w.body_sha256, w.actor, w.purpose_class, w.reviewer, w.recorded_at,"
                " w.storage_id, v.body_sha256, v.record_type, v.object_id, v.version_key"
                f" FROM {JOURNAL} w LEFT JOIN g2_contract.validated_record v"
                "  ON v.storage_id = w.storage_id"
                " WHERE w.scope_id = %s AND w.epoch > %s ORDER BY w.epoch",
                (self.scope_id, epoch),
            ).fetchall()
        out: list[tuple[int, RegistryFact]] = []
        for row in rows:
            (number, kind, object_id, version_key, body, digest, actor, purpose, reviewer,
             recorded_at, sid, stored_digest, *stored_identity) = row  # fmt: skip
            if body_sha256(body) != digest:
                raise StoreConflict(f"journal epoch {number}: the body is not its digest")
            if sid is not None and (
                stored_digest != digest or stored_identity != [kind, object_id, version_key]
            ):
                raise StoreConflict(f"journal epoch {number}: the stored record differs")
            try:
                fact = RegistryFact(
                    kind, object_id, version_key, body, actor, recorded_at,
                    purpose_class=purpose, reviewer=reviewer,
                )  # fmt: skip
            except ValueError as error:
                raise StoreConflict(f"journal epoch {number}: {error}") from error
            out.append((int(number), fact))
        return tuple(out)

    def records(self) -> tuple[PersistedRecord, ...]:
        """Every record this registry scope stored, in commit order (then write order), as the
        connection's row security shows them."""
        with self._lock, self._conn.transaction():
            rows = self._read()
        return tuple(
            PersistedRecord(
                record_type=r[0],
                object_id=r[1],
                version_key=r[2],
                tenant_id=r[3],
                body=r[4],
                sequence=int(r[5]),
                validated_at=r[6],
                supersedes=r[7],
                current=bool(r[8]),
            )
            for r in rows
        )

    def _read(self) -> list[Any]:
        return self._conn.execute(
            "SELECT v.record_type, v.object_id, v.version_key, v.tenant_id, v.body,"
            " v.knowledge_sequence, v.validated_at, p.version_key,"
            " EXISTS (SELECT 1 FROM g2_contract.semantic_head h WHERE h.scope_id = v.scope_id"
            "  AND h.record_type = v.record_type AND h.object_id = v.object_id"
            "  AND h.storage_id = v.storage_id)"
            " FROM g2_contract.validated_record v"
            " LEFT JOIN g2_contract.record_edge e ON e.child_storage_id = v.storage_id"
            "  AND e.role = 'supersedes'"
            " LEFT JOIN g2_contract.validated_record p ON p.storage_id = e.parent_storage_id"
            " WHERE v.scope_id = %s AND v.storage_id LIKE 'policy-record:%%'"
            " ORDER BY v.knowledge_sequence, v.storage_id",
            (self.scope_id,),
        ).fetchall()


def _fact_record(fact: RegistryFact, records: tuple[StoredRecord, ...]) -> StoredRecord | None:
    """The record of ``records`` the fact is about: exactly one for a fact with a core home (the
    same type, identity and body), none otherwise; else ``StoreConflict``."""
    if fact.kind not in DURABLE_TYPES:
        if records:
            raise StoreConflict(f"a {fact.kind} write creates no core record")
        return None
    if len(records) != 1:
        raise StoreConflict(f"a {fact.kind} write creates exactly its own record")
    (record,) = records
    if (record.record_type, record.object_id, record.version_key) != (
        fact.kind, fact.object_id, fact.version_key,
    ) or thaw(record.body) != thaw(fact.body):  # fmt: skip
        raise StoreConflict(f"the {fact.kind} fact is not about the record it stores")
    return record


def _check(record: StoredRecord) -> None:
    """A versioned record's body is its F1 type with the identity the record claims; the
    evaluation row is stored only from a seal (``record_evaluation``)."""
    view = _VIEWS.get(record.record_type)
    if view is None:
        raise StoreConflict(f"{record.record_type} is stored only by record_evaluation")
    try:
        ref = view(thaw(record.body)).ref
    except ValueError as error:
        raise StoreConflict(f"{record.record_type} body is not its type: {error}") from error
    if (ref.id, ref.version) != (record.object_id, record.version_key):
        raise StoreConflict(
            f"{record.record_type} body is {ref.id}@{ref.version}, "
            f"not {record.object_id}@{record.version_key}"
        )


__all__ = [
    "DURABLE_TYPES",
    "HEAD_LOCK_CLASS",
    "IN_PROCESS",
    "JOURNAL",
    "UNSTORED_WRITES",
    "DatabaseRecordStore",
    "JournalReaderRefused",
    "PersistedRecord",
    "PolicyWrite",
    "RecordStore",
    "StoreConflict",
    "StoreUnavailable",
    "StoredRecord",
    "TenantContextRefused",
    "body_sha256",
    "storage_id",
]
