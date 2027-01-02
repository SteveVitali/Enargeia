"""Reads of the sole native occurrence registry, the accepted V2 batch membership and the
registered source-record types, inside the caller's transaction.

``g2_contract.native_occurrence`` is the one tuple registry (D201 §4.4): a tuple resolves to one
``source_record_id`` and one storage row; nothing here keeps a second index. Batches and
observations are the native acceptance owner's rows (``engine_p2.native_batch``,
``native_batch_member``, ``native_observation``), read by exact identity only. Every batch and
observation read is bounded by the scopes the change may read: a batch or observation outside them
answers as absent, never as existing elsewhere.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

import psycopg

from .documents import Seed

Connection = psycopg.Connection[Any]


@dataclass(frozen=True, slots=True)
class Occurrence:
    """One registered occurrence: its handle id, storage row, continuity and record type."""

    source_record_id: str
    storage_id: str
    continuity: str
    record_type: str
    scope_id: str
    knowledge_sequence: int


@dataclass(frozen=True, slots=True)
class Member:
    """An accepted V2 batch member: the batch's scope and the batch and observation bodies."""

    batch_scope: str
    batch: dict[str, Any]
    observation: dict[str, Any]


_OCCURRENCE = (
    "SELECT o.source_record_id, o.storage_id, o.continuity, v.record_type, v.scope_id,"
    " v.knowledge_sequence FROM g2_contract.native_occurrence o"
    " JOIN g2_contract.validated_record v ON v.storage_id = o.storage_id"
)


def _occurrence(row: tuple[Any, ...] | None) -> Occurrence | None:
    return None if row is None else Occurrence(*row)


def occurrence_of_tuple(conn: Connection, seed: Seed) -> Occurrence | None:
    """The registered occurrence of ``seed``'s exact tuple, locked for share."""
    row = conn.execute(
        (
            _OCCURRENCE + " WHERE o.resource_id = %s AND o.resource_epoch = %s"
            " AND o.namespace = %s AND o.record_kind = %s AND o.native_key_fields = %s::text[]"
            " AND o.native_key_values = %s::text[] AND o.occurrence_discriminator = %s"
            " FOR SHARE OF o"
        ).encode(),
        seed.occurrence,
    ).fetchone()
    return _occurrence(row)


def occurrence_of_id(conn: Connection, source_record_id: str) -> Occurrence | None:
    row = conn.execute(
        (_OCCURRENCE + " WHERE o.source_record_id = %s FOR SHARE OF o").encode(),
        (source_record_id,),
    ).fetchone()
    return _occurrence(row)


def member(
    conn: Connection, batch_id: str, observation_id: str, readable: Collection[str]
) -> Member | None:
    """The accepted member ``(batch, observation)`` when both its batch and its observation are
    stored in scopes the change may read (either elsewhere: absent, never existing elsewhere)."""
    row = conn.execute(
        b"SELECT b.scope_id, o.scope_id, b.body, o.body FROM engine_p2.native_batch_member m"
        b" JOIN engine_p2.native_batch b ON b.batch_id = m.batch_id"
        b" JOIN engine_p2.native_observation o ON o.observation_id = m.observation_id"
        b" WHERE m.batch_id = %s AND m.observation_id = %s FOR SHARE OF m",
        (batch_id, observation_id),
    ).fetchone()
    if row is None or row[0] not in readable or row[1] not in readable:
        return None
    if not isinstance(row[2], dict) or not isinstance(row[3], dict):
        return None
    return Member(str(row[0]), row[2], row[3])


def observation_holders(conn: Connection, observation_id: str) -> frozenset[str]:
    """Every handle identity ``observation_id`` is already attached or subject-bound to. The
    observation row is locked first (``FOR NO KEY UPDATE``: foreign-key checks still pass), so two
    registrations of one observation are ordered: the later one waits for the earlier one's end.
    Registration runs only at SERIALIZABLE (``registration._require_serializable``), where the
    later one then fails with a serialization failure (40001) instead of reading the earlier
    one's rows as absent from its snapshot; the kernel's whole-transaction retry reads them and
    refuses it (one accepted observation is the subject of one native identity, ADR-168 §4,
    ADR-171; a REPEATABLE READ transaction would fork it, D-DATA02B-10)."""
    conn.execute(
        b"SELECT 1 FROM engine_p2.native_observation WHERE observation_id = %s FOR NO KEY UPDATE",
        (observation_id,),
    )
    rows = conn.execute(
        b"SELECT source_record_id FROM engine_p2.native_handle_attachment"
        b" WHERE observation_id = %s UNION"
        b" SELECT source_record_id FROM engine_p2.observation_subject WHERE observation_id = %s",
        (observation_id, observation_id),
    ).fetchall()
    return frozenset(str(r[0]) for r in rows)


def artifact_held(conn: Connection, kind: str, artifact_id: str, version: str) -> bool:
    """Whether a logical artifact already holds the identity (the key is global: any scope)."""
    row = conn.execute(
        b"SELECT 1 FROM engine_p2.artifact_version WHERE kind = %s AND artifact_id = %s"
        b" AND version = %s",
        (kind, artifact_id, version),
    ).fetchone()
    return row is not None


def storage_held(conn: Connection, storage_id: str) -> bool:
    row = conn.execute(
        b"SELECT 1 FROM g2_contract.validated_record WHERE storage_id = %s", (storage_id,)
    ).fetchone()
    return row is not None


def source_type_version(conn: Connection, type_id: str) -> tuple[str, ...]:
    """The registered revisions of ``type_id`` when it is a source-record type (never an entity
    type: a source handle cannot enter an entity equality view)."""
    rows = conn.execute(
        b"SELECT r.version FROM engine_p2.type_revision r"
        b" JOIN engine_p2.entity_type t ON t.type_id = r.type_id"
        b" WHERE r.type_id = %s AND t.type_class = 'source_record' ORDER BY r.version",
        (type_id,),
    ).fetchall()
    return tuple(str(r[0]) for r in rows)


def legacy_adapters(
    conn: Connection, observation_id: str, legacy_storage_id: str
) -> tuple[str, ...]:
    """Every actual ``NativeIntakeAdapterRecord`` binding a V2 observation to a legacy storage
    row (the caller refuses more than one; none is ``null``, nothing is invented)."""
    rows = conn.execute(
        b"SELECT adapter_id FROM engine_p2.native_intake_adapter"
        b" WHERE target_observation_id = %s AND legacy_storage_id = %s ORDER BY adapter_id",
        (observation_id, legacy_storage_id),
    ).fetchall()
    return tuple(str(r[0]) for r in rows)


def attached(conn: Connection, source_record_id: str, observation_id: str, batch_id: str) -> bool:
    row = conn.execute(
        b"SELECT 1 FROM engine_p2.native_handle_attachment WHERE source_record_id = %s"
        b" AND observation_id = %s AND batch_id = %s",
        (source_record_id, observation_id, batch_id),
    ).fetchone()
    return row is not None


def source_subject(conn: Connection, source_record_id: str) -> tuple[str, str, str] | None:
    row = conn.execute(
        b"SELECT registered_type, type_version, identity_scope FROM engine_p2.source_subject"
        b" WHERE source_record_id = %s",
        (source_record_id,),
    ).fetchone()
    return None if row is None else (str(row[0]), str(row[1]), str(row[2]))
