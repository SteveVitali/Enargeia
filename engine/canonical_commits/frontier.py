"""Cumulative dependency frontiers and causally closed knowledge vectors (D201 §4.5).

Every accepted ``(scope, sequence)`` stores its complete cumulative prefix frontier in
``engine_p2.commit_requirement``: per required scope, the maximum cut required by the previous
local prefix, every consumed accepted parent (the nonzero cuts of the change's input vector, whose
own frontiers are already cumulative) and every member cut of its atomic group. A member always
requires itself, so an accepted commit has at least one row: a commit point with no row has no
retained frontier, and that is unavailable history, never an empty frontier (a legacy or
policy-registry commit point is not engine history until it is backfilled).

``check_vector`` validates a requested vector against that retained state: unique scopes in
ascending order, every scope known, every nonzero cut an existing retained commit (a cut past the
scope's high-water mark is a future cut: inconsistent; a cut at or below it whose commit or
frontier is gone: unavailable), zero only as the empty prefix of a known scope, and every
requirement of every selected cut met by the vector (a required scope absent, or present below
its required cut, is inconsistent: a future dependency, and a torn atomic group, since each
member requires every co-member). The vector is never advanced, truncated or filled. Coherence
says nothing about simultaneous world truth, and current permission is checked separately.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

import psycopg

from .refusals import CommitRefusal

Connection = psycopg.Connection[Any]
Cut = tuple[str, int]
Result = Literal["coherent", "inconsistent", "unavailable"]
RESULTS: Final = ("coherent", "inconsistent", "unavailable")


@dataclass(frozen=True, slots=True)
class VectorCheck:
    """The validation of one requested vector (D201 ``KnowledgeVectorValidation`` content)."""

    result: Result
    vector: tuple[Cut, ...]
    frontier: tuple[Cut, ...]
    missing: tuple[Cut, ...]
    unavailable: tuple[Cut, ...]

    @property
    def coherent(self) -> bool:
        return self.result == "coherent"


def merge(*frontiers: Mapping[str, int]) -> dict[str, int]:
    """The per-scope maximum of ``frontiers``."""
    out: dict[str, int] = {}
    for frontier in frontiers:
        for scope, sequence in frontier.items():
            out[scope] = max(out.get(scope, 0), sequence)
    return out


def ordered(frontier: Mapping[str, int]) -> tuple[Cut, ...]:
    return tuple(sorted(frontier.items()))


def require_canonical(vector: Sequence[Cut]) -> None:
    """Refuse a vector that is not unique scopes in ascending order (never repaired)."""
    scopes = [scope for scope, _ in vector]
    if not scopes or scopes != sorted(set(scopes)) or any(seq < 0 for _, seq in vector):
        raise CommitRefusal("noncanonical_order", "invalid", "unique ascending scopes, seq >= 0")


def check_vector(
    vector: Sequence[Cut],
    *,
    high_water: Mapping[str, int],
    retained: frozenset[Cut],
    requirements: Mapping[Cut, Mapping[str, int]],
) -> VectorCheck:
    """Validate ``vector`` against retained state (module docstring).

    ``high_water`` is each known scope's knowledge high-water mark, ``retained`` the commit points
    that still exist and ``requirements`` each retained cut's stored frontier (a cut absent from
    it has none)."""
    require_canonical(vector)
    selected = dict(vector)
    missing: set[Cut] = set()
    unavailable: set[Cut] = set()
    frontiers: list[Mapping[str, int]] = [selected]
    for scope, sequence in vector:
        if scope not in high_water or sequence > high_water[scope]:
            missing.add((scope, sequence))
            continue
        if sequence == 0:
            continue
        found = requirements.get((scope, sequence))
        if (scope, sequence) not in retained or not found:
            unavailable.add((scope, sequence))
            continue
        frontiers.append(found)
    frontier = merge(*frontiers)
    for scope, required in frontier.items():
        if selected.get(scope, -1) < required:
            missing.add((scope, required))
    result: Result = "inconsistent" if missing else ("unavailable" if unavailable else "coherent")
    return VectorCheck(
        result,
        tuple(vector),
        ordered(frontier),
        tuple(sorted(missing)),
        tuple(sorted(unavailable)),
    )


def member_frontier(
    cut: Cut,
    prefix: Mapping[str, int] | None,
    parents: Iterable[Mapping[str, int]],
    members: Iterable[Cut],
) -> dict[str, int]:
    """The cumulative frontier of a new member ``cut``: its previous local prefix's frontier,
    every consumed parent's, every co-group member cut and itself. ``prefix`` is ``None`` only
    for a scope's first commit."""
    scope, sequence = cut
    if sequence > 1 and prefix is None:
        raise CommitRefusal("frontier_unavailable", "unavailable", f"no frontier for {scope}")
    return merge(prefix or {}, *parents, dict(members), {scope: sequence})


# --- the retained state ----------------------------------------------------------------------


def _rows(conn: Connection, query: str, *params: object) -> list[tuple[Any, ...]]:
    return conn.execute(query.encode(), params).fetchall()


def retained_state(
    conn: Connection, vector: Sequence[Cut]
) -> tuple[dict[str, int], frozenset[Cut], dict[Cut, dict[str, int]]]:
    """The high-water marks, retained commit points and stored frontiers ``check_vector`` reads
    for ``vector`` (read in the caller's transaction)."""
    scopes = sorted({scope for scope, _ in vector})
    high = {
        scope: int(mark)
        for scope, mark in _rows(
            conn,
            "SELECT scope_id, knowledge_high_water FROM g2_contract.control_scope"
            " WHERE scope_id = ANY(%s)",
            scopes,
        )
    }
    cuts = [(scope, seq) for scope, seq in vector if seq > 0]
    wanted_scopes = [scope for scope, _ in cuts]
    wanted_seqs = [seq for _, seq in cuts]
    retained = frozenset(
        (scope, int(seq))
        for scope, seq in _rows(
            conn,
            "SELECT p.scope_id, p.sequence FROM g2_contract.commit_point p"
            " JOIN unnest(%s::text[], %s::bigint[]) AS w(scope_id, sequence)"
            " ON w.scope_id = p.scope_id AND w.sequence = p.sequence",
            wanted_scopes,
            wanted_seqs,
        )
    )
    requirements: dict[Cut, dict[str, int]] = {}
    for scope, seq, required_scope, required in _rows(
        conn,
        "SELECT r.scope_id, r.knowledge_sequence, r.required_scope_id, r.required_sequence"
        " FROM engine_p2.commit_requirement r"
        " JOIN unnest(%s::text[], %s::bigint[]) AS w(scope_id, sequence)"
        " ON w.scope_id = r.scope_id AND w.sequence = r.knowledge_sequence",
        wanted_scopes,
        wanted_seqs,
    ):
        requirements.setdefault((scope, int(seq)), {})[required_scope] = int(required)
    return high, retained, requirements


def validate_vector(conn: Connection, vector: Sequence[Cut]) -> VectorCheck:
    """``check_vector`` over the database's retained state."""
    require_canonical(vector)
    high, retained, requirements = retained_state(conn, vector)
    return check_vector(vector, high_water=high, retained=retained, requirements=requirements)


def stored_frontier(conn: Connection, cut: Cut) -> dict[str, int] | None:
    """One accepted cut's stored frontier, or ``None`` when none is retained."""
    found = {
        scope: int(seq)
        for scope, seq in _rows(
            conn,
            "SELECT required_scope_id, required_sequence FROM engine_p2.commit_requirement"
            " WHERE scope_id = %s AND knowledge_sequence = %s",
            cut[0],
            cut[1],
        )
    }
    return found or None


def record_frontier(conn: Connection, cut: Cut, frontier: Mapping[str, int]) -> None:
    """Store ``cut``'s complete frontier (it requires itself)."""
    if frontier.get(cut[0]) != cut[1]:
        raise CommitRefusal("frontier_unavailable", "unavailable", "a member requires itself")
    for scope, required in ordered(frontier):
        conn.execute(
            b"INSERT INTO engine_p2.commit_requirement (scope_id, knowledge_sequence,"
            b" required_scope_id, required_sequence) VALUES (%s, %s, %s, %s)",
            (cut[0], cut[1], scope, required),
        )
