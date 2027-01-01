"""What an index sees of the accepted bodies at a cut, and what it cannot (ADR-317).

Every eligible body is counted once: ``held``, ``native_only``, ``unavailable`` or
``not_projected``. Eligible is what was accepted by the cut and not closed by it (08 §7.2: "no
`assertion_closure` for that exact ID/version with `known_to <= cut[scope]`"), so a question about
an earlier time is asked at an earlier cut. A query may rest on the index for one predicate and one
operator only where every one of its bodies is held under a receipt that states that operator. What
could not be read is unknown, and unknown is never complete (08 §7.2: "never a misleading complete
population").
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.semantic_acceptance import HELD, NOT_PROJECTED

from .stored import Row, Vector

STATES: Final = (HELD, "native_only", "unavailable", NOT_PROJECTED)
Predicate = tuple[str, str]


@dataclass(frozen=True, slots=True)
class PredicateCoverage:
    """The bodies of one predicate revision by state, and the operators that every one of them
    takes."""

    counts: Mapping[str, int]
    operators: frozenset[str]

    @property
    def eligible(self) -> int:
        return sum(self.counts.values())


@dataclass(frozen=True, slots=True)
class Coverage:
    """``unknown``: why nobody can say, and then there are no counts."""

    vector: Vector
    predicates: Mapping[Predicate, PredicateCoverage]
    unknown: str | None = None

    @property
    def counts(self) -> dict[str, int]:
        return {s: sum(p.counts[s] for p in self.predicates.values()) for s in STATES}

    @property
    def projected(self) -> bool:
        """Whether every eligible body has its current row, whatever the row can hold."""
        return self.unknown is None and not self.counts[NOT_PROJECTED]

    def complete_for(self, predicate: Predicate, operator: str) -> bool | None:
        """Whether an answer of the index for ``operator`` leaves no accepted body of the predicate
        out. ``None``: unknown. A predicate without a body is completely covered: by none."""
        if self.unknown is not None:
            return None
        found = self.predicates.get(predicate)
        return found is None or operator in found.operators

    def to_json(self) -> list[dict[str, Any]]:
        return [
            {"predicate_id": name, "predicate_version": version, "counts": dict(found.counts),
             "operators": sorted(found.operators)}
            for (name, version), found in sorted(self.predicates.items())
        ]  # fmt: skip


def coverage_of(vector: Vector, rows: Iterable[Row]) -> Coverage:
    """Of the rows at the cut, those that are open at it. The components of a generation hold the
    closed ones too: a repair needs them, and an answer does not."""
    counts: dict[Predicate, Counter[str]] = {}
    operators: dict[Predicate, frozenset[str]] = {}
    for row in rows:
        if row.known_to is not None:
            continue
        name = row.predicate
        counts.setdefault(name, Counter())[row.state] += 1
        mine = frozenset(row.operators)
        operators[name] = operators.get(name, mine) & mine
    return Coverage(vector, {
        name: PredicateCoverage({s: found[s] for s in STATES}, operators[name])
        for name, found in counts.items()
    })  # fmt: skip


def unknown_coverage(vector: Vector, reason: str) -> Coverage:
    return Coverage(vector, {}, reason)


__all__ = ["STATES", "Coverage", "PredicateCoverage", "coverage_of", "unknown_coverage"]
