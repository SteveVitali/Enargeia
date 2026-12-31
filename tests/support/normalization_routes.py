"""Normalization-owner support shared by the RES-C01 / SEM-C05 route tests and the browser test
server: the normalization purpose's fixture provider, the E201 command bodies and
``MountedNormalization``, the owner over a ``NormalizationWorld`` whose fixture records are kept in
memory by committed connections only. Synthetic fixture state only.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

import psycopg

from engine.normalization import KeptRun, payload_of
from engine.security import SecurityContext
from engine.workbench import GrantScope
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import BudgetRootState
from engine.workbench.normalization import (
    COMMANDS,
    NORMALIZATION_PURPOSE,
    READS,
    NormalizationOwner,
    NormalizationStore,
)

from .normalization import NormalizationWorld, Records, kept_together, refingerprinted
from .release_holds import NO_HOLDS
from .semantic_eligibility import FakeConnection
from .source_catalog import REALM, CatalogProvider, grant

RUNS = "/v1/engine/normalizations"
PREVIEWS = f"{RUNS}/preview"
EXECUTIONS = "/v1/engine/semantic/executions"
PATHS = {"res_c01_5": PREVIEWS, "e201_semantic_execute": EXECUTIONS}
ROOT = "fixture-root"
OPERATIONS = frozenset({"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS})


@dataclass
class NormalizationProvider(CatalogProvider):
    """The catalog fixture provider with the normalization purpose's grant and root."""

    operations: frozenset[str] = OPERATIONS
    platform: bool = False  # the grant names no tenant (platform scope)
    asked: int = 0
    moves_after: int | None = None  # the policy epoch moves once this many grants were read

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        self.asked += 1
        epoch = self.epoch
        if self.moves_after is not None and self.asked > self.moves_after:
            epoch = "6"
        permissions = frozenset(catalog().operation(op).permission for op in self.operations)
        scope = grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            operations=self.operations, permissions=permissions - self.removed, policy_epoch=epoch,
        )  # fmt: skip
        return replace(scope, tenant_id=None) if self.platform else scope  # type: ignore[arg-type]

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return self.root if budget_root_id == ROOT else "absent"


@dataclass
class MountedReads:
    """What the connections of one mounted owner's store share, and what a test may change of it."""

    refuses_connections: bool = False
    control: dict[str, tuple[Any, ...]] | None = None  # the control rows, when not the fixture's
    connections: list[ReadConnection] = field(default_factory=list)
    before: Callable[[], None] | None = None  # called as each connection opens
    begun: list[str] = field(default_factory=list)  # the isolation of each transaction so far
    at_begin: Callable[[int], None] | None = None  # called as the n-th of them begins

    def open(self) -> ReadConnection:
        return ReadConnection(self)

    def connect(self) -> ReadConnection:
        if self.before is not None:
            self.before()
        self.connections.append(self.open())
        return self.connections[-1]


class ReadConnection(FakeConnection):
    """A connection of its own that says how each of its transactions began and ended."""

    def __init__(self, mounted: MountedReads) -> None:
        super().__init__(mounted.control)
        self.mounted = mounted
        self.settings: list[str] = []
        self.ended: list[str] = []
        self.broken = False

    def execute(self, query: bytes, params: Any = ()) -> Any:
        if query.startswith(b"SET TRANSACTION") or b"set_config" in query:
            if self.mounted.refuses_connections:
                raise psycopg.OperationalError("synthetic: the server closed the connection")
            if query.startswith(b"SET TRANSACTION"):  # what this transaction will see
                self.mounted.begun.append(query.rpartition(b"LEVEL ")[2].decode())
                if self.mounted.at_begin is not None:
                    self.mounted.at_begin(len(self.mounted.begun))
                if self.mounted.control is not None:
                    self.rows = dict(self.mounted.control)
            self.settings.append(query.decode() + (f" {params[0]}" if params else ""))
            return None
        return super().execute(query, params)

    def rollback(self) -> None:
        self.ended.append("rollback")

    def close(self) -> None:
        self.ended.append("close")
        self.closed = True


class RouteConnection(ReadConnection):
    """One whose run records others see once it commits. The world's ``commits`` script the next
    ones: an exception to raise, and whether the records were kept."""

    def __init__(self, mounted: MountedNormalization) -> None:
        super().__init__(mounted)
        self.runs = mounted
        self.pending: list[tuple[str, KeptRun]] = []

    def commit(self) -> None:
        self.ended.append("commit")
        error, kept = self.runs.commits.pop(0) if self.runs.commits else (None, True)
        if kept:
            rows = self.runs.records.rows
            rows[:] = kept_together(rows, self.pending)
        self.pending = []
        self.broken = self.runs.breaks
        if error is not None:
            raise error

    def rollback(self) -> None:
        super().rollback()
        self.pending = []


@dataclass
class MountedNormalization(MountedReads):
    """The owner over one world's kernel. The fixture job ``job-A`` is admitted for one request at
    a time: the world's own until ``admit`` names another."""

    world: NormalizationWorld = field(default_factory=NormalizationWorld)
    records: Records = field(default_factory=Records)
    commits: list[tuple[Exception | None, bool]] = field(default_factory=list)
    breaks: bool = False  # a connection is broken once its commit was sent

    def __post_init__(self) -> None:
        self.owner = NormalizationOwner(
            NormalizationStore(self.connect, self.world.kernel(), self.records, NO_HOLDS)
        )

    def open(self) -> RouteConnection:
        return RouteConnection(self)

    def admit(self, request: dict[str, Any]) -> dict[str, Any]:
        """``request``, with the fixture job now admitted for exactly it."""
        jobs = self.world.jobs
        jobs.effect_key = request["execution_request"]["effect_key"]
        jobs.payload_digest = payload_of(request)[1]
        return request


def mount_normalization(tenant: str, **changes: Any) -> MountedNormalization:
    """The fixture execution's owner for the signed-in ``tenant``."""
    world = NormalizationWorld()
    world.chain.tenant = world.native.tenant = world.jobs.tenant = tenant
    world.rebind()
    refingerprinted(world.request)
    return MountedNormalization(world=world, **changes)


def another_run(request: dict[str, Any], run_id: str) -> dict[str, Any]:
    """``request`` as the next run: another run, effect and use of the same program and records."""
    body = copy.deepcopy(request)
    body["run_id"] = run_id
    body["execution_request"]["effect_key"] = f"effect-{run_id}"
    binding = body["execution_request"]["current_policy_binding"]
    binding["f1_evaluation"]["id"] = f"use-{run_id}"
    return refingerprinted(body)


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic normalization fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id, "realm": REALM, "purpose": NORMALIZATION_PURPOSE,
                "source_refs": [], "module_refs": [],
            },
            "budget_root_id": ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }  # fmt: skip


def command_target(operation: str, tenant_id: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation, "path_parameters": [], "realm": REALM, "tenant_id": tenant_id,
        "purpose": NORMALIZATION_PURPOSE,
    }  # fmt: skip
