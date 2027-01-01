"""One generation: every component that its capabilities need, from one accepted vector (08 §5,
"Materialize"; ADR-318).

``build`` runs in the caller's transaction. It writes again the index rows that are missing, of an
older projection version or not their body's, reads every accepted group whole, and then records
the generation, its components and the receipt of each. The ID of a generation is made of the work
(tenant, vector, projection version, compiler, components), so the same work finds the same
generation: it is compared and returned, never built twice, and one that would differ is refused.

A generation stays ``building``. Whether it is validated, published or abandoned is decided by the
release owner (DATA03B), who has ``build``, ``compare`` and ``read_generation`` for it. Nothing here
moves a head or touches an accepted assertion, and a build that is refused leaves nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import (
    CommitRefusal,
    conforms,
    producer_seal,
    require_schema_revision,
    seal_artifact,
    store_artifact,
)
from engine.causal_lineage import Edge, StoredLineage
from engine.codec import CodecError, VersionRef, encode, owner_digest
from engine.schemas import D201
from engine.semantic_acceptance import NOT_PROJECTED, project_again
from engine.semantic_acceptance import PROJECTION_VERSION as VERSION

from .components import Content, contents
from .coverage import Coverage, coverage_of
from .kinds import COMPILER, require_buildable
from .stored import (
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
PRODUCER: Final = "canonical projections"
STORAGE: Final = "relational_rows"
EDGES_MAX: Final = 200_000
Beat = Callable[[], object]  # raises once the caller may no longer go on
# One tenant's index rows are written by one transaction at a time.
_LOCK: Final = b"SELECT pg_advisory_xact_lock(hashtextextended(%s, 161))"


@dataclass(frozen=True, slots=True)
class Builder:
    """Who records a generation: the control scope its records are kept in, the exact version of
    the code that writes them, and what they are kept under."""

    scope_id: str
    producer: VersionRef
    retention_ref: str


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
    """The identity of the work, whoever does it and however often."""
    work: dict[str, Any] = {"artifact": {"kind": "GenerationWork", "id": tenant_id, "version": "1"},
            "vector": _cuts(vector), "projection_version": VERSION, "query_compiler": COMPILER,
            "required": list(required)}  # fmt: skip
    return f"generation:{owner_digest('logical-artifact/1', work).hex}"


def _cuts(vector: Vector) -> list[Any]:
    """The vector as D201 writes it."""
    return [{"scope_id": scope, "sequence": sequence} for scope, sequence in vector]


def _vector_digest(vector: Vector) -> str:
    return owner_digest("knowledge-vector/1", _cuts(vector)).hex


def lock_tenant(conn: Connection, tenant_id: str) -> None:
    """Until the transaction ends. Taken before any lock of the kernel, never after one."""
    conn.execute(_LOCK, (tenant_id,))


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


def _projected(
    conn: Connection, tenant_id: str, vector: Vector, bounds: Bounds, beat: Beat
) -> tuple[tuple[Row, ...], int]:
    """The rows at the cut, each with its current projection."""
    rows = read_rows(conn, tenant_id, vector, bounds)
    due = [row for row in rows if row.state == NOT_PROJECTED]
    refused = set()
    for row in due:
        beat()
        code = project_again(conn, row.accepted, row.body)
        refused |= set() if code is None else {code}
    if refused:
        raise CommitRefusal("projection_incomplete", "unavailable", ", ".join(sorted(refused)))
    if not due:
        return rows, 0
    rows = read_rows(conn, tenant_id, vector, bounds)
    if any(row.state == NOT_PROJECTED for row in rows):
        raise CommitRefusal("projection_incomplete", "unavailable", "a row does not hold its body")
    return rows, len(due)


def _record_writer() -> Callable[..., VersionRef]:
    """The one way these records are stored, holding the producer's seal (ADR-194 §2)."""
    own = producer_seal(PRODUCER)

    def store(
        conn: Connection, builder: Builder, body: Mapping[str, Any], kind: str, name: str,
        now: datetime,
    ) -> VersionRef:  # fmt: skip
        return store_artifact(
            conn, builder.scope_id, seal_artifact(body, kind, name), producer=own,
            producer_ref=builder.producer.to_json(), retention_ref=builder.retention_ref,
            recorded_at=now,
        )  # fmt: skip

    return store


store_record: Final = _record_writer()


def build(
    conn: Connection, tenant_id: str, vector: Vector, builder: Builder, *,
    capabilities: Iterable[str], now: datetime, bounds: Bounds | None = None,
    beat: Beat = lambda: None,
) -> Built:  # fmt: skip
    """Build the generation of ``vector`` for ``capabilities``, or find it (module docstring). The
    caller holds the transaction, and commits or undoes all of it. ``beat`` is called between the
    steps of a long build."""
    bounds = bounds or Bounds()
    required = require_buildable(capabilities)
    lock_tenant(conn, tenant_id)
    require_vector(conn, tenant_id, vector, bounds)
    require_schema_revision(conn)
    rows, rewritten = _projected(conn, tenant_id, vector, bounds, beat)
    edges = _edges(conn, tenant_id, vector, rows, beat)
    found = {kind: content for kind, content in contents(rows, edges).items() if kind in required}
    coverage = coverage_of(vector, rows)
    if len(coverage.predicates) > bounds.predicates:  # they are listed in one stored record
        raise CommitRefusal("projection_exceeds_bound", "unavailable", "predicates")
    name = generation_id_of(tenant_id, vector, required)
    held = read_generation(conn, tenant_id, name)
    if held is None:
        held = _record(conn, tenant_id, vector, builder, found, coverage, name, now)
        return Built(held, coverage, False, rewritten)
    digests = {kind: content.digest for kind, content in found.items()}
    if differing := Comparison(held, digests, coverage).differing:
        raise CommitRefusal("generation_differs", "conflict", ", ".join(differing))
    return Built(held, coverage, True, rewritten)


def compare(
    conn: Connection, tenant_id: str, generation: Generation, bounds: Bounds | None = None,
    beat: Beat = lambda: None,
) -> Comparison:  # fmt: skip
    """Read the rows again and compare them with the generation. Nothing is repaired. A group that
    cannot be read whole proves no component."""
    bounds, vector = bounds or Bounds(), generation.vector
    lock_tenant(conn, tenant_id)
    require_vector(conn, tenant_id, vector, bounds)
    rows = read_rows(conn, tenant_id, vector, bounds)
    try:
        found = contents(rows, _edges(conn, tenant_id, vector, rows, beat))
    except CommitRefusal as refusal:
        if refusal.code == "projection_exceeds_bound":
            raise
        found = {}
    digests = {kind: content.digest for kind, content in found.items()}
    return Comparison(generation, digests, coverage_of(vector, rows))


def _record(
    conn: Connection, tenant_id: str, vector: Vector, builder: Builder,
    found: Mapping[str, Content], coverage: Coverage, name: str, now: datetime,
) -> Generation:  # fmt: skip
    vector_digest = _vector_digest(vector)
    schema = VersionRef("Schema", D201.uri, D201.version, D201.sha256)
    components = []
    for kind, content in sorted(found.items()):
        snapshot = f"{kind}:{vector_digest}:{VERSION}"
        receipt = store_record(
            conn, builder,
            {"generation_id": name, "component_id": kind, "snapshot_id": snapshot,
             "component_digest": content.digest, "rows": content.rows,
             "semantic_vector_digest": vector_digest, "projection_version": VERSION,
             "schema_ref": schema.to_json(), "counts": coverage.counts,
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
        "semantic_vector_digest": vector_digest, "components": components,
        "coverage": coverage.to_json(),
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
    b"  c.validation_receipt_id) ORDER BY c.component_id COLLATE \"C\"), '[]'::jsonb)"
    b"  FROM engine_p2.generation_component c WHERE c.generation_id = g.generation_id)"
    b" FROM engine_p2.generation g JOIN engine_p2.artifact_version a"
    b" ON a.kind = 'GenerationManifest' AND a.artifact_id = g.generation_id AND a.version = '1'"
    b" WHERE a.body->>'tenant_id' = %s AND (%s::text IS NULL OR g.generation_id = %s)"
    b' ORDER BY g.created_at DESC, g.generation_id COLLATE "C" LIMIT 1'
)


def read_generation(conn: Connection, tenant_id: str, name: str | None) -> Generation | None:
    """The tenant's generation ``name``, or its newest. ``None``: absent, or another tenant's (the
    same answer). Refused: one whose rows and manifest do not say the same."""
    row = conn.execute(_GENERATION, (tenant_id, name, name)).fetchone()
    if row is None:
        return None
    found = Generation(str(row[0]), str(row[1]), str(row[2]), row[3], row[4])
    try:
        exact = owner_digest("logical-artifact/1", row[4]).hex == found.digest
        same = exact and _mirrored(found, row[5:])
    except (CodecError, KeyError, TypeError):
        same = False
    if not same:
        raise CommitRefusal("generation_records_differ", "unavailable", found.generation_id)
    return found


def _mirrored(found: Generation, rows: Sequence[Any]) -> bool:
    body = found.body()
    told = [body["storage_mode"], body["query_compiler"], body["semantic_vector_digest"]]
    wanted = [[c["component_id"], c["required"], c["kind"], c["schema_ref"]["id"],
               c["schema_ref"]["version"], c["digest"], c["snapshot_id"], c["safe_locator_ref"],
               c["validation_receipt"]["id"]] for c in found.components]  # fmt: skip
    return (
        list(rows[:3]) == told
        and encode(rows[3]) == encode(wanted)
        and _vector_digest(found.vector) == body["semantic_vector_digest"]
        and all(conforms(dict(c), D201, "Component") for c in found.components)
    )


__all__ = [
    "MANIFEST_KIND",
    "PRODUCER",
    "RECEIPT_KIND",
    "Builder",
    "Built",
    "Comparison",
    "Generation",
    "build",
    "compare",
    "generation_id_of",
    "lock_tenant",
    "read_generation",
    "store_record",
]
