"""Exact artifact resolution and the transaction's own logical artifacts in
``engine_p2.artifact_version``.

A referenced artifact resolves only by its exact ``(kind, id, version)`` (globally unique), only
when the stored digest equals the reference's and only when it is stored in one of the scopes the
caller may read (the commit's owning and read scopes, each locked and checked for current control
and barriers first; ADR-164 §6): never a kind/id match, a latest version, a guessed body or an
artifact of another scope (that is answered as unresolved, never as existing elsewhere).

The transaction stores its own records as D201 logical artifacts (the D201 fixture registry
form): the owner body plus an ``artifact`` member ``{kind, id, version, digest}`` whose
digest is ``logical-artifact/1`` over the body minus only that digest, computed by the one codec.
They are registered under the D201 contract schema revision, which must already be registered
with the pinned D201 digest (the transaction never registers a schema).

``seal_artifact`` and ``store_artifact`` are the one sealing and insert path for such records,
public so a subtype owner records its own logical artifacts (in its ``then`` phase) through them
with its producer provenance: a producer name and the exact ``VersionRef`` of the validator that
produced it (ADR-165 §7); an empty or malformed provenance is refused.

Logical-artifact kinds are owned (ADR-191 §5, ADR-193 §6, D-DATA02B-9): ``ARTIFACT_KIND_PRODUCERS``
reserves each kind a sole producer writes to that producer, and the reservation is bound to the
producer's ``ProducerSeal``, not to a name: each reserved producer mints its one seal with
``producer_seal`` once per process, when its module loads (a second mint of a name is refused,
so a module that tried to take an owner's seal first would break that owner's import loudly; the
minting modules are pinned by a test). ``store_artifact`` refuses, before writing, a reserved kind
stored with anything but its producer's own seal object, and a plain producer name that is a
reserved producer's (``artifact_kind_owned``): a caller cannot borrow an owner's name for its own
records either. Unreserved kinds take a plain, non-empty producer name.

A record is registered under the D201 contract schema revision unless its producer names another
registered schema document (``schema=``; the D202 content documents of the content owner), whose
revision must already be registered with its pinned digest.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

import psycopg

from engine.codec import (
    CODEC_ID,
    CodecError,
    VersionRef,
    encode,
    owner_digest,
)
from engine.schemas import D201, SchemaDocument

from .refusals import CommitRefusal
from .subtypes import StoredArtifact

Connection = psycopg.Connection[Any]
D201_SCHEMA_VERSION: Final = "1"
ARTIFACT_PROFILE: Final = "logical-artifact/1"
PRODUCER: Final = "canonical commits"
# Each reserved logical-artifact kind and the one producer that may store it (module docstring).
ARTIFACT_KIND_PRODUCERS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "CanonicalChangeEffect": PRODUCER,
        "ChangeAttempt": PRODUCER,
        "CommitGroupReceipt": PRODUCER,
        "NativeHandleAttachment": "native handles",
        "ContentManifest": "canonical content",
        "PartitionContent": "canonical content",
    }
)


_MINT: Final = object()
_MINTED: dict[str, ProducerSeal] = {}


class ProducerSeal:
    """A reserved producer's writer identity (module docstring): minted only by
    ``producer_seal``, compared by identity, never copied or pickled."""

    __slots__ = ("name",)

    def __init__(self, name: str, mint: object) -> None:
        if mint is not _MINT:
            raise TypeError("a producer seal is minted only by producer_seal")
        self.name = name

    def __copy__(self) -> ProducerSeal:
        raise TypeError("a producer seal is never copied")

    def __deepcopy__(self, memo: object) -> ProducerSeal:
        raise TypeError("a producer seal is never copied")

    def __reduce__(self) -> Any:
        raise TypeError("a producer seal is never pickled")

    def __repr__(self) -> str:
        return f"ProducerSeal({self.name!r})"


def producer_seal(name: str) -> ProducerSeal:
    """The one seal of the reserved producer ``name``, minted once per process."""
    if name not in set(ARTIFACT_KIND_PRODUCERS.values()):
        raise ValueError(f"{name!r} reserves no artifact kind")
    if name in _MINTED:
        raise RuntimeError(f"the seal of {name!r} is already minted")
    seal = _MINTED[name] = ProducerSeal(name, _MINT)
    return seal


SEAL: Final = producer_seal(PRODUCER)  # the transaction's own records


def _producer_name(producer: str | ProducerSeal, kind: str) -> str:
    owner = ARTIFACT_KIND_PRODUCERS.get(kind)
    if type(producer) is ProducerSeal:
        if _MINTED.get(producer.name) is not producer:  # pragma: no cover - minted only here
            raise CommitRefusal("artifact_kind_owned", "forbidden", "not a minted seal")
        if owner is not None and owner != producer.name:
            raise CommitRefusal("artifact_kind_owned", "forbidden", f"{kind} is {owner}'s")
        return producer.name
    if type(producer) is not str or not producer.strip():
        raise CommitRefusal("artifact_provenance", "invalid", "no producer")
    if owner is not None:
        raise CommitRefusal("artifact_kind_owned", "forbidden", f"{kind} is {owner}'s")
    if producer in set(ARTIFACT_KIND_PRODUCERS.values()):
        raise CommitRefusal(
            "artifact_kind_owned", "forbidden", f"{producer} writes only with its seal"
        )
    return producer


def jsonb(value: Any) -> str:
    """The codec's canonical text of a plain JSON value, for a ``jsonb`` parameter."""
    return encode(value).decode("utf-8")


def require_schema_revision(conn: Connection, document: SchemaDocument = D201) -> None:
    """Refuse unless ``document``'s schema revision (default the D201 contracts) is registered
    with its pinned digest."""
    row = conn.execute(
        b"SELECT schema_digest FROM engine_p2.schema_revision WHERE schema_uri = %s"
        b" AND version = %s",
        (document.uri, document.version),
    ).fetchone()
    if row is None or row[0] != document.sha256:
        raise CommitRefusal(
            "schema_revision_unregistered", "unavailable", f"{document.uri} is not registered"
        )


def resolve(conn: Connection, ref: VersionRef, *, scopes: Sequence[str]) -> StoredArtifact | None:
    """The registered artifact of exactly ``ref`` stored in one of ``scopes``, or ``None``
    (absent, another digest or another scope)."""
    row = conn.execute(
        b"SELECT scope_id, schema_uri, schema_version, body, body_object_id, digest"
        b" FROM engine_p2.artifact_version WHERE kind = %s AND artifact_id = %s AND version = %s"
        b" AND scope_id = ANY(%s)",
        (ref.kind, ref.id, ref.version, list(scopes)),
    ).fetchone()
    if row is None or row[5] != ref.digest:
        return None
    scope, uri, version, body, object_id, _ = row
    return StoredArtifact(scope, ref, uri, version, body, object_id)


def seal_artifact(body: Mapping[str, Any], kind: str, artifact_id: str) -> dict[str, Any]:
    """``body`` as a logical artifact: its ``artifact`` member carries the logical digest."""
    record = copy.deepcopy(dict(body))
    record["artifact"] = {"kind": kind, "id": artifact_id, "version": "1", "digest": "0" * 64}
    record["artifact"]["digest"] = owner_digest(ARTIFACT_PROFILE, record).hex
    return record


def ref_of(record: Mapping[str, Any]) -> VersionRef:
    return VersionRef.from_json(record["artifact"])


def store_artifact(
    conn: Connection,
    scope_id: str,
    record: Mapping[str, Any],
    *,
    producer: str | ProducerSeal,
    producer_ref: Mapping[str, Any],
    retention_ref: str,
    recorded_at: datetime,
    schema: SchemaDocument = D201,
) -> VersionRef:
    """Insert one sealed logical artifact (an existing identity is refused by the key) with its
    provenance: ``producer`` (a reserved producer's seal, or a plain non-empty name) and
    ``producer_ref`` (the exact ``VersionRef`` of the producing validator, as JSON); a reserved
    kind only with its producer's seal, under ``schema`` (module docstring)."""
    try:
        VersionRef.from_json(dict(producer_ref))
    except (CodecError, KeyError, TypeError, ValueError):
        raise CommitRefusal("artifact_provenance", "invalid", "no producer reference") from None
    ref = ref_of(record)
    name = _producer_name(producer, ref.kind)
    if owner_digest(ARTIFACT_PROFILE, record).hex != ref.digest:
        raise CommitRefusal("artifact_digest", "invalid", "not a sealed logical artifact")
    if schema != D201:
        require_schema_revision(conn, schema)
    conn.execute(
        b"INSERT INTO engine_p2.artifact_version (scope_id, kind, artifact_id, version,"
        b" schema_uri, schema_version, body, body_object_id, digest, digest_subject,"
        b" digest_codec, producer_ref, retention_ref, recorded_at, producer)"
        b" VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, NULL, %s, %s, %s, %s::jsonb, %s, %s, %s)",
        (
            scope_id, ref.kind, ref.id, ref.version, schema.uri, schema.version,
            jsonb(record), ref.digest, ARTIFACT_PROFILE, CODEC_ID,
            jsonb(dict(producer_ref)), retention_ref, recorded_at, name,
        ),
    )  # fmt: skip
    return ref
