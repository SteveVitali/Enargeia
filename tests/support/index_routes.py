"""Index-owner support shared by the ARCH-C10 route tests and the browser test server: the
purpose's fixture provider and ``MountedIndexes``, the owner over generations and operations kept
in memory. Synthetic fixture state only: nothing here was ever built."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import psycopg

from engine.canonical_projections import BUILT, Generation, Operation, Request, Standing
from engine.codec import VersionRef
from engine.execution import CurrentContext
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import PathParameter, TargetHead
from engine.workbench.indexes import COMMANDS, INDEXES_PURPOSE, READS, IndexesOwner
from engine.workbench.jobs import JobStore
from engine.workbench.registration import GrantScope

from .canonical_commits import available_witness
from .canonical_projections import generation, operation
from .normalization_routes import MountedReads, NormalizationProvider, ReadConnection
from .normalization_routes import context_body as normalization_context
from .semantic_knowledge import REALM

INDEXES = "/v1/engine/indexes"
GENERATIONS = "/v1/engine/generations"
PROTOCOL = ("e201_precondition_read", "e201_ops_1", "e201_ops_2")


@dataclass
class IndexesProvider(NormalizationProvider):
    """The same fixture provider with the grant of the index reads and commands."""

    operations: frozenset[str] = frozenset((*READS, *COMMANDS, *PROTOCOL))
    indexes: IndexesOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        assert self.indexes is not None
        return self.indexes.target_head(operation_id, path_parameters, scope)


@dataclass
class IndexRecordsInMemory:
    """What one tenant has. ``refuses``: what the next admission raises. The rules of an admission
    are ``tests/engine/canonical_projections/test_operations_pg.py``."""

    tenant: str
    now: Callable[[], datetime]
    vector: tuple[tuple[str, int], ...] = (("A", 1),)
    generations: list[Generation] = field(default_factory=list)
    operations: list[Operation] = field(default_factory=list)
    refuses: Exception | None = None
    unreadable: Exception | None = None
    asked: list[Request] = field(default_factory=list)

    def standing(self, conn: Any, tenant_id: str) -> Standing:
        if self.unreadable is not None:
            raise self.unreadable
        if tenant_id != self.tenant:
            return Standing((), None, ())
        newest = self.generations[-1] if self.generations else None
        return Standing(self.vector, newest, tuple(reversed(self.operations)))

    def generation(self, conn: Any, tenant_id: str, name: str) -> Generation | None:
        if self.unreadable is not None:
            raise self.unreadable
        mine = self.generations if tenant_id == self.tenant else []
        return next((g for g in mine if g.generation_id == name), None)

    def admit(self, conn: Any, request: Request, context: CurrentContext) -> Operation:
        self.asked.append(request)
        if self.refuses is not None:
            raise self.refuses
        conn.writes.append(self.admitted(request.action, request.index, request.actor_ref))
        return conn.writes[-1]  # type: ignore[no-any-return]

    def admitted(self, action: str, index: str, actor: str) -> Operation:
        place = len(self.operations) + 1
        held = self.generations[-1] if self.generations else None
        found = operation(
            action, "planned", job="ready", name=f"index-operation:{place}", held=held,
            place=place, index=index, actor=actor,
        )  # fmt: skip
        return replace(found, recorded_at=self.now())

    def finish(self, code: str | None = None) -> Operation:
        """The last operation ends: a rebuild with a generation of its own."""
        last, state = self.operations[-1], "failed" if code else "completed"
        if code is None and last.plan["action"] == "rebuild":
            self.build()
        held, at = self.generations[-1] if self.generations else None, self.now()
        named = held if code is None or last.plan["action"] == "validate" else None
        result = None if named is None else named.ref.to_json()
        outcome = {"state": state, "code": code, "generation_ref": result}
        told = VersionRef("IndexOperationOutcome", last.operation_id, "1", "f" * 64)
        ended = replace(
            last, job_state="succeeded", state=state, outcome=outcome, outcome_ref=told,
            ended_at=at, result=None if named is None else named.generation_id,
        )  # fmt: skip
        self.operations[-1] = ended
        return ended

    def build(self) -> Generation:
        name = f"generation:{len(self.generations) + 1}"
        digests = {kind: f"{n}" * 64 for n, kind in enumerate(BUILT, 1)}
        made = generation(digests, self.vector, name=name, at=self.now())
        self.generations.append(replace(made, digest=f"{len(self.generations) + 1:064x}"))
        return self.generations[-1]


class IndexConnection(ReadConnection):
    """What an act wrote is there once it commits. The mounted ``commits`` script the next ones:
    whether the commit is kept, and whether it answers."""

    def __init__(self, mounted: MountedIndexes) -> None:
        super().__init__(mounted)
        self.own, self.writes = mounted, list[Operation]()

    def execute(self, query: bytes, params: Any = ()) -> Any:
        if b"clock_timestamp" in query:
            return SimpleNamespace(fetchone=lambda: (self.own.records.now(),))
        if query.startswith(b"SET lock_timeout"):
            self.settings.append(query.decode())
            return None
        if b"policy_epoch" in query:
            return SimpleNamespace(fetchall=lambda: [] if self.own.no_scope else [(3,)])
        return super().execute(query, params)

    def commit(self) -> None:
        self.ended.append("commit")
        if not self.writes:
            return
        kept, answers = self.own.commits.pop(0) if self.own.commits else (True, True)
        self.own.records.operations += self.writes if kept else []
        self.writes = []
        if not answers:
            raise psycopg.OperationalError("the connection is lost")

    def rollback(self) -> None:
        super().rollback()
        self.writes = []


@dataclass
class MountedIndexes(MountedReads):
    tenant: str = ""
    clock: Callable[[], datetime] | None = None
    commits: list[tuple[bool, bool]] = field(default_factory=list)
    no_scope: bool = False

    def __post_init__(self) -> None:
        assert self.clock is not None
        self.records = IndexRecordsInMemory(self.tenant, self.clock)
        store = JobStore(self.connect, available_witness, lambda grant: frozenset({"A"}))
        self.owner = IndexesOwner(store, self.records, "A", catalog())

    def open(self) -> ReadConnection:
        return IndexConnection(self)


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    body = normalization_context(tenant_id, **guard)
    body["reason"] = "Isolated synthetic index fixture; no live authority"
    body["guard"]["scope"]["purpose"] = INDEXES_PURPOSE
    return body


def command_target(operation: str, index: str, tenant_id: str | None) -> dict[str, Any]:
    return {"operation_id": operation, "path_parameters": [{"name": "id", "value": index}],
            "realm": REALM, "tenant_id": tenant_id, "purpose": INDEXES_PURPOSE}  # fmt: skip


def ticking(start: datetime) -> Callable[[], datetime]:
    """A clock that moves one second each time it is read."""
    passed = [0]

    def read() -> datetime:
        passed[0] += 1
        return start + timedelta(seconds=passed[0])

    return read


__all__ = [
    "GENERATIONS",
    "INDEXES",
    "IndexRecordsInMemory",
    "IndexesProvider",
    "MountedIndexes",
    "command_target",
    "context_body",
    "ticking",
]
