"""The resolution candidate owner: RES-C02's three reads and its one command over
``engine.resolution_candidates``.

A run is told whole while every accepted assertion that its population rests on may be used, and
otherwise it is the same 404 as one that never was, in the list, the inspection and the history
(ADR-347). It is judged by the stored rows when it is found and by the current witness before the
answer is built; the grant is judged again after it.

``res_c02_5`` takes the D202 ``ResolutionTask`` and records one run and its kernel job. Its receipt
says that the run was recorded, never that anything was found. The same task asked again under
another command continues what an earlier run left. The budget root of the command's Guard has to be
the one that the task names. A commit that did not answer leaves the command's outcome unknown, and
the same command asked again finds what was recorded.

The list judges the latest ``JUDGE_MAX`` runs of the tenant and says so whatever it holds. It shows
whole runs, and makes the documents of one page only: a run that no page can hold is withheld with
the reason, as every page does, and one whose records disagree, or whose index row is missing, is
withheld as one of which nobody knows whether it may be told.

A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.resolution_candidates`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, Final, Protocol

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Builder
from engine.execution import CurrentContext, ExecutionRefusal, JobView, RecordAuthority, Usage
from engine.resolution_candidates import (
    INCOMPLETE,
    RUN_KIND,
    CandidateRunHandler,
    Feature,
    Frame,
    Judge,
    PolicyStanding,
    Request,
    Run,
    Statement,
    admit,
    database_now,
    features,
    read_frame,
    read_run,
    runs_as_read,
    told_of,
    uses_of,
)
from engine.schemas import D202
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
)
from ..jobs import Connection, JobStore, ListQuery, Lookup, PageCursors, refused, serve_page
from ..jobs import Frame as Page
from ..registration import GrantScope
from ..released_reads import ReleasedReads
from ..resources import E201, query_parameters
from .projection import ALWAYS, HISTORY, INSPECT, LIST, RUN, exact, history, state

RESOLUTION_CANDIDATES_PURPOSE: Final = "resolution candidates"
READS: Final = (LIST, INSPECT, HISTORY)
COMMANDS: Final = (RUN,)
JUDGE_MAX: Final = 20
LATEST: Final = f"at_most_the_latest_{JUDGE_MAX}_runs"
UNREAD: Final = "whether_a_run_may_be_told_is_unknown"
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("dependency_unavailable", 503),
}
_DETAILS: Final = {
    "candidate_record_taken": "Another command recorded the same at this moment: ask again.",
    "index_generation_absent": "There is no index at the population's commits: rebuild it first.",
    "resolution_policy_not_active": "Nobody says that this resolution policy is activated.",
    "effect_key_taken": "Another task of this tenant has used this effect key.",
    "task_already_searched": "A recorded run has the row of every partition of this task: another"
    " search needs another task.",
    "task_run_open": "A run of this task, or of another one with its effect key, is not finished.",
    "valid_scope_unsupported": "Only a search over the whole valid time can be run.",
}
Verdicts = Mapping[str, bool | None]  # by run; ``None``: nobody can say


class CandidateRecords(Protocol):
    """What the owner asks of the stored records, on the tenant's connection."""

    def runs(self, conn: Connection, tenant_id: str, most: int) -> Sequence[Run | None]:
        """The latest runs. ``None``: one whose records disagree."""
        ...

    def run(self, conn: Connection, tenant_id: str, run_id: str) -> Run | None: ...

    def frame(self, conn: Connection, tenant_id: str, run: Run) -> Frame: ...

    def told(self, conn: Connection, tenant_id: str, found: Sequence[tuple[Run, Frame]],
             *, witnessed: bool) -> Verdicts: ...  # fmt: skip

    def statements(
        self, conn: Connection, tenant_id: str, found: Sequence[tuple[Run, Frame]]
    ) -> Sequence[Statement]: ...

    def now(self, conn: Connection) -> datetime: ...

    def admit(self, conn: Connection, request: Request, context: CurrentContext) -> Run: ...


@dataclass(frozen=True, slots=True)
class StoredCandidates:
    """``CandidateRecords`` on PostgreSQL. ``policies``: the owner of resolution policies (RES02B);
    without one every task is refused."""

    builder: Builder
    authority: RecordAuthority
    judge: Judge
    policies: PolicyStanding | None = None

    def runs(self, conn: Connection, tenant_id: str, most: int) -> Sequence[Run | None]:
        return runs_as_read(conn, tenant_id, most)

    def run(self, conn: Connection, tenant_id: str, run_id: str) -> Run | None:
        return read_run(conn, tenant_id, run_id)

    def frame(self, conn: Connection, tenant_id: str, run: Run) -> Frame:
        found = read_frame(conn, tenant_id, run.frame_id)
        if found is None:
            raise CommitRefusal("candidate_records_differ", "unavailable", run.run_id)
        return found

    def told(
        self, conn: Connection, tenant_id: str, found: Sequence[tuple[Run, Frame]], *,
        witnessed: bool,
    ) -> Verdicts:  # fmt: skip
        """Runs over one population are judged by it once. Where its records disagree nobody can
        say."""
        by_population: dict[str, bool | None] = {}
        verdicts: dict[str, bool | None] = {}
        for run, frame in found:
            name = frame.population.ref.id
            if name not in by_population:
                by_population[name] = self._stands(conn, tenant_id, frame, witnessed)
            verdicts[run.run_id] = by_population[name]
            if witnessed and verdicts[run.run_id] is True:
                own = (self.builder.scope_id, (RUN_KIND, run.run_id, "1"))
                verdicts[run.run_id] = self.judge.all_stand(
                    conn, tenant_id, (), database_now, [own]
                )
        return verdicts

    def _stands(
        self, conn: Connection, tenant_id: str, frame: Frame, witnessed: bool
    ) -> bool | None:
        try:
            under = uses_of(conn, tenant_id, frame.population.inputs)
        except CommitRefusal:
            return None
        if witnessed:
            return self.judge.all_stand(conn, tenant_id, under, database_now)
        return self.judge.stored(conn, tenant_id, under, database_now(conn))

    def statements(
        self, conn: Connection, tenant_id: str, found: Sequence[tuple[Run, Frame]]
    ) -> Sequence[Statement]:
        """What is read of a population is read once for all its runs."""
        read, told = dict[str, tuple[Feature, ...]](), []
        for run, frame in found:
            name = frame.population.ref.id
            if run.outcome is None and name not in read:
                read[name] = features(conn, tenant_id, frame.population.inputs)
            told.append(told_of(conn, tenant_id, run, frame, read.get(name)))
        return told

    def now(self, conn: Connection) -> datetime:
        return database_now(conn)

    def admit(self, conn: Connection, request: Request, context: CurrentContext) -> Run:
        return admit(
            conn, request, context=context, authority=self.authority, builder=self.builder,
            judge=self.judge, policies=self.policies,
        )  # fmt: skip


@dataclass(frozen=True, slots=True)
class Told:
    """One run that may be told, with its frame."""

    run: Run
    frame: Frame

    @property
    def outcome(self) -> str:
        """The word of the run's outcome. One that has none is an incomplete search."""
        return INCOMPLETE if self.run.outcome is None else str(self.run.outcome["run"]["outcome"])


class ResolutionCandidatesOwner:
    """The owner of the three reads and the command (module docstring). ``scope_id``: the control
    scope in which the runs and their jobs are kept."""

    def __init__(
        self, jobs: JobStore, reads: ReleasedReads, records: CandidateRecords, scope_id: str,
        catalog: Catalog, *, pseudonyms: DigestKey | None = None,
    ) -> None:  # fmt: skip
        self.jobs, self.reads, self.records, self.scope_id = jobs, reads, records, scope_id
        self.catalog = catalog
        self.pseudonyms = pseudonyms or DigestKey.generate()
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        return registry.with_handler(RUN, self.search, purpose=RESOLUTION_CANDIDATES_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The command makes something new: it has no target yet."""
        return None

    # --- the command ----------------------------------------------------------------------------

    def search(self, invocation: Invocation) -> OwnerResult:
        """``res_c02_5``: record one run of the task, and the job that searches."""
        tenant = _tenant(invocation.tenant_id)
        wanted = Request(
            invocation.input, invocation.command_id, invocation.principal_id,
            invocation.context.guard.budget_root_id,
        )  # fmt: skip

        def act(conn: Connection) -> OwnerResult:
            context = self.jobs.context(conn, self.scope_id, tenant)
            try:
                done = self.records.admit(conn, wanted, context)
            except CommitRefusal as refusal:
                raise _refusal(refusal) from None
            return _result(invocation, done)

        try:
            return self.jobs.act(tenant, act)
        except ExecutionRefusal as refusal:
            raise refused(refusal) from None

    # --- the reads ------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if any("\x00" in text for text in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id == INSPECT:
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            one, told, now = self._one(tenant, identifier, whole=True)
            assert told is not None
            shown = state(one.run, one.frame, told, grant, now, self.catalog)
            return {"state": shown, "document": told.document}
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(operation_id, grant, identifier, only, cursor, limit)
        self.cursors.verify(asked)
        if operation_id == LIST:
            return self._list(tenant, asked)
        return self._history(tenant, asked)

    def _one(
        self, tenant: str, identifier: str, *, whole: bool
    ) -> tuple[Told, Statement | None, datetime]:  # fmt: skip
        """The run, judged twice, its statement if it is wanted ``whole``, and the moment after the
        second judgement."""

        def find(conn: Connection) -> tuple[Told, Statement | None]:
            run = self.records.run(conn, tenant, identifier)
            if run is None:
                raise CommandRefusal("absent", 404, "candidate_run_absent")
            frame = self.records.frame(conn, tenant, run)
            _require_told(self.records.told(conn, tenant, [(run, frame)], witnessed=False), run)
            one = Told(run, frame)
            if not whole:
                return one, None
            return one, self.records.statements(conn, tenant, [(run, frame)])[0]

        def release(
            conn: Connection, found: tuple[Told, Statement | None]
        ) -> tuple[Told, Statement | None, datetime]:
            one, told = found
            pair = [(one.run, one.frame)]
            _require_told(self.records.told(conn, tenant, pair, witnessed=True), one.run)
            return one, told, self.records.now(conn)

        return self._read(tenant, find, release)

    def _read[Found, Answer](
        self, tenant: str, find: Callable[[Connection], Found],
        release: Callable[[Connection, Found], Answer],
    ) -> Answer:  # fmt: skip
        try:
            return self.reads.read(tenant, find, release)
        except CommitRefusal:  # records that disagree are never half told, nor what differs
            raise CommandRefusal("dependency_unavailable", 503, "candidate_records") from None

    def _list(self, tenant: str, asked: ListQuery) -> dict[str, Any]:
        """``filter_ref`` takes the ID of a run or of a task, or the word of an outcome."""
        only, records = asked.filter_ref, self.records

        def find(conn: Connection) -> tuple[Page, list[tuple[Told, Statement | None]], bool]:
            runs = records.runs(conn, tenant, JUDGE_MAX)
            latest = [(run, _or_none(partial(records.frame, conn, tenant, run)))
                      for run in runs if run is not None]  # fmt: skip
            whole = [(run, frame) for run, frame in latest if frame is not None]
            said = records.told(conn, tenant, whole, witnessed=False)
            told = [Told(*pair) for pair in whole if said[pair[0].run_id] is True]
            kept = {
                one.run.run_id: one
                for one in told
                if only in (None, one.run.run_id, one.frame.task.task_id, one.outcome)
            }
            page = self.cursors.frame(asked, list(kept))
            window = [kept[name] for name in page.window]
            unknown = len(whole) < len(runs) or None in said.values()
            return page, self._stated(conn, tenant, window), unknown

        def release(
            conn: Connection, found: tuple[Page, list[tuple[Told, Statement | None]], bool]
        ) -> tuple[Page, list[tuple[Told, Statement | None]], bool, Verdicts]:
            pairs = [(one.run, one.frame) for one, _ in found[1]]
            return *found, records.told(conn, tenant, pairs, witnessed=True)

        page, window, unknown, last = self._read(tenant, find, release)
        rows = [told.document if told is not None and last[one.run.run_id] is True else None
                for one, told in window]  # fmt: skip
        unknown = unknown or None in last.values() or any(told is None for _, told in window)
        codes = [*ALWAYS, LATEST, *([UNREAD] if unknown else ())]
        served = serve_page(page, rows, sorted(codes), "CandidateRunPage")
        return served | {"completeness": _completeness(served)}

    def _stated(
        self, conn: Connection, tenant: str, window: Sequence[Told]
    ) -> list[tuple[Told, Statement | None]]:
        """The statements of one page. Where one cannot be read, each is asked for alone."""
        pairs = [(one.run, one.frame) for one in window]
        told = _or_none(partial(self.records.statements, conn, tenant, pairs))
        if told is not None:
            return list(zip(window, told, strict=True))
        alone = (_or_none(partial(self.records.statements, conn, tenant, [pair])) for pair in pairs)
        return [(one, None if found is None else found[0])
                for one, found in zip(window, alone, strict=True)]  # fmt: skip

    def _history(self, tenant: str, asked: ListQuery) -> dict[str, Any]:
        """``filter_ref`` keeps the entries that name this ID."""
        one, _, _ = self._one(tenant, asked.resource_id, whole=False)
        entries = {}
        for entry in history(one.run, one.frame, asked.grant, self.pseudonyms):
            refs = [entry["after_ref"], *entry["evidence_refs"]]
            if asked.filter_ref in (None, *(r["id"] for r in refs if r is not None)):
                entries[str(entry["sequence"])] = entry
        page = self.cursors.frame(asked, list(entries), append_only=True)
        rows = [entries[key] for key in page.window]
        served = serve_page(page, rows, sorted(ALWAYS), "CandidateRunHistory")
        return served | {"completeness": _completeness(served)}


class CandidateRunReconciler:
    """Settles a run whose attempt did not say what it did (``jobs.Reconciler``)."""

    def __init__(self, handler: CandidateRunHandler) -> None:
        self._handler = handler

    def lookup(self, job: JobView) -> Lookup:
        finding = self._handler.recorded(job)
        return Lookup(finding, None if finding == "unknown" else Usage.of(attempts=1))


def _or_none[Found](read: Callable[[], Found]) -> Found | None:
    """What ``read`` finds, or ``None`` where the records disagree."""
    try:
        return read()
    except CommitRefusal:
        return None


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _require_told(verdicts: Verdicts, run: Run) -> None:
    verdict = verdicts.get(run.run_id)
    if verdict is None:
        raise CommandRefusal("current_authority_unknown", 503, UNREAD)
    if verdict is not True:
        raise CommandRefusal("absent", 404, "candidate_run_absent")


def _completeness(page: Mapping[str, Any]) -> str:
    """A page that says only what every page does is complete in its frame."""
    said = set(page["omission_codes"])
    if UNREAD in said:
        return "unknown"
    return "complete_in_frame" if said <= {*ALWAYS, LATEST} else str(page["completeness"])


def _refusal(refusal: CommitRefusal) -> CommandRefusal:
    """The closed Problem of a refusal. One that names a place in the task names it; what a deeper
    owner said of a record stays out of it."""
    code, status = _STATUS.get(refusal.disposition, _STATUS["unavailable"])
    if refusal.code == "task_shape":
        code, status = "invalid_request", 400
    errors = []
    if refusal.detail.startswith("/"):
        errors = [FieldError(f"/input{refusal.detail.rstrip('/')}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors,
                          detail=_DETAILS.get(refusal.code))  # fmt: skip


def _result(invocation: Invocation, done: Run) -> OwnerResult:
    return OwnerResult(
        target_ref=Ref(D202.uri, "CandidateRun", done.run_id), job_id=done.run_id,
        producer_state=done.job_state,
        progress=Progress(0, 1, f"run {done.position} of the task recorded", None),
        result_refs=(exact(done.plan_ref),),
        audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
    )  # fmt: skip


def read_resolution_candidates(
    service: CommandService,
    owner: ResolutionCandidatesOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one candidate run read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    purpose = RESOLUTION_CANDIDATES_PURPOSE
    grant = service.scope_for(context, purpose, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "resolution_candidates_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, purpose, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = [
    "COMMANDS",
    "READS",
    "RESOLUTION_CANDIDATES_PURPOSE",
    "CandidateRecords",
    "CandidateRunReconciler",
    "ResolutionCandidatesOwner",
    "StoredCandidates",
    "read_resolution_candidates",
]
