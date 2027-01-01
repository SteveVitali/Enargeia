"""The one way in which this package stores its records (ADR-194 §2, ADR-318 §3)."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, producer_seal, seal_artifact, store_artifact
from engine.codec import VersionRef, owner_digest

from .stored import Connection

PRODUCER: Final = "canonical projections"
RECORD_OCTETS: Final = 1_048_576  # what a stored body may take (the CHECK of artifact_version)


@dataclass(frozen=True, slots=True)
class Builder:
    """Who records a generation: the control scope its records are kept in, the exact version of
    the code that writes them, and what they are kept under."""

    scope_id: str
    producer: VersionRef
    retention_ref: str


def record_octets(body: Mapping[str, Any]) -> int:
    """What PostgreSQL counts for ``body``: jsonb is written out with one blank after each comma
    and colon, and with every character beyond the control characters as it is."""
    return len(json.dumps(body, ensure_ascii=False).encode("utf-8", "surrogatepass"))


def is_sealed(body: Any, digest: str) -> bool:
    """Whether ``body`` is the logical artifact that ``digest`` names. One that is no artifact at
    all is not."""
    try:
        return owner_digest("logical-artifact/1", body).hex == digest
    except ValueError:  # the codec's refusals
        return False


def _record_writer() -> Callable[..., VersionRef]:
    """The writer, holding the producer's seal."""
    own = producer_seal(PRODUCER)

    def store(
        conn: Connection, builder: Builder, body: Mapping[str, Any], kind: str, name: str,
        now: datetime,
    ) -> VersionRef:  # fmt: skip
        sealed = seal_artifact(body, kind, name)
        if record_octets(sealed) > RECORD_OCTETS:  # before the database refuses it as an error
            raise CommitRefusal("projection_exceeds_bound", "unavailable", kind)
        return store_artifact(
            conn, builder.scope_id, sealed, producer=own,
            producer_ref=builder.producer.to_json(), retention_ref=builder.retention_ref,
            recorded_at=now,
        )  # fmt: skip

    return store


store_record: Final = _record_writer()


__all__ = [
    "PRODUCER",
    "RECORD_OCTETS",
    "Builder",
    "is_sealed",
    "record_octets",
    "store_record",
]
