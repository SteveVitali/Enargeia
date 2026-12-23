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

Nothing is installed in the shipped runtime, so the commit action stays unusable until a subtype
owner installs its validator.
"""

from __future__ import annotations

from collections.abc import Mapping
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
    expected heads, the acting tenant and the transaction clock. They are the validator's copies:
    changing them changes nothing the transaction checks, stores or fingerprints (ADR-164 §5)."""

    proposal: ChangeProposal
    references: Mapping[str, StoredArtifact]
    heads: tuple[HeadState, ...]
    tenant_id: str
    now: datetime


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


class SubtypeValidators:
    """The immutable registry of installed subtype validators (module docstring)."""

    __slots__ = ("_installed",)

    def __init__(self, installed: Mapping[tuple[str, str], SubtypeValidator] | None = None) -> None:
        self._installed: Mapping[tuple[str, str], SubtypeValidator] = MappingProxyType(
            dict(installed or {})
        )

    def with_validator(self, validator: SubtypeValidator) -> SubtypeValidators:
        identity = validator.identity
        if type(identity) is not ValidatorIdentity:
            raise TypeError("a subtype validator declares a ValidatorIdentity")
        key = identity.validator.kind, identity.validator.id
        if key in self._installed:
            raise ValueError(f"validator {key} already has a current revision installed")
        return SubtypeValidators({**self._installed, key: validator})

    @property
    def installed(self) -> tuple[ValidatorIdentity, ...]:
        return tuple(v.identity for _, v in sorted(self._installed.items()))

    def __bool__(self) -> bool:
        return bool(self._installed)

    def dispatch(self, proposal: ChangeProposal) -> SubtypeValidator:
        """The installed validator of exactly the proposal's ``validator_version``."""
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
