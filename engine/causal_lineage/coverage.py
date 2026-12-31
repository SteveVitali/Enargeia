"""What a reverse-index generation covers, and when it may be believed (09 §7.1; ADR-294).

``engine_p2.assertion_dependency`` is indexed by parent. No stored table says what those rows
cover: not the scopes, the cut, the codec, whether they are all there or their checksum. So the
shipped store proves nothing (``NO_COVERAGE``), and every answer comes from the authoritative
bodies and manifests. ``proof_problems`` is the rule for the day a generation is kept: each of the
five is checked against what is asked and against the rows themselves, and one that does not hold
means the fallback, never an empty answer.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, Protocol

from engine.codec import VersionRef, encode

from .records import CODEC, Connection, Cut, Edge


@dataclass(frozen=True, slots=True)
class IndexCoverage:
    """One reverse-index generation. ``parent_scopes`` with ``knowledge``: the scopes whose
    accepted assertions it has, each up to its cut."""

    generation: VersionRef
    parent_scopes: frozenset[str]
    knowledge: Cut
    codec: str
    complete: bool
    checksum: str


class CoverageRecords(Protocol):
    """The owner of the generations."""

    def current(self, conn: Connection, tenant_id: str) -> IndexCoverage | None: ...


class _NoCoverage:
    """Nobody keeps a generation."""

    def current(self, conn: Connection, tenant_id: str) -> IndexCoverage | None:
        return None


NO_COVERAGE: Final[CoverageRecords] = _NoCoverage()


def edges_checksum(edges: Iterable[Edge]) -> str:
    """One digest over the exact set of edges, whatever order they were read in."""
    rows = [[*e.child, *e.parent, e.role, e.dependency_kind, e.selector] for e in sorted(edges)]
    return hashlib.sha256(encode({"codec": CODEC, "edges": rows})).hexdigest()


def proof_problems(coverage: object, scopes: Iterable[str], cut: Cut) -> tuple[str, ...]:
    """Why ``coverage`` does not prove that every accepted assertion of ``scopes`` by ``cut`` is in
    the index. The checksum is compared by whoever read the rows (``checksum_problem``)."""
    if type(coverage) is not IndexCoverage:
        return ("index_coverage_unproved",)
    asked = set(scopes)
    found = []
    if coverage.codec != CODEC:
        found.append("index_codec_differs")
    if coverage.complete is not True:
        found.append("index_incomplete")
    if not asked <= coverage.parent_scopes:
        found.append("index_scope_uncovered")
    if any(coverage.knowledge.get(s, 0) != cut.get(s, 0) for s in asked & coverage.parent_scopes):
        found.append("index_cut_differs")
    return tuple(found)


def checksum_problem(coverage: IndexCoverage, edges: Iterable[Edge]) -> tuple[str, ...]:
    return () if edges_checksum(edges) == coverage.checksum else ("index_checksum_differs",)


__all__ = [
    "NO_COVERAGE",
    "CoverageRecords",
    "IndexCoverage",
    "checksum_problem",
    "edges_checksum",
    "proof_problems",
]
