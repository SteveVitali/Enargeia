"""What each index is now, for the tenant that asks (ADR-318 §4).

The six kinds of index are always all there. Their state is found from the rows and never stored:
``disabled`` (nobody can build it), ``staging`` (an operation is open), ``failed`` (the last one to
end failed), ``stale`` (no generation holds the last commits under the current projection version)
or ``valid``. ``valid`` says that the components of the newest generation were compared with every
accepted body at the tenant's last commits. It does not say that a generation was validated or
published as a release: that is the release owner's word.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import CODEC, IndexCoverage
from engine.semantic_acceptance import PROJECTION_VERSION as VERSION

from .coverage import Coverage, coverage_of, unknown_coverage
from .generations import Generation, read_generation
from .kinds import INDEXES, LINEAGE, UNBUILT
from .operations import Operation, read_operations
from .stored import Bounds, Connection, Doc, Vector, latest_vector, read_rows, require_vector

State = Literal["staging", "valid", "stale", "disabled", "failed"]
STATES: Final[tuple[State, ...]] = ("staging", "valid", "stale", "disabled", "failed")
OPERATIONS_MAX: Final = 200  # of one tenant, the newest first, that a state or a history reads


@dataclass(frozen=True, slots=True)
class Standing:
    """Everything one reading of a tenant's indexes rests on."""

    vector: Vector
    generation: Generation | None
    operations: tuple[Operation, ...]

    @property
    def current(self) -> bool:
        """Whether the newest generation holds the last commits as they are projected now."""
        found = self.generation
        return (
            found is not None
            and found.vector == self.vector
            and found.projection_version == VERSION
        )


@dataclass(frozen=True, slots=True)
class IndexState:
    """One index. ``component``: its part of ``generation``, the newest one. ``rebuild``: the last
    rebuild that was asked for."""

    index: str
    state: State
    reason: str | None
    generation: Generation | None
    component: Doc | None
    rebuild: Operation | None


def standing(conn: Connection, tenant_id: str) -> Standing:
    return Standing(
        latest_vector(conn, tenant_id),
        read_generation(conn, tenant_id, None),
        read_operations(conn, tenant_id, OPERATIONS_MAX),
    )


def index_state(index: str, at: Standing) -> IndexState:
    kind = INDEXES[index]
    if kind in UNBUILT:
        return IndexState(index, "disabled", UNBUILT[kind].reason, None, None, None)
    held = at.generation
    component = None
    if held is not None:
        component = next((c for c in held.components if c["kind"] == kind), None)
    rebuild = next((o for o in at.operations if o.plan["action"] == "rebuild"), None)
    state, reason = _state(at, component)
    return IndexState(index, state, reason, held, component, rebuild)


def _state(at: Standing, component: Doc | None) -> tuple[State, str | None]:
    if any(one.open for one in at.operations):
        return "staging", None
    last = next((o for o in at.operations if o.outcome is not None or o.failure), None)
    if last is not None and last.failure is not None and _after(last, at.generation):
        return "failed", last.failure
    if at.generation is None:
        return "stale", "never_built"
    if not at.current or component is None:
        return "stale", "behind_the_last_commit"
    return "valid", None


def _after(last: Operation, held: Generation | None) -> bool:
    """A generation that was built since answers an older failure."""
    return held is None or (last.ended_at or last.recorded_at) >= held.created_at


def coverage_at(
    conn: Connection, tenant_id: str, vector: Vector, bounds: Bounds | None = None
) -> Coverage:
    """What the index sees of every accepted body at ``vector``, read from the rows now. It is
    unknown, with the reason, where they cannot all be read."""
    bounds = bounds or Bounds()
    try:
        require_vector(conn, tenant_id, vector, bounds)
        return coverage_of(vector, read_rows(conn, tenant_id, vector, bounds))
    except CommitRefusal as refusal:
        return unknown_coverage(vector, refusal.code)


class GenerationCoverage:
    """``engine.causal_lineage.CoverageRecords`` from the newest generation (D-RES04A-1): its
    lineage component is the reverse index of every scope at its vector, and its digest is the
    checksum over those edges. The graph compares both with what it reads."""

    def current(self, conn: Connection, tenant_id: str) -> IndexCoverage | None:
        found = read_generation(conn, tenant_id, None)
        if found is None:
            return None
        mine = next((c for c in found.components if c["kind"] == LINEAGE), None)
        if mine is None:
            return None
        return IndexCoverage(
            found.ref, frozenset(scope for scope, _ in found.vector), dict(found.vector), CODEC,
            True, str(mine["digest"]),
        )  # fmt: skip


__all__ = [
    "OPERATIONS_MAX",
    "STATES",
    "GenerationCoverage",
    "IndexState",
    "Standing",
    "State",
    "coverage_at",
    "index_state",
    "standing",
]
