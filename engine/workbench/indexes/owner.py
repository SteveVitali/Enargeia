"""The index owner: ARCH-C10's three reads and two commands and the components of a generation
(``arch_c04_7``) over ``engine.canonical_projections``.

Every read is one read-only snapshot of the tenant. It tells of generations, components and
operations, and of no assertion: it judges no use and gives the same answer whether or not the
caller may be told what an index holds. Another tenant's generation and one that never was are the
same 404. The grant is judged again after the answer is built.

``arch_c10_4`` and ``arch_c10_5`` record one operation and its kernel job. The command names the
index at the generation it has (``target_ref``); one that was given for another generation is 412,
and one beside an operation that is open, or that runs, is 409. A rebuild may name one published
release that gives way, by its exact reference; a release that its caller may not be told of now is
refused like one that is not served (ADR-330 §5).
The budget root of the command's Guard pays. A receipt says that the operation was recorded, never
that it was done: the job does it. A commit that did not answer leaves the command's outcome
unknown.

A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.indexes`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Protocol

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    INDEXES,
    OPERATIONS_MAX,
    RELEASE_KIND,
    UNBUILT,
    Action,
    Bounds,
    Builder,
    Generation,
    IndexOperationHandler,
    Operation,
    Request,
    Standing,
    admit,
    index_state,
    read_generation,
    require_index,
    standing,
)
from engine.codec import VersionRef
from engine.execution import (
    CurrentContext,
    ExecutionRefusal,
    JobView,
    RecordAuthority,
    Usage,
)
from engine.schemas import D201
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..jobs import Connection, JobStore, ListQuery, Lookup, PageCursors, refused, serve_page
from ..registration import GrantScope
from ..resources import E201, query_parameters
from .projection import (
    ALWAYS,
    COMPONENTS,
    HISTORY,
    INSPECT,
    LIST,
    REBUILD,
    VALIDATE,
    components,
    document,
    etag,
    history,
    index_ref,
    named,
    state,
    unbuilt,
)

INDEXES_PURPOSE: Final = "canonical projections"
READS: Final = (LIST, INSPECT, HISTORY, COMPONENTS)
COMMANDS: Final = (REBUILD, VALIDATE)
LATEST: Final = f"at_most_the_latest_{OPERATIONS_MAX}_operations"
_ACTIONS: Final[Mapping[str, Action]] = {REBUILD: "rebuild", VALIDATE: "validate"}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("dependency_unavailable", 503),
}


_DETAILS: Final = {
    "generation_absent": "There is no generation to validate: rebuild first.",
    "generation_changed": "The index has another generation now: read it again.",
    "index_operation_open": "Another operation on the indexes is not finished.",
    "release_changed": "The release that was named is not served now.",
    "vector_too_wide": "More control scopes have accepted groups than one index can name.",
    "vector_unbuildable": "Nothing was accepted yet, so there is nothing to build.",
}


class IndexRecords(Protocol):
    """What the owner asks of the stored records, on the tenant's connection."""

    def standing(self, conn: Connection, tenant_id: str) -> Standing: ...

    def generation(self, conn: Connection, tenant_id: str, name: str) -> Generation | None: ...

    def admit(self, conn: Connection, request: Request, context: CurrentContext) -> Operation: ...


@dataclass(frozen=True, slots=True)
class StoredIndexes:
    """``IndexRecords`` on PostgreSQL. ``told``: the owner of the releases, asked whether the tenant
    may be told of one now (``engine.generation_releases.release_may_be_told``). Without one no
    release gives way."""

    builder: Builder
    authority: RecordAuthority
    bounds: Bounds = field(default_factory=Bounds)
    told: Callable[[Connection, str, VersionRef], bool] | None = None

    def standing(self, conn: Connection, tenant_id: str) -> Standing:
        return standing(conn, tenant_id)

    def generation(self, conn: Connection, tenant_id: str, name: str) -> Generation | None:
        return read_generation(conn, tenant_id, name)

    def admit(self, conn: Connection, request: Request, context: CurrentContext) -> Operation:
        """The kernel asks for current control and for the root when it registers the job. Asked
        here before, it would hold its lock in front of the tenant's (``operations``)."""

        def told(release: VersionRef) -> bool:
            if self.told is None:
                raise CommitRefusal("releases_unknown", "unavailable")
            return self.told(conn, context.tenant_id, release)

        return admit(
            conn, request, context=context, authority=self.authority, builder=self.builder,
            bounds=self.bounds, told=told,
        )  # fmt: skip


class IndexesOwner:
    """The owner of the four reads and the two commands (module docstring). ``scope_id``: the
    control scope in which the operations, their jobs and the generations are kept."""

    def __init__(
        self, store: JobStore, records: IndexRecords, scope_id: str, catalog: Catalog, *,
        pseudonyms: DigestKey | None = None,
    ) -> None:  # fmt: skip
        self.store, self.records, self.scope_id = store, records, scope_id
        self.catalog = catalog
        self.pseudonyms = pseudonyms or DigestKey.generate()
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        for operation_id in COMMANDS:
            registry = registry.with_handler(operation_id, self.operate, purpose=INDEXES_PURPOSE)
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The index at its generation (``None``: no such index), as its inspection gives it."""
        index = {p.name: p.value for p in path_parameters}.get("id", "")
        if operation_id not in COMMANDS or index not in INDEXES:
            return None
        at = self._standing(_tenant(scope.tenant_id))
        named = None if at.generation is None else at.generation.ref
        return TargetHead(etag(index, at), (index_ref(index, named),))

    # --- commands -------------------------------------------------------------------------------

    def operate(self, invocation: Invocation) -> OwnerResult:
        """``arch_c10_4`` and ``arch_c10_5``: record the operation and the job that runs it."""
        tenant = _tenant(invocation.tenant_id)
        index = {p.name: p.value for p in invocation.path_parameters}.get("id", "")
        try:
            require_index(index)
        except CommitRefusal as refusal:
            raise _refusal(refusal, index) from None
        asked = decode_control_input(invocation.input)
        for holds, member, code in (
            (_plain(asked.target_ref) == (E201, "Index", index), "target_ref",
             "target_ref_is_another"),
            (asked.checkpoint_ref is None, "checkpoint_ref", "checkpoint_ref_unused"),
            (not asked.basis_refs or (
                invocation.operation_id == REBUILD
                and [_release(r) is not None for r in asked.basis_refs] == [True]),
             "basis_refs", "basis_refs_unused"),
        ):  # fmt: skip
            if not holds:
                errors = [FieldError(f"/input/{member}", code)]
                raise CommandRefusal("invalid_semantics", 422, code, field_errors=errors)
        wanted = Request(
            _ACTIONS[invocation.operation_id], index, _expected(asked.target_ref),
            invocation.command_id, invocation.principal_id,
            invocation.context.guard.budget_root_id,
            _release(asked.basis_refs[0]) if asked.basis_refs else None,
        )  # fmt: skip

        def act(conn: Connection) -> OwnerResult:
            context = self.store.context(conn, self.scope_id, tenant)
            try:
                done = self.records.admit(conn, wanted, context)
            except CommitRefusal as refusal:
                raise _refusal(refusal, index) from None
            return _result(invocation, asked.target_ref, done)

        try:
            return self.store.act(tenant, act)
        except ExecutionRefusal as refusal:
            raise refused(refusal) from None

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the four reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if any("\x00" in text for text in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id == INSPECT:
            return self._inspect(tenant, grant, identifier, query)
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(operation_id, grant, identifier, only, cursor, limit)
        self.cursors.verify(asked)
        if operation_id == COMPONENTS:
            return self._components(tenant, asked)
        if operation_id == HISTORY:
            return self._history(tenant, asked)
        return self._list(tenant, asked)

    def _standing(self, tenant: str) -> Standing:
        return self._snapshot(tenant, lambda conn: self.records.standing(conn, tenant))

    def _snapshot[T](self, tenant: str, read: Callable[[Connection], T]) -> T:
        try:
            return self.store.snapshot(tenant, read)
        except CommitRefusal as refusal:  # records that disagree are never half told
            raise _refusal(refusal, "") from None

    def _inspect(
        self, tenant: str, grant: GrantScope, index: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if index not in INDEXES:
            raise CommandRefusal("absent", 404, "index_absent")
        at, now = self._snapshot(
            tenant, lambda conn: (self.records.standing(conn, tenant), _clock(conn))
        )
        found = index_state(index, at)
        shown = state(found, at, grant, now, self.catalog)
        return {"state": shown, "document": document(found, at, self.scope_id)}

    def _list(self, tenant: str, asked: ListQuery) -> dict[str, Any]:
        """All six, whatever they are. ``filter_ref``: one by its ID, or those of a generation."""
        at, only = self._standing(tenant), asked.filter_ref
        rows = {index: document(index_state(index, at), at, self.scope_id)
                for index in sorted(INDEXES)}  # fmt: skip
        kept = [i for i, row in rows.items() if only in (None, i, row["generation_ref"]["id"])]
        frame = self.cursors.frame(asked, kept)
        disabled = [unbuilt(INDEXES[i]) for i in kept if INDEXES[i] in UNBUILT]
        page = serve_page(frame, [rows[i] for i in frame.window], [*ALWAYS, *disabled], "IndexPage")
        return page | {"completeness": "complete_in_frame"}

    def _history(self, tenant: str, asked: ListQuery) -> dict[str, Any]:
        """``filter_ref`` keeps the entries that name this ID."""
        index, only = asked.resource_id, asked.filter_ref
        if index not in INDEXES:
            raise CommandRefusal("absent", 404, "index_absent")
        operations = self._standing(tenant).history
        entries = {}
        for entry in history(index, operations, asked.grant, self.pseudonyms):
            refs = [entry["before_ref"], entry["after_ref"], *entry["evidence_refs"]]
            names = {name for r in refs if r is not None for name in (r["id"], r.get("version"))}
            if only is None or only in names:
                entries[str(entry["sequence"])] = entry
        frame = self.cursors.frame(asked, list(entries), append_only=True)
        rows = [entries[key] for key in frame.window]
        page = serve_page(frame, rows, [*ALWAYS, LATEST], "IndexHistory")
        whole = not operations or operations[-1].position == 1
        return page | {"completeness": "complete_in_frame" if whole else "partial"}

    def _components(self, tenant: str, asked: ListQuery) -> dict[str, Any]:
        """The generation's components. Each kind that nobody can build is named as missing."""
        name = asked.resource_id
        found = self._snapshot(tenant, lambda conn: self.records.generation(conn, tenant, name))
        if found is None:
            raise CommandRefusal("absent", 404, "generation_absent")
        rows = components(found)
        kept = [k for k, c in rows.items() if asked.filter_ref in (None, k, c["kind"])]
        frame = self.cursors.frame(asked, kept)
        codes = [*ALWAYS, *(unbuilt(kind) for kind in UNBUILT)]
        page = serve_page(frame, [rows[k] for k in frame.window], codes, "ComponentPage")
        return page | {"completeness": "complete_in_frame"}


class IndexOperationReconciler:
    """Settles an index operation whose attempt did not say what it did (``jobs.Reconciler``)."""

    def __init__(self, handler: IndexOperationHandler) -> None:
        self._handler = handler

    def lookup(self, job: JobView) -> Lookup:
        finding = self._handler.recorded(job)
        return Lookup(finding, None if finding == "unknown" else Usage.of(attempts=1))


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _clock(conn: Connection) -> Any:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    return row[0]


def _plain(ref: Ref) -> tuple[str, str, str]:
    return ref.schema_uri, ref.kind, ref.id


def _release(ref: Ref) -> VersionRef | None:
    """The published release that may lose its rows by the rebuild (ADR-323 §3). ``None``: the
    reference names no exact release."""
    if (ref.schema_uri, ref.kind) != (D201.uri, RELEASE_KIND) or ref.version is None:
        return None
    return None if ref.digest is None else VersionRef(ref.kind, ref.id, ref.version, ref.digest)


def _expected(ref: Ref) -> VersionRef | None:
    if ref.version is None or ref.digest is None:
        return None
    return VersionRef("GenerationManifest", ref.version, "1", ref.digest)


def _refusal(refusal: CommitRefusal, index: str) -> CommandRefusal:
    """The closed Problem of a refusal. What a deeper owner said of a record stays out of it; why
    an index cannot be built is said, for it is the same for everybody."""
    code, status = _STATUS.get(refusal.disposition, _STATUS["unavailable"])
    detail = _DETAILS.get(refusal.code)
    if refusal.code == "index_disabled":
        detail = unbuilt(INDEXES[index])
    return CommandRefusal(code, status, refusal.code, detail=detail)


def _result(invocation: Invocation, target: Ref, done: Operation) -> OwnerResult:
    return OwnerResult(
        target_ref=target, job_id=done.job_id, producer_state=done.job_state,
        progress=Progress(0, 1, f"index {done.plan['action']} recorded", None),
        result_refs=(named(done.plan_ref),),
        audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
    )  # fmt: skip


def read_indexes(
    service: CommandService,
    owner: IndexesOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one index read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, INDEXES_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "indexes_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, INDEXES_PURPOSE, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = [
    "COMMANDS",
    "INDEXES_PURPOSE",
    "READS",
    "IndexOperationReconciler",
    "IndexRecords",
    "IndexesOwner",
    "StoredIndexes",
    "read_indexes",
]
