"""Lineage-owner support shared by the RES-C10 route tests and the browser test server: the
purpose's fixture provider and ``MountedLineage``, the owner over accepted assertions kept in
memory. Synthetic fixture state only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, cast

from engine.causal_lineage import Node
from engine.workbench.capability_catalog import catalog
from engine.workbench.causal_lineage import (
    COMMANDS,
    LINEAGE_PURPOSE,
    READS,
    LineageOwner,
    LineageStore,
    artifact_id,
)
from engine.workbench.commands import (
    Invocation,
    OwnerResult,
    PathParameter,
    Ref,
    ResultVisibility,
    TargetHead,
)
from engine.workbench.registration import GrantScope

from .causal_lineage import LineageWorld, assertion
from .normalization import AT
from .normalization_routes import MountedReads, NormalizationProvider
from .normalization_routes import context_body as normalization_context

ARTIFACTS = "/v1/engine/artifacts"
PROTOCOL = ("e201_precondition_read", "e201_ops_1", "e201_ops_2")


@dataclass
class LineageProvider(NormalizationProvider):
    """The same fixture provider with the grant of the artifact reads and questions."""

    operations: frozenset[str] = frozenset((*READS, *COMMANDS, *PROTOCOL))
    lineage: LineageOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        assert self.lineage is not None
        return self.lineage.target_head(operation_id, path_parameters, scope)

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> ResultVisibility | None:
        assert self.lineage is not None
        found = self.lineage.result_visibility(scope, operation_id, result_refs)
        return cast(ResultVisibility, found)


@dataclass
class MountedLineage(MountedReads):
    """``loses``: whether the next question is answered and then loses its answer."""

    world: LineageWorld = field(default_factory=LineageWorld)
    at: datetime = AT
    tenant: str = ""

    def __post_init__(self) -> None:
        store = LineageStore(self.connect, self.world.reader(), lambda conn: self.at)
        self.owner = LineageOwner(store, catalog())
        self.loses = False
        ask = self.owner.ask

        def asked(invocation: Invocation) -> OwnerResult:
            result = ask(invocation)
            if self.loses:
                self.loses = False
                raise RuntimeError("the answer was lost")
            return result

        self.owner.ask = asked  # type: ignore[method-assign]  # before the owner is installed

    def accept(self, name: str, *rests_on: Node | dict[str, Any], **members: Any) -> str:
        """Accept an assertion of the mounted tenant; its path identifier."""
        self.world.records.accept(name, *rests_on, tenant=self.tenant, **members)
        return path_id(name)


def path_id(name: str, version: str = "1") -> str:
    return artifact_id(assertion(name, version))


def command_target(operation: str, name: str, tenant_id: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation, "path_parameters": [{"name": "id", "value": path_id(name)}],
        "realm": normalization_context(tenant_id)["guard"]["scope"]["realm"],
        "tenant_id": tenant_id, "purpose": LINEAGE_PURPOSE,
    }  # fmt: skip


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    body = normalization_context(tenant_id, **guard)
    body["reason"] = "Isolated synthetic lineage fixture; no live authority"
    body["guard"]["scope"]["purpose"] = LINEAGE_PURPOSE
    return body


def graph_input(
    roots: Sequence[dict[str, Any]], cut: dict[str, Any], direction: str = "outbound",
    **members: Any,
) -> dict[str, Any]:  # fmt: skip
    return {
        "root_refs": list(roots), "direction": direction, "edge_kinds": [], "max_depth": 3,
        "max_nodes": 200, "max_edges": 500, "cut_ref": cut, **members,
    }  # fmt: skip


__all__ = [
    "ARTIFACTS",
    "LineageProvider",
    "MountedLineage",
    "command_target",
    "context_body",
    "graph_input",
    "path_id",
]
