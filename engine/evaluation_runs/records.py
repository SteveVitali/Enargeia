"""The refusal, the run's typed inputs and the seams the charter and run owner reads but never owns.

* ``RunArtifacts`` answers whether an exact outside artifact a charter or run cites (an arm, the
  oracle, the artifact manifest) is recorded and current for the tenant, and an arm's C202
  identity (program, dependency manifest, task policy, eligible scope). ``None`` is unknown
  authority (503); nothing is assumed of an artifact its owner did not answer.
* ``RunObservations`` is the producer's report of what each arm did on each frozen opportunity
  (the claim it emitted, an abstention, a failure, a cancellation, nothing): the observed output
  and its cost references, never a verdict. Truth comes only from the label owner
  (``EvaluationDesigns.resolved_truth``). ``None`` means the producer has not reported;
  an answer its contract does not declare is no answer (``declared_observation``).
* ``RunJobs`` admits a run as a kernel child job of its charter's one budget root, answers the
  root's state read-only before anything is recorded, and the job's state with its last recorded
  attempt outcome (``outcome``), from which alone a staged result is served (``KernelRuns`` in
  ``stepping``, ADR-247).

* ``LockEvidence`` answers for the items a lock or invalidation cites that other owners hold
  (ADR-254): the impact and remaining obligations of a review, an invalidation's basis and a
  milestone readout, each ``current``, ``superseded`` (recorded, but no longer its owner's
  current version) or ``absent``. ``None`` is unknown authority (503).

``RunArtifacts``, ``RunObservations`` and ``LockEvidence`` are asked under the registry's lock, and
by the current eligibility check while it holds control scope rows: each answers without waiting for
a control scope row, or for any lock whose holder may wait for one (ADR-268 §1). The kernel cannot
promise that, so ``RunJobs`` is never asked under that lock.

An owner that raises has not answered: ``answered`` turns that into its typed unknown (503).

None of them is connected in production: every run is then unavailable (F-018, D-EVAL02A-2).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from engine.evaluation_design import FIELDS, DesignRefusal

from .vocabulary import OBSERVATIONS

RefusalKind = Literal[
    "absent", "conflict", "forbidden", "invalid", "stale", "exhausted", "unavailable"
]


EvidenceRole = Literal["impact", "obligation", "basis", "milestone_readout"]
EvidenceStanding = Literal["current", "superseded", "absent"]


class RunRefusal(Exception):
    """A charter, run or readout act refused: ``kind`` maps to its status, ``pointer`` names the
    request member at fault."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(code)
        self.kind = kind
        self.code = code
        self.pointer = pointer


def answered[Answer](ask: Callable[[], Answer], unknown: str, pointer: str | None = None) -> Answer:
    """One read-only question to an owner outside this package. An owner that raises (its store
    unreachable, a bug) said nothing: ``unknown`` authority (503), never an untyped failure."""
    try:
        return ask()
    except Exception as failure:
        if isinstance(failure, RunRefusal) and failure.kind == "unavailable":
            raise
        raise RunRefusal("unavailable", unknown, pointer) from None


@dataclass(frozen=True, slots=True)
class ArmBinding:
    """An arm's C202 identity (C202 ``ArtifactRef``s and ``Scope``) and the principals who
    authored its program and policies (``author_ids``; the evaluator is never one, ADR-248 §5;
    empty: the owner names nobody, which is unknown authorship, never "no author", ADR-256 §1),
    from its owner."""

    program_ref: Mapping[str, Any]
    dependency_manifest_ref: Mapping[str, Any]
    task_policy_ref: Mapping[str, Any]
    eligible_scope: Mapping[str, Any]
    author_ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class Observation:
    """What one arm did on one opportunity: ``status`` (``OBSERVATIONS``), the claim an emitted
    output asserts (its complete typed ref), ``useful``: the producer's own claim that the
    output was useful, which a run never reads or counts (usefulness comes only from resolved
    independent truth, ADR-248 §3), the output and cost references the producer recorded, and a
    harm stop it reported, and ``features_at``: when the latest feature or input the output used
    was observed (``None``: not reported; a protocol-bound run then never counts the output).
    Never a verdict."""

    status: str
    claim_ref: Mapping[str, Any] | None = None
    useful: bool | None = None
    output_refs: tuple[Mapping[str, Any], ...] = ()
    cost_refs: tuple[Mapping[str, Any], ...] = ()
    harm_stop: bool = False
    features_at: datetime | None = None


def declared_observation(report: Observation) -> bool:
    """Whether every member a run judges by is one the contract declares: the status, the claim (a
    complete typed ref), the harm stop and an instant with its offset."""
    claim, seen = report.claim_ref, report.features_at
    if type(report.status) is not str or report.status not in OBSERVATIONS:
        return False
    if type(report.harm_stop) is not bool:
        return False
    if seen is not None and (not isinstance(seen, datetime) or seen.utcoffset() is None):
        return False
    try:
        return claim is None or bool(FIELDS.ref(dict(claim), "/claim_ref"))
    except (DesignRefusal, TypeError, ValueError):
        return False


def stated_members(report: Observation) -> tuple[str, ...]:
    """What an emitted report said besides its status, so that a later read can tell a producer that
    leaves it out from one that says something else (ADR-264 §1). ``harm_stop`` always has an
    answer, and ``useful`` is never read."""
    members = ("claim_ref", "features_at", "output_refs", "cost_refs")
    return tuple(member for member in members if getattr(report, member))


@dataclass(frozen=True, slots=True)
class RunAdmission:
    """What ``RunJobs.register`` admits: the run, its tenant, root and authority."""

    realm: str
    tenant_id: str
    run_id: str
    budget_root_id: str
    authority_ref: str
    extra: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class JobOutcome:
    """The kernel's word on a run's job: its G4 state and its last recorded attempt outcome
    (``None`` members: no outcome recorded yet)."""

    state: str
    attempt_id: str | None
    effect_state: str | None
    result_ref: str | None


class RunArtifacts(Protocol):
    def current(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> bool | None:
        """Whether ``ref`` names an exact recorded current artifact (``None``: unknown)."""
        ...

    def arm(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> ArmBinding | None:
        """The arm's C202 identity (``None``: unknown)."""
        ...


class RunObservations(Protocol):
    def observe(
        self,
        realm: str,
        tenant_id: str,
        run_id: str,
        arm_ref: Mapping[str, Any],
        opportunity_id: str,
    ) -> Observation | None:
        """The producer's report for one arm and opportunity (``None``: not reported)."""
        ...


class RunJobs(Protocol):
    def root_state(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        """``admitted``, ``exhausted``, ``absent`` or ``None`` (unknown control)."""
        ...

    def register(self, admission: RunAdmission) -> str:
        """Admit the run as a kernel child job of its root; returns the job ID or raises
        ``RunRefusal`` (``JOB_ENDED``: the run's job exists and will run no attempt)."""
        ...

    def outcome(self, realm: str, tenant_id: str, job_id: str) -> JobOutcome | None:
        """The job's state and last attempt outcome (``None``: unknown). An exception (the
        kernel unreachable) is unknown authority to the registry: 503 ``kernel_unavailable``."""
        ...


class LockEvidence(Protocol):
    def resolves(
        self,
        realm: str,
        tenant_id: str,
        role: EvidenceRole,
        ref: Mapping[str, Any],
        evaluation_ref: Mapping[str, Any],
    ) -> EvidenceStanding | None:
        """How ``ref`` stands with its owner for the tenant, in ``role`` for the evaluation
        ``evaluation_ref`` (its C202 binding): its exact current record, an exact recorded version
        a later one replaced, or nothing it holds (withdrawn included); ``None``: cannot be
        judged."""
        ...
