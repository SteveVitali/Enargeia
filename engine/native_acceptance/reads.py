"""Reads of accepted native batches and the V2 batch handoff to native handle registration,
inside the caller's transaction (``app.tenant_id`` set).

* ``read_native_batch``: the E201 ``NativeIntakeInspection`` of one accepted batch of the caller's
  tenant (the batch's tenant is its ``NativeBatchReady`` outbox row's): the exact stored batch,
  its member observations in batch order, the store sidecar and the members' adapter records;
  ``complete_in_frame`` only for a comparable batch, else ``partial`` (positive observations
  only). Another tenant's batch, or none, is ``None``.
* ``handle_seeds``: the D201 ``NativeHandleSeed`` of each native key tuple of an accepted batch,
  for the native handle owner's ``NativeHandlePlan`` (``engine.native_handles``): one seed per
  tuple of the batch, naming every member observation of that tuple and the batch; an observation
  with no native key gets no seed. The seed's identity is opaque and new: a tuple already
  registered is answered by registration as held (``tuple_collision``), never merged here
  (D-DISC03C-4).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Any

import psycopg

from .records import AcceptanceRefusal
from .vocabulary import BATCH_OWNER, COMPARABLE_EFFECT, OBSERVATION_KIND

Connection = psycopg.Connection[Any]
_BATCH = (
    b"SELECT b.body, b.acceptance_policy_body, b.effect_key, b.scope_id"
    b" FROM engine_p2.native_batch b JOIN g2_contract.outbox o ON o.outbox_id = b.outbox_id"
    b" WHERE b.batch_id = %s AND o.tenant_id = %s"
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


def handle_seeds(
    conn: Connection,
    tenant_id: str,
    batch_id: str,
    *,
    record_kind: str,
    discriminator: str,
    continuity: str = "source_scoped",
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
        key = (
            observation["resource_ref"]["id"],
            observation["resource_ref"]["version"],
            observation["resource_epoch"],
            observation["namespace"],
            tuple(observation["native_key_fields"]),
            tuple(observation["native_key_values"]),
        )
        groups.setdefault(key, []).append(str(observation["id"]))
        first.setdefault(key, observation)
    batch_ref = {
        "contract_owner": BATCH_OWNER,
        "id": batch_id,
        "evidence_locator": f"native-batch:{batch_id}",
    }
    return [
        {
            "id": f"source-record-{secrets.token_hex(12)}",
            "resource_ref": dict(first[key]["resource_ref"]),
            "resource_epoch": first[key]["resource_epoch"],
            "namespace": first[key]["namespace"],
            "record_kind": record_kind,
            "native_key_fields": list(first[key]["native_key_fields"]),
            "native_key_values": list(first[key]["native_key_values"]),
            "occurrence_discriminator": discriminator,
            "continuity": continuity,
            "observation_refs": [{"kind": f"C201.{OBSERVATION_KIND}", "id": o} for o in ids],
            "accepted_batch_refs": [dict(batch_ref)],
            "canonical_semantics": "native_identity_only",
        }
        for key, ids in groups.items()
    ]
