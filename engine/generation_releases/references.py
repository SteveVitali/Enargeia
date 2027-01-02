"""What each scope of a release pins beside its cut (D201 ``ReleaseScope``; ADR-324 §3).

What was accepted says most of it itself. By the cut of its scope, every accepted assertion names
the native batches it rests on, the mapping it was made with and its predicate, whose module the
registry names. These are read from the bodies, each once and in one order.

Nobody has recorded three things that D201 requires, so a caller is asked for them
(``PublicationSources``): the view of resolved identities, the coverage of the scope and the exact
compiler. What it does not say is refused by name, and never filled in. A scope in which nothing
was accepted by the cut can name no mapping and no module, and no owner proves that it is empty.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Row
from engine.codec import CodecError, VersionRef
from engine.native_acceptance import BATCH_OWNER, accepted_batch_ref

from .manifests import COMPILER_KIND, Cuts, Doc
from .record_store import Connection

NATIVE_MAX: Final = 1024  # the bounds of D201 ``ReleaseScope``
REFS_MAX: Final = 256


@dataclass(frozen=True, slots=True)
class ScopeViews:
    """The view of resolved identities and the coverage of one scope at one cut."""

    resolution: VersionRef
    coverage: VersionRef


class PublicationSources(Protocol):
    """Who states what no record of this engine does. ``None``: nobody can say."""

    def views(
        self, conn: Connection, tenant_id: str, scope_id: str, sequence: int
    ) -> ScopeViews | None: ...

    def compiler(self, name: str) -> VersionRef | None:
        """The exact version of the query compiler that a generation names."""
        ...

    def serving(self, conn: Connection, tenant_id: str) -> Sequence[Doc] | None:
        """The F1 policy bindings under which the tenant's release is to be served. They are
        quoted here, and judged at every gate."""
        ...


def asked[T](ask: Callable[[], object], kind: type[T], code: str) -> T:
    """What an owner says, if it is of ``kind``. One that raises has said nothing. A database
    error stays itself: the transaction is over."""
    try:
        said = ask()
    except psycopg.Error:
        raise
    except Exception:
        said = None
    if type(said) is not kind:
        raise CommitRefusal(code, "unavailable")
    return said


_MODULES: Final = (
    b"SELECT p.predicate_id, p.version, m.module_id, m.version, m.definition_digest"
    b" FROM engine_p2.predicate_revision p JOIN engine_p2.module_revision m"
    b" ON m.module_id = p.module_id AND m.version = p.module_version"
    b" WHERE (p.predicate_id, p.version) IN"
    b" (SELECT * FROM unnest(%s::text[], %s::text[]))"
)


def _modules(conn: Connection, rows: Sequence[Row]) -> Mapping[tuple[str, str], VersionRef]:
    """The ontology module of each predicate that is used."""
    used = sorted({row.predicate for row in rows})
    found = conn.execute(_MODULES, ([p for p, _ in used], [v for _, v in used])).fetchall()
    return {(str(r[0]), str(r[1])): VersionRef("OntologyModule", *map(str, r[2:])) for r in found}


def scope_vector(
    conn: Connection, tenant_id: str, vector: Cuts, rows: Sequence[Row],
    epochs: Mapping[str, int], sources: PublicationSources,
) -> list[dict[str, Any]]:  # fmt: skip
    """The ``ReleaseScope`` of every cut. ``rows``: every accepted assertion by it."""
    modules = _modules(conn, rows)
    found = []
    for scope, sequence in vector:
        mine = [row for row in rows if row.accepted.scope_id == scope]
        if not mine:
            raise CommitRefusal("scope_without_assertions", "unavailable", scope)
        views = asked(
            lambda s=scope, n=sequence: sources.views(conn, tenant_id, s, n),  # type: ignore[misc]
            ScopeViews, "scope_views_unstated",
        )  # fmt: skip
        found.append({
            "scope_id": scope, "knowledge_sequence": sequence,
            "native_acceptance_refs": _native(mine),
            "ontology_refs": _once([modules.get(row.predicate) for row in mine],
                                   "ontology_unstated"),
            "mapping_refs": _once([_mapping(row.body) for row in mine], "mapping_unstated"),
            "resolution_ref": views.resolution.to_json(),
            "coverage_ref": views.coverage.to_json(),
            "policy_epoch_at_build": epochs[scope],
        })  # fmt: skip
    return found


def _mapping(body: Doc) -> VersionRef | None:
    try:
        return VersionRef.from_json(body["mapping_ref"])
    except (CodecError, KeyError, TypeError, ValueError):
        return None


def _once(refs: Sequence[VersionRef | None], code: str) -> list[dict[str, Any]]:
    """Each of them once, in the order of its parts. One that nobody states refuses them all."""
    if any(ref is None for ref in refs):
        raise CommitRefusal(code, "unavailable")
    named = sorted({(r.kind, r.id, r.version, r.digest) for r in refs if r is not None})
    if len(named) > REFS_MAX:
        raise CommitRefusal("references_exceed_bound", "unavailable", code)
    return [VersionRef(*parts).to_json() for parts in named]


def _native(rows: Sequence[Row]) -> list[dict[str, Any]]:
    """The accepted native batches that the assertions rest on, for and against."""
    batches = set()
    for row in rows:
        for part in (*row.body["support"], *row.body["contrary"]):
            ref = part.get("batch_ref")
            if ref is None:
                continue
            if ref["kind"] != BATCH_OWNER:
                raise CommitRefusal("native_acceptance_unstated", "unavailable", str(ref["kind"]))
            batches.add(str(ref["id"]))
    if len(batches) > NATIVE_MAX:
        raise CommitRefusal("references_exceed_bound", "unavailable", "native_acceptance_unstated")
    return [accepted_batch_ref(batch) for batch in sorted(batches)]


def compiler_ref(sources: PublicationSources, name: str) -> dict[str, Any]:
    """The exact compiler of a generation, named ``id/version`` in its manifest."""
    found = asked(lambda: sources.compiler(name), VersionRef, "compiler_unstated")
    if (found.kind, f"{found.id}/{found.version}") != (COMPILER_KIND, name):
        raise CommitRefusal("compiler_differs", "unavailable")
    return found.to_json()


__all__ = [
    "NATIVE_MAX",
    "REFS_MAX",
    "PublicationSources",
    "ScopeViews",
    "asked",
    "compiler_ref",
    "scope_vector",
]
