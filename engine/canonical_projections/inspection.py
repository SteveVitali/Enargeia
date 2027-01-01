"""What each index is now, for the tenant that asks (ADR-318 §4).

The six kinds of index are always all there. Their state is found from the rows and never stored:
``disabled`` (nobody can build it), ``staging`` (an operation is open), ``failed`` (the last one to
end failed), ``stale`` (no generation holds the last commits under the current projection version)
or ``valid``. ``valid`` says that the components of the generation were compared with every accepted
body at the tenant's last commits. It does not say that a generation was validated or published as a
release: that is the release owner's word. Nor does it say that the registry has nothing new: a
rebuild after a registration may hold more, as another revision (ADR-321 §2).

The generation is the one at the tenant's last commits where there is one, and else the newest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import CODEC, IndexCoverage
from engine.semantic_acceptance import PROJECTION_VERSION as VERSION

from .coverage import Coverage, coverage_of, unknown_coverage
from .generations import Generation, current_generation
from .kinds import INDEXES, LINEAGE, UNBUILT
from .operations import Operation, has_open_operation, read_operations
from .stored import Bounds, Connection, Doc, Vector, latest_vector, read_rows, require_vector

State = Literal["staging", "valid", "stale", "disabled", "failed"]
STATES: Final[tuple[State, ...]] = ("staging", "valid", "stale", "disabled", "failed")
OPERATIONS_MAX: Final = 200  # of one tenant, the newest first, that a state or a history reads
HISTORY_STEP: Final = 100


@dataclass(frozen=True, slots=True)
class Standing:
    """Everything one reading of a tenant's indexes rests on. ``operations``: the newest first.
    ``open``: whether any operation is open, in those or before them."""

    vector: Vector
    generation: Generation | None
    operations: tuple[Operation, ...]
    open: bool = False

    @property
    def history(self) -> tuple[Operation, ...]:
        """The operations that a history shows, the newest first: all of them up to
        ``OPERATIONS_MAX``. With more, the first one shown moves on only once in ``HISTORY_STEP``
        operations, so that a reader who goes from page to page is not stopped by each new one."""
        over = (self.operations[0].position if self.operations else 0) - OPERATIONS_MAX
        first = 1 + HISTORY_STEP * -(-over // HISTORY_STEP) if over > 0 else 1
        return tuple(one for one in self.operations if one.position >= first)

    @property
    def current(self) -> bool:
        """Whether the generation holds the last commits as they are projected now."""
        found = self.generation
        return (
            found is not None
            and found.vector == self.vector
            and found.projection_version == VERSION
        )


@dataclass(frozen=True, slots=True)
class IndexState:
    """One index. ``component``: its part of ``generation``. ``rebuild``: the last rebuild that was
    asked for. ``reason`` can be the exact code of a failure: what a reader is told of it is not
    decided here."""

    index: str
    state: State
    reason: str | None
    generation: Generation | None
    component: Doc | None
    rebuild: Operation | None


def standing(conn: Connection, tenant_id: str) -> Standing:
    vector = latest_vector(conn, tenant_id)
    return Standing(
        vector,
        current_generation(conn, tenant_id, vector),
        read_operations(conn, tenant_id, OPERATIONS_MAX),
        has_open_operation(conn, tenant_id),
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
    if at.open:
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
    """What the index sees of every eligible body at ``vector``, read from the rows now. It is
    unknown, with the reason, where they cannot all be read. A scope that ``vector`` does not name
    is not spoken of: ``Coverage.vector`` says which are."""
    bounds = bounds or Bounds()
    try:
        require_vector(conn, vector, bounds)
        return coverage_of(vector, read_rows(conn, tenant_id, vector, bounds))
    except CommitRefusal as refusal:
        return unknown_coverage(vector, refusal.code)


class GenerationCoverage:
    """``engine.causal_lineage.CoverageRecords`` from the current generation (D-RES04A-1): its
    lineage component is the reverse index of every scope at its vector, and its digest is the
    checksum over those edges. The graph compares both with what it reads."""

    def current(self, conn: Connection, tenant_id: str) -> IndexCoverage | None:
        found = current_generation(conn, tenant_id, latest_vector(conn, tenant_id))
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
    "HISTORY_STEP",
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
