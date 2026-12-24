"""The refusal, history event and seams of task configuration.

``ConfigurationRefusal`` is the one error (its ``kind`` maps to a transport status at the
workbench owner). The seams are what this owner reads but never owns:

* ``BudgetProfiles``: the exact C202 ``BudgetProfile`` a task policy's ``budget_ref`` names (the
  budget owner's record; none is connected in production, D-SEM03A-2);
* ``ProcessorAuthority``: whether a model program's ``processor_authority_ref`` permits sending
  task inputs to the program's own provider now (the production one is ``DeskProcessorAuthority``,
  which binds the recorded admission desk use review to the provider and a task-processing
  purpose and judges it again through ``engine.use_policy``);
* ``CitedReferences``: whether a cited schema, demonstration, prohibition, tool schema, change
  policy, charge bound, source or population ref resolves exactly in the tenant's permitted
  scope (the authored-artifact store, D-ADMIN01B-4; none is connected in production,
  D-SEM03A-2);
* ``RetrievalPackages``: the exact knowledge package versions a model program retrieves from
  (``engine.semantic_knowledge.KnowledgePackages`` satisfies it).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


class ConfigurationRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry (``before``/``after``: C202 ArtifactRefs or E201 Refs)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    operation_id: str
    before: Mapping[str, Any] | None = field(repr=False)
    after: Mapping[str, Any] | None = field(repr=False)
    evidence: tuple[Mapping[str, Any], ...] = field(repr=False, default=())


class BudgetProfiles(Protocol):
    def profile(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> Mapping[str, Any] | None:
        """The body of the tenant's ``BudgetProfile`` named by the C202 ``ArtifactRef``
        (``None`` when absent); unknown authority raises ``unavailable``."""
        ...


class ProcessorAuthority(Protocol):
    def judge(self, realm: str, tenant_id: str, program: Mapping[str, Any], now: datetime) -> str:
        """``permit`` when the program's exact ``processor_authority_ref`` permits sending task
        inputs to the program's ``provider`` (and model) for task processing now, else the
        reason (``processor_unknown``, ``processor_not_exact``, ``processor_act_<act>``,
        ``processor_provider_not_reviewed``, ``processor_purpose_not_task``,
        ``processor_<result>``); unknown control raises ``unavailable``."""
        ...


class CitedReferences(Protocol):
    def resolves(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> bool:
        """Whether ``ref`` (a C202 ``ArtifactRef`` or an E201 ``Ref`` cited at ``member``)
        resolves exactly (kind, schema, version, digest) for the tenant now."""
        ...


class RetrievalPackages(Protocol):
    def package(self, realm: str, package_id: str, *, tenant_id: str) -> Any:
        """The tenant's ``PackageState`` (``versions``, ``lifecycle``) or ``None``."""
        ...
