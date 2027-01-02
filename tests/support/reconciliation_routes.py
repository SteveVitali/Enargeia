"""Reconciliation-owner support shared by the RES-C08 route tests and the browser test server: the
purpose's fixture provider and ``MountedReconciliation``, the owner over accepted assertions kept in
memory. Synthetic fixture state only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from engine.workbench.reconciliation import READS, ReconciliationOwner, ReconciliationStore

from .accepted_questions import QuestionWorld
from .normalization import AT
from .normalization_routes import MountedReads, NormalizationProvider

QUESTIONS = "/v1/engine/assertion-reconciliations"
ASSERTIONS = "/v1/engine/assertions"


@dataclass
class ReconciliationProvider(NormalizationProvider):
    """The same fixture provider with the grant of the reconciliation reads."""

    operations: frozenset[str] = frozenset(READS)


@dataclass
class MountedReconciliation(MountedReads):
    world: QuestionWorld = field(default_factory=QuestionWorld)
    at: datetime = AT
    tenant: str = ""

    def __post_init__(self) -> None:
        self.owner = ReconciliationOwner(
            ReconciliationStore(self.connect, self.world.reader(), lambda conn: self.at)
        )

    def accept(self, name: str, value: str = "Issued", **members: object) -> str:
        """Accept an assertion of the mounted tenant; the ID of its question."""
        found: str = self.world.records.accept(name, value, tenant=self.tenant, **members)  # type: ignore[arg-type]
        return found


def assertion_path(name: str) -> str:
    return f"{ASSERTIONS}/{name}/reconciliation"
