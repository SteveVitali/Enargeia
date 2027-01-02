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
)
_LAST: Final = b" AND body->>'set_id' = %s ORDER BY (body->>'attempt')::bigint DESC LIMIT 1"


def read_records(
    conn: Connection, scope_id: str, kind: str, tenant_id: str, most: int
) -> dict[str, tuple[VersionRef, dict[str, Any]]]:  # fmt: skip
    """The tenant's records of one kind in the scope, by ID. Refused: one that is not what its
    digest names, and more than ``most``."""
    rows = conn.execute(
        _RECORDS + b" LIMIT %s", (scope_id, kind, tenant_id, most + 1)
    ).fetchall()  # fmt: skip
    if len(rows) > most:
        raise CommitRefusal("segment_exceeds_bound", "unavailable", kind)
    return {str(name): _exact(kind, name, digest, body) for name, digest, body in rows}


def count_records(conn: Connection, scope_id: str, kind: str, tenant_id: str) -> int:
    """How many there are, and no body is read."""
    row = conn.execute(
        b"SELECT count(*) FROM (" + _RECORDS + b") r", (scope_id, kind, tenant_id)
    ).fetchone()
    return 0 if row is None else int(row[0])


def read_last_attempt(
    conn: Connection, scope_id: str, kind: str, tenant_id: str, set_id: str
) -> tuple[VersionRef, dict[str, Any]] | None:
    """The last of the attempts at one set that are recorded."""
    row = conn.execute(_RECORDS + _LAST, (scope_id, kind, tenant_id, set_id)).fetchone()
    return None if row is None else _exact(kind, *row)


def _exact(kind: str, name: object, digest: str, body: Any) -> tuple[VersionRef, dict[str, Any]]:
    if not is_sealed(body, digest):
        raise CommitRefusal("segment_records_differ", "unavailable", str(name))
    return VersionRef(kind, str(name), "1", str(digest)), dict(body)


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
    "count_records",
    "database_now",
    "read_last_attempt",
    "read_records",
    "store_record",
]
