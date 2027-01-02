"""The one way in which this package stores its records: each sealed, and written once
(ADR-194 §2, ADR-334)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, producer_seal, seal_artifact, store_artifact
from engine.canonical_projections import RECORD_OCTETS, Builder, is_sealed, record_octets
from engine.codec import VersionRef

from .accepted import Connection

PRODUCER: Final = "canonical segments"
PLAN: Final = "SegmentSetPlan"
VALIDATION: Final = "SegmentValidation"
MANIFEST: Final = "SegmentManifest"


def _record_writer() -> Callable[..., VersionRef]:
    """The writer, holding the producer's seal."""
    own = producer_seal(PRODUCER)

    def store(
        conn: Connection, writer: Builder, body: Mapping[str, Any], kind: str, name: str,
        now: datetime,
    ) -> VersionRef:  # fmt: skip
        sealed = seal_artifact(body, kind, name)
        if record_octets(sealed) > RECORD_OCTETS:  # before the database refuses it as an error
            raise CommitRefusal("segment_exceeds_bound", "unavailable", kind)
        return store_artifact(
            conn, writer.scope_id, sealed, producer=own, producer_ref=writer.producer.to_json(),
            retention_ref=writer.retention_ref, recorded_at=now,
        )  # fmt: skip

    return store


store_record: Final = _record_writer()
_RECORDS: Final = (
    b"SELECT artifact_id, digest, body FROM engine_p2.artifact_version WHERE scope_id = %s"
    b" AND kind = %s AND version = '1' AND body->>'tenant_id' = %s"
    b" AND (%s::text IS NULL OR body->>'set_id' = %s) LIMIT %s"
)


def read_records(
    conn: Connection, scope_id: str, kind: str, tenant_id: str, most: int,
    set_id: str | None = None,
) -> dict[str, tuple[VersionRef, dict[str, Any]]]:  # fmt: skip
    """The tenant's records of one kind in the scope, by ID. Refused: one that is not what its
    digest names, and more than ``most``."""
    values = (scope_id, kind, tenant_id, set_id, set_id, most + 1)
    rows = conn.execute(_RECORDS, values).fetchall()
    if len(rows) > most:
        raise CommitRefusal("segment_exceeds_bound", "unavailable", kind)
    for name, digest, body in rows:
        if not is_sealed(body, digest):
            raise CommitRefusal("segment_records_differ", "unavailable", str(name))
    return {str(name): (VersionRef(kind, str(name), "1", str(digest)), dict(body))
            for name, digest, body in rows}  # fmt: skip


def database_now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    if row is None or not isinstance(row[0], datetime):
        raise CommitRefusal("clock_unavailable", "unavailable")
    return row[0]


__all__ = [
    "MANIFEST",
    "PLAN",
    "PRODUCER",
    "VALIDATION",
    "database_now",
    "read_records",
    "store_record",
]
