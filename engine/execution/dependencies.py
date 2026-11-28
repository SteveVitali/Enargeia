"""Job dependencies: plan validation and readiness from durable result predicates.

A plan is rejected when a dependency is missing, repeated, self-referential, cyclic or over the
bound. Readiness names the exact result predicate a job needs (``captured``,
``accepted_observation``, ``accepted_comparable``, ``published``, ``reconciled``), never generic
success: a dependency that finished without the required predicate blocks its dependant, and a
pending one keeps it waiting (no worker slot while waiting). Optional dependencies are declared
prospectively and never hold a job back.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from .refusals import ExecutionRefusal
from .vocabulary import DEPENDENCY_PREDICATES, MAX_DEPENDENCIES, DependencyPredicate

Readiness = Literal["ready", "waiting", "blocked_dependency"]
_SHA256 = re.compile(r"[a-f0-9]{64}")


@dataclass(frozen=True, slots=True)
class Dependency:
    """The G4 ``Dependency``: a job, whether it is required, its predicate and expected digest."""

    job_id: str
    required: bool
    predicate: DependencyPredicate
    expected_result_digest: str | None = None

    def __post_init__(self) -> None:
        if type(self.job_id) is not str or not 1 <= len(self.job_id) <= 256:
            raise ExecutionRefusal("plan_rejected", "a dependency names a job identifier")
        if type(self.required) is not bool:
            raise ExecutionRefusal("plan_rejected", "required must be a boolean")
        if self.predicate not in DEPENDENCY_PREDICATES:
            raise ExecutionRefusal("plan_rejected", f"unknown predicate {self.predicate!r}")
        digest = self.expected_result_digest
        if digest is not None and not (type(digest) is str and _SHA256.fullmatch(digest)):
            raise ExecutionRefusal("plan_rejected", "expected_result_digest must be SHA-256 hex")

    def to_json(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "required": self.required,
            "predicate": self.predicate,
            "expected_result_digest": self.expected_result_digest,
        }


@dataclass(frozen=True, slots=True)
class DependencyResult:
    """What the dependency's owner durably recorded: the predicates it achieved (each with its
    result digest) and whether the job is finished (no further predicate will arrive)."""

    achieved: Mapping[DependencyPredicate, str]
    finished: bool


def validate_plan(
    plan: Mapping[str, Sequence[Dependency]], known_jobs: frozenset[str] = frozenset()
) -> None:
    """Refuse a plan whose dependencies are missing, repeated, self-referential, cyclic or more
    than the bound; ``known_jobs`` are already registered jobs a new job may depend on."""
    for job_id, deps in plan.items():
        if len(deps) > MAX_DEPENDENCIES:
            raise ExecutionRefusal("plan_rejected", f"{job_id} has more than {MAX_DEPENDENCIES}")
        targets = [d.job_id for d in deps]
        if len(set(targets)) != len(targets):
            raise ExecutionRefusal("plan_rejected", f"{job_id} names a dependency twice")
        if job_id in targets:
            raise ExecutionRefusal("plan_rejected", f"{job_id} depends on itself")
        missing = [t for t in targets if t not in plan and t not in known_jobs]
        if missing:
            raise ExecutionRefusal("plan_rejected", f"{job_id} depends on unknown jobs {missing}")
    _require_acyclic(plan)


def _require_acyclic(plan: Mapping[str, Sequence[Dependency]]) -> None:
    done: set[str] = set()
    for start in plan:
        if start in done:
            continue
        path: list[str] = []
        on_path: set[str] = set()
        stack: list[tuple[str, int]] = [(start, 0)]
        while stack:
            node, index = stack.pop()
            if index == 0:
                path.append(node)
                on_path.add(node)
            deps = [d.job_id for d in plan.get(node, ()) if d.job_id in plan]
            if index < len(deps):
                stack.append((node, index + 1))
                nxt = deps[index]
                if nxt in on_path:
                    raise ExecutionRefusal("plan_rejected", f"dependency cycle through {nxt}")
                if nxt not in done:
                    stack.append((nxt, 0))
                continue
            path.pop()
            on_path.discard(node)
            done.add(node)


def readiness(deps: Sequence[Dependency], results: Mapping[str, DependencyResult]) -> Readiness:
    """``ready`` once every required predicate is achieved (with its expected digest),
    ``blocked_dependency`` when a required one can no longer be, else ``waiting``."""
    pending = False
    for dep in deps:
        if not dep.required:
            continue
        result = results.get(dep.job_id)
        digest = None if result is None else result.achieved.get(dep.predicate)
        if digest is not None:
            if dep.expected_result_digest in (None, digest):
                continue
            return "blocked_dependency"
        if result is not None and result.finished:
            return "blocked_dependency"
        pending = True
    return "waiting" if pending else "ready"
