"""The records, refusals and seams of profiles and packages.

``KnowledgeRefusal`` is the one error (its ``kind`` maps to a transport status at the workbench
owner). A record keeps immutable versions in order, its lifecycle events and its history
``Event``s; reads return frozen copies. The seams are what this owner reads but never owns:

* ``EvidenceSource``: the exact current C202 ``SemanticEvidenceView`` a profile cites (the
  production one is ``IntakeEvidence`` over ``engine.semantic_intake``; packets are never read
  again here);
* ``KnowledgeArtifacts``: the exact authored E201 ``KnowledgeDefinition`` and
  ``RetrievalManifest`` versions a package cites (the authored-artifact store, D-ADMIN01B-4;
  none is connected in production);
* ``OntologyVersions``: exact served ontology module versions (``engine.ontology``'s
  ``OntologyRegistry`` satisfies it);
* ``EntryUse``: whether a retrieval manifest entry's ``use_scope_ref`` permits its use now (the
  production one is ``DeskEntryUse``, which evaluates the recorded use review through
  ``engine.use_policy``; ADR-179 §4);
* ``ProfileReferences``: whether a profile's assurance policy, mapping and joinability proposal
  refs and workload binding resolve exactly in the tenant's permitted scope (none is connected
  in production, D-SEM01B-7; ADR-179 §5).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from engine.ontology import ContractRef

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


class KnowledgeRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry of a record (``before``/``after``: C202 ArtifactRefs)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: Mapping[str, Any] | None = field(repr=False)
    after: Mapping[str, Any] | None = field(repr=False)
    evidence: tuple[Mapping[str, Any], ...] = field(repr=False, default=())


class EvidenceSource(Protocol):
    """The exact current evidence view a profile cites."""

    def view(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> tuple[Mapping[str, Any], str] | None:
        """``(document, lifecycle)`` of the tenant's view named exactly by the C202
        ``ArtifactRef`` (``None``: absent or another version); a view whose use is not current
        raises ``KnowledgeRefusal("forbidden", "use_not_current")``; unknown control raises
        ``unavailable``."""
        ...


class KnowledgeArtifacts(Protocol):
    """The authored E201 knowledge artifacts a package cites, by exact identity."""

    def artifact(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> Mapping[str, Any] | None:
        """The body of the tenant's authored artifact named exactly by the C202
        ``ArtifactRef`` (kind, id, version, digest), ``None`` when absent."""
        ...


class OntologyVersions(Protocol):
    """Exact ontology module versions (``engine.ontology.OntologyRegistry``)."""

    def resolve(self, realm: str, ref: ContractRef) -> Any: ...

    def is_served(self, realm: str, ref: ContractRef) -> bool: ...


class EntryUse(Protocol):
    """The current use of a retrieval manifest entry (its E201 ``use_scope_ref``)."""

    def use(self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime) -> str:
        """``permit`` when the entry may be used now, else the reason (``use_scope_unknown``,
        ``use_<result>``); unknown control raises ``KnowledgeRefusal("unavailable", ...)``."""
        ...


class ProfileReferences(Protocol):
    """The exact references a profile cites besides its evidence view (C202: every ref resolves
    the exact kind/schema/version/digest and current permitted scope)."""

    def resolves(self, realm: str, tenant_id: str, member: str, value: Mapping[str, Any]) -> bool:
        """Whether ``value`` (the C202 ``ArtifactRef`` of ``member``, or the whole C201
        ``WorkloadBinding`` for ``workload_binding``) resolves exactly for the tenant now; an
        ``assurance_policy_ref`` resolves only to a published assurance policy (the rubric)."""
        ...
