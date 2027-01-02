"""What the owner of the generation and release routes asks of the stored records
(``ReleaseRecords``), and its one implementation on PostgreSQL over ``engine.generation_releases``
and ``engine.canonical_projections``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Protocol

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    Bounds,
    Builder,
    Generation,
    current_generation,
    latest_vector,
    read_generation,
    read_rows,
)
from engine.canonical_projections import Operation as IndexOperation
from engine.canonical_projections import Request as IndexRequest
from engine.canonical_projections import admit as admit_index_operation
from engine.codec import VersionRef
from engine.execution import CurrentContext, RecordAuthority
from engine.generation_releases import (
    MARKS_MAX,
    OPERATIONS_MAX,
    Mark,
    Operation,
    PublicationSources,
    Release,
    ReleaseGates,
    Request,
    Validation,
    admit,
    candidate_marks,
    database_now,
    last_validation,
    may_be_told,
    read_comparison,
    read_comparisons,
    read_head,
    read_operation,
    read_operations,
    read_releases,
    read_validation,
    record_comparison,
    release_marks,
    release_ref,
    same,
    scope_vector,
)

from ..jobs import Connection
from .requests import CreationInput

COMPARISONS_MAX = 200
Doc = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class Creation:
    """One command to build the next generation."""

    asked: CreationInput
    home: str
    command_id: str
    actor_ref: str
    root_id: str


class ReleaseRecords(Protocol):
    """On the tenant's connection. Every refusal is a ``CommitRefusal``."""

    @property
    def build_scope(self) -> str:
        """The control scope in which generations are built and their jobs are kept."""
        ...

    def candidates(self, conn: Connection, tenant_id: str) -> tuple[Mark, ...]:
        """Of the last candidate of each generation, the newest first: one more than
        ``MARKS_MAX`` when there are more."""
        ...

    def marks(
        self, conn: Connection, tenant_id: str, name: str | None, heads: bool
    ) -> tuple[Mark, ...]:
        """Of the releases, as ``candidates``."""
        ...

    def head(self, conn: Connection, tenant_id: str, home: str) -> Mark | None:
        """Of the release that is served."""
        ...

    def generation(self, conn: Connection, tenant_id: str, name: str) -> Generation | None: ...

    def validation(
        self, conn: Connection, tenant_id: str, held: Generation
    ) -> Validation | None: ...

    def validation_of(self, conn: Connection, tenant_id: str, name: str) -> Validation | None: ...

    def release(self, conn: Connection, tenant_id: str, name: str) -> Release | None: ...

    def operations(self, conn: Connection, tenant_id: str) -> tuple[Operation, ...]: ...

    def operation(self, conn: Connection, tenant_id: str, name: str) -> Operation | None: ...

    def comparisons(
        self, conn: Connection, tenant_id: str, release_id: str, with_one_of: Sequence[str]
    ) -> tuple[tuple[str, Doc, datetime], ...]:
        """The newest first: one more than ``COMPARISONS_MAX`` when there are more."""
        ...

    def told(
        self, conn: Connection, tenant_id: str, home: str, marks: Sequence[Mark]
    ) -> tuple[bool, ...]:
        """Whether each may be told now. When nobody can say it is refused, whatever is asked."""
        ...

    def admit(self, conn: Connection, request: Request, context: CurrentContext) -> Operation: ...

    def create(
        self, conn: Connection, wanted: Creation, context: CurrentContext
    ) -> IndexOperation: ...

    def compare(
        self, conn: Connection, tenant_id: str, home: str, name: str, before: Doc, after: Doc,
        most: int, actor_ref: str,
    ) -> tuple[VersionRef, Doc]: ...  # fmt: skip


@dataclass(frozen=True, slots=True)
class StoredReleases:
    """``ReleaseRecords`` on PostgreSQL. ``publisher``: who writes; its scope is replaced by the
    publication scope of the tenant. ``indexes``: who builds generations (``arch_c10_4`` too)."""

    publisher: Builder
    indexes: Builder
    gates: ReleaseGates
    sources: PublicationSources
    authority: RecordAuthority
    bounds: Bounds = field(default_factory=Bounds)

    @property
    def build_scope(self) -> str:
        return self.indexes.scope_id

    def candidates(self, conn: Connection, tenant_id: str) -> tuple[Mark, ...]:
        return candidate_marks(conn, tenant_id, MARKS_MAX + 1)

    def marks(
        self, conn: Connection, tenant_id: str, name: str | None, heads: bool
    ) -> tuple[Mark, ...]:
        return release_marks(conn, tenant_id, name=name, heads=heads, most=MARKS_MAX + 1)

    def head(self, conn: Connection, tenant_id: str, home: str) -> Mark | None:
        name = read_head(conn, home).release_id
        return None if name is None else next(iter(self.marks(conn, tenant_id, name, True)), None)

    def generation(self, conn: Connection, tenant_id: str, name: str) -> Generation | None:
        return read_generation(conn, tenant_id, name)

    def validation(self, conn: Connection, tenant_id: str, held: Generation) -> Validation | None:
        return last_validation(conn, tenant_id, held)

    def validation_of(self, conn: Connection, tenant_id: str, name: str) -> Validation | None:
        return read_validation(conn, tenant_id, name)

    def release(self, conn: Connection, tenant_id: str, name: str) -> Release | None:
        return next(iter(read_releases(conn, tenant_id, name=name)), None)

    def operations(self, conn: Connection, tenant_id: str) -> tuple[Operation, ...]:
        return read_operations(conn, tenant_id, OPERATIONS_MAX)

    def operation(self, conn: Connection, tenant_id: str, name: str) -> Operation | None:
        return read_operation(conn, tenant_id, name)

    def comparisons(
        self, conn: Connection, tenant_id: str, release_id: str, with_one_of: Sequence[str]
    ) -> tuple[tuple[str, Doc, datetime], ...]:
        return read_comparisons(conn, tenant_id, release_id, with_one_of, COMPARISONS_MAX + 1)

    def told(
        self, conn: Connection, tenant_id: str, home: str, marks: Sequence[Mark]
    ) -> tuple[bool, ...]:
        return may_be_told(conn, self.gates, self.sources, tenant_id, home, marks)

    def admit(self, conn: Connection, request: Request, context: CurrentContext) -> Operation:
        publisher = replace(self.publisher, scope_id=context.scope_id)
        return admit(conn, request, context=context, authority=self.authority, publisher=publisher)

    def create(self, conn: Connection, wanted: Creation, context: CurrentContext) -> IndexOperation:
        """Compare what was sent, and then ask the one builder of generations for the next one. It
        is the same operation as a rebuild, in the same order with every other one."""
        tenant, asked = context.tenant_id, wanted.asked
        vector = latest_vector(conn, tenant)
        self._require_scope(conn, tenant, vector, asked.scope)
        current = current_generation(conn, tenant, vector)
        held = [] if current is None else [dict(c) for c in current.components]
        if any(not any(same(c, own) for own in held) for c in asked.components):
            raise CommitRefusal("component_differs", "conflict")
        if self._served(conn, tenant, wanted.home) != asked.head:
            raise CommitRefusal("stale_head", "stale")
        request = IndexRequest(
            "rebuild", "key", None if current is None else current.ref, wanted.command_id,
            wanted.actor_ref, wanted.root_id,
        )  # fmt: skip
        done = admit_index_operation(
            conn, request, context=context, authority=self.authority, builder=self.indexes,
            bounds=self.bounds,
        )  # fmt: skip
        if [asked.scope["scope_id"], asked.scope["knowledge_sequence"]] not in done.plan["vector"]:
            raise CommitRefusal("scope_changed", "stale")  # it moved between the two readings
        return done

    def _served(self, conn: Connection, tenant: str, home: str) -> tuple[str | None, int]:
        """The head and its revision. One that may not be told now is as none (ADR-330 §5)."""
        head, mark = read_head(conn, home), self.head(conn, tenant, home)
        told = self.told(conn, tenant, home, [] if mark is None else [mark])
        return (head.release_id, head.revision) if told == (True,) else (None, 0)

    def _require_scope(
        self, conn: Connection, tenant: str, vector: Sequence[tuple[str, int]], sent: Doc
    ) -> None:
        """The sent scope is one of the vector, with every reference that the owner finds of it."""
        cut = (sent["scope_id"], sent["knowledge_sequence"])
        if cut not in vector:
            raise CommitRefusal("scope_changed", "stale")
        row = conn.execute(
            b"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id = %s", (cut[0],)
        ).fetchone()
        if row is None:
            raise CommitRefusal("control_unavailable", "unavailable", cut[0])
        rows = read_rows(conn, tenant, (cut,), self.bounds)
        (own,) = scope_vector(conn, tenant, (cut,), rows, {cut[0]: int(row[0])}, self.sources)
        if not same(own, dict(sent)):
            raise CommitRefusal("scope_differs", "conflict")

    def compare(
        self, conn: Connection, tenant_id: str, home: str, name: str, before: Doc, after: Doc,
        most: int, actor_ref: str,
    ) -> tuple[VersionRef, Doc]:  # fmt: skip
        """One command has one comparison, also when its answer was lost."""
        if (held := read_comparison(conn, tenant_id, name)) is not None:
            named = [release_ref(before).to_json(), release_ref(after).to_json()]
            if [held["before_ref"], held["after_ref"]] != named:
                raise CommitRefusal("release_comparison_differs", "conflict", name)
            return VersionRef.from_json(held["artifact"]), held
        publisher = replace(self.publisher, scope_id=home)
        return record_comparison(
            conn, publisher, name, tenant_id, before, after, most, actor_ref, database_now(conn)
        )


__all__ = ["COMPARISONS_MAX", "Creation", "ReleaseRecords", "StoredReleases"]
