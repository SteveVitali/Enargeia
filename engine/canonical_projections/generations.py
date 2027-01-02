"""One generation: every component that its capabilities need, from one accepted vector (08 §5,
"Materialize"; ADR-318, ADR-321).

``build`` runs in the caller's transaction. It writes again the index rows that are missing, of an
older projection version or not their body's, reads every accepted group whole, and then records
the generation, its components and the receipt of each. The ID of a generation is made of the work
(tenant, vector, projection version, compiler, components), so the same work finds the same
generation: it is compared and returned, never built twice, and one that would differ is refused.

What the registry had is an input too. The account of a generation (``accounts``) pins it. Once the
registry has more, the same work is another revision of the generation beside the first one, and
``restore`` writes damaged rows again exactly as the generation that is named had them.

A generation stays ``building``. Whether it is validated or published is decided by
``engine.generation_releases``, which has ``compare`` and ``read_generation`` for it. The rows that
a published head rests on are kept: a build that would change one is refused
``release_rests_on_rows`` unless its caller names that release as one that gives way
(``yielding``; ADR-323 §3).
Nothing here moves a head or touches an accepted assertion, and a build that is refused leaves
nothing.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, conforms, require_schema_revision
from engine.causal_lineage import Edge, StoredLineage
from engine.codec import VersionRef, encode, owner_digest
from engine.schemas import D201
from engine.semantic_acceptance import NOT_PROJECTED, project_again
from engine.semantic_acceptance import PROJECTION_VERSION as VERSION

from .accounts import (
    ACCOUNT_KIND,
    Registry,
    account_body,
    held_registry,
    pinned_absent,
    registry_of,
    rests_on,
    stored_epochs,
)
from .components import Content, contents
from .coverage import Coverage, coverage_of
from .kinds import COMPILER, ROW_QUERY, require_buildable
from .record_store import Builder, is_sealed, store_record
from .stored import (
    Beat,
    Bounds,
    Connection,
    Doc,
    Row,
    Vector,
    groups_of,
    read_rows,
    require_vector,
)

MANIFEST_KIND: Final = "GenerationManifest"
RECEIPT_KIND: Final = "ValidationReceipt"
RELEASE_KIND: Final = "EngineReleaseManifest"
STORAGE: Final = "relational_rows"
EDGES_MAX: Final = 200_000
# A generation in one of these states still stands for its work. The DDL has two more, ``failed``
# and ``abandoned``.
LIVE: Final = ("building", "validated")
_PROBED: Final = 32  # revisions that one look for the last one asks about
# One tenant's index rows are written by one transaction at a time.
_LOCK: Final = b"SELECT pg_advisory_xact_lock(hashtextextended(%s, 161))"
_TRY_LOCK: Final = b"SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 161))"


@dataclass(frozen=True, slots=True)
class Generation:
    """A recorded generation, equal to its stored manifest."""

    generation_id: str
    digest: str
    state: str
    created_at: datetime
    _body: Doc = field(repr=False)

    def body(self) -> dict[str, Any]:
        return dict(self._body)

    @property
    def vector(self) -> Vector:
        return tuple((c["scope_id"], c["sequence"]) for c in self._body["vector"])

    @property
    def components(self) -> tuple[Doc, ...]:
        """The D201 ``Component`` records, by ID."""
        return tuple(self._body["components"])

    @property
    def projection_version(self) -> str:
        return str(self._body["projection_version"])

    @property
    def ref(self) -> VersionRef:
        return VersionRef(MANIFEST_KIND, self.generation_id, "1", self.digest)


@dataclass(frozen=True, slots=True)
class Built:
    """``resumed``: the generation had been recorded before. ``rewritten``: the assertions whose
    index rows were written again."""

    generation: Generation
    coverage: Coverage
    resumed: bool
    rewritten: int


@dataclass(frozen=True, slots=True)
class Comparison:
    """What the stored rows give now beside what the generation recorded, by component kind."""

    generation: Generation
    found: Mapping[str, str]
    coverage: Coverage

    @property
    def differing(self) -> tuple[str, ...]:
        return tuple(sorted(
            str(c["kind"]) for c in self.generation.components
            if self.found.get(c["kind"]) != c["digest"]
        ))  # fmt: skip


def generation_id_of(tenant_id: str, vector: Vector, required: Sequence[str]) -> str:
    """The identity of the work, whoever does it and however often. It is the ID of its first
    revision. Like every one of them it is one segment of a route (``arch_c04_7``)."""
    work: dict[str, Any] = {"artifact": {"kind": "GenerationWork", "id": tenant_id, "version": "1"},
            "vector": _cuts(vector), "projection_version": VERSION, "query_compiler": COMPILER,
            "required": list(required)}  # fmt: skip
    return f"generation-{owner_digest('logical-artifact/1', work).hex}"


def revision_id(work: str, revision: int) -> str:
    """The ID of a revision of the work. The number is told openly: a digest over what the registry
    had would only hide that there is another revision, and could be guessed."""
    return work if revision == 1 else f"{work}-{revision}"


def work_of(generation_id: str) -> str:
    """The work that a generation is a revision of."""
    return "-".join(generation_id.split("-")[:2])


def _cuts(vector: Vector) -> list[Any]:
    """The vector as D201 writes it."""
    return [{"scope_id": scope, "sequence": sequence} for scope, sequence in vector]


def _vector_digest(vector: Vector) -> str:
    return owner_digest("knowledge-vector/1", _cuts(vector)).hex


def lock_tenant(conn: Connection, tenant_id: str) -> None:
    """Until the transaction ends. Taken before any lock of the kernel, never after one: whoever
    waits here holds nothing that the holder may need."""
    conn.execute(_LOCK, (tenant_id,))


def try_lock_tenant(conn: Connection, tenant_id: str) -> bool:
    """``lock_tenant`` without waiting: whether the lock is now held."""
    row = conn.execute(_TRY_LOCK, (tenant_id,)).fetchone()
    return row is not None and row[0] is True


def _edges(
    conn: Connection, tenant_id: str, vector: Vector, rows: Sequence[Row], beat: Beat
) -> tuple[Edge, ...]:
    """The stored reverse index at the cut, after every group of it was read whole: a reading of a
    group compares its rows with the bodies and the lineage manifest (``read_accepted``)."""
    records = StoredLineage()
    found = {row.accepted.identity for row in rows}
    read = set()
    for group_id in groups_of(rows):
        beat()
        read |= {a.identity for a in records.group(conn, tenant_id, group_id).assertions}
    edges = tuple(records.index(conn, tenant_id, dict(vector), EDGES_MAX + 1))
    if len(edges) > EDGES_MAX:
        raise CommitRefusal("projection_exceeds_bound", "unavailable", "lineage edges")
    if read != found or {(e.child[1], e.child[2]) for e in edges} != {
        (i.assertion_id, i.version) for i in found
    }:  # an accepted assertion always rests on something
        raise CommitRefusal("accepted_rows_differ", "unavailable")
    return edges


def served_generations(conn: Connection, tenant_id: str) -> dict[VersionRef, str]:
    """The generation of each published head of the tenant, by the reference of its release: the
    digest is the one that its manifest is registered with."""
    rows = conn.execute(_SERVED, (tenant_id,)).fetchall()
    return {
        VersionRef(RELEASE_KIND, str(release), "1", str(digest)): str(generation)
        for release, generation, digest in rows
    }


def _require_served(
    conn: Connection, tenant_id: str, yielding: frozenset[VersionRef], bounds: Bounds, beat: Beat
) -> None:
    """Refuse rows that were just written if a published head does not hold with them."""
    served = served_generations(conn, tenant_id)
    for release, name in sorted(served.items(), key=lambda head: head[0].id):
        if release in yielding:
            continue
        held = read_generation(conn, tenant_id, name)
        if held is None or compare(conn, tenant_id, held, bounds, beat).differing:
            raise CommitRefusal("release_rests_on_rows", "conflict", release.id)


def _due(row: Row, registry: Registry) -> bool:
    """Whether the row is to be written again: it does not hold its body, or the registry had
    another answer when it was written."""
    if row.state == NOT_PROJECTED:
        return True
    return row.absent is not None and row.absent is not (row.asked in pinned_absent(registry))


def _projected(
    conn: Connection, tenant_id: str, vector: Vector, bounds: Bounds, beat: Beat,
    wanted: Registry | None,
) -> tuple[tuple[Row, ...], Registry, int]:  # fmt: skip
    """The rows at the cut, each projected with what ``wanted`` says that the registry had, or with
    what it has now."""
    rows = read_rows(conn, tenant_id, vector, bounds, beat)
    registry = registry_of(conn, rows) if wanted is None else wanted
    absent = pinned_absent(registry)
    due = [row for row in rows if _due(row, registry)]
    refused = set()
    for row in due:
        beat()
        code = project_again(conn, row.accepted, row.body, absent)
        refused |= set() if code is None else {code}
    if refused:
        raise CommitRefusal("projection_incomplete", "unavailable", ", ".join(sorted(refused)))
    if not due:
        return rows, registry, 0
    rows = read_rows(conn, tenant_id, vector, bounds, beat)
    if any(_due(row, registry) for row in rows):
        raise CommitRefusal("projection_incomplete", "unavailable", "a row does not hold its body")
    return rows, registry, len(due)


def build(
    conn: Connection, tenant_id: str, vector: Vector, builder: Builder, *,
    capabilities: Iterable[str], now: datetime, bounds: Bounds | None = None,
    beat: Beat = lambda: None, yielding: Iterable[VersionRef] = (),
) -> Built:  # fmt: skip
    """Build the generation of ``vector`` for ``capabilities`` with what the registry has now, or
    find it (module docstring). The caller holds the transaction, and commits or undoes all of it.
    One who chose ``vector`` otherwise than by ``latest_vector`` asks ``require_every_scope`` in
    the same snapshot. ``beat`` is called between the steps of a long build. ``yielding``: the
    releases that may lose their rows by it (module docstring)."""
    required, bounds = require_buildable(capabilities), bounds or Bounds()
    built = _build(conn, tenant_id, vector, builder, required, now, bounds, beat, None)
    if built.rewritten:
        _require_served(conn, tenant_id, frozenset(yielding), bounds, beat)
    return built


def restore(
    conn: Connection, tenant_id: str, generation: Generation, builder: Builder, *, now: datetime,
    bounds: Bounds | None = None, beat: Beat = lambda: None,
) -> Built:  # fmt: skip
    """Write the index rows of ``generation`` again as it had them, with the registry that it pins.
    It records no generation: one that cannot be had again is refused ``generation_differs``."""
    required = tuple(sorted(str(c["kind"]) for c in generation.components))
    return _build(
        conn, tenant_id, generation.vector, builder, required, now, bounds or Bounds(), beat,
        generation,
    )  # fmt: skip


def _build(
    conn: Connection, tenant_id: str, vector: Vector, builder: Builder, required: Sequence[str],
    now: datetime, bounds: Bounds, beat: Beat, wanted: Generation | None,
) -> Built:  # fmt: skip
    lock_tenant(conn, tenant_id)
    require_vector(conn, vector, bounds)
    require_schema_revision(conn)
    epochs = stored_epochs(conn, vector)
    pinned = None if wanted is None else held_registry(conn, wanted.ref)
    rows, registry, rewritten = _projected(conn, tenant_id, vector, bounds, beat, pinned)
    edges = _edges(conn, tenant_id, vector, rows, beat)
    beat()
    found = {
        kind: content for kind, content in contents(rows, edges, beat).items() if kind in required
    }
    coverage = coverage_of(vector, rows)
    if len(coverage.predicates) > bounds.predicates:  # they are listed in one stored record
        raise CommitRefusal("projection_exceeds_bound", "unavailable", "predicates")
    held, work = wanted, generation_id_of(tenant_id, vector, required)
    last = 0
    if held is None:
        last = _last_revision(conn, work)
        held = next((one for one in _live(conn, tenant_id, work, last)
                     if rests_on(conn, one.ref, registry)), None)  # fmt: skip
    if held is None:
        name = revision_id(work, last + 1)
        held = _record(conn, tenant_id, vector, builder, found, name, now)
        account = account_body(held.ref, registry, found, coverage, epochs)
        store_record(conn, builder, account, ACCOUNT_KIND, name, now)
        return Built(held, coverage, False, rewritten)
    digests = {kind: content.digest for kind, content in found.items()}
    if differing := Comparison(held, digests, coverage).differing:
        raise CommitRefusal("generation_differs", "conflict", ", ".join(differing))
    return Built(held, coverage, True, rewritten)


def compare(
    conn: Connection, tenant_id: str, generation: Generation, bounds: Bounds | None = None,
    beat: Beat = lambda: None,
) -> Comparison:  # fmt: skip
    """Read the rows again and compare them with the generation, at its own cut: whatever was
    accepted, closed or first used after it is outside. Nothing is repaired. A group that cannot
    be read whole proves no component."""
    bounds, vector = bounds or Bounds(), generation.vector
    lock_tenant(conn, tenant_id)
    require_vector(conn, vector, bounds)
    rows = read_rows(conn, tenant_id, vector, bounds, beat)
    try:
        found = contents(rows, _edges(conn, tenant_id, vector, rows, beat), beat)
    except CommitRefusal as refusal:
        if refusal.code == "projection_exceeds_bound":
            raise
        found = {}
    digests = {kind: content.digest for kind, content in found.items()}
    return Comparison(generation, digests, coverage_of(vector, rows))


def _record(
    conn: Connection, tenant_id: str, vector: Vector, builder: Builder,
    found: Mapping[str, Content], name: str, now: datetime,
) -> Generation:  # fmt: skip
    """The generation with its components and their receipts. Their digests are told to readers, so
    no number that is withheld is under one of them: a short list of guesses would give it. Such
    numbers are in the account, whose digest nobody is told."""
    vector_digest = _vector_digest(vector)
    schema = VersionRef("Schema", D201.uri, D201.version, D201.sha256)
    components = []
    for kind, content in sorted(found.items()):
        snapshot = f"{kind}:{vector_digest}:{VERSION}"
        receipt = store_record(
            conn, builder,
            {"generation_id": name, "component_id": kind, "snapshot_id": snapshot,
             "component_digest": content.digest,
             "semantic_vector_digest": vector_digest, "projection_version": VERSION,
             "schema_ref": schema.to_json(),
             "checks": ["every_group_read_whole", "every_body_projected"]},
            RECEIPT_KIND, f"{name}:{kind}", now,
        )  # fmt: skip
        components.append({
            "component_id": kind, "kind": kind, "required": True, "snapshot_id": snapshot,
            "schema_ref": schema.to_json(), "digest": content.digest,
            "safe_locator_ref": f"engine_p2:{kind}", "validation_receipt": receipt.to_json(),
        })  # fmt: skip
    body = {
        "generation_id": name, "tenant_id": tenant_id, "storage_mode": STORAGE,
        "query_compiler": COMPILER, "projection_version": VERSION,
        "vector": _cuts(vector),
        "semantic_vector_digest": vector_digest, "components": components, "account_id": name,
    }  # fmt: skip
    ref = store_record(conn, builder, body, MANIFEST_KIND, name, now)
    conn.execute(
        b"INSERT INTO engine_p2.generation (generation_id, storage_mode, manifest_digest,"
        b" query_compiler, semantic_vector_digest, state, validation_receipt_id, created_at)"
        b" VALUES (%s, %s, %s, %s, %s, 'building', NULL, %s)",
        (name, STORAGE, ref.digest, COMPILER, vector_digest, now),
    )
    for c in components:
        conn.execute(
            b"INSERT INTO engine_p2.generation_component (generation_id, component_id, required,"
            b" kind, schema_uri, schema_version, digest, snapshot_id, safe_locator_ref,"
            b" validation_receipt_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (name, c["component_id"], c["required"], c["kind"], D201.uri, D201.version,
             c["digest"], c["snapshot_id"], c["safe_locator_ref"],
             f"{name}:{c['kind']}"),
        )  # fmt: skip
    held = read_generation(conn, tenant_id, name)
    if held is None:
        raise CommitRefusal("generation_unrecorded", "unavailable", name)
    return held


# --- reading --------------------------------------------------------------------------------
_GENERATION: Final = (
    b"SELECT g.generation_id, g.manifest_digest, g.state, g.created_at, a.body,"
    b" g.storage_mode, g.query_compiler, g.semantic_vector_digest,"
    b" (SELECT coalesce(jsonb_agg(jsonb_build_array(c.component_id, c.required, c.kind,"
    b"  c.schema_uri, c.schema_version, c.digest, c.snapshot_id, c.safe_locator_ref,"
    b"  c.validation_receipt_id, r.digest, r.body)"
    b"  ORDER BY c.component_id COLLATE \"C\"), '[]'::jsonb)"
    b"  FROM engine_p2.generation_component c LEFT JOIN engine_p2.artifact_version r"
    b"  ON r.kind = 'ValidationReceipt' AND r.artifact_id = c.validation_receipt_id"
    b"  AND r.version = '1' WHERE c.generation_id = g.generation_id)"
    b" FROM engine_p2.generation g JOIN engine_p2.artifact_version a"
    b" ON a.kind = 'GenerationManifest' AND a.artifact_id = g.generation_id AND a.version = '1'"
    b" WHERE a.body->>'tenant_id' = %s AND "
)
_BY_ID: Final = _GENERATION + b"g.generation_id = %s"
_NEWEST: Final = _GENERATION + (
    b'g.state = ANY(%s::text[]) ORDER BY g.created_at DESC, g.generation_id COLLATE "C" LIMIT 1'
)
_SERVED: Final = (
    b"SELECT r.release_id, r.generation_id, m.digest FROM engine_p2.release_head h"
    b" JOIN engine_p2.engine_release r ON r.release_id = h.release_id"
    b" JOIN engine_p2.artifact_version m ON m.scope_id = r.manifest_scope"
    b" AND m.kind = r.manifest_kind AND m.artifact_id = r.manifest_id"
    b" AND m.version = r.manifest_version"
    b" JOIN engine_p2.artifact_version a ON a.kind = 'GenerationManifest'"
    b" AND a.artifact_id = r.generation_id AND a.version = '1' WHERE a.body->>'tenant_id' = %s"
)
_RECORDED: Final = (
    b"SELECT count(*) FROM engine_p2.generation WHERE generation_id = ANY(%s::text[])"
)


def read_generation(conn: Connection, tenant_id: str, name: str | None) -> Generation | None:
    """The tenant's generation ``name``, or its newest live one, which takes a look at the manifest
    of every tenant. ``None``: absent, or another tenant's (the same answer). Refused: one whose
    rows, manifest and receipts do not say the same."""
    if name is None:
        row = conn.execute(_NEWEST, (tenant_id, list(LIVE))).fetchone()
    else:
        row = conn.execute(_BY_ID, (tenant_id, name)).fetchone()
    if row is None:
        return None
    found = Generation(str(row[0]), str(row[1]), str(row[2]), row[3], row[4])
    try:
        same = is_sealed(row[4], found.digest) and _mirrored(found, row[5:])
    except (KeyError, TypeError):
        same = False
    if not same:
        raise CommitRefusal("generation_records_differ", "unavailable", found.generation_id)
    return found


def _last_revision(conn: Connection, work: str) -> int:
    """How many revisions of the work are recorded, in any state. They are numbered in order."""
    last = 0
    while True:
        names = [revision_id(work, last + n) for n in range(1, _PROBED + 1)]
        row = conn.execute(_RECORDED, (names,)).fetchone()
        found = 0 if row is None else int(row[0])
        last += found
        if found < _PROBED:
            return last


def _live(conn: Connection, tenant_id: str, work: str, last: int) -> Iterable[Generation]:
    """The revisions of the work that still stand for it, the last one first."""
    for revision in range(last, 0, -1):
        found = read_generation(conn, tenant_id, revision_id(work, revision))
        if found is not None and found.state in LIVE:
            yield found


def current_generation(conn: Connection, tenant_id: str, vector: Vector) -> Generation | None:
    """The generation that the indexes at ``vector`` are judged by: the last live one of their own
    work, found by its key, or else the tenant's newest, whatever it holds."""
    if vector:
        work = generation_id_of(tenant_id, vector, require_buildable(ROW_QUERY))
        found = next(iter(_live(conn, tenant_id, work, _last_revision(conn, work))), None)
        if found is not None:
            return found
    return read_generation(conn, tenant_id, None)


def _mirrored(found: Generation, rows: Sequence[Any]) -> bool:
    """Whether the generation's rows and the receipt of each component are what the manifest says
    of them."""
    body = found.body()
    told = [body["storage_mode"], body["query_compiler"], body["semantic_vector_digest"]]
    wanted = [[c["component_id"], c["required"], c["kind"], c["schema_ref"]["id"],
               c["schema_ref"]["version"], c["digest"], c["snapshot_id"], c["safe_locator_ref"],
               c["validation_receipt"]["id"], c["validation_receipt"]["digest"]]
              for c in found.components]  # fmt: skip
    return (
        list(rows[:3]) == told
        and encode([row[:-1] for row in rows[3]]) == encode(wanted)
        and all(is_sealed(row[-1], row[-2]) for row in rows[3])
        and _vector_digest(found.vector) == body["semantic_vector_digest"]
        and all(conforms(dict(c), D201, "Component") for c in found.components)
    )


__all__ = [
    "LIVE",
    "MANIFEST_KIND",
    "RECEIPT_KIND",
    "RELEASE_KIND",
    "Built",
    "Comparison",
    "Generation",
    "build",
    "compare",
    "current_generation",
    "generation_id_of",
    "lock_tenant",
    "read_generation",
    "restore",
    "revision_id",
    "served_generations",
    "try_lock_tenant",
    "work_of",
]
