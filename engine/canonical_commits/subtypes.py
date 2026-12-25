"""The one registered subtype-validator dispatch port of the canonical transaction.

The generic transaction owns locks, participants, fences, roots, current control, expected heads,
frontiers, receipts and outboxes; it never interprets a change's semantic or native body. Each
change subtype's owner (the native-handle registration owner, the content and semantic
acceptance owners) installs exactly one ``SubtypeValidator`` per validator identity with
``SubtypeValidators.with_validator`` (the registry is immutable: an installation is a new
registry). The transaction dispatches by the effect's exact ``validator_version`` reference
(kind, id, version and digest) and calls the validator inside its own pinned, locked
transaction; the validator returns the complete allocation and head changes, which the
transaction then validates itself (the result must be exactly a ``ValidatedChange`` of exact
``Allocation``/``HeadChange`` tuples with ``str`` members; the allocation is compared with the
stored manifest the transaction resolves and reads itself).

* A change whose ``validator_version`` names no installed validator is refused
  (``subtype_unavailable``): it is never executed, and there is no generic fallback.
* An installed validator that does not declare the change's manifest kind or requested operation
  refuses it (``subtype_unsupported``).
* One current revision per validator identity: installing another version or digest of an
  installed validator's ``(kind, id)`` is refused (``ValueError``), as is a second installation
  of the same exact identity.
* An owner may reserve operations its validator declares to that validator alone
  (``with_validator(validator, exclusive=...)``, ADR-165 §2): installing a second validator that
  declares a reserved operation is refused (``ValueError``), and so is reserving an operation
  another installed validator already declares. Operations nobody reserves stay shareable (a
  ``correction`` across content families).

``with_validator`` reads the validator's ``identity`` once and keeps an exact copy of it (its
reference and its manifest kinds, operations and acts as the registry's own exact values,
ADR-197 §5): ``dispatch`` and the transaction use only that copy, so dispatching runs no
validator code, and an ``identity`` changed after installation changes nothing.

Nothing is installed in the shipped runtime, so the commit action stays unusable until a subtype
owner installs its validator.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, Protocol

import psycopg

from engine.codec import VersionRef

from .proposal import ChangeProposal
from .refusals import CommitRefusal

Connection = psycopg.Connection[Any]
MANIFEST_KINDS: Final = ("ContentManifest", "NativeHandlePlan")
OPERATIONS: Final = (
    "initial_accept",
    "append",
    "correction",
    "retraction",
    "resolution",
    "ontology_migration",
    "native_handle_registration",
)
# The F1 acts a participant's current-use bindings may name (F2 F1UseScope ``act``).
F1_ACTS: Final = (
    "access_document", "acquire_once", "acquire_recurring", "store", "extract", "derive",
    "serve", "download", "embed", "resell", "import_tenant_reference", "process_external",
    "notify_service", "notify_correction", "release_public",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class ValidatorIdentity:
    """What a subtype owner installs: the exact validator reference, the manifest kinds and
    requested operations it validates and the F1 acts every participant must bind currently."""

    validator: VersionRef
    manifest_kinds: frozenset[str]
    operations: frozenset[str]
    required_acts: frozenset[str]

    def __post_init__(self) -> None:
        if type(self.validator) is not VersionRef:
            raise TypeError("a validator identity is an exact D201 VersionRef")
        if not self.manifest_kinds or not self.manifest_kinds <= set(MANIFEST_KINDS):
            raise ValueError(f"manifest kinds must be among {MANIFEST_KINDS}")
        if not self.operations or not self.operations <= set(OPERATIONS):
            raise ValueError("requested operations must be D201 operations")
        if not self.required_acts or not self.required_acts <= set(F1_ACTS):
            raise ValueError("required acts must be F1 acts")


@dataclass(frozen=True, slots=True)
class StoredArtifact:
    """One registered ``engine_p2.artifact_version`` row, resolved by exact identity."""

    scope_id: str
    ref: VersionRef
    schema_uri: str
    schema_version: str
    body: Mapping[str, Any] | None = field(repr=False)
    body_object_id: str | None


@dataclass(frozen=True, slots=True)
class HeadState:
    """A locked canonical head as stored (``version`` ``None``: no head yet)."""

    scope_id: str
    kind: str
    object_id: str
    version: str | None
    revision: int


@dataclass(frozen=True, slots=True)
class PendingChange:
    """What a validator sees: its own fresh decoding of the proposal, deep copies of its exact
    resolved references (each stored in an owning or read scope of the change), the locked
    expected heads, the acting tenant, the transaction clock and the stored allocation the
    transaction read before calling it (``engine.canonical_commits.allocations``, ADR-193 §8: no
    subtype reads it again). They are the validator's copies: changing them changes nothing the
    transaction checks, stores or fingerprints (ADR-164 §5)."""

    proposal: ChangeProposal
    references: Mapping[str, StoredArtifact]
    heads: tuple[HeadState, ...]
    tenant_id: str
    now: datetime
    allocation: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class Allocation:
    """One output effect and the one owning scope it mutates."""

    effect_key: str
    owning_scope_id: str


@dataclass(frozen=True, slots=True)
class HeadChange:
    """The version a canonical head moves to at its scope's new commit."""

    scope_id: str
    kind: str
    object_id: str
    version: str


@dataclass(frozen=True, slots=True)
class ValidatedChange:
    """A validator's result: the complete allocation union (ascending encoded key) and every
    head change."""

    allocations: tuple[Allocation, ...]
    head_changes: tuple[HeadChange, ...]


class SubtypeValidator(Protocol):
    identity: ValidatorIdentity

    def validate(self, conn: Connection, change: PendingChange) -> ValidatedChange:
        """Validate the change's body inside the transaction (raise ``CommitRefusal``)."""
        ...


@dataclass(frozen=True, slots=True)
class Dispatched:
    """The installed validator of a change and the exact copy of its identity read once at
    installation (module docstring): the transaction reads the identity only from here."""

    validator: SubtypeValidator
    identity: ValidatorIdentity


def _snapshot(identity: object) -> ValidatorIdentity:
    """An exact copy of an installed validator's identity: its reference re-decoded, its
    members as the registry's own exact strings."""
    if type(identity) is not ValidatorIdentity:
        raise TypeError("a subtype validator declares a ValidatorIdentity")
    if type(identity.validator) is not VersionRef:
        raise TypeError("a validator identity is an exact D201 VersionRef")
    return ValidatorIdentity(
        VersionRef.from_json(identity.validator.to_json()),
        frozenset(k for k in MANIFEST_KINDS if k in frozenset(identity.manifest_kinds)),
        frozenset(o for o in OPERATIONS if o in frozenset(identity.operations)),
        frozenset(a for a in F1_ACTS if a in frozenset(identity.required_acts)),
    )


def _installed_entry(entry: Dispatched | SubtypeValidator) -> Dispatched:
    """A registry entry with its identity copied by ``_snapshot``, also for a caller-supplied
    ``Dispatched`` (exactly that type; re-review NIT-A, ADR-200 §6)."""
    if isinstance(entry, Dispatched):
        if type(entry) is not Dispatched:
            raise TypeError("an installed entry is exactly a Dispatched")
        return Dispatched(entry.validator, _snapshot(entry.identity))
    return Dispatched(entry, _snapshot(entry.identity))


class SubtypeValidators:
    """The immutable registry of installed subtype validators (module docstring)."""

    __slots__ = ("_installed", "_reserved")

    def __init__(
        self,
        installed: Mapping[tuple[str, str], Dispatched | SubtypeValidator] | None = None,
        reserved: Mapping[str, tuple[str, str]] | None = None,
    ) -> None:
        entries = {  # an identity is read once, here or by ``with_validator``, and copied exactly
            key: _installed_entry(entry) for key, entry in (installed or {}).items()
        }
        self._installed: Mapping[tuple[str, str], Dispatched] = MappingProxyType(entries)
        self._reserved: Mapping[str, tuple[str, str]] = MappingProxyType(dict(reserved or {}))
        for operation, owner in self._reserved.items():
            declaring = {
                key for key, v in self._installed.items() if operation in v.identity.operations
            }
            if declaring != {owner}:
                raise ValueError(f"operation {operation} is reserved to exactly {owner}")

    def with_validator(
        self, validator: SubtypeValidator, *, exclusive: Iterable[str] = ()
    ) -> SubtypeValidators:
        """A new registry with ``validator`` installed and the ``exclusive`` operations (each one
        it declares) reserved to it (module docstring)."""
        identity = _snapshot(validator.identity)  # read once (module docstring)
        key = identity.validator.kind, identity.validator.id
        if key in self._installed:
            raise ValueError(f"validator {key} already has a current revision installed")
        reserving = list(exclusive) if not isinstance(exclusive, str) else [exclusive]
        if any(type(op) is not str for op in reserving) or not set(reserving) <= set(
            identity.operations
        ):
            raise ValueError("a validator reserves only operations it declares")
        for operation in sorted(identity.operations):
            if operation in self._reserved:
                owner = self._reserved[operation]
                raise ValueError(f"operation {operation} is reserved to validator {owner}")
        for operation in sorted(set(reserving)):
            for other, installed in self._installed.items():
                if operation in installed.identity.operations:
                    raise ValueError(f"operation {operation} is already declared by {other}")
        reserved = {**self._reserved, **dict.fromkeys(reserving, key)}
        entry = Dispatched(validator, identity)
        return SubtypeValidators({**self._installed, key: entry}, reserved)

    @property
    def installed(self) -> tuple[ValidatorIdentity, ...]:
        return tuple(v.identity for _, v in sorted(self._installed.items()))

    @property
    def reserved(self) -> Mapping[str, tuple[str, str]]:
        """Each reserved operation and the ``(kind, id)`` of the one validator it is reserved to."""
        return self._reserved

    def __bool__(self) -> bool:
        return bool(self._installed)

    def dispatch(self, proposal: ChangeProposal) -> Dispatched:
        """The installed validator of exactly the proposal's ``validator_version``, with the
        identity copied at installation (no validator code runs here)."""
        wanted = proposal.references["validator_version"]
        found = self._installed.get((wanted.kind, wanted.id))
        if found is None or found.identity.validator != wanted:
            raise CommitRefusal("subtype_unavailable", "unavailable", "no installed validator")
        manifest = proposal.references["proposed_content_manifest"].kind
        if (
            manifest not in found.identity.manifest_kinds
            or proposal.requested_operation not in found.identity.operations
        ):
            raise CommitRefusal("subtype_unsupported", "invalid", "validator does not take it")
        return found


NO_VALIDATORS: Final = SubtypeValidators()
