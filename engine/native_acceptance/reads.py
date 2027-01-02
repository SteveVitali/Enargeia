"""Reads of accepted native batches and the V2 batch handoff to native handle registration,
inside the caller's transaction (``app.tenant_id`` set).

* ``read_native_batch``: the E201 ``NativeIntakeInspection`` of one accepted batch of the caller's
  tenant (the batch's tenant is its ``NativeBatchReady`` outbox row's): the exact stored batch,
  its member observations in batch order, the store sidecar and the members' adapter records;
  ``complete_in_frame`` only for a comparable batch, else ``partial`` (positive observations
  only). Another tenant's batch, or none, is ``None``.
* ``read_observation``: one accepted observation of the caller's tenant (a member of one of its
  batches) with its scope. Another tenant's, one in no batch, or none, is ``None``.
* ``read_corrections``: every accepted observation of the caller's tenant that supersedes one of
  the named observations, directly or through another correction (a re-extraction is a new
  observation in a new batch, C201 I20), as ``(correction, corrected)`` pairs.
* ``handle_seeds``: the D201 ``NativeHandleSeed`` of each native key tuple of an accepted batch,
  for the native handle owner's ``NativeHandlePlan`` (``engine.native_handles``): one seed per
  tuple and continuity of the batch, naming every member observation of that tuple and the batch;
  an observation with no native key gets no seed. The continuity is the observations' own key
  status (``CONTINUITY_OF``: a documented key is ``source_scoped``, a candidate or repeated key
  ``candidate``, a key seen with different content ``conflicting``), never a caller default. The
  seed's identity is opaque but stable: derived from the batch and the tuple, so an at-least-once
  consumer that asks again proposes the same identities. A tuple already registered is answered
  by registration as held (``tuple_collision``), never merged here (D-DISC03C-4; ADR-172).
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final

import psycopg

from engine.codec import encode

from .records import AcceptanceRefusal
from .vocabulary import BATCH_OWNER, COMPARABLE_EFFECT, OBSERVATION_KIND

Connection = psycopg.Connection[Any]
_BATCH = (
    b"SELECT b.body, b.acceptance_policy_body, b.effect_key, b.scope_id"
    b" FROM engine_p2.native_batch b JOIN g2_contract.outbox o ON o.outbox_id = b.outbox_id"
    b" WHERE b.batch_id = %s AND o.tenant_id = %s"
)
# The D201 ``NativeHandleSeed.continuity`` of each C201 key status an accepted observation carries.
CONTINUITY_OF: Final = MappingProxyType(
    {
        "documented_key": "source_scoped",
        "candidate_unique_in_frame": "candidate",
        "duplicate_identical": "candidate",
        "conflicting": "conflicting",
        "unresolved_reuse": "unresolved_reuse",
    }
)


@dataclass(frozen=True, slots=True)
class BatchInspection:
    """One accepted batch as stored, with its scope."""

    scope_id: str
    document: dict[str, Any]


def read_native_batch(conn: Connection, tenant_id: str, batch_id: str) -> BatchInspection | None:
    """The ``NativeIntakeInspection`` of one accepted batch (module docstring)."""
    row = conn.execute(_BATCH, (batch_id, tenant_id)).fetchone()
    if row is None:
        return None
    body, sidecar, effect, scope = row
    members = conn.execute(
        b"SELECT o.observation_id, o.body FROM engine_p2.native_batch_member m"
        b" JOIN engine_p2.native_observation o ON o.observation_id = m.observation_id"
        b" WHERE m.batch_id = %s",
        (batch_id,),
    ).fetchall()
    by_id = {str(r[0]): r[1] for r in members}
    order = [str(o) for o in body["observation_refs"]]
    if set(by_id) != set(order):
        raise AcceptanceRefusal("unavailable", "batch_membership_differs")
    adapters = conn.execute(
        b"SELECT body FROM engine_p2.native_intake_adapter WHERE target_observation_id = ANY(%s)"
        b" ORDER BY adapter_id",
        (order,),
    ).fetchall()
    return BatchInspection(
        str(scope),
        {
            "batch": body,
            "observations": [by_id[o] for o in order],
            "store_binding": sidecar,
            "adapter_refs": [r[0] for r in adapters],
            "completeness": (
                "complete_in_frame" if str(effect).startswith(COMPARABLE_EFFECT) else "partial"
            ),
        },
    )


_OBSERVATION = (
    b"SELECT o.scope_id, o.body FROM engine_p2.native_observation o WHERE o.observation_id = %s"
    b" AND EXISTS (SELECT 1 FROM engine_p2.native_batch_member m"
    b" JOIN engine_p2.native_batch b ON b.batch_id = m.batch_id"
    b" JOIN g2_contract.outbox x ON x.outbox_id = b.outbox_id"
    b" WHERE m.observation_id = o.observation_id AND x.tenant_id = %s)"
)


def read_observation(
    conn: Connection, tenant_id: str, observation_id: str
) -> tuple[str, dict[str, Any]] | None:
    """The scope and exact body of one accepted observation (module docstring)."""
    row = conn.execute(_OBSERVATION, (observation_id, tenant_id)).fetchone()
    return None if row is None else (str(row[0]), dict(row[1]))


_CORRECTIONS = (
    b"WITH RECURSIVE correction (observation_id, corrected_id) AS ("
    b" SELECT o.observation_id, o.supersedes_observation_id FROM engine_p2.native_observation o"
    b" WHERE o.supersedes_observation_id = ANY(%s)"
    b" UNION SELECT o.observation_id, o.supersedes_observation_id"
    b" FROM engine_p2.native_observation o"
    b" JOIN correction c ON o.supersedes_observation_id = c.observation_id)"
    b" SELECT DISTINCT c.observation_id, c.corrected_id FROM correction c"
    b" JOIN engine_p2.native_batch_member m ON m.observation_id = c.observation_id"
    b" JOIN engine_p2.native_batch b ON b.batch_id = m.batch_id"
    b" JOIN g2_contract.outbox x ON x.outbox_id = b.outbox_id WHERE x.tenant_id = %s"
    b" ORDER BY 1, 2"
)


def read_corrections(
    conn: Connection, tenant_id: str, observation_ids: Sequence[str]
) -> tuple[tuple[str, str], ...]:
    """The corrections of ``observation_ids`` (module docstring)."""
    rows = conn.execute(_CORRECTIONS, (list(observation_ids), tenant_id)).fetchall()
    return tuple((str(r[0]), str(r[1])) for r in rows)


def accepted_batch_ref(batch_id: str) -> dict[str, str]:
    """The D201 ``NativeAcceptedBatchRef`` of an accepted batch."""
    return {
        "contract_owner": BATCH_OWNER,
        "id": batch_id,
        "evidence_locator": f"native-batch:{batch_id}",
    }


def handle_seeds(
    conn: Connection,
    tenant_id: str,
    batch_id: str,
    *,
    record_kind: str,
    discriminator: str,
) -> list[dict[str, Any]]:
    """The ``NativeHandleSeed`` values of an accepted batch (module docstring)."""
    found = read_native_batch(conn, tenant_id, batch_id)
    if found is None:
        raise AcceptanceRefusal("absent", "native_batch_absent")
    groups: dict[tuple[Any, ...], list[str]] = {}
    first: dict[tuple[Any, ...], dict[str, Any]] = {}
    for observation in found.document["observations"]:
        if not observation["native_key_values"]:
            continue
        continuity = CONTINUITY_OF.get(str(observation["key_status"]))
        if continuity is None:  # a stored observation with a key never has a missing status
            raise AcceptanceRefusal("unavailable", "key_status_unknown")
        key = (
            observation["resource_ref"]["id"],
            observation["resource_ref"]["version"],
            observation["resource_epoch"],
            observation["namespace"],
            tuple(observation["native_key_fields"]),
            tuple(observation["native_key_values"]),
            continuity,
        )
        groups.setdefault(key, []).append(str(observation["id"]))
        first.setdefault(key, observation)
    batch_ref = accepted_batch_ref(batch_id)
    return [
        {
            "id": _seed_id(batch_id, key),
            "resource_ref": dict(first[key]["resource_ref"]),
            "resource_epoch": first[key]["resource_epoch"],
            "namespace": first[key]["namespace"],
            "record_kind": record_kind,
            "native_key_fields": list(first[key]["native_key_fields"]),
            "native_key_values": list(first[key]["native_key_values"]),
            "occurrence_discriminator": discriminator,
            "continuity": key[-1],
            "observation_refs": [{"kind": f"C201.{OBSERVATION_KIND}", "id": o} for o in ids],
            "accepted_batch_refs": [dict(batch_ref)],
            "canonical_semantics": "native_identity_only",
        }
        for key, ids in groups.items()
    ]


def _seed_id(batch_id: str, key: tuple[Any, ...]) -> str:
    """The stable opaque identity of a batch's seed of one tuple (``source-record-<24 hex>``)."""
    material = ["native-handle-seed", batch_id, *key[:4], list(key[4]), list(key[5]), key[6]]
    return f"source-record-{hashlib.sha256(encode(material)).hexdigest()[:24]}"
