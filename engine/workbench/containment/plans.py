"""Recovery plans: the closed E201 ``RecoveryPlanDraft`` versions and their append-only book.

``PlanBook`` appends immutable versions per tenant, realm and plan name: a new name needs
``expected_previous: null``, a new version names the current head exactly (409 otherwise), a
version string is never reused and a stored version never changes. Each version keeps the
command ID whose receipt created it, so the recovery-runs read can show that exact receipt.

Process-local, like the command ledger: the E201 authoring storage (a ``schema_catalog``/
``validated_record`` row with its compare-and-set head) is owed (D-OPS03-2). A plan is a proposal:
nothing here restores, isolates or cuts over anything.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import Final

from engine.codec import encode

from ..commands import CommandRefusal, Ref
from ..operations import RecoveryPlan

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
PLAN_KIND: Final = "RecoveryPlanDraft"


def plan_id_of(name: str) -> str:
    """A plan's resource ID: one URL path segment for any name."""
    return "recovery-plan-" + hashlib.sha256(name.encode()).hexdigest()[:24]


@dataclass(frozen=True, slots=True)
class PlanVersion:
    """One immutable plan version, its predecessor, author and creating command."""

    ref: Ref
    plan: RecoveryPlan
    previous: Ref | None
    created_at: datetime
    author_id: str
    command_id: str


@dataclass
class PlanRecord:
    plan_id: str
    versions: list[PlanVersion] = field(default_factory=list)

    @property
    def head(self) -> PlanVersion:
        return self.versions[-1]


class PlanBook:
    """The append-only, process-local recovery-plan store (module docstring)."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str, str], PlanRecord] = {}
        self._lock = Lock()

    def append(
        self,
        tenant_id: str,
        realm: str,
        plan: RecoveryPlan,
        author_id: str,
        command_id: str,
        now: datetime,
    ) -> PlanVersion:
        plan_id = plan_id_of(plan.name)
        with self._lock:
            record = self._records.get((tenant_id, realm, plan_id))
            head = None if record is None else record.head.ref
            if plan.expected_previous != head:
                raise CommandRefusal("conflict", 409, "recovery_plan_head_moved")
            if record is not None and any(v.ref.version == plan.version for v in record.versions):
                raise CommandRefusal("conflict", 409, "recovery_plan_version_exists")
            digest = hashlib.sha256(encode(plan.body)).hexdigest()
            ref = Ref(E201, PLAN_KIND, plan_id, plan.version, digest)
            version = PlanVersion(ref, plan, head, now, author_id, command_id)
            if record is None:
                record = self._records[tenant_id, realm, plan_id] = PlanRecord(plan_id)
            record.versions.append(version)
            return version

    def records(self, tenant_id: str, realm: str) -> tuple[PlanRecord, ...]:
        with self._lock:
            found = [r for (t, m, _), r in self._records.items() if (t, m) == (tenant_id, realm)]
        return tuple(sorted(found, key=lambda r: r.plan_id))


__all__ = ["PLAN_KIND", "PlanBook", "PlanRecord", "PlanVersion", "plan_id_of"]
