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
``producer_seal`` once per process, when its module loads, and keeps it only in the closure of
the function that stores with it (a second mint of a name is refused, so a module that tried to
take an owner's seal first would break that owner's import loudly; the minting modules are pinned
by a test). No module attribute holds a seal or the registry of minted seals (ADR-194 §2): a seal
is not borrowed by importing it, though in-process Python cannot stop deliberate reflection. A
reserved producer that accepts its kinds through a subtype validator binds that validator's exact
type with its seal, once (``bind_producer_validator``, ADR-197 §4).

Inside a subtype's phase (``phase_guard``) ``store_artifact`` stores only in one of the change's
owning scopes (``phase_write_scope``), and ``accept_artifact`` is a phase's one way to bind a
stored artifact to its scope's assigned commit (ADR-197 §4): only after this transaction
assigned the commits (never on a replay), and only an artifact produced for the dispatched
validator: a reserved kind only when the dispatched validator is exactly the type its producer
bound, an unreserved kind only when its stored ``producer_ref`` is the dispatched validator's
reference (``acceptance_producer``, forbidden). Both are counted by the phase guard through the
one counting call it issues, held only in these functions' closure (ADR-194 §1, ADR-197 §6).
``store_artifact`` refuses, before writing, a reserved kind
stored with anything but its producer's own seal object, and a plain producer name that is a
reserved producer's (``artifact_kind_owned``): a caller cannot borrow an owner's name for its own
records either. Unreserved kinds take a plain, non-empty producer name.

A record is registered under the D201 contract schema revision unless its producer names another
registered schema document (``schema=``; the D202 content documents of the content owner), whose
revision must already be registered with its pinned digest.

A kind of ``EXACT_PROFILES`` is no logical artifact: D201 gives its accepted record a digest
profile of its own and no ``artifact`` member (``release-record/1``: "Registry digest is outside
body"). ``store_exact_record`` stores such a body as it is, with its digest beside it, by the same
rules for its producer and phase; ``store_artifact`` refuses the kind (``artifact_profile``).
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, Protocol

import psycopg

from engine.codec import (
    CODEC_ID,
    CodecError,
    VersionRef,
    encode,
    owner_digest,
)
from engine.schemas import D201, SchemaDocument

from . import phase_guard
from .refusals import CommitRefusal
from .subtypes import StoredArtifact

Connection = psycopg.Connection[Any]
D201_SCHEMA_VERSION: Final = "1"
ARTIFACT_PROFILE: Final = "logical-artifact/1"
# Each kind that is stored as its exact body, and the digest profile of it (module docstring).
EXACT_PROFILES: Final[Mapping[str, str]] = MappingProxyType(
    {"EngineReleaseManifest": "release-record/1"}
)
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
        "RepairPlan": "repair runs",
        "RepairContainment": "repair runs",
        "RepairTransition": "repair runs",
        "GenerationManifest": "canonical projections",
        "GenerationAccount": "canonical projections",
        "IndexOperationPlan": "canonical projections",
        "IndexOperationOutcome": "canonical projections",
        "EngineReleaseManifest": "generation releases",
        "GenerationValidation": "generation releases",
        "KnowledgeVectorValidation": "generation releases",
        "ReleaseComparison": "generation releases",
        "ReleaseOperationPlan": "generation releases",
        "ReleaseOperationOutcome": "generation releases",
        "SegmentSetPlan": "canonical segments",
        "SegmentValidation": "canonical segments",
        "SegmentManifest": "canonical segments",
        "BlockingPolicy": "resolution candidates",
        "EligiblePopulation": "resolution candidates",
        "ResolutionTask": "resolution candidates",
        "ResolutionFrame": "resolution candidates",
        "CandidateRunPlan": "resolution candidates",
        "CandidateBlock": "resolution candidates",
        "CandidateRun": "resolution candidates",
    }
)


class ProducerSeal:
    """A reserved producer's writer identity (module docstring): minted only by
    ``producer_seal``, compared by identity, never constructed, copied or pickled."""

    __slots__ = ("name",)
    name: str

    def __init__(self, *_: object) -> None:
        raise TypeError("a producer seal is minted only by producer_seal")

    def __copy__(self) -> ProducerSeal:
        raise TypeError("a producer seal is never copied")

    def __deepcopy__(self, memo: object) -> ProducerSeal:
        raise TypeError("a producer seal is never copied")

    def __reduce__(self) -> Any:
        raise TypeError("a producer seal is never pickled")

    def __repr__(self) -> str:
        return f"ProducerSeal({self.name!r})"


def _seal_registry() -> tuple[
    Callable[[str], ProducerSeal],
    Callable[[object], str | None],
    Callable[[ProducerSeal, type], None],
    Callable[[str], type | None],
]:
    """The minting function, the minted-seal test and the producers' bound validator types over
    one registry that only these closures hold (ADR-194 §2, ADR-197 §4): no module attribute
    holds a seal or the registry."""
    minted: dict[str, ProducerSeal] = {}
    bound: dict[str, type] = {}

    def producer_seal(name: str) -> ProducerSeal:
        """The one seal of the reserved producer ``name``, minted once per process: keep it in
        the owner's closure, never in a module attribute."""
        if name not in set(ARTIFACT_KIND_PRODUCERS.values()):
            raise ValueError(f"{name!r} reserves no artifact kind")
        if name in minted:
            raise RuntimeError(f"the seal of {name!r} is already minted")
        seal = object.__new__(ProducerSeal)
        object.__setattr__(seal, "name", name)
        minted[name] = seal
        return seal

    def minted_name(seal: object) -> str | None:
        """The producer of ``seal`` if it is exactly a minted seal, else ``None``."""
        name = getattr(seal, "name", None)
        return name if type(name) is str and minted.get(name) is seal else None

    def bind_producer_validator(seal: ProducerSeal, validator_type: type) -> None:
        """Bind the exact subtype-validator type through which the seal's producer accepts its
        reserved kinds (``accept_artifact``): once per producer, with its own minted seal."""
        name = minted_name(seal)
        if name is None or not isinstance(validator_type, type):
            raise TypeError("a producer binds its validator type with its own minted seal")
        if name in bound:
            raise RuntimeError(f"the validator of {name!r} is already bound")
        bound[name] = validator_type

    def bound_validator(name: str) -> type | None:
        return bound.get(name)

    return producer_seal, minted_name, bind_producer_validator, bound_validator


producer_seal, _minted_name, bind_producer_validator, _bound_validator = _seal_registry()


def _producer_name(producer: str | ProducerSeal, kind: str) -> str:
    owner = ARTIFACT_KIND_PRODUCERS.get(kind)
    if type(producer) is ProducerSeal:
        name = _minted_name(producer)
        if name is None:
            raise CommitRefusal("artifact_kind_owned", "forbidden", "not a minted seal")
        if owner is not None and owner != name:
            raise CommitRefusal("artifact_kind_owned", "forbidden", f"{kind} is {owner}'s")
        return name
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


def _logical_digest(record: Mapping[str, Any]) -> str:
    """The record's ``logical-artifact/1`` digest; a record that is no JSON tree (a cycle, a
    shared container, too deep) is the typed ``artifact_shape`` (re-review NIT-3)."""
    try:
        return owner_digest(ARTIFACT_PROFILE, record).hex
    except CodecError as error:
        raise CommitRefusal("artifact_shape", "invalid", f"not plain JSON: {error}") from None


def seal_artifact(body: Mapping[str, Any], kind: str, artifact_id: str) -> dict[str, Any]:
    """``body`` as a logical artifact: its ``artifact`` member carries the logical digest."""
    record = copy.deepcopy(dict(body))
    record["artifact"] = {"kind": kind, "id": artifact_id, "version": "1", "digest": "0" * 64}
    record["artifact"]["digest"] = _logical_digest(record)
    return record


def ref_of(record: Mapping[str, Any]) -> VersionRef:
    return VersionRef.from_json(record["artifact"])


class _StoreArtifact(Protocol):
    def __call__(
        self,
        conn: Connection,
        scope_id: str,
        record: Mapping[str, Any],
        *,
        producer: str | ProducerSeal,
        producer_ref: Mapping[str, Any],
        retention_ref: str,
        recorded_at: datetime,
        schema: SchemaDocument = D201,
    ) -> VersionRef: ...


class _StoreExactRecord(Protocol):
    def __call__(
        self,
        conn: Connection,
        scope_id: str,
        kind: str,
        record_id: str,
        record: Mapping[str, Any],
        *,
        producer: ProducerSeal,
        producer_ref: Mapping[str, Any],
        retention_ref: str,
        recorded_at: datetime,
    ) -> VersionRef: ...


class _AcceptArtifact(Protocol):
    def __call__(self, conn: Connection, ref: VersionRef) -> tuple[str, int]: ...


def exact_digest(kind: str, record: Mapping[str, Any]) -> str:
    """The digest of a record of ``EXACT_PROFILES``, over its whole body."""
    profile = EXACT_PROFILES.get(kind)
    if profile is None:
        raise CommitRefusal("artifact_profile", "invalid", f"{kind} has no profile of its own")
    try:
        return owner_digest(profile, record).hex
    except ValueError as error:  # the codec's refusals
        raise CommitRefusal("artifact_shape", "invalid", str(error)) from None


def _kernel_paths() -> tuple[_StoreArtifact, _StoreExactRecord, _AcceptArtifact]:
    """``store_artifact``, ``store_exact_record`` and ``accept_artifact``, holding the phase
    guard's one counting call in their closure (ADR-197 §6): no module attribute holds it."""
    count = phase_guard.counter()

    def insert(
        conn: Connection,
        scope_id: str,
        ref: VersionRef,
        record: Mapping[str, Any],
        *,
        profile: str,
        name: str,
        producer_ref: Mapping[str, Any],
        retention_ref: str,
        recorded_at: datetime,
        schema: SchemaDocument,
    ) -> VersionRef:
        if schema != D201:
            require_schema_revision(conn, schema)
        view = phase_guard.active(conn)
        in_phase = view is not None and view.in_phase
        if view is not None and in_phase and scope_id not in view.owning_scopes:
            raise CommitRefusal(
                "phase_write_scope", "forbidden",
                "a phase stores only in its change's owning scopes",
            )  # fmt: skip
        rows = _insert_artifact(
            conn, scope_id, ref, record, schema, producer_ref, retention_ref, recorded_at, name,
            profile,
        )  # fmt: skip
        if in_phase:
            count(conn, phase_guard.ARTIFACTS, rows)  # a phase's kernel-path insert (ADR-194 §1)
        return ref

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
        """Insert one sealed logical artifact (an existing identity is refused by the key) with
        its provenance: ``producer`` (a reserved producer's seal, or a plain non-empty name) and
        ``producer_ref`` (the exact ``VersionRef`` of the producing validator, as JSON); a
        reserved kind only with its producer's seal, under ``schema`` (module docstring)."""
        _require_provenance(producer_ref)
        ref = ref_of(record)
        name = _producer_name(producer, ref.kind)
        if ref.kind in EXACT_PROFILES:
            raise CommitRefusal("artifact_profile", "invalid", f"{ref.kind} is stored as it is")
        if _logical_digest(record) != ref.digest:
            raise CommitRefusal("artifact_digest", "invalid", "not a sealed logical artifact")
        return insert(
            conn, scope_id, ref, record, profile=ARTIFACT_PROFILE, name=name,
            producer_ref=producer_ref, retention_ref=retention_ref, recorded_at=recorded_at,
            schema=schema,
        )  # fmt: skip

    def store_exact_record(
        conn: Connection,
        scope_id: str,
        kind: str,
        record_id: str,
        record: Mapping[str, Any],
        *,
        producer: ProducerSeal,
        producer_ref: Mapping[str, Any],
        retention_ref: str,
        recorded_at: datetime,
    ) -> VersionRef:
        """Insert ``record`` as it is, as ``kind`` ``record_id`` version 1, with the digest of the
        kind's own profile beside it (module docstring). Returned: its reference by that digest."""
        _require_provenance(producer_ref)
        name = _producer_name(producer, kind)
        ref = VersionRef(kind, record_id, "1", exact_digest(kind, record))
        return insert(
            conn, scope_id, ref, record, profile=EXACT_PROFILES[kind], name=name,
            producer_ref=producer_ref, retention_ref=retention_ref, recorded_at=recorded_at,
            schema=D201,
        )  # fmt: skip

    def accept_artifact(conn: Connection, ref: VersionRef) -> tuple[str, int]:
        """Bind the artifact of exactly ``ref`` to its change's assigned commit (module
        docstring, ADR-197 §4): only inside a subtype's ``apply`` or ``then`` phase of an
        acceptance on ``conn`` after this transaction assigned the commits (never on a replay),
        only an artifact stored with its exact digest in one of the change's owning scopes and
        produced for the dispatched validator, at that scope's commit. The kernel's path for a
        phase's acceptance rows: any other insert into ``engine_p2.accepted_artifact`` from a
        phase is ``subtype_kernel_write``. A binding already held at that commit is returned as
        it is; one at another commit is ``artifact_accepted`` (conflict); only a concurrent
        transaction's binding raises the database's ``UniqueViolation``."""
        view = phase_guard.active(conn)
        if view is None or not view.in_phase or view.cuts is None:
            raise CommitRefusal(
                "acceptance_phase_required", "forbidden",
                "an artifact is accepted only in its change's post-assignment phase",
            )  # fmt: skip
        row = conn.execute(
            b"SELECT scope_id, digest, producer_ref FROM engine_p2.artifact_version"
            b" WHERE kind = %s AND artifact_id = %s AND version = %s AND scope_id = ANY(%s)",
            (ref.kind, ref.id, ref.version, sorted(view.cuts)),
        ).fetchone()
        if row is None or row[1] != ref.digest:
            raise CommitRefusal("artifact_unavailable", "unavailable", f"{ref.kind} {ref.id}")
        scope_id = str(row[0])
        owner = ARTIFACT_KIND_PRODUCERS.get(ref.kind)
        if owner is not None:
            bound = _bound_validator(owner)
            produced = bound is not None and view.validator_type is bound
        else:
            produced = row[2] == view.validator.to_json()
        if not produced:
            raise CommitRefusal(
                "acceptance_producer", "forbidden",
                f"{ref.kind} {ref.id} was not produced for this change's validator",
            )  # fmt: skip
        sequence = view.cuts[scope_id]
        held = conn.execute(
            b"SELECT knowledge_sequence FROM engine_p2.accepted_artifact WHERE scope_id = %s"
            b" AND kind = %s AND artifact_id = %s AND version = %s",
            (scope_id, ref.kind, ref.id, ref.version),
        ).fetchone()
        if held is not None:
            if int(held[0]) == sequence:
                return scope_id, sequence
            raise CommitRefusal("artifact_accepted", "conflict", f"{ref.kind} {ref.id}")
        rows = conn.execute(
            b"INSERT INTO engine_p2.accepted_artifact (scope_id, kind, artifact_id, version,"
            b" knowledge_sequence) VALUES (%s, %s, %s, %s, %s)",
            (scope_id, ref.kind, ref.id, ref.version, sequence),
        ).rowcount
        count(conn, phase_guard.ACCEPTANCES, rows)
        return scope_id, sequence

    return store_artifact, store_exact_record, accept_artifact


store_artifact, store_exact_record, accept_artifact = _kernel_paths()


def _require_provenance(producer_ref: Mapping[str, Any]) -> None:
    try:
        VersionRef.from_json(dict(producer_ref))
    except (CodecError, KeyError, TypeError, ValueError):
        raise CommitRefusal("artifact_provenance", "invalid", "no producer reference") from None


def _insert_artifact(
    conn: Connection,
    scope_id: str,
    ref: VersionRef,
    record: Mapping[str, Any],
    schema: SchemaDocument,
    producer_ref: Mapping[str, Any],
    retention_ref: str,
    recorded_at: datetime,
    name: str,
    profile: str,
) -> int:
    return conn.execute(
        b"INSERT INTO engine_p2.artifact_version (scope_id, kind, artifact_id, version,"
        b" schema_uri, schema_version, body, body_object_id, digest, digest_subject,"
        b" digest_codec, producer_ref, retention_ref, recorded_at, producer)"
        b" VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, NULL, %s, %s, %s, %s::jsonb, %s, %s, %s)",
        (
            scope_id, ref.kind, ref.id, ref.version, schema.uri, schema.version,
            jsonb(record), ref.digest, profile, CODEC_ID,
            jsonb(dict(producer_ref)), retention_ref, recorded_at, name,
        ),
    ).rowcount  # fmt: skip


def _kernel_writer() -> Callable[..., VersionRef]:
    """The transaction's own record writer, holding the kernel's seal in its closure."""
    seal = producer_seal(PRODUCER)

    def store_kernel_record(
        conn: Connection,
        scope_id: str,
        record: Mapping[str, Any],
        *,
        producer_ref: Mapping[str, Any],
        retention_ref: str,
        recorded_at: datetime,
    ) -> VersionRef:
        """Store one of the transaction's own records, only from the kernel's own writes."""
        view = phase_guard.active(conn)
        if view is None or view.in_phase or ref_of(record).kind not in KERNEL_KINDS:
            raise CommitRefusal(
                "artifact_kind_owned", "forbidden", "only the transaction stores its records"
            )
        return store_artifact(
            conn, scope_id, record, producer=seal, producer_ref=producer_ref,
            retention_ref=retention_ref, recorded_at=recorded_at,
        )  # fmt: skip

    return store_kernel_record


KERNEL_KINDS: Final = frozenset(k for k, p in ARTIFACT_KIND_PRODUCERS.items() if p == PRODUCER)
_store_kernel_record: Final = _kernel_writer()
