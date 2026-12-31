"""The current-state providers a command needs, and the process-local command state.

``CommandProvider`` is the interface the independent owners implement: current grant scope per
purpose (security and policy), the current control generation (the current-control service),
target heads (each resource's owner), budget roots (the budget-root owner), owner-effect
reconciliation (the job and effect owner), stored claim purposes and the complete-readiness
provider. Until each owner is connected the workbench runtime has no provider and every command
route refuses with a typed 503; tests inject fixture providers. No method may return a
placeholder: an unknown answer is ``None`` (or a raised timeout/connection error), and the
service refuses on it.

``CommandState`` holds the process-local admission book and namespace ledger.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from engine.security import DigestKey, SecurityContext

from ..registration import GrantScope
from .admission import AdmissionBook
from .ledger import CommandLedger, Namespace
from .wire import PathParameter, Ref

BudgetRootState = Literal["admitted", "exhausted", "absent"]
ResultVisibility = Literal["available", "restricted", "unavailable"]


@dataclass(frozen=True, slots=True)
class TargetHead:
    """A resource target's current transport ETag and owner head references."""

    etag: str
    owner_head_refs: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class Absence:
    """The effect owner's reconciliation: no admitted command and no unsettled effect for the
    namespace key, valid until ``valid_until``."""

    valid_until: datetime


class CommandProvider(Protocol):
    """Current state from the owners; a timeout or connection error means unavailable."""

    realm: str

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None: ...

    def control_generation(self, tenant_id: str, now: datetime) -> int | None: ...

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None: ...

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None: ...

    def reconcile_absence(
        self, namespace: Namespace, fingerprint: str, now: datetime
    ) -> Absence | None: ...

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> ResultVisibility | None:
        """Whether everything that a kept receipt names may still be shown to ``scope``:
        ``result_refs`` is its target, if it has one, and then its results."""
        ...

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None: ...

    @property
    def complete_readiness(self) -> object | None: ...


@dataclass
class CommandState:
    """The process-local admission book and namespace ledger of one runtime."""

    admissions: AdmissionBook
    ledger: CommandLedger

    @classmethod
    def started(cls, key: DigestKey, now: datetime) -> CommandState:
        return cls(AdmissionBook(key), CommandLedger(now))
