"""The one way in which this package stores its records: each sealed, and written once
(ADR-194 §2, ADR-324 §2). The manifest of a published release is stored exactly as it is, with its
``release-record/1`` digest beside it (ADR-330 §3); every other record is a logical artifact."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    CommitRefusal,
    producer_seal,
    seal_artifact,
    store_artifact,
    store_exact_record,
)
from engine.canonical_projections import RECORD_OCTETS, Builder, is_sealed, record_octets
from engine.codec import VersionRef

from .manifests import MANIFEST

Connection = psycopg.Connection[Any]
PRODUCER: Final = "generation releases"


def _record_writers() -> tuple[Callable[..., VersionRef], Callable[..., VersionRef]]:
    """The writers of the records and of an accepted manifest, holding the producer's seal."""
    own = producer_seal(PRODUCER)

    def store(
        conn: Connection, publisher: Builder, body: Mapping[str, Any], kind: str, name: str,
        now: datetime,
    ) -> VersionRef:  # fmt: skip
        sealed = seal_artifact(body, kind, name)
        _require_storable(sealed, kind)
        return store_artifact(
            conn, publisher.scope_id, sealed, producer=own,
            producer_ref=publisher.producer.to_json(), retention_ref=publisher.retention_ref,
            recorded_at=now,
        )  # fmt: skip

    def store_manifest(
        conn: Connection, publisher: Builder, manifest: Mapping[str, Any], now: datetime
    ) -> VersionRef:
        _require_storable(manifest, MANIFEST)
        return store_exact_record(
            conn, publisher.scope_id, MANIFEST, str(manifest["release_id"]), manifest,
            producer=own, producer_ref=publisher.producer.to_json(),
            retention_ref=publisher.retention_ref, recorded_at=now,
        )  # fmt: skip

    return store, store_manifest


def _require_storable(body: Mapping[str, Any], kind: str) -> None:
    """Before the database refuses it as an error."""
    if record_octets(body) > RECORD_OCTETS:
        raise CommitRefusal("release_exceeds_bound", "unavailable", kind)


store_record, store_manifest = _record_writers()
_RECORD: Final = (
    b"SELECT digest, body FROM engine_p2.artifact_version"
    b" WHERE kind = %s AND artifact_id = %s AND version = '1'"
)


def read_record(conn: Connection, kind: str, name: str) -> dict[str, Any] | None:
    """The sealed record. Refused: one that is not what its digest names."""
    row = conn.execute(_RECORD, (kind, name)).fetchone()
    if row is None:
        return None
    if not is_sealed(row[1], row[0]):
        raise CommitRefusal("release_records_differ", "unavailable", name)
    return dict(row[1])


def database_now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    if row is None or not isinstance(row[0], datetime):
        raise CommitRefusal("clock_unavailable", "unavailable")
    return row[0]


__all__ = [
    "PRODUCER",
    "Connection",
    "database_now",
    "read_record",
    "store_manifest",
    "store_record",
]
