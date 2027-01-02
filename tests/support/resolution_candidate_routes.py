"""Candidate-owner support shared by the RES-C02 route tests and the browser test server: the
purpose's fixture provider and ``MountedCandidates``, the owner over runs kept in memory. Every
document is the real one of its frame. Synthetic fixture state only: nothing here was ever
registered or searched for real."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.execution import CurrentContext
from engine.resolution_candidates import Frame, Request, Run, decode_task
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import PathParameter, TargetHead
from engine.workbench.jobs import JobStore
from engine.workbench.registration import GrantScope
from engine.workbench.released_reads import ReleasedReads
from engine.workbench.resolution_candidates import (
    COMMANDS,
    READS,
    RESOLUTION_CANDIDATES_PURPOSE,
    ResolutionCandidatesOwner,
)

from .canonical_commits import available_witness
from .index_routes import IndexConnection
from .normalization_routes import ROOT, MountedReads, NormalizationProvider, ReadConnection
from .normalization_routes import context_body as normalization_context
from .resolution_candidates import Doc, feature, frame_of, one_pass, searched, task_body
from .semantic_knowledge import REALM

CANDIDATES = "/v1/engine/resolution-candidates"
RUNS = f"{CANDIDATES}/runs"
PROTOCOL = ("e201_precondition_read", "e201_ops_1", "e201_ops_2")
# Two permits of one number, a third without one, and a pass that nobody can run.
FEATURES = (feature("permit-a", "0007"), feature("permit-b", "0007"), feature("permit-c", "0008"))
PASSES = (one_pass(partitions=1), one_pass("near", "spatial_neighbourhood"))


@dataclass
class CandidatesProvider(NormalizationProvider):
    """The same fixture provider with the grant of the candidate reads and the command."""

    operations: frozenset[str] = frozenset((*READS, *COMMANDS, *PROTOCOL))
    candidates: ResolutionCandidatesOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        assert self.candidates is not None
        return self.candidates.target_head(operation_id, path_parameters, scope)


@dataclass
class CandidateRecordsInMemory:
    """What one tenant has. ``verdicts``: what the judge says of a run that is not simply told,
    when it is found and when it is released. ``refuses``: what the next admission raises; the
    rules of an admission are ``tests/engine/resolution_candidates/test_runs_pg.py``."""

    tenant: str
    clock: Callable[[], datetime]
    features: Sequence[Any] = FEATURES
    passes: Sequence[Doc] = PASSES
    operations: list[Run] = field(default_factory=list)  # the runs; ``IndexConnection`` adds them
    frames: dict[str, Frame] = field(default_factory=dict)
    rows: dict[str, int] = field(default_factory=dict)  # how many partitions a run searched
    verdicts: dict[str, tuple[Any, Any]] = field(default_factory=dict)
    refuses: Exception | None = None
    unreadable: Exception | None = None
    asked: list[Request] = field(default_factory=list)
    contexts: list[CurrentContext] = field(default_factory=list)

    def runs(self, conn: Any, tenant_id: str, most: int) -> Sequence[Run]:
        mine = self.operations if tenant_id == self.tenant else []
        return tuple(reversed(mine))[:most]

    def run(self, conn: Any, tenant_id: str, run_id: str) -> Run | None:
        return next((r for r in self.runs(conn, tenant_id, 1000) if r.run_id == run_id), None)

    def frame(self, conn: Any, tenant_id: str, run: Run) -> Frame:
        if self.unreadable is not None:
            raise self.unreadable
        return self.frames[run.run_id]

    def told(
        self, conn: Any, tenant_id: str, found: Sequence[tuple[Run, Frame]], *, witnessed: bool
    ) -> dict[str, Any]:
        told = (True, True)
        return {r.run_id: self.verdicts.get(r.run_id, told)[int(witnessed)] for r, _ in found}

    def document(self, conn: Any, tenant_id: str, run: Run, frame: Frame) -> Doc:
        if run.outcome is not None:
            return dict(run.outcome["run"])
        return self._document(run, frame, 0, "waiting")

    def _document(self, run: Run, frame: Frame, rows: int | None, rest: str) -> Doc:
        return searched(frame, self.features, rows=rows, rest=rest, run_id=run.run_id)

    def now(self, conn: Any = None) -> datetime:
        return self.clock()

    def admit(self, conn: Any, request: Request, context: CurrentContext) -> Run:
        self.asked.append(request)
        self.contexts.append(context)
        if self.refuses is not None:
            raise self.refuses
        task = decode_task(request.body)
        if task.root_id != request.root_id:
            raise CommitRefusal("root_budget_differs", "invalid", "/root_budget_id")
        conn.writes.append(self.made(task.task_id, request.actor_ref))
        return conn.writes[-1]  # type: ignore[no-any-return]

    def made(self, task_id: str, actor: str) -> Run:
        """A new run of the task, whose job did not begin."""
        name = f"candidate-run-{len(self.operations) + 1}"
        frame = frame_of(self.passes, features=self.features, task_id=task_id)
        of_task = [r for r in self.operations if self.frames[r.run_id].task.task_id == task_id]
        plan = {"tenant_id": self.tenant, "run_id": name, "actor_ref": actor,
                "position": len(of_task) + 1, "frame_ref": frame.ref.to_json()}  # fmt: skip
        self.frames[name] = frame
        told = VersionRef("CandidateRunPlan", name, "1", "d" * 64)
        return Run(name, "ready", self.clock(), plan, told, None, None, None)

    def begin(self, task_id: str = "task-1", actor: str = "someone") -> Run:
        self.operations.append(self.made(task_id, actor))
        return self.operations[-1]

    def finish(self, rows: int | None = None, rest: str = "deferred") -> Run:
        """The last run ends, after ``rows`` partitions when its time was over."""
        last = self.operations[-1]
        document = self._document(last, self.frames[last.run_id], rows, rest)
        told = VersionRef("CandidateRun", last.run_id, "1", "e" * 64)
        ended = replace(last, job_state="succeeded", outcome={"run": document}, outcome_ref=told,
                        ended_at=self.clock())  # fmt: skip
        self.operations[-1] = ended
        return ended


@dataclass
class MountedCandidates(MountedReads):
    tenant: str = ""
    clock: Callable[[], datetime] | None = None
    commits: list[tuple[bool, bool]] = field(default_factory=list)
    no_scope: bool = False

    def __post_init__(self) -> None:
        assert self.clock is not None
        self.records = CandidateRecordsInMemory(self.tenant, self.clock)
        store = JobStore(self.connect, available_witness, lambda grant: frozenset({"A"}))
        reads = ReleasedReads(self.connect, "candidate_records")
        self.owner = ResolutionCandidatesOwner(store, reads, self.records, "A", catalog())

    def open(self) -> ReadConnection:
        return IndexConnection(self)  # type: ignore[arg-type]


def task(**changes: Any) -> Doc:
    """A task that the budget root of the fixture provider pays for."""
    return task_body(**{"root_budget_id": ROOT, **changes})


def context_body(tenant_id: str | None, **guard: Any) -> Doc:
    body = normalization_context(tenant_id, **guard)
    body["reason"] = "Isolated synthetic candidate fixture; no live authority"
    body["guard"]["scope"]["purpose"] = RESOLUTION_CANDIDATES_PURPOSE
    return body


def command_target(operation: str, tenant_id: str | None) -> Doc:
    return {"operation_id": operation, "path_parameters": [], "realm": REALM,
            "tenant_id": tenant_id, "purpose": RESOLUTION_CANDIDATES_PURPOSE}  # fmt: skip
