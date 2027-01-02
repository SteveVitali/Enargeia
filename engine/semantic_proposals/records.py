"""The refusal, the immutable record shapes and the seams of mapping, joinability and
ontology-extension proposals.

``ProposalRefusal`` is the one error (its ``kind`` maps to a transport status at the workbench
owner). A recorded version is immutable (``Version``); a record's state (``RecordState``) is a
snapshot of its versions, its owner lifecycle, the decisions recorded on it and its history.

Seams (what this owner reads but never owns; none is connected in production, D-SEM01C-2):

* ``ProposalReferences``: whether an exact cited artifact this owner does not record (a
  counterexample, a production trace, a grain, an output relation, a diagnostic manifest, a
  scope population, a key rule's pinned artifact, a predicate or ontology descriptor, an
  extension's evidence, migration plan and evaluation case) resolves for the tenant now, and the
  independent evidence basis of an extension's evidence (repeated copies share one basis);
* ``EmissionRules``: the exact C202 ``EmissionRule`` a mapping edge cites (SEM02B owns emission
  rules with the semantic program; 07 owner sections).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from engine.semantic_rules import plain

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


class ProposalRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry of a record (refs are C202 ``ArtifactRef`` values)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: Mapping[str, Any] | None = field(repr=False)
    after: Mapping[str, Any] | None = field(repr=False)
    evidence: tuple[Mapping[str, Any], ...] = field(repr=False, default=())


@dataclass(frozen=True, slots=True)
class Version:
    """One immutable recorded version (``ref``: its C202 ``ArtifactRef``-shaped identity)."""

    ref: Mapping[str, Any] = field(repr=False)
    author_id: str
    command_id: str
    recorded_at: datetime
    _document: Mapping[str, Any] = field(repr=False)

    @property
    def version(self) -> str:
        return str(self.ref["version"])

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body


@dataclass(frozen=True, slots=True)
class RecordState:
    """A record's versions in order, the head's lifecycle, the decisions on the head (copies),
    every decision on any version and the record's own history."""

    record_id: str
    tenant_id: str
    kind: str
    versions: tuple[Version, ...]
    lifecycle: str
    decisions: tuple[Mapping[str, Any], ...] = field(repr=False)
    events: tuple[Event, ...] = field(repr=False)
    all_decisions: tuple[Mapping[str, Any], ...] = field(repr=False, default=())
    # An extension's adjudication (07 §4.2); ``None`` for every other kind or before a decision.
    adjudication: str | None = None

    @property
    def head(self) -> Version:
        return self.versions[-1]

    @property
    def author_ids(self) -> frozenset[str]:
        return frozenset(v.author_id for v in self.versions)

    def version(self, version: str) -> Version | None:
        return next((v for v in self.versions if v.version == version), None)


class ProposalReferences(Protocol):
    def resolves(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> bool:
        """Whether ``ref`` (the C202 ``ArtifactRef`` or E201 ``Ref`` cited at ``member``, or a
        whole C201 ``WorkloadBinding``) names exactly one artifact the tenant may cite now (kind,
        ID, version, digest and, when carried, schema version); never a newer or other version
        of the same ID. Unknown authority raises ``ProposalRefusal("unavailable", ...)``."""
        ...

    def basis(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> str | None:
        """The independent evidence basis of an extension's cited evidence (its publisher and
        lineage: two copies of one document share a basis); ``None`` when it does not resolve."""
        ...


class EmissionRules(Protocol):
    def rule(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """The C202 ``EmissionRule`` body the tenant's ``ref`` names exactly (``None``: absent or
        another version). Unknown authority raises ``ProposalRefusal("unavailable", ...)``."""
        ...
