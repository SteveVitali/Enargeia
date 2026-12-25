"""Staging content artifacts: the one path that registers a ``ContentManifest`` or
``PartitionContent`` body before the canonical transaction accepts it (canonical §11.1 step 3).

``stage_content`` runs inside the caller's transaction under the staging job's current effect
authority (``engine.execution.require_effect_authority``: current control, job pointer and fence,
lease, cancellation, deadline and root), decodes the body (a schema-valid D202 manifest, or a
``PartitionContent`` by the composition of ``documents``), and stores it once through the
kernel's ``store_artifact`` under the registered D202 schema revision with this owner's
provenance; the kernel reserves both kinds to this producer (ADR-191 §5), so no other writer can
pre-stage a content identity. Staging is never acceptance: a staged body is unreachable from any
known snapshot until TX-A accepts the manifest that pins it (``ContentValidator.apply`` binds each
partition to its real commit).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, Disposition, store_artifact
from engine.codec import VersionRef
from engine.execution import CurrentContext, ExecutionRefusal, require_effect_authority
from engine.schemas import D202

from .documents import MANIFEST_KIND, PARTITION_KIND, decode_manifest, decode_partition, refuse

Connection = psycopg.Connection[Any]
PRODUCER: Final = "canonical content"
_STALE: Final = frozenset({"stale_fence", "lease_expired", "cancelled", "deadline"})


def stage_content(
    conn: Connection,
    scope_id: str,
    body: Mapping[str, Any],
    *,
    job_id: str,
    fence: int,
    context: CurrentContext,
    producer_ref: Mapping[str, Any],
    retention_ref: str,
    recorded_at: datetime,
) -> VersionRef:
    """Stage one sealed content body in ``scope_id`` (module docstring); its exact reference."""
    if context.scope_id != scope_id:
        raise refuse("staging_scope", "the staging job acts in another scope", "forbidden")
    try:
        require_effect_authority(conn, job_id, fence, context)
    except ExecutionRefusal as refusal:
        disposition: Disposition = "stale" if refusal.code in _STALE else "unavailable"
        raise CommitRefusal(refusal.code, disposition, f"{scope_id}: {refusal.detail}") from None
    kind = body.get("contract_type") if isinstance(body, Mapping) else None
    if kind == MANIFEST_KIND:
        record = decode_manifest(body)
    elif kind == PARTITION_KIND:
        record = decode_partition(body)
    else:
        raise refuse("content_shape", "not a ContentManifest or PartitionContent")
    if record["artifact"]["kind"] != kind:
        raise refuse("content_identity", "the artifact kind is not the contract type")
    try:
        with conn.transaction():  # a held identity is refused as what it is, nothing written
            return store_artifact(
                conn, scope_id, record, producer=PRODUCER, producer_ref=producer_ref,
                retention_ref=retention_ref, recorded_at=recorded_at, schema=D202,
            )  # fmt: skip
    except psycopg.errors.UniqueViolation:
        raise refuse(
            "content_identity_held", "the identity is already staged", "conflict"
        ) from None
