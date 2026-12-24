"""The closed D201 native-handle documents: the ``NativeHandlePlan`` decoder, the final
``SourceRecordHandleV2`` body, the ``NativeHandleAttachment`` logical artifact and the C202
``NativeSubjectBinding`` of an observation subject.

The D201 definitions ``NativeHandlePlan``, ``NativeHandleSeed`` and ``NativeHandleAttachment`` are
not in the one production schema registry (D-DATA02B-2), so the plan is decoded here as a closed
document (exact member sets, the plan's own ``artifact`` equal to the reference that resolved it)
and each seed is judged by the one validator as part of its final ``SourceRecordHandleV2``
(registered): a seed is exactly that handle minus ``kind``, ``created_commit``, ``created_at`` and
``policy_binding``, so the validator decides every seed member. Tests check the decoder against
the one validator over an extended registry.

Everything returned is a fresh copy: nothing here keeps or changes a caller's value.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import (
    D201_CONTRACTS_SHA256,
    D201_SCHEMA_ID,
    VersionRef,
    digest,
    encode,
    owner_digest,
    parse,
)
from engine.schemas import C202, InstanceError, schema_validator

PLAN_KIND: Final = "NativeHandlePlan"
HANDLE_KIND: Final = "SourceRecordHandleV2"
HANDLE_RECORD_TYPE: Final = "D201.SourceRecordHandleV2"
LEGACY_RECORD_TYPE: Final = "F3.SourceRecordHandle"
ATTACHMENT_KIND: Final = "NativeHandleAttachment"
OBSERVATION_KIND: Final = "C201.NativeObservationV2"
BATCH_OWNER: Final = "C201.NativeAcceptedBatchV2"
HANDLE_PROFILE: Final = "native-handle/1"
ARTIFACT_PROFILE: Final = "logical-artifact/1"
SEED_MEMBERS: Final = (
    "id", "resource_ref", "resource_epoch", "namespace", "record_kind", "native_key_fields",
    "native_key_values", "occurrence_discriminator", "continuity", "observation_refs",
    "accepted_batch_refs", "canonical_semantics",
)  # fmt: skip
MAX_SEEDS: Final = 100_000
_ID_OCTETS: Final = 512  # engine_p2.id


def plain(value: Any) -> Any:
    """A fresh plain-JSON copy of ``value``: every mapping a ``dict`` and every list or tuple a
    ``list`` (the kernel may hand frozen views; nothing read is ever kept or changed)."""
    if isinstance(value, str | bool | int | float) or value is None:
        return value
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    return copy.deepcopy(value)


def _refuse(code: str, detail: str, *pointers: str) -> CommitRefusal:
    return CommitRefusal(code, "invalid", detail, pointers=tuple(pointers))


@dataclass(frozen=True, slots=True)
class BatchRef:
    """A C201 ``NativeAcceptedBatchRef`` (owner ``C201.NativeAcceptedBatchV2``)."""

    batch_id: str
    evidence_locator: str

    def to_json(self) -> dict[str, str]:
        return {
            "contract_owner": BATCH_OWNER,
            "id": self.batch_id,
            "evidence_locator": self.evidence_locator,
        }


@dataclass(frozen=True, slots=True)
class Seed:
    """One decoded ``NativeHandleSeed``: the complete native occurrence tuple and its exact V2
    observation and batch references, in their declared order."""

    handle_id: str
    resource_id: str
    resource_version: str
    resource_epoch: str
    namespace: str
    record_kind: str
    key_fields: tuple[str, ...]
    key_values: tuple[str, ...]
    discriminator: str
    continuity: str
    observations: tuple[str, ...]
    batches: tuple[BatchRef, ...]
    _raw: str  # the seed's canonical text: ``body()`` rebuilds a fresh copy

    @property
    def occurrence(self) -> tuple[Any, ...]:
        """The sole registry's unique tuple (resource id, not version, is the identity)."""
        return (
            self.resource_id, self.resource_epoch, self.namespace, self.record_kind,
            list(self.key_fields), list(self.key_values), self.discriminator,
        )  # fmt: skip

    def body(self) -> dict[str, Any]:
        value = parse(self._raw.encode("utf-8"))
        return value if isinstance(value, dict) else {}


@dataclass(frozen=True, slots=True)
class Plan:
    ref: VersionRef
    seeds: tuple[Seed, ...]


def _string(value: object, pointer: str) -> str:
    if type(value) is not str or not value:
        raise _refuse("plan_shape", "not a nonempty string", pointer)
    return value


def _strings(value: object, pointer: str) -> tuple[str, ...]:
    if type(value) is not list or any(type(v) is not str for v in value):
        raise _refuse("plan_shape", "not a list of strings", pointer)
    return tuple(value)


def _seed(value: object, pointer: str) -> Seed:
    if type(value) is not dict or set(value) != set(SEED_MEMBERS):
        raise _refuse("plan_shape", "a seed has exactly the NativeHandleSeed members", pointer)
    resource = value["resource_ref"]
    if type(resource) is not dict or set(resource) != {"id", "version"}:
        raise _refuse("plan_shape", "resource_ref is an F2 VersionRef", f"{pointer}/resource_ref")
    observations = value["observation_refs"]
    batches = value["accepted_batch_refs"]
    if type(observations) is not list or any(
        type(o) is not dict or set(o) != {"kind", "id"} or o["kind"] != OBSERVATION_KIND
        for o in observations
    ):
        raise _refuse("plan_shape", "V2 observation references", f"{pointer}/observation_refs")
    if type(batches) is not list or any(
        type(b) is not dict
        or set(b) != {"contract_owner", "id", "evidence_locator"}
        or b["contract_owner"] != BATCH_OWNER
        for b in batches
    ):
        raise _refuse("plan_shape", "V2 batch references", f"{pointer}/accepted_batch_refs")
    seed = Seed(
        handle_id=_string(value["id"], f"{pointer}/id"),
        resource_id=_string(resource["id"], f"{pointer}/resource_ref/id"),
        resource_version=_string(resource["version"], f"{pointer}/resource_ref/version"),
        resource_epoch=_string(value["resource_epoch"], f"{pointer}/resource_epoch"),
        namespace=_string(value["namespace"], f"{pointer}/namespace"),
        record_kind=_string(value["record_kind"], f"{pointer}/record_kind"),
        key_fields=_strings(value["native_key_fields"], f"{pointer}/native_key_fields"),
        key_values=_strings(value["native_key_values"], f"{pointer}/native_key_values"),
        discriminator=_string(
            value["occurrence_discriminator"], f"{pointer}/occurrence_discriminator"
        ),
        continuity=_string(value["continuity"], f"{pointer}/continuity"),
        observations=tuple(_string(o["id"], f"{pointer}/observation_refs") for o in observations),
        batches=tuple(
            BatchRef(
                _string(b["id"], f"{pointer}/accepted_batch_refs"),
                _string(b["evidence_locator"], f"{pointer}/accepted_batch_refs"),
            )
            for b in batches
        ),
        _raw=encode(value).decode("utf-8"),
    )
    if len(seed.key_fields) != len(seed.key_values):
        raise _refuse("native_key_arity", "one value per native key field", pointer)
    if not seed.key_fields and seed.continuity != "missing_key":
        raise _refuse("native_key_missing", "no key fields is missing_key continuity", pointer)
    if len(set(seed.observations)) != len(seed.observations):
        raise _refuse("observation_repeated", "an observation is cited once", pointer)
    if len({b.batch_id for b in seed.batches}) != len(seed.batches):
        raise _refuse("batch_repeated", "a batch is cited once", pointer)
    return seed


def decode_plan(body: Mapping[str, Any] | None, ref: VersionRef) -> Plan:
    """The closed ``NativeHandlePlan`` that ``ref`` resolved (``CommitRefusal`` otherwise)."""
    if body is None:
        raise CommitRefusal("plan_unavailable", "unavailable", "the plan body is not retained")
    plan = plain(body)
    if set(plan) != {"artifact", "seeds"}:
        raise _refuse("plan_shape", "a plan has exactly artifact and seeds", "")
    if plan["artifact"] != ref.to_json():
        raise _refuse("plan_shape", "the plan's own artifact is not its reference", "/artifact")
    seeds = plan["seeds"]
    if type(seeds) is not list or not 1 <= len(seeds) <= MAX_SEEDS:
        raise _refuse("plan_shape", "one to 100000 seeds", "/seeds")
    decoded = tuple(_seed(s, f"/seeds/{i}") for i, s in enumerate(seeds))
    ids = [s.handle_id for s in decoded]
    if len(set(ids)) != len(ids):
        raise _refuse("handle_repeated", "a handle is seeded once", "/seeds")
    tuples = [encode(list(s.occurrence)) for s in decoded]
    if len(set(tuples)) != len(tuples):
        raise CommitRefusal("tuple_collision", "conflict", "two seeds share one native tuple")
    observations = [o for s in decoded for o in s.observations]
    if len(set(observations)) != len(observations):
        # one accepted observation is the subject of one native identity (ADR-168 §4)
        raise _refuse("observation_repeated", "an observation is cited by one seed", "/seeds")
    return Plan(ref, decoded)


def handle_body(
    seed: Seed, cut: tuple[str, int], created_at: str, binding: Mapping[str, Any]
) -> dict[str, Any]:
    """The final ``SourceRecordHandleV2`` of ``seed`` registered at ``cut`` (``CommitRefusal``
    unless the one validator accepts it)."""
    body = seed.body()
    final = {
        "kind": HANDLE_KIND,
        **body,
        "created_commit": {"scope_id": cut[0], "sequence": cut[1]},
        "created_at": created_at,
        "policy_binding": plain(binding),
    }
    try:
        result = schema_validator().validate(
            final, D201_SCHEMA_ID, f"/$defs/{HANDLE_KIND}", version="1",
            digest=D201_CONTRACTS_SHA256,
        )  # fmt: skip
    except InstanceError:
        raise _refuse("handle_invalid", "not plain JSON", f"/seeds/{seed.handle_id}") from None
    if not result.valid:
        raise _refuse(
            "handle_invalid",
            "not a D201 SourceRecordHandleV2",
            *(f"/handle/{seed.handle_id}{p}" for p in sorted(result.instance_paths())),
        )
    return final


def handle_digest(body: Mapping[str, Any]) -> str:
    """The storage body hash: ``native-handle/1`` over the entire final body."""
    return digest(HANDLE_PROFILE, plain(body)).hex


def attachment_id(handle_id: str, observation_id: str, batch_id: str) -> str:
    """An unambiguous attachment identity (the codec's canonical text of the three ids)."""
    return "native-attachment:" + encode([handle_id, observation_id, batch_id]).decode("utf-8")


def storage_id(handle_id: str) -> str:
    return f"source-record-handle:{handle_id}"


def fits(identifier: str) -> bool:
    return 0 < len(identifier.encode("utf-8")) <= _ID_OCTETS


def attachment(
    *,
    handle_id: str,
    handle_owner: str,
    observation_id: str,
    batch: BatchRef,
    adapter_id: str | None,
    cut: tuple[str, int],
    binding: Mapping[str, Any],
) -> dict[str, Any]:
    """The immutable ``NativeHandleAttachment`` logical artifact (its digest by the codec)."""
    record: dict[str, Any] = {
        "handle_id": handle_id,
        "handle_owner": handle_owner,
        "observation_ref": {"kind": OBSERVATION_KIND, "id": observation_id},
        "batch_ref": batch.to_json(),
        "adapter_ref": adapter_id,
        "accepted_at_commit": {"scope_id": cut[0], "sequence": cut[1]},
        "policy_binding": plain(binding),
        "artifact": {
            "kind": ATTACHMENT_KIND,
            "id": attachment_id(handle_id, observation_id, batch.batch_id),
            "version": "1",
            "digest": "0" * 64,
        },
    }
    record["artifact"]["digest"] = owner_digest(ARTIFACT_PROFILE, record).hex
    return record


def subject_binding(
    observation_id: str, seed: Seed, native_grain: str, registered_type: str
) -> dict[str, Any] | None:
    """The C202 ``NativeSubjectBinding`` of an observation subject, or ``None`` when the seed has
    no native key values (C202 requires at least one: a missing-key handle stays unbindable).
    The binding is judged by the one validator (C202 ``NativeSubjectBinding`` is registered)."""
    if not seed.key_values:
        return None
    binding = {
        "observation_id": observation_id,
        "source_subject": {"kind": "source_record", "id": seed.handle_id},
        "resource_epoch": seed.resource_epoch,
        "namespace": seed.namespace,
        "ordered_key_values": list(seed.key_values),
        "native_grain": native_grain,
        "registered_type": registered_type,
        "basis": "source_described_only",
    }
    result = schema_validator().validate(
        binding, C202.uri, "/$defs/NativeSubjectBinding", version=C202.version, digest=C202.sha256
    )
    if not result.valid:
        raise _refuse("subject_binding_invalid", "not a C202 NativeSubjectBinding", seed.handle_id)
    return binding
