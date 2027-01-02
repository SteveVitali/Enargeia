"""The one way in which this package stores and reads its own sealed records (ADR-194 §2).

Nobody else writes one of these kinds. They are logical artifacts of the control scope that the
mounted owner was given, each with the tenant that it belongs to in its body.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, producer_seal, seal_artifact, store_artifact
from engine.canonical_projections import RECORD_OCTETS, Builder, is_sealed, record_octets
from engine.codec import VersionRef
from engine.execution import scoped_ref

from .inputs import Connection

PRODUCER: Final = "resolution candidates"
POLICY_KIND: Final = "BlockingPolicy"
POPULATION_KIND: Final = "EligiblePopulation"
TASK_KIND: Final = "ResolutionTask"
FRAME_KIND: Final = "ResolutionFrame"
PLAN_KIND: Final = "CandidateRunPlan"
BLOCK_KIND: Final = "CandidateBlock"
RUN_KIND: Final = "CandidateRun"
_READ: Final = (
    b"SELECT artifact_id, digest, body FROM engine_p2.artifact_version"
    b" WHERE kind = %s AND artifact_id = ANY(%s::text[]) AND version = '1'"
    b" AND body->>'tenant_id' = %s"
)


def record_id(kind: str, *parts: str) -> str:
    """The ID of a record, and of a job. It has no colon, so a route can carry it."""
    return scoped_ref(kind, *parts).replace(":", "-")


def _record_writer() -> Callable[..., VersionRef]:
    """The writer, holding the producer's seal."""
    own = producer_seal(PRODUCER)

    def store(
        conn: Connection, builder: Builder, body: Mapping[str, Any], kind: str, name: str,
        now: datetime,
    ) -> VersionRef:  # fmt: skip
        sealed = seal_artifact(body, kind, name)
        if record_octets(sealed) > RECORD_OCTETS:  # before the database refuses it as an error
            raise CommitRefusal("candidate_record_exceeds_bound", "unavailable", kind)
        try:
            return store_artifact(
                conn, builder.scope_id, sealed, producer=own,
                producer_ref=builder.producer.to_json(), retention_ref=builder.retention_ref,
                recorded_at=now,
            )  # fmt: skip
        except psycopg.errors.UniqueViolation:  # one of its name since it was looked for
            raise CommitRefusal("candidate_record_taken", "conflict", kind) from None

    return store


store_record: Final = _record_writer()


def read_records(
    conn: Connection, tenant_id: str, kind: str, names: Sequence[str]
) -> dict[str, tuple[VersionRef, dict[str, Any]]]:
    """The tenant's records of ``kind`` by ID, each the one its digest names. One that is missing,
    and one of another tenant, is simply not there."""
    found = {}
    for name, digest, body in conn.execute(_READ, (kind, list(names), tenant_id)).fetchall():
        if not is_sealed(body, str(digest)):
            raise CommitRefusal("candidate_records_differ", "unavailable", kind)
        found[str(name)] = VersionRef(kind, str(name), "1", str(digest)), dict(body)
    return found


def read_exact(
    conn: Connection, tenant_id: str, ref: VersionRef, kind: str
) -> dict[str, Any] | None:
    """The body of exactly ``ref``, a record of ``kind`` of the tenant."""
    if ref.kind != kind:
        return None
    found = read_records(conn, tenant_id, kind, [ref.id]).get(ref.id)
    return None if found is None or found[0] != ref else found[1]


__all__ = [
    "BLOCK_KIND",
    "FRAME_KIND",
    "PLAN_KIND",
    "POLICY_KIND",
    "POPULATION_KIND",
    "PRODUCER",
    "RUN_KIND",
    "TASK_KIND",
    "read_exact",
    "read_records",
    "record_id",
    "store_record",
]
