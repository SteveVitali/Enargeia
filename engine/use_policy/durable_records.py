"""The durable policy records: the part of the registry the installed schema can hold.

DEFERRALS D-FUND04-2 asks for the policy registry's records in PostgreSQL behind the same
``PolicyRegistry`` API. The installed J1/G2 schema holds four of the F1 record types as
``g2_contract.validated_record`` rows (core_base.sql:502-505): ``F1.SourceResource``,
``F1.FieldPolicy``, ``F1.AdmissionDecision`` (identity ``id+version``) and ``F1.UseEvaluation``
(identity ``id``, version key ``''``, core_base.sql:75). It holds no ``F1.LifecycleTransition``,
``F1.ExceptionCase`` or FUND04 delegation, hold or entitlement row, and no column for the
registry's own facts about a record (a decision's purpose class and recorder, a resource's
proposer). So the registry's authority stays in process and this store is its durable sink for
the records that have an installed home (ADR-132). ``UNSTORED_WRITES`` names what it cannot hold.

A ``RecordStore`` receives each accepted registry write as a ``PolicyWrite``: the records the
write created that have an installed home, in the order the write created them. The registry
commits its in-process state only after ``persist`` returns, so a write the database refuses is
refused whole. ``IN_PROCESS`` persists nothing (the fixture backend). ``DatabaseRecordStore``
writes, in one transaction (a savepoint inside the caller's open one) and under one
transaction-scoped advisory lock per registry scope:

* one ``g2_contract.commit_point`` per write, its ``sequence`` the next in the registry's control
  scope, so the commit order of every write (decisions and evaluations included) is the
  sequence order whatever the records' own timestamps say;
* one tenantless ``validated_record`` row per record (an evaluation keeps its own tenant): the
  exact original body, ``storage_revision`` 0, ``validated_at`` the recording clock, the body's
  SHA-256 over its canonical codec bytes and the F1 schema source digest as validator contract;
* a ``record_edge`` ``supersedes`` row from a decision version to the version it supersedes;
* the object's ``semantic_head`` (its current-version index), moved by compare-and-set from the
  head the registry expected: a write whose expected head is not the stored one is refused, so a
  second registry (another process, or this one after a restart) never forks a stored history.

Rows are only inserted; the store never updates or deletes a record, an edge or a commit point
(the head is the one mutable index F1 permits). Tenantless rows are writable only on the AM-02
writer path (``validated_writer``, ADR-014); the store adds no grant, role or policy, and refuses
to write tenantless records under a tenant context.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.codec import encode

from .gate import Evaluation
from .record_schemas import F1_URI, SOURCE_SHA256
from .records import aware, parse_time, thaw

# The F1 record types the installed schema holds as validated records (core_base.sql:502-505).
DURABLE_TYPES: Final = frozenset(
    {"F1.SourceResource", "F1.FieldPolicy", "F1.AdmissionDecision", "F1.UseEvaluation"}
)
# Registry writes whose records have no installed home, with the constraint that refuses them.
UNSTORED_WRITES: Final = (
    ("record_transition", "F1.LifecycleTransition: no g2_contract.schema_catalog row"),
    ("record_exception", "F1.ExceptionCase: no g2_contract.schema_catalog row"),
    ("record_delegation", "FUND04 Delegation: no schema or catalog row"),
    ("revoke_delegation", "FUND04 Delegation: no schema or catalog row"),
    ("install_hold", "FUND04 SourceHold: no schema or catalog row"),
    ("release_hold", "FUND04 SourceHold: no schema or catalog row"),
    ("record_entitlement", "FUND04 CustomerEntitlement: no schema or catalog row"),
    ("revoke_entitlement", "FUND04 CustomerEntitlement: no schema or catalog row"),
)
# One advisory-lock class for every registry scope (the second key is the scope's hash).
_LOCK_CLASS: Final = 0x46_31_50_52  # "F1PR"


class StoreConflict(ValueError):
    """The database already holds a conflicting history (nothing is recorded)."""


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
    """The records one accepted registry write created, at its recording clock."""

    records: tuple[StoredRecord, ...]
    recorded_at: datetime


class RecordStore(Protocol):
    """Where the registry keeps the records of each accepted write (see the module docstring)."""

    def persist(self, write: PolicyWrite) -> None: ...


class _InProcess:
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
    no retention basis). Give it an idle connection: each write is then its own committed
    transaction before the registry commits in process. A write made while the connection is
    inside the caller's transaction is a savepoint that the caller commits or rolls back (the
    tests roll back); the registry cannot see that later outcome.
    """

    def __init__(self, conn: Any, *, scope_id: str, retention_disposition_ref: str) -> None:
        if not scope_id or not retention_disposition_ref:
            raise ValueError("a scope id and a retention disposition reference are required")
        self._conn: Final = conn
        self.scope_id: Final = scope_id
        self.retention_disposition_ref: Final = retention_disposition_ref

    # -- writes ----------------------------------------------------------------------------
    def persist(self, write: PolicyWrite) -> None:
        if write.records:
            self._write(write.records, aware(write.recorded_at), tenant_id=None)

    def record_evaluation(
        self, evaluation: Evaluation, *, retention_disposition_ref: str | None = None
    ) -> str:
        """Store one sealed evaluation as its unversioned ``F1.UseEvaluation`` row (the row's
        tenant is the evaluation's; a tenant row needs that tenant's context) and return its
        storage id. Only the exact object the evaluator sealed is stored."""
        if type(evaluation) is not Evaluation or not evaluation.sealed:
            raise ValueError("only a sealed evaluation from evaluate_use is stored")
        body = evaluation.to_json()
        record = StoredRecord("F1.UseEvaluation", evaluation.id, "", body, head=True)
        recorded = parse_time(str(body["evaluated_at"]))
        self._write(
            (record,),
            recorded,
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
    ) -> None:
        import psycopg

        conn = self._conn
        try:
            with conn.transaction():
                context = conn.execute(
                    "SELECT nullif(current_setting('app.tenant_id', true), '')"
                ).fetchone()[0]
                if context != tenant_id:
                    raise StoreConflict(
                        f"records of tenant {tenant_id!r} are not written under context {context!r}"
                    )
                conn.execute(
                    "SELECT pg_advisory_xact_lock(%s, hashtext(%s))", (_LOCK_CLASS, self.scope_id)
                )
                sequence = self._commit_point(records, recorded_at)
                for record in records:
                    self._insert(record, sequence, recorded_at, tenant_id, retention)
        except StoreConflict:
            raise
        except psycopg.errors.IntegrityError as error:
            raise StoreConflict(f"the database refuses the write: {error}") from error

    def _commit_point(self, records: tuple[StoredRecord, ...], recorded_at: datetime) -> int:
        conn = self._conn
        sequence = int(
            conn.execute(
                "SELECT coalesce(max(sequence), 0) + 1 FROM g2_contract.commit_point"
                " WHERE scope_id = %s",
                (self.scope_id,),
            ).fetchone()[0]
        )
        key = hashlib.sha256(
            encode([self.scope_id, [[r.record_type, r.object_id, r.version_key] for r in records]])
        ).hexdigest()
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

    def _move_head(self, record: StoredRecord, sid: str) -> None:
        conn = self._conn
        row = conn.execute(
            "SELECT version_key FROM g2_contract.semantic_head WHERE scope_id = %s"
            " AND record_type = %s AND object_id = %s FOR UPDATE",
            (self.scope_id, record.record_type, record.object_id),
        ).fetchone()
        stored = None if row is None else row[0]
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
    def records(self) -> tuple[PersistedRecord, ...]:
        """Every record this registry scope stored, in commit order (then write order), as the
        connection's row security shows them."""
        rows = self._conn.execute(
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


__all__ = [
    "DURABLE_TYPES",
    "IN_PROCESS",
    "UNSTORED_WRITES",
    "DatabaseRecordStore",
    "PersistedRecord",
    "PolicyWrite",
    "RecordStore",
    "StoreConflict",
    "StoredRecord",
    "body_sha256",
    "storage_id",
]
