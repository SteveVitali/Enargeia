"""The mounted owner of generations, releases and serving heads (ARCH-C04, ARCH-C05; ADR-328).

``ReleasesOwner`` serves seven reads and installs four commands on the shared protocol. Validating
and publishing each record one operation and its job (``engine.generation_releases``); building
records the one rebuild operation of the indexes; comparing answers at once. No command says that
something was published: its receipt names the job.

``homes`` gives each tenant the one control scope in which it publishes. A scope has one head, so
two tenants never share one.

Every manifest that is told was judged in a snapshot of its own after everything else was read
(``reading``). One that may not be told now is absent: it is in no list, its ID answers as one that
never was, and a generation whose candidate may not be told answers as one without a candidate.
When nobody can say, the answer is 503. A kept receipt is judged again by ``result_visibility``.

``arch_c04_5`` is a proof branch of the operation catalog, so the milestone guard is asked first
(BR-PROOF, MP-CLAIM; ADR-240). An ordinary publication is never a complete claim, whatever its
manifest or review says.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Generation
from engine.codec import VersionRef
from engine.execution import ExecutionRefusal, JobView, Usage
from engine.generation_releases import (
    MANIFEST,
    OPERATIONS_MAX,
    RELEASES_MAX,
    Operation,
    Release,
    ReleaseOperationHandler,
    Request,
    Validation,
    comparison_id_of,
    database_now,
    operation_id_of,
    same,
)
from engine.schemas import D201
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
)
from ..evaluation_design import MilestonePhases
from ..jobs import Connection, JobStore, ListQuery, Lookup, PageCursors, refused, serve_page
from ..registration import GrantScope
from ..resources import E201, query_parameters
from .projection import ALWAYS as ALWAYS
from .projection import (
    CANDIDATES,
    COMPARE,
    CREATE,
    GENERATION,
    GENERATION_HISTORY,
    GENERATIONS,
    HEADS,
    PUBLISH,
    RELEASE,
    RELEASE_HISTORY,
    RELEASES,
    ROWS,
    VALIDATE,
    comparison_entry,
    etag,
    exact,
    generation_state,
    in_order,
    named,
    operation_entries,
    release_ref,
    release_state,
    seen_entry,
)
from .records import Creation, ReleaseRecords
from .requests import (
    comparison_input,
    creation_input,
    publication_input,
    validation_target,
)

RELEASES_PURPOSE: Final = "generation releases"
READS: Final = (GENERATIONS, GENERATION, GENERATION_HISTORY, RELEASES, RELEASE, RELEASE_HISTORY,
                HEADS)  # fmt: skip
COMMANDS: Final = (VALIDATE, PUBLISH, CREATE, COMPARE)
LATEST: Final = f"at_most_the_latest_{OPERATIONS_MAX}_operations"
_LISTS: Final = {GENERATIONS: "GenerationPage", RELEASES: "ReleasePage", HEADS: "ServingHeadPage"}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("dependency_unavailable", 503),
}
_DETAILS: Final = {
    "candidate_absent": "There is no candidate to show: validate the generation.",
    "candidate_differs": "The manifest is not the candidate of the last validation.",
    "candidate_superseded": "The generation was validated again: read its candidate again.",
    "component_differs": "A component is not one of the current generation.",
    "generation_not_validated": "Validate the generation first.",
    "release_operation_open": "Another operation on the releases is not finished.",
    "index_operation_open": "Another operation on the indexes is not finished.",
    "scope_changed": "The scope has another last commit now.",
    "scope_differs": "The scope is not the one that the accepted assertions give.",
    "stale_head": "Another release is served now, or none is.",
}
Doc = Mapping[str, Any]


class ReleasesOwner:
    """The owner of the seven reads and four commands (module docstring)."""

    def __init__(
        self, store: JobStore, records: ReleaseRecords, homes: Mapping[str, str],
        catalog: Catalog, milestones: MilestonePhases, *, pseudonyms: DigestKey | None = None,
    ) -> None:  # fmt: skip
        self.homes = dict(homes)
        if len(set(self.homes.values())) != len(self.homes):
            raise ValueError("two tenants cannot publish in one control scope")
        self.store, self.records, self.catalog = store, records, catalog
        self.milestones = milestones
        self.pseudonyms = pseudonyms or DigestKey.generate()
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        for operation_id, handler in (
            (VALIDATE, self.validate), (PUBLISH, self.publish), (CREATE, self.create),
            (COMPARE, self.compare),
        ):  # fmt: skip
            registry = registry.with_handler(operation_id, handler, purpose=RELEASES_PURPOSE)
        return registry

    def _home(self, tenant: str) -> str:
        home = self.homes.get(tenant)
        if home is None:
            raise CommandRefusal("dependency_unavailable", 503, "publication_scope_unset")
        return home

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The generation with its candidate and its last operation (``None``: no such one)."""
        if operation_id not in (VALIDATE, PUBLISH):
            return None
        tenant, name = _tenant(scope.tenant_id), _identifier(path_parameters)
        found = self._snapshot(tenant, lambda conn: self._held(conn, tenant, name))
        if found is None:
            return None
        held, last, operations = found
        return TargetHead(etag(held, last, operations), (exact(held.ref),))

    def _held(
        self, conn: Connection, tenant: str, name: str
    ) -> tuple[Generation, Validation | None, list[Operation]] | None:
        held = self.records.generation(conn, tenant, name)
        if held is None:
            return None
        operations = self.records.operations(conn, tenant)
        mine = [one for one in operations if one.generation_id == name]
        return held, self.records.validation(conn, tenant, held), mine

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> str:
        """Whether every release that a kept receipt names may still be told."""
        names = sorted({ref.id for ref in result_refs if ref.kind == MANIFEST})
        try:
            tenant = _tenant(scope.tenant_id)
            home = self._home(tenant)
            told = [self._release(tenant, home, name) is not None for name in names]
        except CommandRefusal:
            return "unavailable"
        return "available" if all(told) else "restricted"

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None:
        """Whether a publication rests on first-complete readiness: no record of a generation or
        of its validation says so, so each is an ordinary one. ``None``: not this owner's."""
        return False if operation_id == PUBLISH else None

    # --- commands -------------------------------------------------------------------------------

    def validate(self, invocation: Invocation) -> OwnerResult:
        """``arch_c04_4``: record a validation and the job that runs it."""
        name = _identifier(invocation.path_parameters)
        target = validation_target(invocation.input, name)
        return self._admit(invocation, name, target, None)

    def publish(self, invocation: Invocation) -> OwnerResult:
        """``arch_c04_5``: record the publication of the sent candidate and its job."""
        self._guard(invocation)
        name = _identifier(invocation.path_parameters)
        sent = publication_input(invocation.input, name)
        target = Ref(D201.uri, "GenerationManifest", name)
        return self._admit(invocation, name, target, (sent.manifest, sent.review))

    def _guard(self, invocation: Invocation) -> None:
        """A release stores no milestone protocol, so nothing of one is claimed for it. The guard
        records nothing: an owner it asks that raises is unknown authority."""
        try:
            self.milestones.admit(
                invocation, stored_protocol_ref=None, stored_task_kind=None, submitted_role=None
            )
        except CommandRefusal:
            raise
        except Exception:
            code = "milestone_authority_unknown"
            raise CommandRefusal("dependency_unavailable", 503, code) from None

    def _admit(
        self, invocation: Invocation, name: str, target: Ref, sent: tuple[Doc, Doc] | None
    ) -> OwnerResult:
        tenant = _tenant(invocation.tenant_id)
        home = self._home(tenant)

        def act(conn: Connection) -> OwnerResult:
            held = self.records.generation(conn, tenant, name)
            if held is None:
                raise CommitRefusal("generation_absent", "absent", name)
            if target.version is not None and target != exact(held.ref):
                raise CommitRefusal("generation_changed", "stale")
            candidate = None
            if sent is not None:
                candidate = self._candidate(conn, tenant, held, invocation.command_id, sent[0])
            done = self.records.admit(conn, Request(
                "validate" if sent is None else "publish", held.ref, candidate,
                invocation.command_id, invocation.principal_id,
                invocation.context.guard.budget_root_id, None if sent is None else sent[1],
            ), self.store.context(conn, home, tenant))  # fmt: skip
            return _result(invocation, exact(held.ref), done.operation_id, done.job_state,
                           f"{done.action} recorded", named(done.plan_ref))  # fmt: skip

        return self._act(tenant, act)

    def _candidate(
        self, conn: Connection, tenant: str, held: Generation, command_id: str, sent: Doc
    ) -> VersionRef:
        """The validation whose candidate was sent, all of it: the last one, or the one that this
        very command was recorded with before its answer was lost."""
        before = self.records.operation(conn, tenant, operation_id_of(tenant, command_id))
        recorded = None if before is None else before.plan["validation_ref"]
        if recorded is None:
            found = self.records.validation(conn, tenant, held)
        else:
            found = self.records.validation_of(conn, tenant, recorded["id"])
        if found is None:
            raise CommitRefusal("generation_not_validated", "conflict")
        if not same(found.candidate, dict(sent)):
            raise CommitRefusal("candidate_differs", "conflict")
        return found.ref

    def create(self, invocation: Invocation) -> OwnerResult:
        """``arch_c04_6``: ask for the next generation. It is validated and published apart."""
        tenant = _tenant(invocation.tenant_id)
        home, scope = self._home(tenant), self.records.build_scope
        asked = creation_input(invocation.input, home)

        def act(conn: Connection) -> OwnerResult:
            done = self.records.create(conn, Creation(
                asked, home, invocation.command_id, invocation.principal_id,
                invocation.context.guard.budget_root_id,
            ), self.store.context(conn, scope, tenant))  # fmt: skip
            return _result(invocation, None, done.job_id, done.job_state, "build recorded",
                           named(done.plan_ref))  # fmt: skip

        return self._act(tenant, act)

    def compare(self, invocation: Invocation) -> OwnerResult:
        """``arch_c05_4``: what two releases pin differently. It is recorded, and the history of
        the later one tells it."""
        tenant = _tenant(invocation.tenant_id)
        home = self._home(tenant)
        asked = comparison_input(invocation.input)
        name = comparison_id_of(tenant, invocation.command_id)

        def act(conn: Connection) -> OwnerResult:
            found = []
            for ref in (asked.before, asked.after):
                one = next(iter(self.records.releases(conn, tenant, ref.id, False)), None)
                if one is None or ref not in (_plain(one), release_ref(one.manifest)):
                    raise CommitRefusal("release_absent", "absent", ref.id)
                found.append(one.manifest)
            if not all(self.records.told(conn, tenant, home, found)):
                raise CommitRefusal("release_absent", "absent")
            _, body = self.records.compare(
                conn, tenant, home, name, found[0], found[1], asked.most, invocation.principal_id
            )
            shown, total = len(body["rows"]), int(body["total"])
            after = release_ref(found[1])
            return OwnerResult(
                target_ref=after, job_id=None, producer_state="succeeded",
                progress=Progress(shown, total, "differing members recorded", None),
                result_refs=(release_ref(found[0]), after,
                             Ref(D201.uri, "ReleaseComparison", name)),
                audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
            )  # fmt: skip

        return self._act(tenant, act)

    def _act(self, tenant: str, act: Callable[[Connection], OwnerResult]) -> OwnerResult:
        def told(conn: Connection) -> OwnerResult:
            try:
                return act(conn)
            except CommitRefusal as refusal:
                raise _refusal(refusal) from None

        try:
            return self.store.act(tenant, told)
        except ExecutionRefusal as refusal:
            raise refused(refusal) from None

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the seven reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        home = self._home(tenant)
        if any("\x00" in text for text in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id in (GENERATION, RELEASE):
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            if operation_id == GENERATION:
                return self._generation(tenant, home, grant, identifier)
            return self._inspect(tenant, home, grant, identifier)
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(operation_id, grant, identifier, only, cursor, limit)
        self.cursors.verify(asked)
        if operation_id in _LISTS:
            return self._list(tenant, home, asked)
        if operation_id == GENERATION_HISTORY:
            return self._generation_history(tenant, home, asked)
        return self._release_history(tenant, home, asked)

    def _snapshot[T](self, tenant: str, read: Callable[[Connection], T]) -> T:
        try:
            return self.store.snapshot(tenant, read)
        except CommitRefusal as refusal:  # records that disagree are never half told
            raise _refusal(refusal) from None

    def _told(
        self, tenant: str, home: str, manifests: Sequence[Doc]
    ) -> tuple[tuple[bool, ...], datetime]:
        """The last question of every read, in a snapshot of its own (module docstring)."""
        return self._snapshot(
            tenant,
            lambda conn: (self.records.told(conn, tenant, home, manifests), database_now(conn)),
        )

    def _release(self, tenant: str, home: str, name: str) -> tuple[Release, datetime] | None:
        """A release that may be told now."""
        rows = self._snapshot(tenant, lambda c: self.records.releases(c, tenant, name, False))
        (told, now) = self._told(tenant, home, [r.manifest for r in rows])
        return (rows[0], now) if rows and told[0] else None

    def _list(self, tenant: str, home: str, asked: ListQuery) -> dict[str, Any]:
        """``filter_ref``: one release or generation by its ID."""
        operation, only = asked.operation_id, asked.filter_ref

        def find(conn: Connection) -> list[Doc]:
            if operation == GENERATIONS:
                return [one.candidate for one in self.records.validated(conn, tenant)]
            heads = operation == HEADS
            return [r.manifest for r in self.records.releases(conn, tenant, None, heads)]

        found = self._snapshot(tenant, find)
        told, _ = self._told(tenant, home, found)
        key = "generation_id" if operation == GENERATIONS else "release_id"
        rows = {
            str(one[key]): dict(one) for one, may in zip(found, told, strict=True)
            if may and only in (None, one["generation_id"], one["release_id"])
        }  # fmt: skip
        frame = self.cursors.frame(asked, list(rows))
        own = {GENERATIONS: [CANDIDATES], HEADS: [ROWS]}.get(operation, [])
        page = serve_page(frame, [rows[i] for i in frame.window], [*ALWAYS, *own],
                          _LISTS[operation])  # fmt: skip
        whole = len(found) < RELEASES_MAX
        return page | {"completeness": "complete_in_frame" if whole else "partial"}

    def _generation(self, tenant: str, home: str, grant: GrantScope, name: str) -> dict[str, Any]:
        """A generation that is not there, has no candidate or has one that may not be told now:
        one answer for the three, for two would tell of the third."""

        def find(conn: Connection) -> Any:
            found = self._held(conn, tenant, name)
            if found is None or found[1] is None:
                return None
            release = str(found[1].candidate["release_id"])
            published = self.records.releases(conn, tenant, release, False)
            busy = any(one.open for one in self.records.operations(conn, tenant))
            return *found, bool(published), busy

        found = self._snapshot(tenant, find)
        candidates = [] if found is None else [found[1].candidate]
        told, now = self._told(tenant, home, candidates)
        if found is None or not told[0]:
            raise _refusal(CommitRefusal("candidate_absent", "absent", name))
        held, last, operations, published, busy = found
        state = generation_state(held, last, operations, published, busy, grant, now, self.catalog)
        return {"state": state, "document": candidates[0]}

    def _inspect(self, tenant: str, home: str, grant: GrantScope, name: str) -> dict[str, Any]:
        found = self._release(tenant, home, name)
        if found is None:
            raise _refusal(CommitRefusal("release_absent", "absent", name))
        release, now = found
        state = release_state(release, grant, now, self.catalog)
        return {"state": state, "document": dict(release.manifest)}

    def _generation_history(self, tenant: str, home: str, asked: ListQuery) -> dict[str, Any]:
        """Every validation and publication of the generation. A release is named while it may
        be told; whether one is not named for that reason is never said."""
        name = asked.resource_id

        def find(conn: Connection) -> Any:
            held = self.records.generation(conn, tenant, name)
            if held is None:
                return None
            every = self.records.operations(conn, tenant)
            mine = [one for one in every if one.generation_id == name]
            ids = sorted({one.release_id for one in mine if one.release_id is not None})
            rows = [r for i in ids for r in self.records.releases(conn, tenant, i, False)]
            return held, mine, rows, len(every)

        found = self._snapshot(tenant, find)
        if found is None:
            raise _refusal(CommitRefusal("generation_absent", "absent", name))
        held, mine, rows, count = found
        told, _ = self._told(tenant, home, [r.manifest for r in rows])
        refs = {r.release_id: release_ref(r.manifest)
                for r, may in zip(rows, told, strict=True) if may}  # fmt: skip
        subject = exact(held.ref)
        entries = [e for one in mine for e in operation_entries(
            one, subject, refs.get, asked.grant, self.pseudonyms)]  # fmt: skip
        return self._history(asked, entries, count, "GenerationHistory")

    def _release_history(self, tenant: str, home: str, asked: ListQuery) -> dict[str, Any]:
        """The validation and the publications of the release, when it was seen, and what it was
        compared with, as far as that may be told."""
        name = asked.resource_id

        def find(conn: Connection) -> Any:
            (release,) = self.records.releases(conn, tenant, name, False) or (None,)
            if release is None:
                return None
            every = self.records.operations(conn, tenant)
            compared = self.records.comparisons(conn, tenant, name)
            before = {
                i: self.records.releases(conn, tenant, i, False)
                for i in {str(body["before_ref"]["id"]) for _, body, _ in compared}
            }
            earlier = [r for found in before.values() for r in found]
            return release, every, compared, earlier

        found = self._snapshot(tenant, find)
        manifests = [] if found is None else [r.manifest for r in (found[0], *found[3])]
        told, _ = self._told(tenant, home, manifests)
        if found is None or not told[0]:
            raise _refusal(CommitRefusal("release_absent", "absent", name))
        release, every, compared, earlier = found
        shown = {r.release_id for r, may in zip(earlier, told[1:], strict=True) if may}
        subject = release_ref(release.manifest)
        published = [one for one in every if one.release_id == name]
        made = {one.plan["validation_ref"]["id"] for one in published}
        own = [one for one in every if one in published or one.operation_id in made]
        entries = [e for one in own for e in operation_entries(
            one, subject, lambda _: subject, asked.grant, self.pseudonyms)]  # fmt: skip
        entries += seen_entry(release)
        entries += [
            (at, comparison_entry(key, body, at, asked.grant, self.pseudonyms))
            for key, body, at in compared
            if body["before_ref"]["id"] in shown
        ]
        return self._history(asked, entries, len(every), "ReleaseHistory")

    def _history(
        self, asked: ListQuery, entries: list[tuple[datetime, dict[str, Any]]], read: int,
        kind: str,
    ) -> dict[str, Any]:  # fmt: skip
        """``filter_ref`` keeps the entries that name this ID."""
        only, kept = asked.filter_ref, {}
        for entry in in_order(entries):
            refs = [entry["before_ref"], entry["after_ref"], *entry["evidence_refs"]]
            if only is None or only in {ref["id"] for ref in refs if ref is not None}:
                kept[str(entry["sequence"])] = entry
        frame = self.cursors.frame(asked, list(kept), append_only=True)
        rows = [kept[key] for key in frame.window]
        page = serve_page(frame, rows, [*ALWAYS, LATEST], kind)
        whole = read < OPERATIONS_MAX
        return page | {"completeness": "complete_in_frame" if whole else "partial"}


class ReleaseOperationReconciler:
    """Settles a release operation whose attempt did not say what it did (``jobs.Reconciler``)."""

    def __init__(self, handler: ReleaseOperationHandler) -> None:
        self._handler = handler

    def lookup(self, job: JobView) -> Lookup:
        finding = self._handler.recorded(job)
        return Lookup(finding, None if finding == "unknown" else Usage.of(attempts=1))


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(parameters: tuple[PathParameter, ...]) -> str:
    return {p.name: p.value for p in parameters}.get("id", "")


def _plain(release: Release) -> Ref:
    return Ref(D201.uri, MANIFEST, release.release_id)


def _refusal(refusal: CommitRefusal) -> CommandRefusal:
    """The closed Problem of a refusal. What a deeper owner said of a record stays out of it."""
    code, status = _STATUS.get(refusal.disposition, _STATUS["unavailable"])
    return CommandRefusal(code, status, refusal.code, detail=_DETAILS.get(refusal.code))


def _result(
    invocation: Invocation, target: Ref | None, job_id: str, state: str, unit: str, plan: Ref
) -> OwnerResult:
    return OwnerResult(
        target_ref=target, job_id=job_id, producer_state=state,
        progress=Progress(0, 1, unit, None), result_refs=(plan,),
        audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
    )  # fmt: skip


def read_releases(
    service: CommandService, owner: ReleasesOwner | None, context: SecurityContext,
    operation_id: str, identifier: str, query: Mapping[str, str],
) -> dict[str, Any]:  # fmt: skip
    """Serve one read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, RELEASES_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "generation_releases_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, RELEASES_PURPOSE, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = [
    "COMMANDS",
    "READS",
    "RELEASES_PURPOSE",
    "ReleaseOperationReconciler",
    "ReleasesOwner",
    "read_releases",
]
