"""The mounted owner of generations, releases and serving heads (ARCH-C04, ARCH-C05; ADR-328).

``ReleasesOwner`` serves seven reads and installs four commands on the shared protocol. Validating
and publishing each record one operation and its job (``engine.generation_releases``); building
records the one rebuild operation of the indexes; comparing answers at once. No command says that
something was published: its receipt names the job.

``homes`` gives each tenant the one control scope in which it publishes. A scope has one head, so
two tenants never share one.

Every manifest that is told was judged in a snapshot of its own after everything else was read
(``reading``). One that may not be told now is absent, for a command as for a read: it is in no
list, its ID answers as one that never was, a head is as none, and a generation whose candidate may
not be told answers as one without a candidate. When nobody can say, the answer is 503 for every
ID, also for one that never was. A kept receipt is judged again by ``result_visibility``.

A list asks about one mark of each manifest (``reading``) and reads one page of manifests. Whether
it is whole is a matter of how many there are, and never of what was withheld.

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
    MARKS_MAX,
    OPERATIONS_MAX,
    Mark,
    Operation,
    Release,
    ReleaseOperationHandler,
    Request,
    Validation,
    behind,
    comparison_id_of,
    database_now,
    manifest_ref,
    mark_of,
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
from ..jobs import Connection, Frame, JobStore, ListQuery, Lookup, PageCursors, refused, serve_page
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
    release_state,
    seen_entry,
)
from .records import COMPARISONS_MAX, Creation, ReleaseRecords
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
COMPARED: Final = f"at_most_the_latest_{COMPARISONS_MAX}_comparisons"
NEWEST: Final = f"at_most_the_newest_{MARKS_MAX}"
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
                command = invocation.command_id
                candidate = self._candidate(conn, tenant, home, held, command, sent[0])
            done = self.records.admit(conn, Request(
                "validate" if sent is None else "publish", held.ref, candidate,
                invocation.command_id, invocation.principal_id,
                invocation.context.guard.budget_root_id, None if sent is None else sent[1],
            ), self.store.context(conn, home, tenant))  # fmt: skip
            return _result(invocation, exact(held.ref), done.operation_id, done.job_state,
                           f"{done.action} recorded", named(done.plan_ref))  # fmt: skip

        return self._act(tenant, act)

    def _candidate(
        self, conn: Connection, tenant: str, home: str, held: Generation, command_id: str,
        sent: Doc,
    ) -> VersionRef:  # fmt: skip
        """The validation whose candidate was sent, all of it: the last one, if it may be told now,
        or the one that this very command was recorded with before its answer was lost."""
        before = self.records.operation(conn, tenant, operation_id_of(tenant, command_id))
        recorded = None if before is None else before.plan["validation_ref"]
        if recorded is None:
            last = self.records.validation(conn, tenant, held)
            marks = [] if last is None else [_candidate_mark(last)]
            found = last if self.records.told(conn, tenant, home, marks) == (True,) else None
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
            refs = (asked.before, asked.after)
            found = [
                one for ref in refs
                if (one := self.records.release(conn, tenant, ref.id)) is not None
                and ref in (_plain(one), exact(one.ref))
            ]  # fmt: skip
            told = self.records.told(conn, tenant, home, [_mark(one) for one in found])
            if len(found) != len(refs) or not all(told):
                raise CommitRefusal("release_absent", "absent")
            before, after = exact(found[0].ref), exact(found[1].ref)
            _, body = self.records.compare(
                conn,
                tenant,
                home,
                name,
                found[0].manifest,
                found[1].manifest,
                asked.most,
                invocation.principal_id,
            )
            shown, total = len(body["rows"]), int(body["total"])
            return OwnerResult(
                target_ref=after, job_id=None, producer_state="succeeded",
                progress=Progress(shown, total, "differing members recorded", None),
                result_refs=(before, after, Ref(D201.uri, "ReleaseComparison", name)),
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
        self, tenant: str, home: str, marks: Sequence[Mark]
    ) -> tuple[tuple[bool, ...], datetime]:
        """The last question of every read, in a snapshot of its own (module docstring)."""
        return self._snapshot(
            tenant,
            lambda conn: (self.records.told(conn, tenant, home, marks), database_now(conn)),
        )

    def _release(self, tenant: str, home: str, name: str) -> tuple[Release, datetime] | None:
        """A release that may be told now."""
        found = self._snapshot(tenant, lambda conn: self.records.release(conn, tenant, name))
        told, now = self._told(tenant, home, [] if found is None else [_mark(found)])
        return (found, now) if found is not None and told == (True,) else None

    def _list(self, tenant: str, home: str, asked: ListQuery) -> dict[str, Any]:
        """``filter_ref``: one release or generation by its ID."""
        operation, only = asked.operation_id, asked.filter_ref
        of_generations = operation == GENERATIONS

        def manifest(conn: Connection, mark: Mark) -> dict[str, Any] | None:
            if not of_generations:
                release = self.records.release(conn, tenant, mark.release_id)
                return None if release is None else dict(release.manifest)
            held = self.records.generation(conn, tenant, mark.generation_id)
            last = None if held is None else self.records.validation(conn, tenant, held)
            return None if last is None else last.candidate

        def find(conn: Connection) -> tuple[Frame, list[Mark], list[dict[str, Any] | None], int]:
            if of_generations:
                marks = self.records.candidates(conn, tenant)
            else:
                marks = self.records.marks(conn, tenant, None, operation == HEADS)
            first = marks[:MARKS_MAX]
            told = self.records.told(conn, tenant, home, first)
            kept = {
                mark.generation_id if of_generations else mark.release_id: mark
                for mark, may in zip(first, told, strict=True)
                if may and only in (None, mark.generation_id, mark.release_id)
            }
            frame = self.cursors.frame(asked, list(kept))
            shown = [kept[i] for i in frame.window]
            return frame, shown, [manifest(conn, mark) for mark in shown], len(marks)

        frame, shown, rows, count = self._snapshot(tenant, find)
        told, _ = self._told(tenant, home, shown)
        own = {GENERATIONS: [CANDIDATES], HEADS: [ROWS]}.get(operation, [])
        items = [row if may else None for row, may in zip(rows, told, strict=True)]
        page = serve_page(frame, items, [*ALWAYS, NEWEST, *own], _LISTS[operation])
        return page | {"completeness": _completeness(count <= MARKS_MAX)}

    def _generation(self, tenant: str, home: str, grant: GrantScope, name: str) -> dict[str, Any]:
        """A generation that is not there, has no candidate or has one that may not be told now:
        one answer for the three, for two would tell of the third."""

        def find(conn: Connection) -> Any:
            served = self.records.head(conn, tenant, home)
            found = self._held(conn, tenant, name)
            if found is None or found[1] is None:
                return served, None
            release = str(found[1].candidate["release_id"])
            published = self.records.marks(conn, tenant, release, False)
            busy = any(one.open for one in self.records.operations(conn, tenant))
            return served, (*found, bool(published), busy)

        served, found = self._snapshot(tenant, find)
        marks = [] if found is None else [_candidate_mark(found[1])]
        told, now = self._told(tenant, home, [*marks, *([] if served is None else [served])])
        if found is None or not told[0]:
            raise _refusal(CommitRefusal("candidate_absent", "absent", name))
        held, last, operations, published, busy = found
        head_told = served is not None and told[1]
        superseded = head_told and behind(held.vector, served.cuts)
        state = generation_state(held, last, operations, published, busy, superseded, head_told,
                                 grant, now, self.catalog)  # fmt: skip
        return {"state": state, "document": last.candidate}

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
            served = self.records.head(conn, tenant, home)
            held = self.records.generation(conn, tenant, name)
            if held is None:
                return served, None
            every = self.records.operations(conn, tenant)
            mine = [one for one in every if one.generation_id == name]
            ids = {one.release_id for one in mine if one.release_id is not None}
            marks = [m for i in sorted(ids) for m in self.records.marks(conn, tenant, i, False)]
            return served, (held, mine, marks, _whole(every))

        served, found = self._snapshot(tenant, find)
        named = [] if found is None else found[2]
        told, _ = self._told(tenant, home, [*named, *([] if served is None else [served])])
        if found is None:
            raise _refusal(CommitRefusal("generation_absent", "absent", name))
        held, mine, _, whole = found
        refs = {m.release_id: exact(m.ref) for m, may in zip(named, told, strict=False) if may}
        subject, head_told = exact(held.ref), served is not None and told[-1]
        entries = [e for one in mine for e in operation_entries(
            one, subject, refs.get, head_told, asked.grant, self.pseudonyms)]  # fmt: skip
        return self._history(asked, entries, whole, "GenerationHistory", [])

    def _release_history(self, tenant: str, home: str, asked: ListQuery) -> dict[str, Any]:
        """The validation and the publications of the release, when it was seen, and what it was
        compared with, as far as that may be told."""
        name = asked.resource_id

        def find(conn: Connection) -> Any:
            release = self.records.release(conn, tenant, name)
            if release is None:
                return None
            every = self.records.operations(conn, tenant)
            others = self.records.marks(conn, tenant, None, False)
            told = self.records.told(conn, tenant, home, others[:MARKS_MAX])
            may = {m.release_id: m for m, yes in zip(others, told, strict=False) if yes}
            compared = self.records.comparisons(conn, tenant, name, sorted(may))
            first = compared[:COMPARISONS_MAX]
            earlier = [may[i] for i in sorted({body["before_ref"]["id"] for _, body, _ in first})]
            whole = (_whole(every) and len(others) <= MARKS_MAX
                     and len(compared) <= COMPARISONS_MAX)  # fmt: skip
            return release, every, first, earlier, whole

        found = self._snapshot(tenant, find)
        marks = [] if found is None else [_mark(found[0]), *found[3]]
        told, _ = self._told(tenant, home, marks)
        if found is None or not told[0]:
            raise _refusal(CommitRefusal("release_absent", "absent", name))
        release, every, compared, earlier, whole = found
        shown = {m.release_id for m, may in zip(earlier, told[1:], strict=True) if may}
        subject = exact(release.ref)
        published = [one for one in every if one.release_id == name]
        made = {one.plan["validation_ref"]["id"] for one in published}
        own = [one for one in every if one in published or one.operation_id in made]
        # All of these completed, so none has a failure to tell.
        entries = [e for one in own for e in operation_entries(
            one, subject, lambda _: subject, False, asked.grant, self.pseudonyms)]  # fmt: skip
        entries += seen_entry(release)
        entries += [
            (at, comparison_entry(key, body, at, asked.grant, self.pseudonyms))
            for key, body, at in compared
            if body["before_ref"]["id"] in shown
        ]
        return self._history(asked, entries, whole, "ReleaseHistory", [COMPARED])

    def _history(
        self, asked: ListQuery, entries: list[tuple[datetime, dict[str, Any]]], whole: bool,
        kind: str, bounds: list[str],
    ) -> dict[str, Any]:  # fmt: skip
        """``filter_ref`` keeps the entries that name this ID."""
        only, kept = asked.filter_ref, {}
        for entry in in_order(entries):
            refs = [entry["before_ref"], entry["after_ref"], *entry["evidence_refs"]]
            if only is None or only in {ref["id"] for ref in refs if ref is not None}:
                kept[str(entry["sequence"])] = entry
        frame = self.cursors.frame(asked, list(kept), append_only=True)
        rows = [kept[key] for key in frame.window]
        page = serve_page(frame, rows, [*ALWAYS, LATEST, *bounds], kind)
        return page | {"completeness": _completeness(whole)}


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


def _whole(operations: Sequence[Operation]) -> bool:
    """Whether the newest ones that were read are all there are."""
    return not operations or operations[-1].position == 1


def _completeness(whole: bool) -> str:
    return "complete_in_frame" if whole else "partial"


def _mark(release: Release) -> Mark:
    return mark_of(release.ref, release.manifest)


def _candidate_mark(last: Validation) -> Mark:
    return mark_of(manifest_ref(last.candidate), last.candidate)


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
