"""Exact typed references: D201 VersionRef/NativeRef/LogicalRef/ProducerVersionRef/KnowledgeCut,
C201's producer Ref with its structured Digest, C202's ArtifactRef and the C202 port NativeRef.

Each parser enforces its source definition exactly (closed properties, required fields,
lengths, enums, digest patterns) and returns a frozen typed value carrying its schema URI. The
unions are kept apart: D201 ``LogicalRef`` admits ``D201.SourceRecordHandleV2`` natives, while
the C202 port union (``Port_D201_NativeRef``) does not, so a reduced union is never published
under the full D201 URI or the reverse. ``ProducerVersionRef`` is a true ``oneOf``: a D201
VersionRef (hex digest), a C201 Ref (structured ``{algorithm, hex, subject}`` digest, no
schema_version) or a C202 ArtifactRef (string digest plus schema_version). An original producer
digest is never rewritten or re-encoded into another producer's form.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import ClassVar, Final, NoReturn, Self

from .canonical_json import JsonNumber, JsonValue

D201_SCHEMA_ID: Final = "urn:enargeia:phase2:D201:contracts:1"
C201_SCHEMA_ID: Final = "urn:enargeia:phase2:c201:candidate:1"
C202_SCHEMA_ID: Final = "urn:enargeia:design:phase2:C202:contracts:1"

ID_MAX_LENGTH: Final = 512
# Knowledge sequences are stored as PostgreSQL bigint (engine_p2 D201 schema).
MAX_SEQUENCE: Final = 2**63 - 1
_HEX64: Final = re.compile(r"[a-f0-9]{64}")
_SURROGATE: Final = re.compile("[\ud800-\udfff]")

# D201-contracts.json /$defs/NativeRef/properties/kind/enum
D201_NATIVE_KINDS: Final = (
    "F1.UseEvaluation",
    "F2.NativeObservation",
    "F2.AcceptedBatch",
    "F2.CoverageRecord",
    "F3.SourceRecordHandle",
    "C201.NativeObservationV2",
    "C201.NativeAcceptedBatchV2",
    "D201.SourceRecordHandleV2",
)
# C202-contracts.json /$defs/Port_D201_NativeRef/properties/kind/enum (no D201 V2 handle)
C202_PORT_NATIVE_KINDS: Final = (
    "F1.UseEvaluation",
    "F2.NativeObservation",
    "F2.AcceptedBatch",
    "F2.CoverageRecord",
    "F3.SourceRecordHandle",
    "C201.NativeObservationV2",
    "C201.NativeAcceptedBatchV2",
)
# C201-contracts.json /$defs/Digest
C201_DIGEST_ALGORITHMS: Final = ("sha256",)
C201_DIGEST_SUBJECTS: Final = (
    "original_bytes",
    "selected_projection",
    "extraction",
    "manifest",
    "schema",
    "contract",
    "safe_request_fingerprint",
)


class RefError(ValueError):
    """A value is not an instance of the named typed reference definition."""

    def __init__(self, definition: str, detail: str) -> None:
        super().__init__(f"{definition}: {detail}")
        self.definition = definition
        self.detail = detail


def _reject(definition: str, detail: str) -> NoReturn:
    raise RefError(definition, detail)


def _closed(
    value: JsonValue, definition: str, required: tuple[str, ...]
) -> Mapping[str, JsonValue]:
    if not isinstance(value, Mapping):
        _reject(definition, "must be a JSON object")
    extra = sorted(set(value) - set(required))
    if extra:
        _reject(definition, f"unexpected properties {extra}")
    missing = [name for name in required if name not in value]
    if missing:
        _reject(definition, f"missing required properties {missing}")
    return value


def _string(value: JsonValue, definition: str, name: str, *, max_length: int | None) -> str:
    if not isinstance(value, str):
        _reject(definition, f"{name} must be a string")
    if _SURROGATE.search(value) is not None:
        _reject(definition, f"{name} contains a lone surrogate")
    if len(value) < 1 or (max_length is not None and len(value) > max_length):
        bound = f"1..{max_length}" if max_length is not None else "at least 1"
        _reject(definition, f"{name} must have {bound} characters")
    return value


def _id(value: JsonValue, definition: str, name: str) -> str:
    return _string(value, definition, name, max_length=ID_MAX_LENGTH)


def _hex(value: JsonValue, definition: str, name: str) -> str:
    if not isinstance(value, str) or _HEX64.fullmatch(value) is None:
        _reject(definition, f"{name} must be 64 lowercase hexadecimal characters")
    return value


def _enum(value: JsonValue, definition: str, name: str, allowed: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in allowed:
        _reject(definition, f"{name} {value!r} is not one of {list(allowed)}")
    return value


@dataclass(frozen=True, slots=True)
class VersionRef:
    """D201 ``VersionRef`` (also the shape of C202's ``Port_D201_VersionRef``)."""

    SCHEMA_URI: ClassVar[str] = f"{D201_SCHEMA_ID}#/$defs/VersionRef"
    kind: str
    id: str
    version: str
    digest: str

    @classmethod
    def from_json(cls, value: JsonValue) -> Self:
        name = "VersionRef"
        record = _closed(value, name, ("kind", "id", "version", "digest"))
        return cls(
            kind=_id(record["kind"], name, "kind"),
            id=_id(record["id"], name, "id"),
            version=_id(record["version"], name, "version"),
            digest=_hex(record["digest"], name, "digest"),
        )

    def to_json(self) -> dict[str, JsonValue]:
        return {"kind": self.kind, "id": self.id, "version": self.version, "digest": self.digest}


@dataclass(frozen=True, slots=True)
class PortVersionRef(VersionRef):
    """C202 ``Port_D201_VersionRef``: the same shape under the C202 port schema URI."""

    SCHEMA_URI: ClassVar[str] = f"{C202_SCHEMA_ID}#/$defs/Port_D201_VersionRef"


@dataclass(frozen=True, slots=True)
class NativeRef:
    """D201 ``NativeRef``: a native evidence identity, never a version/digest ref."""

    SCHEMA_URI: ClassVar[str] = f"{D201_SCHEMA_ID}#/$defs/NativeRef"
    KINDS: ClassVar[tuple[str, ...]] = D201_NATIVE_KINDS
    kind: str
    id: str

    @classmethod
    def from_json(cls, value: JsonValue) -> Self:
        name = cls.__name__
        record = _closed(value, name, ("kind", "id"))
        return cls(_enum(record["kind"], name, "kind", cls.KINDS), _id(record["id"], name, "id"))

    def to_json(self) -> dict[str, JsonValue]:
        return {"kind": self.kind, "id": self.id}


@dataclass(frozen=True, slots=True)
class PortNativeRef(NativeRef):
    """C202 ``Port_D201_NativeRef``: the reduced union C202 proposals consume."""

    SCHEMA_URI: ClassVar[str] = f"{C202_SCHEMA_ID}#/$defs/Port_D201_NativeRef"
    KINDS: ClassVar[tuple[str, ...]] = C202_PORT_NATIVE_KINDS


@dataclass(frozen=True, slots=True)
class C201Digest:
    """C201 structured ``Digest``: algorithm, hex and declared subject are all retained."""

    SCHEMA_URI: ClassVar[str] = f"{C201_SCHEMA_ID}#/$defs/Digest"
    algorithm: str
    hex: str
    subject: str

    @classmethod
    def from_json(cls, value: JsonValue) -> C201Digest:
        name = "C201.Digest"
        record = _closed(value, name, ("algorithm", "hex", "subject"))
        return cls(
            algorithm=_enum(record["algorithm"], name, "algorithm", C201_DIGEST_ALGORITHMS),
            hex=_hex(record["hex"], name, "hex"),
            subject=_enum(record["subject"], name, "subject", C201_DIGEST_SUBJECTS),
        )

    def to_json(self) -> dict[str, JsonValue]:
        return {"algorithm": self.algorithm, "hex": self.hex, "subject": self.subject}


@dataclass(frozen=True, slots=True)
class C201Ref:
    """C201 producer ``Ref``: no schema_version, structured digest."""

    SCHEMA_URI: ClassVar[str] = f"{C201_SCHEMA_ID}#/$defs/Ref"
    kind: str
    id: str
    version: str
    digest: C201Digest

    @classmethod
    def from_json(cls, value: JsonValue) -> C201Ref:
        name = "C201.Ref"
        record = _closed(value, name, ("kind", "id", "version", "digest"))
        return cls(
            kind=_string(record["kind"], name, "kind", max_length=None),
            id=_id(record["id"], name, "id"),
            version=_string(record["version"], name, "version", max_length=None),
            digest=C201Digest.from_json(record["digest"]),
        )

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "kind": self.kind,
            "id": self.id,
            "version": self.version,
            "digest": self.digest.to_json(),
        }


@dataclass(frozen=True, slots=True)
class C202ArtifactRef:
    """C202 ``ArtifactRef``: its own schema_version and a string digest."""

    SCHEMA_URI: ClassVar[str] = f"{C202_SCHEMA_ID}#/$defs/ArtifactRef"
    id: str
    version: str
    kind: str
    schema_version: str
    digest: str

    @classmethod
    def from_json(cls, value: JsonValue) -> C202ArtifactRef:
        name = "C202.ArtifactRef"
        record = _closed(value, name, ("id", "version", "kind", "schema_version", "digest"))
        return cls(
            id=_string(record["id"], name, "id", max_length=None),
            version=_string(record["version"], name, "version", max_length=None),
            kind=_string(record["kind"], name, "kind", max_length=None),
            schema_version=_string(
                record["schema_version"], name, "schema_version", max_length=None
            ),
            digest=_hex(record["digest"], name, "digest"),
        )

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "id": self.id,
            "version": self.version,
            "kind": self.kind,
            "schema_version": self.schema_version,
            "digest": self.digest,
        }


@dataclass(frozen=True, slots=True)
class KnowledgeCut:
    """D201 ``KnowledgeCut``: one scope at an exact nonnegative integer sequence."""

    SCHEMA_URI: ClassVar[str] = f"{D201_SCHEMA_ID}#/$defs/KnowledgeCut"
    scope_id: str
    sequence: int

    @classmethod
    def from_json(cls, value: JsonValue) -> KnowledgeCut:
        name = "KnowledgeCut"
        record = _closed(value, name, ("scope_id", "sequence"))
        return cls(_id(record["scope_id"], name, "scope_id"), _integer(record["sequence"], name))

    def to_json(self) -> dict[str, JsonValue]:
        return {"scope_id": self.scope_id, "sequence": self.sequence}


def _integer(value: JsonValue, definition: str) -> int:
    if isinstance(value, bool):
        _reject(definition, "sequence must be an integer, not a boolean")
    if isinstance(value, int):
        number = value
    elif isinstance(value, JsonNumber):
        if value.negative or (value.digits and value.exponent < len(value.digits) - 1):
            _reject(definition, "sequence must be a nonnegative integer")
        # Bound before converting: a short token such as 1e100000000 must not build a huge int.
        if value.digits and value.exponent > 18:
            _reject(definition, "sequence exceeds the bigint knowledge sequence range")
        number = int(value.as_decimal())
    else:
        _reject(definition, "sequence must be an integer")
    if number < 0:
        _reject(definition, "sequence must be nonnegative")
    if number > MAX_SEQUENCE:
        _reject(definition, "sequence exceeds the bigint knowledge sequence range")
    return number


type LogicalRef = VersionRef | NativeRef
type PortLogicalRef = PortVersionRef | PortNativeRef
type ProducerVersionRef = VersionRef | C201Ref | C202ArtifactRef


def _one_of[T](
    value: JsonValue, definition: str, branches: tuple[Callable[[JsonValue], T], ...]
) -> T:
    matches: list[T] = []
    failures: list[str] = []
    for parse in branches:
        try:
            matches.append(parse(value))
        except RefError as exc:
            failures.append(str(exc))
    if len(matches) != 1:
        why = "matches no branch" if not matches else f"matches {len(matches)} branches"
        _reject(definition, f"{why} ({'; '.join(failures)})")
    return matches[0]


_LOGICAL: Final[tuple[Callable[[JsonValue], LogicalRef], ...]] = (
    VersionRef.from_json,
    NativeRef.from_json,
)
_PORT_LOGICAL: Final[tuple[Callable[[JsonValue], PortLogicalRef], ...]] = (
    PortVersionRef.from_json,
    PortNativeRef.from_json,
)
_PRODUCER: Final[tuple[Callable[[JsonValue], ProducerVersionRef], ...]] = (
    VersionRef.from_json,
    C201Ref.from_json,
    C202ArtifactRef.from_json,
)


def parse_logical_ref(value: JsonValue) -> LogicalRef:
    """D201 ``LogicalRef`` = oneOf(VersionRef, NativeRef)."""
    return _one_of(value, "LogicalRef", _LOGICAL)


def parse_port_logical_ref(value: JsonValue) -> PortLogicalRef:
    """C202 ``Port_D201_LogicalRef`` = oneOf(Port_D201_VersionRef, Port_D201_NativeRef)."""
    return _one_of(value, "Port_D201_LogicalRef", _PORT_LOGICAL)


def parse_producer_version_ref(value: JsonValue) -> ProducerVersionRef:
    """D201 ``ProducerVersionRef`` = oneOf(VersionRef, C201 Ref, C202 ArtifactRef)."""
    return _one_of(value, "ProducerVersionRef", _PRODUCER)
