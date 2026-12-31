"""The landed owners behind the kernel's ports: accepted native records and handles, the durable
execution kernel. Each reads on the caller's connection; none keeps anything."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from engine.canonical_commits import validate_vector
from engine.execution import (
    CurrentContext,
    ExecutionRefusal,
    read_attempts,
    read_job,
    require_effect_authority,
)
from engine.native_acceptance import BatchInspection, read_corrections, read_native_batch
from engine.native_handles import HandleView, read_handle, read_subject_binding

from .records import Connection, JobHeld


@dataclass(frozen=True, slots=True)
class StoredNative:
    def batch(self, conn: Connection, tenant_id: str, batch_id: str) -> BatchInspection | None:
        return read_native_batch(conn, tenant_id, batch_id)

    def handle(self, conn: Connection, tenant_id: str, record_id: str) -> HandleView | None:
        return read_handle(conn, tenant_id, record_id)

    def binding(
        self, conn: Connection, source_record_id: str, observation_id: str
    ) -> Mapping[str, Any] | None:
        return read_subject_binding(conn, source_record_id, observation_id)

    def corrections(
        self, conn: Connection, tenant_id: str, observation_ids: Sequence[str]
    ) -> Sequence[tuple[str, str]]:
        return read_corrections(conn, tenant_id, observation_ids)

    def coherent(self, conn: Connection, vector: Sequence[tuple[str, int]]) -> bool:
        return validate_vector(conn, vector).coherent


@dataclass(frozen=True, slots=True)
class StoredJobs:
    def scope_of(
        self, conn: Connection, job_id: str, scope_ids: Sequence[str], tenant_id: str
    ) -> str | None:
        view = read_job(conn, job_id, scope_ids, tenant_id)
        return None if view is None else view.scope_id

    def held(self, conn: Connection, job_id: str, fence: int, context: CurrentContext) -> JobHeld:
        """Effect authority first: its locks hold the job, lease and cancellation this reads."""
        authority = require_effect_authority(conn, job_id, fence, context)
        view = read_job(conn, job_id, (context.scope_id,), context.tenant_id)
        if view is None:
            raise ExecutionRefusal("unknown_job", job_id)
        claims = [
            entry.body
            for entry in read_attempts(conn, view)
            if entry.body.get("fence") == fence and entry.body.get("started_at") is not None
        ]
        if not claims:
            raise ExecutionRefusal("attempt_unknown", job_id)
        return JobHeld(
            authority.effect_key, view.kind, view.spec["payload_ref"],
            view.spec["payload_digest"], view.root_ledger_id,
            view.cancellation_scope_id, authority.cancellation_generation,
            datetime.fromisoformat(claims[0]["started_at"]),
        )  # fmt: skip
