"""The kinds of index and of component, and what relates them (ADR-318).

Three closed vocabularies meet here: E201 ``IndexInspection.kind``, D201 ``Component.kind`` and what
a query needs. An index that nobody can build is stated with its reason and owner. It is never left
out of a list, and never built, required or called valid.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from engine.canonical_commits import CommitRefusal

CANONICAL: Final = "canonical_manifest"
KEYS: Final = "key_index"
LINEAGE: Final = "lineage_index"
SERVING: Final = "pg_serving"
# What this package builds, in the order of their names, as D201 orders a component list.
BUILT: Final = (CANONICAL, KEYS, LINEAGE, SERVING)
COMPILER: Final = "engine-query/1"  # 08 §7.2


@dataclass(frozen=True, slots=True)
class Unbuilt:
    """Why nobody can build a component, and who is to."""

    reason: str
    owner: str


# Their tickets are in D-DATA03A-1. "Optional vector assistance" (08 §7) is chosen by nobody.
UNBUILT: Final[Mapping[str, Unbuilt]] = MappingProxyType({
    "iceberg_table": Unbuilt("the growth table writer is not built", "the growth migration"),
    "parquet_analytics": Unbuilt("the analytical file writer is not built", "the sealed segments"),
    "spatial": Unbuilt("no registered transform makes an index geometry", "the spatial queries"),
    "text": Unbuilt("no text configuration is registered", "the operator, who registers one"),
    "vector": Unbuilt("no embedding model is registered", "nobody, for it is optional"),
})  # fmt: skip
COMPONENTS: Final = frozenset({*BUILT, *UNBUILT})  # D201 ``Component.kind``, entire

# E201 ``IndexInspection.kind`` -> the component it is part of. ``source_link_index`` is a table of
# the serving rows and has no component kind of its own.
INDEXES: Final[Mapping[str, str]] = MappingProxyType({
    "key": KEYS, "lineage": LINEAGE, "search": "text", "source_link": SERVING,
    "spatial": "spatial", "vector": "vector",
})  # fmt: skip

# A query capability and every component that its answers need (D201 rule 12), registered here:
# a builder is told what is required, and never asked what it brought.
CAPABILITIES: Final[Mapping[str, frozenset[str]]] = MappingProxyType({
    "analytical-scan/1": frozenset({CANONICAL, "parquet_analytics"}),
    "growth-scan/1": frozenset({CANONICAL, "iceberg_table"}),
    "lineage-read/1": frozenset({CANONICAL, LINEAGE}),
    "row-query/1": frozenset({CANONICAL, KEYS, LINEAGE, SERVING}),
    "semantic-assistance/1": frozenset({CANONICAL, SERVING, "vector"}),
    "spatial-query/1": frozenset({CANONICAL, KEYS, SERVING, "spatial"}),
    "text-search/1": frozenset({CANONICAL, KEYS, SERVING, "text"}),
})  # fmt: skip
ROW_QUERY: Final = ("row-query/1",)


def require_buildable(capabilities: Iterable[str]) -> tuple[str, ...]:
    """Every component that the capabilities need, in order. Refused: none, one that is not
    registered, and one that needs a component nobody can build."""
    asked = sorted(set(capabilities))
    unknown = [c for c in asked if c not in CAPABILITIES]
    if not asked or unknown:
        raise CommitRefusal("capability_unregistered", "invalid", ", ".join(unknown) or "none")
    needed = sorted(frozenset().union(*(CAPABILITIES[c] for c in asked)))
    for kind in needed:
        if kind in UNBUILT:
            why = UNBUILT[kind]
            raise CommitRefusal(
                "component_unbuilt", "unavailable", f"{kind}: {why.reason} ({why.owner})"
            )
    return tuple(needed)


__all__ = [
    "BUILT",
    "CANONICAL",
    "CAPABILITIES",
    "COMPILER",
    "COMPONENTS",
    "INDEXES",
    "KEYS",
    "LINEAGE",
    "ROW_QUERY",
    "SERVING",
    "UNBUILT",
    "Unbuilt",
    "require_buildable",
]
