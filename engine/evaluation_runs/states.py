"""The recorded, immutable states of the evaluation registry: versions, history, charters, staged
and served results, readout locks and invalidations (``registry`` records them, nothing else)."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class Recorded:
    """One immutable recorded version: its E201 ref, body, author, time and command."""

    ref: Mapping[str, Any]
    body: Mapping[str, Any]
    author_id: str
    at: datetime
    command_id: str

    def document(self) -> dict[str, Any]:
        return copy.deepcopy(dict(self.body))


@dataclass(frozen=True, slots=True)
class HistoryEvent:
    event: str
    actor_id: str
    at: datetime
    operation_id: str
    ref: Mapping[str, Any]
    # A lock or invalidation concerns one arm's evaluation (its C202 binding ID); a run's own
    # events concern every arm (``None``).
    evaluation_id: str | None = None
    evidence: tuple[Mapping[str, Any], ...] = ()
    obligations: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True, slots=True)
class CharterState:
    charter_id: str
    tenant_id: str
    versions: tuple[Recorded, ...]
    events: tuple[HistoryEvent, ...]

    @property
    def head(self) -> Recorded:
        return self.versions[-1]

    def version(self, label: str) -> Recorded | None:
        return next((v for v in self.versions if v.ref["version"] == label), None)


@dataclass(frozen=True, slots=True)
class ReadoutLock:
    """One lock of an evaluation: the independent reviewer's recorded E201 ``ReviewInput`` (its
    author is the locker), the locked ``StudyReadout`` version (``None``: a run with no protocol),
    the reviewer's reason and the milestone duties still pending when it was locked. ``ended``:
    why it no longer stands and ``ended_at`` when that was first observed; an ended lock never
    stands again (ADR-256 §7)."""

    review: Recorded
    readout: Recorded | None
    reason: str
    pending: tuple[str, ...] = ()
    milestone_readout_ref: Mapping[str, Any] | None = None
    ended: tuple[str, ...] = ()
    ended_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Invalidation:
    """The recorded invalidation of an evaluation: its E201 ``ControlInput``, the caller's reason
    and the invalidated ``StudyReadout`` version (``None``: a run with no protocol)."""

    control: Recorded
    reason: str
    readout: Recorded | None


@dataclass(frozen=True, slots=True)
class ArmOutcome:
    """One arm's trusted results: its accounting, C202 binding and (protocol-bound) readout, then
    its lock and invalidation (EVAL02C). ``readout`` stays the version the run produced; each
    later act appends a version (``head_readout``) and changes no earlier one. ``former_locks``:
    the ended locks a later lock replaced, oldest first."""

    arm_ref: Mapping[str, Any]
    accounting: Mapping[str, Any]
    binding: Recorded
    readout: Recorded | None
    truth: Mapping[str, Any]  # opportunity id -> (bucket, label refs, members stated) at production
    lock: ReadoutLock | None = None
    invalidation: Invalidation | None = None
    former_locks: tuple[ReadoutLock, ...] = ()

    @property
    def head_readout(self) -> Recorded | None:
        """The latest recorded readout version (``None``: a run with no protocol)."""
        for act in (self.invalidation, self.lock):
            if act is not None:
                return act.readout
        return self.readout


@dataclass(frozen=True, slots=True)
class JudgedEvaluation:
    """One evaluation judged now against one unchanged stored state (``EvaluationRuns.judged``):
    its run and arm, the latest readout version with its current eligibility (``None``: a run with
    no protocol), what the read must keep naming and why the caller could not lock it."""

    run: RunState
    outcome: ArmOutcome
    readout: Mapping[str, Any] | None
    reasons: tuple[str, ...]
    lock_blocker: str | None


@dataclass(frozen=True, slots=True)
class Staged:
    """Results computed inside one claimed kernel attempt, not yet served (ADR-247 §3).
    ``started``: the order the attempt began to compute in; an earlier one never replaces a
    later one's results (ADR-268 §1)."""

    job_id: str
    attempt_id: str
    result_ref: str
    outcomes: tuple[ArmOutcome, ...]
    at: datetime
    opportunity_ids: tuple[str, ...] = ()
    started: int = 0


@dataclass(frozen=True, slots=True)
class RefusedAdmission:
    """A kernel job registered for a run that was then refused, because what the admission rests
    on changed while the kernel was asked: no run was recorded, so the job runs nothing."""

    run_id: str
    job_id: str
    code: str
    operation_id: str
    at: datetime


@dataclass(frozen=True, slots=True)
class RunState:
    run_id: str
    tenant_id: str
    request: Recorded
    charter_ref: Mapping[str, Any]
    job_id: str
    state: str
    events: tuple[HistoryEvent, ...]
    outcomes: tuple[ArmOutcome, ...] = field(default=())
    omissions: tuple[str, ...] = field(default=())
    staged: Staged | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class EvaluatedState:
    """Everything recorded in process that a judgement of one run rests on, at one moment: the
    run, its charter with every version, and the design registry's ``revision`` (frames, policies,
    protocols, labels, exposures). Two equal ones: nothing recorded changed between them."""

    run: RunState
    charter: CharterState
    design_revision: int
