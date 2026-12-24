"""Native handle registration: the kernel's TX-A and the handle rows at the actual commits, in one
PostgreSQL transaction.

``register_native_handles`` decodes the D201 ``CanonicalChangeProposal`` with the kernel, opens
one SERIALIZABLE transaction on the caller's idle connection, runs the kernel's ``accept_change``
with this owner's installed subtype validator (``NativeRegistrationValidator``; the kernel does
every generic check, writes the commits, group, receipt, frontiers, heads and outboxes) and then,
at each owning scope's actual positive commit, writes:

* for a new handle: the exact final ``SourceRecordHandleV2`` body as its ``g2_contract
  .validated_record`` row (``record_type`` ``D201.SourceRecordHandleV2``, ``version_key`` ''
  , ``object_id`` the handle id, scope and sequence the body's ``created_commit``, no tenant: the
  catalog registers it ``tenant_private=false``; body hash ``native-handle/1``), its one
  ``g2_contract.native_occurrence`` tuple, its ``engine_p2.native_handle_v2`` row and its
  ``engine_p2.source_subject``;
* for every seed: one immutable ``NativeHandleAttachment`` per accepted (observation, batch)
  (a logical artifact in ``engine_p2.artifact_version`` and its ``engine_p2
  .native_handle_attachment`` row) and the observation's ``engine_p2.observation_subject``
  (C202 ``NativeSubjectBinding``). A legacy F3 handle keeps its identity, storage, body and
  original ``created_commit``; no F3 or F2 row is written or relabelled.

Then it commits. Nothing semantic is written: no activation, assertion or content manifest
acceptance beyond the kernel's own record of the plan. A serialization failure or deadlock retries
the whole transaction under the same immutable proposal; a refusal rolls everything back; a
COMMIT that does not answer is the kernel's ``CommitOutcomeUnknown`` (submit the same proposal
again: its effect identity returns the original receipt, after the current gates, with no write).

The kernel's generic commit path cannot run this subtype (its validator refuses outside this
call): the kernel offers no phase after the commits are assigned in which a subtype writes its
own rows, so the retry loop of ``commit_change`` is composed here around ``accept_change`` and
the handle writes (reported to the kernel owner).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    Acceptance,
    CommitOutcomeUnknown,
    CommitRefusal,
    CurrentGates,
    SubtypeValidators,
    accept_change,
    decode_proposal,
)
from engine.codec import CODEC_ID, D201_CONTRACTS_SHA256, D201_SCHEMA_ID, encode, parse
from engine.schemas import json_instance

from . import documents
from .validator import _ACTIVE, OPERATION, NativeRegistrationValidator, Registered, _Slot

Connection = psycopg.Connection[Any]
PRODUCER: Final = "native handles"
_RETRIED: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)


@dataclass(frozen=True, slots=True)
class Registration:
    """The accepted registration: the kernel's group acceptance and, per seed, the handle id,
    its owning commit and whether it was created (``new``) or attached to."""

    acceptance: Acceptance
    handles: tuple[tuple[str, str, int, str], ...]  # (handle id, scope, sequence, mode)


def _jsonb(value: Any) -> str:
    return encode(value).decode("utf-8")


def _x(conn: Connection, query: bytes, *params: object) -> None:
    conn.execute(query, params)


def _write(
    conn: Connection, item: Registered, cut: tuple[str, int], accepted_at: str, retention: str
) -> None:
    seed = item.seed
    binding = json_instance(parse(item.binding.encode("utf-8")))
    if not isinstance(binding, dict):  # unreachable: the validator stored an object
        raise CommitRefusal("validator_result", "unavailable", "no derive binding")
    at = datetime.fromisoformat(accepted_at)
    if item.mode == "new":
        body = documents.handle_body(seed, cut, accepted_at, binding)
        _x(
            conn,
            b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            b" body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            b" VALUES (%s, %s, %s, '', 0, NULL, %s, %s, %s::jsonb, %s, %s, %s, %s)",
            item.storage_id, documents.HANDLE_RECORD_TYPE, seed.handle_id, cut[0], cut[1],
            _jsonb(body), documents.handle_digest(body), D201_CONTRACTS_SHA256, at, retention,
        )  # fmt: skip
        _x(
            conn,
            b"INSERT INTO g2_contract.native_occurrence (source_record_id, storage_id,"
            b" resource_id, resource_epoch, namespace, record_kind, native_key_fields,"
            b" native_key_values, occurrence_discriminator, continuity)"
            b" VALUES (%s, %s, %s, %s, %s, %s, %s::text[], %s::text[], %s, %s)",
            seed.handle_id, item.storage_id, *seed.occurrence, seed.continuity,
        )  # fmt: skip
        _x(
            conn,
            b"INSERT INTO engine_p2.native_handle_v2 (source_record_id, storage_id, record_type,"
            b" version_key, scope_id, created_sequence) VALUES (%s, %s, %s, '', %s, %s)",
            seed.handle_id, item.storage_id, documents.HANDLE_RECORD_TYPE, cut[0], cut[1],
        )  # fmt: skip
    _x(
        conn,
        b"INSERT INTO engine_p2.source_subject (source_record_id, registered_type, type_version,"
        b" identity_scope) VALUES (%s, %s, %s, %s) ON CONFLICT (source_record_id) DO NOTHING",
        seed.handle_id, item.registered_type, item.type_version, item.identity_scope,
    )  # fmt: skip
    bound: set[str] = set()
    for pair in item.pairs:
        record = documents.attachment(
            handle_id=seed.handle_id, handle_owner=item.handle_owner,
            observation_id=pair.observation_id, batch=pair.batch, adapter_id=pair.adapter_id,
            cut=cut, binding=binding,
        )  # fmt: skip
        ref = record["artifact"]
        _x(
            conn,
            b"INSERT INTO engine_p2.artifact_version (scope_id, kind, artifact_id, version,"
            b" schema_uri, schema_version, body, body_object_id, digest, digest_subject,"
            b" digest_codec, producer_ref, retention_ref, recorded_at, producer)"
            b" VALUES (%s, %s, %s, %s, %s, '1', %s::jsonb, NULL, %s, %s, %s, '{}'::jsonb, %s,"
            b" %s, %s)",
            cut[0], ref["kind"], ref["id"], ref["version"], D201_SCHEMA_ID, _jsonb(record),
            ref["digest"], documents.ARTIFACT_PROFILE, CODEC_ID, retention, at, PRODUCER,
        )  # fmt: skip
        _x(
            conn,
            b"INSERT INTO engine_p2.native_handle_attachment (scope_id, artifact_kind,"
            b" attachment_id, version, source_record_id, observation_id, batch_id,"
            b" accepted_sequence) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            cut[0], ref["kind"], ref["id"], ref["version"], seed.handle_id, pair.observation_id,
            pair.batch.batch_id, cut[1],
        )  # fmt: skip
        if pair.observation_id in bound:
            continue
        bound.add(pair.observation_id)
        subject = documents.subject_binding(
            pair.observation_id, seed, pair.native_grain, item.registered_type
        )
        if subject is not None:
            _x(
                conn,
                b"INSERT INTO engine_p2.observation_subject (observation_id, source_record_id,"
                b" binding_body) VALUES (%s, %s, %s::jsonb) ON CONFLICT DO NOTHING",
                pair.observation_id, seed.handle_id, _jsonb(subject),
            )  # fmt: skip


def _accept(
    conn: Connection,
    body: Mapping[str, Any],
    tenant_id: str,
    validator: NativeRegistrationValidator,
    gates: CurrentGates,
    retention_ref: str,
) -> Registration:
    proposal = decode_proposal(body)
    validators = SubtypeValidators().with_validator(validator)
    slot = _Slot(proposal.fingerprint)
    token = _ACTIVE.set(slot)
    try:
        acceptance = accept_change(
            conn, proposal, tenant_id=tenant_id, validators=validators, gates=gates,
            retention_ref=retention_ref,
        )  # fmt: skip
    finally:
        _ACTIVE.reset(token)
    members = dict(acceptance.members)
    if acceptance.replayed:
        return Registration(acceptance, _stored(conn, acceptance))
    plan = slot.plan
    if plan is None:  # unreachable: an accepted new effect ran this owner's validator
        raise CommitRefusal("validator_result", "unavailable", "no validated registration")
    accepted_at = str(acceptance.receipt["accepted_at"])
    for item in plan.items:
        _write(conn, item, (item.scope_id, members[item.scope_id]), accepted_at, retention_ref)
    handles = tuple((i.seed.handle_id, i.scope_id, members[i.scope_id], i.mode) for i in plan.items)
    return Registration(acceptance, handles)


def _stored(conn: Connection, acceptance: Acceptance) -> tuple[tuple[str, str, int, str], ...]:
    """A replay's handles as the original registration stored them (no write)."""
    found: list[tuple[str, str, int, str]] = []
    for scope, sequence in acceptance.members:
        rows = conn.execute(
            b"SELECT DISTINCT a.source_record_id, h.source_record_id IS NOT NULL, v.record_type"
            b" FROM engine_p2.native_handle_attachment a"
            b" JOIN g2_contract.native_occurrence o ON o.source_record_id = a.source_record_id"
            b" JOIN g2_contract.validated_record v ON v.storage_id = o.storage_id"
            b" LEFT JOIN engine_p2.native_handle_v2 h ON h.source_record_id = a.source_record_id"
            b" AND h.scope_id = a.scope_id AND h.created_sequence = a.accepted_sequence"
            b" WHERE a.scope_id = %s AND a.accepted_sequence = %s ORDER BY 1",
            (scope, sequence),
        ).fetchall()
        for handle, created, record_type in rows:
            mode = (
                "new" if created else "legacy" if record_type == documents.LEGACY_RECORD_TYPE
                else "attached"
            )  # fmt: skip
            found.append((str(handle), scope, sequence, mode))
    return tuple(found)


def _precheck(body: Mapping[str, Any], validator: NativeRegistrationValidator) -> None:
    if type(validator) is not NativeRegistrationValidator:
        raise CommitRefusal("subtype_unavailable", "unavailable", "not the native validator")
    effect = body.get("effect") if isinstance(body, Mapping) else None
    if not isinstance(effect, Mapping) or effect.get("requested_operation") != OPERATION:
        raise CommitRefusal("subtype_unsupported", "invalid", "not a native handle registration")


def accept_registration(
    conn: Connection,
    body: Mapping[str, Any],
    *,
    tenant_id: str,
    validator: NativeRegistrationValidator,
    gates: CurrentGates,
    retention_ref: str,
) -> Registration:
    """The registration inside the caller's open transaction, in its own savepoint: a refusal
    (the kernel's or a competing registration's unique tuple) leaves nothing behind in the
    caller's transaction. The caller commits."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise CommitRefusal("transaction_required", "unavailable", "run inside the transaction")
    _precheck(body, validator)
    try:
        with conn.transaction():
            return _accept(conn, body, tenant_id, validator, gates, retention_ref)
    except psycopg.errors.UniqueViolation:
        # A competing registration took the tuple or the identity: replan, never overwrite.
        raise CommitRefusal("tuple_collision", "conflict", "replan the registration") from None


def register_native_handles(
    conn: Connection,
    body: Mapping[str, Any],
    *,
    tenant_id: str,
    validator: NativeRegistrationValidator,
    gates: CurrentGates,
    retention_ref: str,
    attempts: int = 3,
) -> Registration:
    """Register the plan of ``body`` atomically on the idle ``conn`` in its own SERIALIZABLE
    transaction, committed (module docstring)."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        raise CommitRefusal("connection_busy", "unavailable", "the connection is not idle")
    _precheck(body, validator)
    for _ in range(attempts):
        try:
            conn.execute(b"BEGIN ISOLATION LEVEL SERIALIZABLE")
            registration = accept_registration(
                conn, body, tenant_id=tenant_id, validator=validator, gates=gates,
                retention_ref=retention_ref,
            )  # fmt: skip
        except _RETRIED:
            conn.rollback()
            continue
        except BaseException:
            conn.rollback()
            raise
        try:
            conn.commit()
        except _RETRIED:
            conn.rollback()
            continue
        except psycopg.Error as error:
            raise CommitOutcomeUnknown(str(error)) from error
        return registration
    raise CommitRefusal("serialization_exhausted", "unavailable", "retry the same proposal")
