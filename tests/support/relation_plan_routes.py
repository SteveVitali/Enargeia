"""Relation-plan support shared by the RES-C07 route tests and the browser test server: the
purpose's fixture provider and ``MountedPlans``, the owner over ``relation_planning.PlanWorld``.
Synthetic fixture state only.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import psycopg

from engine.relation_planning import PlanApplication, PlanRelease
from engine.semantic_eligibility import StoredControls
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import PathParameter, TargetHead
from engine.workbench.registration import GrantScope
from engine.workbench.relation_planning import (
    COMMANDS,
    READS,
    RELATION_PLANNING_PURPOSE,
    PlanStore,
    RelationPlansOwner,
)

from .canonical_commits import FixtureUse, available_witness
from .normalization_routes import MountedReads, NormalizationProvider, ReadConnection
from .normalization_routes import context_body as normalization_context
from .relation_planning import PlanWorld, plan_world
from .release_holds import NO_HOLDS
from .semantic_knowledge import REALM

PLANS = "/v1/engine/relation-plans"
PROTOCOL = ("e201_precondition_read", "e201_ops_1", "e201_ops_2")


@dataclass
class PlansProvider(NormalizationProvider):
    """The same fixture provider with the grant of the relation plans."""

    operations: frozenset[str] = frozenset((*READS, *COMMANDS, *PROTOCOL))
    relation_plans: RelationPlansOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        assert self.relation_plans is not None
        return self.relation_plans.target_head(operation_id, path_parameters, scope)


class PlanConnection(ReadConnection):
    """A connection whose commands begin with a setting and a commit of their own. A ``broken``
    one answers the end of its transaction as psycopg does: its server is gone."""

    def execute(self, query: bytes, params: Any = ()) -> Any:
        if query.startswith(b"SET lock_timeout"):
            self.settings.append(query.decode())
            return None
        return super().execute(query, params)

    def commit(self) -> None:
        self.ended.append("commit")

    def rollback(self) -> None:
        super().rollback()
        if self.broken:
            raise psycopg.OperationalError("the connection is lost")


@dataclass
class MountedPlans(MountedReads):
    """``application``: an act other than one to which nobody is connected."""

    tenant: str = ""
    start: datetime | None = None
    clock: Callable[[], datetime] | None = None
    application: Callable[[Any, PlanRelease], PlanApplication] | None = None
    use: FixtureUse = field(default_factory=FixtureUse)

    def __post_init__(self) -> None:
        self.world: PlanWorld = plan_world(self.tenant, self.start, self.clock)
        controls = StoredControls(available_witness, None)  # type: ignore[arg-type]
        self.release = PlanRelease(self.world.plans, self.use, controls, NO_HOLDS)
        make = self.application or self._unconnected
        self.acts = make(self.world.plans, self.release)
        store = PlanStore(self.connect, self.release, self.now)
        self.owner = RelationPlansOwner(store, self.acts, catalog())

    def _unconnected(self, plans: Any, release: PlanRelease) -> PlanApplication:
        return PlanApplication(plans, release, self.now)

    def now(self, conn: Any) -> datetime:
        return self.clock() if self.clock is not None else self.world.proposals.tick()

    def open(self) -> ReadConnection:
        return PlanConnection(self)


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    body = normalization_context(tenant_id, **guard)
    body["reason"] = "Isolated synthetic relation plan fixture; no live authority"
    body["guard"]["scope"]["purpose"] = RELATION_PLANNING_PURPOSE
    return body


def command_target(operation: str, plan: str | None, tenant_id: str | None) -> dict[str, Any]:
    named = [] if plan is None else [{"name": "id", "value": plan}]
    return {"operation_id": operation, "path_parameters": named, "realm": REALM,
            "tenant_id": tenant_id, "purpose": RELATION_PLANNING_PURPOSE}  # fmt: skip


def e201_ref(ref: Any, uri: str) -> dict[str, Any]:
    return {"schema_uri": uri, **{m: ref[m] for m in ("kind", "id", "version", "digest")}}


__all__ = [
    "PLANS",
    "MountedPlans",
    "PlansProvider",
    "command_target",
    "context_body",
    "e201_ref",
]
