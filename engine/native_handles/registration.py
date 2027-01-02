"""Native handle registration: the kernel's TX-A and the handle rows at the actual commits, in one
PostgreSQL transaction.

``register_native_handles`` decodes the D201 ``CanonicalChangeProposal`` with the kernel and calls
the kernel's ``commit_change`` (its SERIALIZABLE transaction, whole-transaction retry and COMMIT
classification, never a copy; ADR-165, ADR-168) with this owner's installed subtype validator
(``NativeRegistrationValidator``, reserved ``exclusive`` to the operation; the kernel does every
generic check, writes the commits, group, receipt, frontiers, heads and outboxes) and this owner's
writes as the kernel's post-assignment phase (``then``). At each owning scope's actual positive
commit, inside the kernel's savepoint, the phase writes:

* for a new handle: the exact final ``SourceRecordHandleV2`` body as its ``g2_contract
  .validated_record`` row (``record_type`` ``D201.SourceRecordHandleV2``, ``version_key`` ''
  , ``object_id`` the handle id, scope and sequence the body's ``created_commit``, no tenant: the
  catalog registers it ``tenant_private=false``; body hash ``native-handle/1``), its one
  ``g2_contract.native_occurrence`` tuple, its ``engine_p2.native_handle_v2`` row and its
  ``engine_p2.source_subject``;
* for every seed: one immutable ``NativeHandleAttachment`` per accepted (observation, batch)
  (a logical artifact recorded through the kernel's ``store_artifact`` with this owner's producer
  provenance, and its ``engine_p2.native_handle_attachment`` row) and the observation's
  ``engine_p2.observation_subject`` (C202 ``NativeSubjectBinding``). A legacy F3 handle keeps its
  identity, storage, body and original ``created_commit``; no F3 or F2 row is written or
  relabelled.

Nothing semantic is written: no activation, assertion or content manifest acceptance beyond the
kernel's own record of the plan. A serialization failure or deadlock (in the kernel or in these
writes) retries the whole transaction under the same immutable proposal and runs the writes again;
a refusal rolls everything back; only the unique native tuple held by another identity is
``tuple_collision`` (the identity holding another tuple is ``handle_id_collision``; any other
unique violation propagates as the database error it is); a COMMIT the database refused is the
kernel's ``commit_refused`` and one that does not answer its ``CommitOutcomeUnknown`` (submit the
same proposal again: its effect identity returns the original receipt, after the current gates,
with no write, and the handles in the plan's order).

The kernel's generic commit path cannot run this subtype without these writes: the validator
refuses any caller but this owner's registration (``native_registration_owner_required``), and the
in-TX-A ``SubtypeValidator.apply`` phase stays DATA02C's choice (D-DATA02B-1).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    Acceptance,
    ChangeProposal,
    CommitRefusal,
    CurrentGates,
    SubtypeValidators,
    SubtypeWrites,
    accept_change,
    active_phase,
    commit_change,
    decode_proposal,
    producer_seal,
    resolve,
    store_artifact,
)
from engine.codec import D201_CONTRACTS_SHA256, VersionRef, encode, parse
from engine.schemas import json_instance

from . import documents
from .validator import (
    _ACTIVE,
    OPERATION,
    NativeRegistrationValidator,
    Registered,
    _Slot,
    install_validator,
)

Connection = psycopg.Connection[Any]
PRODUCER: Final = "native handles"
Handles = tuple[tuple[str, str, int, str], ...]
_CONSTRAINT: Final = (
    b"SELECT contype, cardinality(conkey) FROM pg_constraint"
    b" WHERE conrelid = 'g2_contract.native_occurrence'::regclass AND conname = %s"
)
_TUPLE_COLUMNS: Final = 7  # the one unique native tuple (D201 §4.4)


@dataclass(frozen=True, slots=True)
class Registration:
    """The accepted registration: the kernel's group acceptance and, per seed in the plan's order,
    the handle id, its owning commit and whether it was created (``new``) or attached to."""

    acceptance: Acceptance
    handles: Handles  # (handle id, scope, sequence, mode)


def _jsonb(value: Any) -> str:
    return encode(value).decode("utf-8")


def _x(conn: Connection, query: bytes, *params: object) -> None:
    conn.execute(query, params)


def _occurrence(conn: Connection, item: Registered) -> None:
    """The handle's one occurrence tuple; only the unique native tuple held by another identity is
    ``tuple_collision`` (a competing registration took it: replan)."""
    seed = item.seed
    try:
        with conn.transaction():
            _x(
                conn,
                b"INSERT INTO g2_contract.native_occurrence (source_record_id, storage_id,"
                b" resource_id, resource_epoch, namespace, record_kind, native_key_fields,"
                b" native_key_values, occurrence_discriminator, continuity)"
                b" VALUES (%s, %s, %s, %s, %s, %s, %s::text[], %s::text[], %s, %s)",
                seed.handle_id, item.storage_id, *seed.occurrence, seed.continuity,
            )  # fmt: skip
    except psycopg.errors.UniqueViolation as error:
        held = conn.execute(_CONSTRAINT, (error.diag.constraint_name,)).fetchone()
        if held is not None and tuple(held) == ("u", _TUPLE_COLUMNS):
            raise CommitRefusal("tuple_collision", "conflict", "replan the registration") from None
        if held is not None and held[0] == "p":
            raise CommitRefusal(
                "handle_id_collision", "conflict", "the id holds another tuple"
            ) from None
        raise


type _Writing = Callable[[Connection, _Slot], AbstractContextManager[None]]


def _attachment_writer() -> tuple[Callable[..., VersionRef], _Writing]:
    """The reserved ``NativeHandleAttachment``'s writer, holding this owner's seal in its
    closure (ADR-193 §6, ADR-194 §2): no module attribute holds the seal, and the seal stores no
    other owner's reserved kind. It writes only inside this owner's own registration flow
    (re-review MINOR-4, ADR-197 §7, ADR-200 §7): while a registration's slot is set and that
    registration's own ``then`` runs on the connection (``writing``, entered only by ``_phase``),
    inside the kernel's post-assignment phase of an acceptance this transaction assigned and
    dispatched to exactly a ``NativeRegistrationValidator``, with that validator's reference as
    the provenance; anything else (also a record or reference that is not a mapping) is
    ``artifact_kind_owned``, before the connection is touched."""
    seal = producer_seal(PRODUCER)
    running: dict[int, tuple[Connection, _Slot]] = {}

    @contextmanager
    def writing(conn: Connection, slot: _Slot) -> Iterator[None]:
        """The registration's own ``then`` on ``conn`` for ``slot`` (``_phase``)."""
        if id(conn) in running:
            raise CommitRefusal(
                "artifact_kind_owned", "forbidden", "a registration's writes are already running"
            )
        running[id(conn)] = (conn, slot)
        try:
            yield
        finally:
            del running[id(conn)]

    def own_phase(conn: Connection) -> bool:
        slot = _ACTIVE.get()
        entry = running.get(id(conn))
        return slot is not None and entry is not None and entry[0] is conn and entry[1] is slot

    def store_attachment(
        conn: Connection,
        scope_id: str,
        record: Mapping[str, Any],
        producer_ref: Mapping[str, Any],
        retention: str,
        at: datetime,
    ) -> VersionRef:
        artifact = record.get("artifact") if isinstance(record, Mapping) else None
        kind = artifact.get("kind") if isinstance(artifact, Mapping) else None
        view = active_phase(conn)
        if (
            kind != documents.ATTACHMENT_KIND
            or not own_phase(conn)
            or view is None
            or not view.in_phase
            or view.cuts is None
            or view.validator_type is not NativeRegistrationValidator
            or not isinstance(producer_ref, Mapping)
            or dict(producer_ref) != view.validator.to_json()
        ):
            raise CommitRefusal(
                "artifact_kind_owned", "forbidden",
                "only the native registration stores its attachments",
            )  # fmt: skip
        return store_artifact(
            conn, scope_id, record, producer=seal, producer_ref=producer_ref,
            retention_ref=retention, recorded_at=at,
        )  # fmt: skip

    return store_attachment, writing


_WRITER: Final = _attachment_writer()
_store_attachment: Final = _WRITER[0]
_writing: Final = _WRITER[1]


def _write(
    conn: Connection,
    item: Registered,
    cut: tuple[str, int],
    accepted_at: str,
    retention: str,
    producer_ref: Mapping[str, Any],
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
        _occurrence(conn, item)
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
        ref = _store_attachment(conn, cut[0], record, producer_ref, retention, at)
        _x(
            conn,
            b"INSERT INTO engine_p2.native_handle_attachment (scope_id, artifact_kind,"
            b" attachment_id, version, source_record_id, observation_id, batch_id,"
            b" accepted_sequence) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            cut[0], ref.kind, ref.id, ref.version, seed.handle_id, pair.observation_id,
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


def _stored(conn: Connection, proposal: ChangeProposal, acceptance: Acceptance) -> Handles:
    """A replay's handles as the original registration stored them, in the plan's order (no
    write): the registered plan is read back by its exact reference."""
    ref = proposal.references["proposed_content_manifest"]
    found = resolve(conn, ref, scopes=proposal.readable_scopes)
    if found is None:
        raise CommitRefusal("plan_unavailable", "unavailable", "the registered plan is absent")
    plan = documents.decode_plan(found.body, ref)
    cuts = set(acceptance.members)
    handles: list[tuple[str, str, int, str]] = []
    for seed in plan.seeds:
        rows = conn.execute(
            b"SELECT DISTINCT a.scope_id, a.accepted_sequence, h.source_record_id IS NOT NULL,"
            b" v.record_type FROM engine_p2.native_handle_attachment a"
            b" JOIN g2_contract.native_occurrence o ON o.source_record_id = a.source_record_id"
            b" JOIN g2_contract.validated_record v ON v.storage_id = o.storage_id"
            b" LEFT JOIN engine_p2.native_handle_v2 h ON h.source_record_id = a.source_record_id"
            b" AND h.scope_id = a.scope_id AND h.created_sequence = a.accepted_sequence"
            b" WHERE a.source_record_id = %s",
            (seed.handle_id,),
        ).fetchall()
        mine = [r for r in rows if (str(r[0]), int(r[1])) in cuts]
        if len(mine) != 1:
            raise CommitRefusal("registration_unavailable", "unavailable", seed.handle_id)
        scope, sequence, created, record_type = mine[0]
        mode = (
            "new" if created else "legacy" if record_type == documents.LEGACY_RECORD_TYPE
            else "attached"
        )  # fmt: skip
        handles.append((seed.handle_id, str(scope), int(sequence), mode))
    return tuple(handles)


def _phase(
    proposal: ChangeProposal,
    validator: NativeRegistrationValidator,
    slot: _Slot,
    retention_ref: str,
) -> SubtypeWrites[Registration]:
    """The registration's writes as the kernel's post-assignment phase (ADR-165 §1): at the
    assigned cuts after every kernel write, or, on a replay, the stored handles (no write)."""
    producer_ref = validator.identity.validator.to_json()

    def then(conn: Connection, acceptance: Acceptance) -> Registration:
        with _writing(conn, slot):  # this registration's own writes (ADR-200 §7)
            return _then(conn, acceptance)

    def _then(conn: Connection, acceptance: Acceptance) -> Registration:
        if acceptance.replayed:
            return Registration(acceptance, _stored(conn, proposal, acceptance))
        plan, slot.plan = slot.plan, None
        if plan is None or plan.fingerprint != proposal.fingerprint:
            # unreachable: an accepted new effect ran this owner's validator in this attempt
            raise CommitRefusal("validator_result", "unavailable", "no validated registration")
        members = dict(acceptance.members)
        accepted_at = str(acceptance.receipt["accepted_at"])
        for item in plan.items:
            cut = (item.scope_id, members[item.scope_id])
            _write(conn, item, cut, accepted_at, retention_ref, producer_ref)
        return Registration(
            acceptance,
            tuple((i.seed.handle_id, i.scope_id, members[i.scope_id], i.mode) for i in plan.items),
        )

    return then


def _require_serializable(conn: Connection) -> None:
    """Refuse a registration in a transaction below SERIALIZABLE (``accept_registration``). Outside
    a transaction nothing is read: the kernel refuses it (``transaction_required``)."""
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        return
    row = conn.execute(b"SHOW transaction_isolation").fetchone()
    if row is None or row[0] != "serializable":
        raise CommitRefusal(
            "serializable_required",
            "invalid",
            "a native registration runs only in a SERIALIZABLE transaction",
        )


def _precheck(body: Mapping[str, Any], validator: NativeRegistrationValidator) -> None:
    if type(validator) is not NativeRegistrationValidator:
        raise CommitRefusal("subtype_unavailable", "unavailable", "not the native validator")
    effect = body.get("effect") if isinstance(body, Mapping) else None
    if not isinstance(effect, Mapping) or effect.get("requested_operation") != OPERATION:
        raise CommitRefusal("subtype_unsupported", "invalid", "not a native handle registration")


def _prepared(
    body: Mapping[str, Any], validator: NativeRegistrationValidator
) -> tuple[ChangeProposal, SubtypeValidators]:
    _precheck(body, validator)
    return decode_proposal(body), install_validator(SubtypeValidators(), validator)


def accept_registration(
    conn: Connection,
    body: Mapping[str, Any],
    *,
    tenant_id: str,
    validator: NativeRegistrationValidator,
    gates: CurrentGates,
    retention_ref: str,
) -> Registration:
    """The registration inside the caller's open transaction: the kernel's ``accept_change`` with
    this owner's writes as its phase, all in the kernel's one savepoint, so a refusal (the
    kernel's, the validator's or a competing registration's unique tuple) leaves nothing behind in
    the caller's transaction (outside one: the kernel's ``transaction_required``). The caller
    commits.

    The caller's transaction must be SERIALIZABLE (``serializable_required`` otherwise, before
    anything is read): at REPEATABLE READ two registrations of one observation each read the
    other's rows as absent from their snapshot and fork it into two native identities (D201
    §4.4, D-DATA02B-10). Under SERIALIZABLE the later one fails with a serialization failure
    (40001); ``register_native_handles`` retries it whole and the retry reads the earlier one's
    rows and refuses it (``observation_registered``); a caller of this function rolls back and
    submits again (ADR-171)."""
    _require_serializable(conn)
    proposal, validators = _prepared(body, validator)
    slot = _Slot(proposal.fingerprint)
    token = _ACTIVE.set(slot)
    try:
        return accept_change(
            conn, proposal, tenant_id=tenant_id, validators=validators, gates=gates,
            retention_ref=retention_ref, then=_phase(proposal, validator, slot, retention_ref),
        )  # fmt: skip
    finally:
        _ACTIVE.reset(token)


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
    """Register the plan of ``body`` atomically on the idle ``conn``: the kernel's
    ``commit_change`` with this owner's writes as its phase (module docstring; a connection that
    is not idle is the kernel's ``connection_busy``)."""
    proposal, validators = _prepared(body, validator)
    slot = _Slot(proposal.fingerprint)
    token = _ACTIVE.set(slot)
    try:
        return commit_change(
            conn, proposal, tenant_id=tenant_id, validators=validators, gates=gates,
            retention_ref=retention_ref, attempts=attempts,
            then=_phase(proposal, validator, slot, retention_ref),
        )  # fmt: skip
    finally:
        _ACTIVE.reset(token)
