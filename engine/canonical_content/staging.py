"""Staging content artifacts: the one path that registers a ``ContentManifest`` or
``PartitionContent`` body before the canonical transaction accepts it (canonical §11.1 step 3).

``stage_content`` runs inside the caller's transaction under the staging job's current effect
authority (``engine.execution.require_effect_authority``: current control, job pointer and fence,
lease, cancellation, deadline and root), decodes the body (a schema-valid D202 manifest, or a
``PartitionContent`` by the composition of ``documents``), and stores it once through the
kernel's ``store_artifact`` under the registered D202 schema revision with this owner's
provenance; the kernel reserves both kinds to this producer's seal (ADR-191 §5, ADR-193 §6), so
no other writer can pre-stage a content identity.

Content identities are namespaced by scope (ADR-193 §5): the artifact id must be
``<scope_id>/<name>`` with a non-empty ``name`` holding no ``/``, naming exactly the staging
scope (scope IDs are globally unique and each belongs to one tenant). An identity of any other
namespace is refused ``staging_identity_scope`` (forbidden) before anything is read, whether or
not another scope holds it, so staging neither claims nor reveals another scope's (or tenant's)
identity. Within its own namespace, staging the identical body again (the same digest, producer
and producer reference, after a lost acknowledgement) answers the existing reference without
writing; a different body under a held identity is ``content_identity_held`` (conflict). Text
holding a NUL is ``nul_character`` and any other non-JSON value the decoder's shape code, both
before anything is written. Staging is never acceptance: a staged body is unreachable from any
known snapshot until TX-A accepts the manifest that pins it (``ContentValidator.apply`` binds each
partition to its real commit).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    CommitRefusal,
    Disposition,
    bind_producer_validator,
    producer_seal,
    store_artifact,
)
from engine.codec import VersionRef
from engine.execution import CurrentContext, ExecutionRefusal, require_effect_authority
from engine.schemas import D202

from .documents import MANIFEST_KIND, PARTITION_KIND, decode_manifest, decode_partition, refuse
from .validator import ContentValidator

Connection = psycopg.Connection[Any]
PRODUCER: Final = "canonical content"
_STALE: Final = frozenset({"stale_fence", "lease_expired", "cancelled", "deadline"})


def _stager() -> Callable[..., VersionRef]:
    """``stage_content``, holding this owner's seal in its closure (ADR-194 §2): no module
    attribute holds the seal. The seal binds the content validator's type once, so only a
    change dispatched to exactly a ``ContentValidator`` accepts this owner's kinds (ADR-197 §4)."""
    seal = producer_seal(PRODUCER)
    bind_producer_validator(seal, ContentValidator)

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
            raise CommitRefusal(
                refusal.code, disposition, f"{scope_id}: {refusal.detail}"
            ) from None
        kind = body.get("contract_type") if isinstance(body, Mapping) else None
        if kind == MANIFEST_KIND:
            record = decode_manifest(body)
        elif kind == PARTITION_KIND:
            record = decode_partition(body)
        else:
            raise refuse("content_shape", "not a ContentManifest or PartitionContent")
        if record["artifact"]["kind"] != kind:
            raise refuse("content_identity", "the artifact kind is not the contract type")
        namespace, _, name = str(record["artifact"]["id"]).rpartition("/")
        if namespace != scope_id or not name:
            raise refuse(
                "staging_identity_scope", "the identity is not in the staging scope's namespace",
                "forbidden",
            )  # fmt: skip
        try:
            with conn.transaction():  # a held identity is judged below, nothing written
                return store_artifact(
                    conn, scope_id, record, producer=seal, producer_ref=producer_ref,
                    retention_ref=retention_ref, recorded_at=recorded_at, schema=D202,
                )  # fmt: skip
        except psycopg.errors.UniqueViolation:
            pass
        ref = VersionRef.from_json(record["artifact"])
        held = conn.execute(
            b"SELECT scope_id, digest, producer, producer_ref FROM engine_p2.artifact_version"
            b" WHERE kind = %s AND artifact_id = %s AND version = %s",
            (ref.kind, ref.id, ref.version),
        ).fetchone()
        if (
            held is not None
            and tuple(held[:3]) == (scope_id, ref.digest, PRODUCER)
            and (held[3] == dict(producer_ref))
        ):
            return ref  # the identical body, already staged (a lost acknowledgement)
        raise refuse("content_identity_held", "the identity is already staged", "conflict")

    return stage_content


stage_content: Final = _stager()
