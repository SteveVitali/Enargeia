"""The owner of the repair routes: RES-C09's runs and RES-C14's obligations over
``engine.repair_runs`` (ADR-353 to ADR-355).

Every command is one step of the repair writer, taken as a job of its own in one transaction, so
its receipt says ``succeeded`` only of a step that stands. The writer's rules are the only rules:
this owner reads what was asked, finds what it names, and states the step.

* ``res_c09_4`` records a repair of a sealed plan. The plan's containment record is one that a
  repair of the scope is planned with already, or comes from the connected planner.
* ``res_c09_5`` is refused: no transition of a repair, and none of its job, is a pause.
* ``res_c09_6`` takes an interrupted repair, or one that was only asked for, behind the barrier
  that the command names or that it has.
* ``res_c09_7`` cancels where nothing is owed any more or the named repair has taken it all over.
* ``res_c09_8`` goes on with the plan version that the command names, which the planner has.
* ``res_c14_5`` states what became of one obligation. It never ends a repair.

A command that is sent again is told what it did, as its own job recorded it. Its target and the
progress are always as they are now (ADR-358).

A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.repairs`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final, Protocol

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.execution import CurrentContext
from engine.repair_runs import (
    BARRIER_KIND,
    INTERRUPTED,
    PLAN_KIND,
    SETTLED,
    ActionUpdate,
    Actor,
    CommandDone,
    CommandStanding,
    NewPlan,
    RepairCommand,
    RepairRuns,
    Replan,
    Request,
    RootStanding,
    RunDetail,
    RunView,
    Step,
    act_as_job,
    action_names,
    answered,
    change_accepted,
    planned_containment,
    read_named_actions,
    read_repair,
    read_run,
    repair_history,
    repair_names,
    require_within_limits,
    root_standing,
)
from engine.schemas import D202
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    ControlInput,
    FieldError,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..jobs import (
    ITEM_WITHHELD,
    Connection,
    ListQuery,
    PageCursors,
    WorkDisposition,
    decode_disposition,
    serve_page,
)
from ..registration import GrantScope
from ..resources import E201, digest_of, query_parameters, servable, wire_time
from .projection import (
    CANCEL,
    CUT,
    DISPOSE,
    ITEMS_NAMED,
    NO_PAUSE,
    OBLIGATION,
    OBLIGATION_HISTORY,
    OBLIGATION_UNREAD,
    OBLIGATIONS,
    OWED_BY_RUN,
    PAUSE,
    PRESENT_ONLY,
    REPLAN,
    REQUEST,
    RESUME,
    RUN,
    RUN_UNREAD,
    RUNS,
    TRANSITIONS,
    exact,
    fits,
    inspection,
    items_named,
    obligation_etag,
    obligation_history,
    obligation_id,
    obligation_of,
    obligation_ref,
    obligation_state,
    person,
    run_etag,
    run_of,
    run_ref,
    run_state,
    too_large,
)
from .refusals import problem, refused
from .store import RepairStore

REPAIRS_PURPOSE: Final = "repairs"
READS: Final = (RUNS, RUN, TRANSITIONS, OBLIGATIONS, OBLIGATION, OBLIGATION_HISTORY, OWED_BY_RUN)
COMMANDS: Final = (REQUEST, PAUSE, RESUME, CANCEL, REPLAN, DISPOSE)
WORKS_ON_IT: Final = "repair orchestration"  # who has the next step of a repair
_PAGE: Final = 100  # transitions of one read
_OBLIGATION: Final = "repair-obligation"  # how the job of a disposition names its result


class PlannedRepairs(Protocol):
    """The planner of repairs (RES04C). It gives back only what it made and sealed itself."""

    def containment(self, conn: Connection, tenant_id: str, ref: VersionRef) -> Any | None:
        """The exact containment record, a plain object. Anything else says nothing."""
        ...

    def plan(self, conn: Connection, tenant_id: str, ref: VersionRef) -> NewPlan | None:
        """The exact plan with its containment record. Anything else says nothing."""
        ...


class RepairsOwner:
    """The seven reads and six commands (module docstring). ``standing``: under what the jobs of
    the commands act."""

    def __init__(
        self, store: RepairStore, standing: CommandStanding, catalog: Catalog, *,
        runs: RepairRuns | None = None, planner: PlannedRepairs | None = None,
    ) -> None:  # fmt: skip
        self.store, self.standing, self.catalog = store, standing, catalog
        self.runs, self.planner = runs or RepairRuns(), planner
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        handlers = {REQUEST: self.request, PAUSE: self.pause, RESUME: self.resume,
                    CANCEL: self.cancel, REPLAN: self.replan, DISPOSE: self.dispose}  # fmt: skip
        for operation, handler in handlers.items():
            registry = registry.with_handler(operation, handler, purpose=REPAIRS_PURPOSE)
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The present head of the run or obligation of the path, as its inspection gives it. A
        pause is refused here already, so that nobody is admitted to one, alone or in bulk."""
        if operation_id not in COMMANDS or operation_id == REQUEST:
            return None
        tenant, identifier = _tenant(scope.tenant_id), _identifier(path_parameters)
        _require_text(identifier)

        def view(conn: Connection, context: CurrentContext) -> TargetHead:
            if operation_id == DISPOSE:
                detail, key = _obligation(conn, context, identifier)
                ref = obligation_ref(identifier, detail.run, detail.actions[key])
                return TargetHead(obligation_etag(ref, detail.run), (ref,))
            detail = read_repair(conn, context, identifier, witnessed=False)
            shown = inspection(detail, _root(conn, context, detail.run).job.state)
            return TargetHead(run_etag(shown), (run_ref(detail.run),))

        try:
            head = self._read(tenant, view)
            if operation_id == PAUSE:
                raise refused("invalid_semantics", 422, NO_PAUSE)
            return head
        except CommandRefusal as refusal:
            if refusal.status == 404:
                return None
            raise

    # --- commands -------------------------------------------------------------------------------

    def request(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_4``. The run and its effect are named by the sealed plan, which names its
        root, so that the same plan is one repair. Whoever asks for it by another command is
        refused and told which it is."""
        tenant, plan = _tenant(invocation.tenant_id), invocation.input
        if not isinstance(plan, Mapping):
            raise CommandRefusal("invalid_request", 400, "plan_shape")
        ref = _member(plan, "artifact", PLAN_KIND)
        scope = _member(plan, "affected_scope_ref", None)
        seen = _member(plan, "trigger_ref", None)
        root = invocation.context.guard.budget_root_id
        limits = plan.get("limits")
        bound = limits.get("binding_ref") if isinstance(limits, Mapping) else None
        if not isinstance(bound, Mapping) or bound.get("id") != root:
            raise refused("conflict", 409, "budget_root_differs", "/input/limits/binding_ref")
        name = digest_of({"tenant_id": tenant, "plan": ref.to_json()})

        def step(conn: Connection, actor: Actor, evidence: list[Any]) -> RunView:
            held = planned_containment(conn, actor.context, scope)
            if held is None:
                held = self._planned(
                    dict, lambda planner: planner.containment(conn, tenant, scope), scope
                )
            asked = Request(f"repair-{name}", f"repair-effect-{name}", NewPlan(plan, held),
                            [*evidence, seen.to_json()], WORKS_ON_IT,
                            "install the containment that the plan asks for")  # fmt: skip
            run = self.runs.request(conn, actor, asked)
            return require_within_limits(conn, actor.context, run, added=True)

        said = {"plan": ref.to_json(), "content": digest_of(plan)}
        try:
            return self._on_run(invocation, f"repair-{name}", said, (), step)
        except CommandRefusal as refusal:
            if refusal.guard == "effect_conflict":
                refusal.field_errors = (FieldError(f"/repair-runs/repair-{name}", "is_there"),)
                refusal.next_operation_ids = (RUN,)
            raise

    def pause(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_5``: refused. Nobody is admitted to one either (``target_head``)."""
        raise refused("invalid_semantics", 422, NO_PAUSE)

    def resume(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_6``."""
        asked = decode_control_input(invocation.input)
        barrier, basis = _taken(asked, BARRIER_KIND)
        frontier = None if asked.checkpoint_ref is None else _exact(asked.checkpoint_ref)

        def step(conn: Connection, actor: Actor, run: RunView, evidence: list[Any]) -> RunView:
            if run.state not in ("requested", *INTERRUPTED):
                raise refused("conflict", 409, "repair_not_interrupted")
            to = "contained" if run.decided is None else "propagating"
            then = "plan the repair" if run.decided is None else "go on with what is owed"
            return self.runs.advance(conn, actor, Step(
                run.run_id, run.revision, to, evidence, WORKS_ON_IT, then, frontier, barrier,
            ))  # fmt: skip

        return self._control(invocation, asked, basis, step)

    def cancel(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_7``. The run that takes over is named at the revision that was seen."""
        asked = decode_control_input(invocation.input)
        _no_checkpoint(asked)
        named, basis = _taken(asked, "RepairRun")

        def step(conn: Connection, actor: Actor, run: RunView, evidence: list[Any]) -> RunView:
            then = "nothing: no obligation of it is open"
            if named is not None:
                other = _absent_as(
                    "replacement_absent", lambda: read_run(conn, actor.context, named.id)
                )
                if exact(named) != run_ref(other):
                    raise refused("stale_version", 412, "replacement_head_differs")
                then = f"follow {named.id}"
            return self.runs.advance(conn, actor, Step(
                run.run_id, run.revision, "cancelled", evidence, WORKS_ON_IT, then,
                replacement=None if named is None else named.id,
            ))  # fmt: skip

        return self._control(invocation, asked, basis, step)

    def replan(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_8``. A run that is at work becomes stale first, which says why it has a new
        plan: two transitions, in one transaction."""
        asked = decode_control_input(invocation.input)
        _no_checkpoint(asked)
        barrier, rest = _taken(asked, BARRIER_KIND)
        wanted, basis = _taken(ControlInput(asked.target_ref, None, rest), PLAN_KIND)
        if wanted is None:
            raise refused("invalid_semantics", 422, "plan_missing", "/input/basis_refs")

        def step(conn: Connection, actor: Actor, run: RunView, evidence: list[Any]) -> RunView:
            tenant = actor.context.tenant_id
            new = self._planned(NewPlan, lambda planner: planner.plan(conn, tenant, wanted), wanted)
            if run.state not in INTERRUPTED and run.state != "requested":
                run = self.runs.advance(conn, actor, Step(
                    run.run_id, run.revision, "stale", evidence, WORKS_ON_IT,
                    "go on with the new plan",
                ))  # fmt: skip
            effect = digest_of({"run_id": run.run_id, "plan": wanted.to_json()})
            run = self.runs.advance(conn, actor, Step(
                run.run_id, run.revision, "contained", evidence, WORKS_ON_IT, "plan the repair",
                barrier=barrier, replan=Replan(f"repair-effect-{effect}", new),
            ))  # fmt: skip
            return require_within_limits(conn, actor.context, run, added=False)

        return self._control(invocation, asked, basis, step)

    def dispose(self, invocation: Invocation) -> OwnerResult:
        """``res_c14_5``: one obligation, at the state that the person saw."""
        tenant, asked = _tenant(invocation.tenant_id), decode_disposition(invocation.input)
        identifier = _identifier(invocation.path_parameters)
        run_id = run_of(identifier)
        if run_id is None:
            raise CommandRefusal("absent", 404, "obligation_absent")
        if asked.remaining_children:
            raise refused("invalid_semantics", 422, "obligation_has_no_children",
                          "/input/remaining_children")  # fmt: skip
        if asked.disposition == "completed_with_evidence" and not asked.effect_receipt_refs:
            raise refused("invalid_semantics", 422, "completion_without_receipt",
                          "/input/effect_receipt_refs")  # fmt: skip

        def step(conn: Connection, actor: Actor, evidence: list[Any]) -> tuple[None, str]:
            if asked.next_due_at <= invocation.now:
                raise refused("invalid_semantics", 422, "next_due_at_past", "/input/next_due_at")
            detail, key = _obligation(conn, actor.context, identifier)
            held = detail.actions[key]
            _require_target(asked.obligation_ref, obligation_ref(identifier, detail.run, held))
            if held["state"] in SETTLED:
                raise refused("conflict", 409, "action_kept")
            if not self.store.is_member(conn, asked.owner_id, tenant):
                raise refused("invalid_semantics", 422, "obligation_owner_ineligible",
                              "/input/owner_id")  # fmt: skip
            new = _disposed(held, asked, person(tenant, asked.owner_id), evidence, invocation.now)
            update = ActionUpdate(run_id, detail.run.revision, held["state"], new)
            new = self.runs.record_action(conn, actor, update)
            stands = obligation_ref(identifier, detail.run, new)
            return None, f"{_OBLIGATION}/{stands.version}/{stands.digest}"

        def told(conn: Connection, context: CurrentContext, done: CommandDone[None]) -> _Told:
            detail, key = _obligation(conn, context, identifier)
            _, version, digest = done.result_ref.split("/")
            result = Ref(D202.uri, "RepairObligation", identifier, version, digest)
            return detail.run, obligation_ref(identifier, detail.run, detail.actions[key]), result

        # Who asked is no evidence of the obligation: its job has the words of the command.
        return self._act(invocation, run_id, invocation.input, asked.effect_receipt_refs, step,
                         told)  # fmt: skip

    def _control(
        self, invocation: Invocation, asked: ControlInput, basis: Sequence[Ref],
        step: Callable[[Connection, Actor, RunView, list[Any]], RunView],
    ) -> OwnerResult:  # fmt: skip
        """One command on the run of the path, at the revision that its target names."""
        run_id = _identifier(invocation.path_parameters)

        def on_target(conn: Connection, actor: Actor, evidence: list[Any]) -> RunView:
            run = read_run(conn, actor.context, run_id)
            _require_target(asked.target_ref, run_ref(run))
            return step(conn, actor, run, evidence)

        return self._on_run(invocation, run_id, invocation.input, basis, on_target)

    def _on_run(
        self, invocation: Invocation, run_id: str, said: Any, refs: Sequence[Ref],
        step: Callable[[Connection, Actor, list[Any]], RunView],
    ) -> OwnerResult:  # fmt: skip
        """``step`` appends a transition: that is the result, and who asked is evidence of it."""

        def taken(conn: Connection, actor: Actor, evidence: list[Any]) -> tuple[RunView, str]:
            run = step(conn, actor, [_command(invocation, run_id, said).ref.to_json(), *evidence])
            return run, str(run.last.body["artifact"]["id"])

        def told(conn: Connection, context: CurrentContext, done: CommandDone[RunView]) -> _Told:
            run = done.made or read_run(conn, context, run_id)
            return run, run_ref(run), _transition(conn, context, run, done.result_ref)

        return self._act(invocation, run_id, said, refs, taken, told)

    def _act[Made](
        self, invocation: Invocation, run_id: str, said: Any, refs: Sequence[Ref],
        step: Callable[[Connection, Actor, list[Any]], tuple[Made, str]],
        told: Callable[[Connection, CurrentContext, CommandDone[Made]], _Told],
    ) -> OwnerResult:  # fmt: skip
        """``step`` as the job of this command, and ``told``: what is said of it, whether it was
        taken just now or before."""
        command = _command(invocation, run_id, said)
        named = (*refs, *invocation.context.evidence_refs)
        evidence = [ref.to_json() for ref in dict.fromkeys(map(_exact, named))]

        def work(conn: Connection, current: CurrentContext) -> OwnerResult:
            done = act_as_job(
                conn, current, self.standing, command, lambda actor: step(conn, actor, evidence),
                first=lambda: self.store.require_standing(conn, self.standing),
            )  # fmt: skip
            return _result(invocation, command, *told(conn, current, done))

        try:
            return self.store.act(command.tenant_id, work)
        except CommitRefusal as refusal:
            raise problem(refusal, of_plan=invocation.operation_id == REQUEST) from None

    def _planned[Made](
        self, kind: type[Made], ask: Callable[[PlannedRepairs], Any], ref: VersionRef
    ) -> Made:
        """The planner's own record ``ref``. One that raises, answers nothing, something else or
        another record has said nothing."""
        planner, code = self.planner, "repair_planner_unavailable"
        found = answered(None if planner is None else lambda: ask(planner), kind, code)
        record = found.plan if isinstance(found, NewPlan) else found
        if not isinstance(record, Mapping) or record.get("artifact") != ref.to_json():
            raise refused("dependency_unavailable", 503, code)
        return found

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        """One of the seven reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        _require_text([identifier, *query.values()])
        if operation_id in (RUN, OBLIGATION):
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            read = self._run if operation_id == RUN else self._one_obligation
            return read(tenant, grant, identifier, now)
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(operation_id, grant, identifier, only, cursor, limit)
        self.cursors.verify(asked)
        page = {RUNS: self._runs, TRANSITIONS: self._transitions, OBLIGATIONS: self._obligations,
                OWED_BY_RUN: self._obligations,
                OBLIGATION_HISTORY: self._obligation_history}  # fmt: skip
        found: dict[str, Any] = servable(self._read(
            tenant, lambda conn, context: page[operation_id](conn, context, asked)
        ))  # fmt: skip
        return found

    def _read[Found](
        self, tenant: str, view: Callable[[Connection, CurrentContext], Found]
    ) -> Found:
        try:
            return self.store.read(tenant, view)
        except CommitRefusal as refusal:
            raise problem(refusal) from None

    def _run(self, tenant: str, grant: GrantScope, run_id: str, now: datetime) -> dict[str, Any]:
        def view(conn: Connection, context: CurrentContext) -> tuple[RunDetail, RootStanding, bool]:
            detail = read_repair(conn, context, run_id, witnessed=False)
            accepted = change_accepted(conn, detail.run)
            return detail, _root(conn, context, detail.run), accepted

        detail, root, accepted = self._read(tenant, view)
        for whole in (True, False):
            state = run_state(
                detail, root, grant, now, self.catalog, planner=self.planner is not None,
                accepted=accepted, whole=whole,
            )  # fmt: skip
            shown = inspection(detail, root.job.state, whole=whole)
            body: dict[str, Any] = servable({"state": state, "document": shown})
            if fits(body):
                return body
        raise too_large(detail)

    def _one_obligation(
        self, tenant: str, grant: GrantScope, identifier: str, now: datetime
    ) -> dict[str, Any]:
        def view(
            conn: Connection, context: CurrentContext
        ) -> tuple[RunDetail, tuple[str, str], RootStanding]:
            detail, key = _obligation(conn, context, identifier)
            return detail, key, _root(conn, context, detail.run)

        detail, key, root = self._read(tenant, view)
        state = obligation_state(detail, key, identifier, root, grant, now, self.catalog)
        body: dict[str, Any] = servable({"state": state, "document": detail.actions[key]})
        return body

    def _runs(
        self, conn: Connection, context: CurrentContext, asked: ListQuery
    ) -> dict[str, Any]:  # fmt: skip
        """``filter_ref`` takes a run, a state, a plan or a present effect key."""
        listed = repair_names(conn, context, asked.filter_ref)
        frame = self.cursors.frame(asked, listed.names)
        rows: list[dict[str, Any] | None] = []
        said = {CUT} if listed.more else set[str]()
        for name in frame.window:
            try:
                rows.append(dict(read_run(conn, context, name).body))
            except CommitRefusal as refusal:
                if refusal.disposition != "unavailable":
                    raise
                rows.append(None)
                said.add(RUN_UNREAD)
        return serve_page(frame, rows, sorted(said), "RepairRunPage")

    def _transitions(
        self, conn: Connection, context: CurrentContext, asked: ListQuery
    ) -> dict[str, Any]:
        """``filter_ref`` takes a state that was entered or the job of a step. History only grows:
        what follows the first page's own end is on no page of it."""
        run, only = read_run(conn, context, asked.resource_id), asked.filter_ref
        if only is None:
            names = [str(n) for n in range(run.revision + 1)]
            frame = self.cursors.frame(asked, names, append_only=True)
            found = self._steps(conn, context, run, frame.start - 1, len(frame.window))
        else:
            found = [t for t in self._steps(conn, context, run, -1, run.revision + 1)
                     if only in (t["to_state"], t["job_id"])]  # fmt: skip
            kept = {str(t["revision"]): t for t in found}
            frame = self.cursors.frame(asked, list(kept), append_only=True)
            found = [kept[name] for name in frame.window]
        return serve_page(frame, found, [], "RepairTransitionPage")

    def _steps(
        self, conn: Connection, context: CurrentContext, run: RunView, after: int, count: int
    ) -> list[Any]:
        """``count`` transitions after revision ``after``, which the run has."""
        found: list[Any] = []
        while len(found) < count:
            most = min(_PAGE, count - len(found))
            part, _ = repair_history(
                conn, context, run.run_id, after + len(found), most, witnessed=False
            )
            if not part:
                raise CommandRefusal("dependency_unavailable", 503, "repair_rows_differ")
            found += [t.body for t in part]
        return found

    def _obligations(
        self, conn: Connection, context: CurrentContext, asked: ListQuery
    ) -> dict[str, Any]:
        """Of one run or of all. ``filter_ref`` takes the identifier of an obligation, a layer, a
        state or, among all, a run. Beside each item stands by what it is opened, and whose it
        is."""
        only, run_id = asked.filter_ref, None
        if asked.operation_id == OWED_BY_RUN:
            run_id = read_run(conn, context, asked.resource_id).run_id
        named = None if only is None else run_of(only)
        if named is None:
            listed = action_names(conn, context, only, run_id)
        else:
            listed = action_names(conn, context, None, named)
        by_id = {obligation_id(name) or repr(name): name for name in listed.names}
        if named is not None:
            by_id = {
                i: name for i, name in by_id.items() if i == only and run_id in (None, name[0])
            }
        frame = self.cursors.frame(asked, list(by_id))
        window = [by_id[i] for i in frame.window]
        found = read_named_actions(conn, context, window)
        said = {CUT} if listed.more else set[str]()
        if any(found.get(name) is None for name in window):
            said.add(OBLIGATION_UNREAD)
        rows = [None if (row := found.get(name)) is None else dict(row) for name in window]
        served = serve_page(
            frame, rows, sorted({ITEMS_NAMED, *said}), "RepairObligationPage", items_named(window)
        )
        whole = not said and ITEM_WITHHELD not in served["omission_codes"]
        return served | ({"completeness": "complete_in_frame"} if whole else {})

    def _obligation_history(
        self, conn: Connection, context: CurrentContext, asked: ListQuery
    ) -> dict[str, Any]:
        """``filter_ref`` keeps the entries whose evidence names this ID."""
        detail, key = _obligation(conn, context, asked.resource_id)
        entries = {
            str(entry["sequence"]): entry
            for entry in obligation_history(detail, key, asked.resource_id)
            if asked.filter_ref in (None, *(ref["id"] for ref in entry["evidence_refs"]))
        }
        frame = self.cursors.frame(asked, list(entries))
        rows = [entries[name] for name in frame.window]
        return serve_page(frame, rows, [PRESENT_ONLY], "RepairObligationHistory")


# --- what was asked ------------------------------------------------------------------------------


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(parameters: tuple[PathParameter, ...]) -> str:
    return {p.name: p.value for p in parameters}.get("id", "")


def _require_text(said: Any) -> None:
    """No text in ``said`` holds a NUL, which no column can keep."""
    if isinstance(said, str) and "\x00" in said:
        raise refused("invalid_request", 400, "nul_character")
    if isinstance(said, Mapping):
        said = [*said, *said.values()]
    if isinstance(said, list | tuple):
        for one in said:
            _require_text(one)


def _command(invocation: Invocation, run_id: str, said: Any) -> RepairCommand:
    """What was asked, in the words that name its job."""
    tenant, context = _tenant(invocation.tenant_id), invocation.context
    words = {
        "operation": invocation.operation_id, "reason": context.reason, "input": said,
        "evidence": [ref.wire() for ref in context.evidence_refs],
        "authority": [ref.wire() for ref in context.guard.authority_refs],
    }  # fmt: skip
    _require_text([words, invocation.input])
    return RepairCommand(
        tenant, run_id, person(tenant, invocation.principal_id), context.guard.budget_root_id, words
    )


def _exact(ref: Ref) -> VersionRef:
    """What a repair rests on is kept by its exact name."""
    if ref.version is None or ref.digest is None:
        raise refused("invalid_semantics", 422, "reference_not_exact")
    return VersionRef(ref.kind, ref.id, ref.version, ref.digest)


def _member(plan: Mapping[str, Any], name: str, kind: str | None) -> VersionRef:
    """An exact reference in the plan. The rest of the plan is judged as a whole by the writer."""
    ref: VersionRef | None
    try:
        ref = VersionRef.from_json(plan[name])
    except (KeyError, TypeError, ValueError):
        ref = None
    if ref is None or kind not in (None, ref.kind):
        raise CommandRefusal("invalid_request", 400, "plan_shape",
                             field_errors=[FieldError(f"/input/{name}", "reference")])  # fmt: skip
    return ref


def _taken(asked: ControlInput, kind: str) -> tuple[VersionRef | None, tuple[Ref, ...]]:
    """The one basis of ``kind`` that means something to the command, and the rest of the basis,
    which is evidence."""
    of_kind = [ref for ref in asked.basis_refs if ref.kind == kind]
    if len(of_kind) > 1:
        raise refused("invalid_semantics", 422, "basis_ambiguous", "/input/basis_refs")
    rest = tuple(ref for ref in asked.basis_refs if ref.kind != kind)
    return (_exact(of_kind[0]) if of_kind else None), rest


def _no_checkpoint(asked: ControlInput) -> None:
    if asked.checkpoint_ref is not None:
        raise refused("invalid_semantics", 422, "checkpoint_not_used", "/input/checkpoint_ref")


def _require_target(named: Ref, present: Ref) -> None:
    """The command was made for what stands now."""
    if (named.schema_uri, named.kind, named.id) != (present.schema_uri, present.kind, present.id):
        raise refused("invalid_semantics", 422, "target_differs")
    if named != present:
        raise refused("stale_version", 412, "repair_head_differs")


def _obligation(
    conn: Connection, context: CurrentContext, identifier: str
) -> tuple[RunDetail, tuple[str, str]]:
    """The obligation with its run. One that is not there is the same 404 as another tenant's."""
    run_id = run_of(identifier)
    if run_id is None:
        raise CommandRefusal("absent", 404, "obligation_absent")
    detail = read_repair(conn, context, run_id, witnessed=False)
    key = obligation_of(identifier, detail.actions)
    if key is None:
        raise CommandRefusal("absent", 404, "obligation_absent")
    return detail, key


def _root(conn: Connection, context: CurrentContext, run: RunView) -> RootStanding:
    """The budget root of a run, as a command on it would meet it now."""
    standing = root_standing(conn, context, run.root_id)
    if standing is None:
        raise refused("dependency_unavailable", 503, "repair_rows_differ")
    return standing


def _transition(conn: Connection, context: CurrentContext, run: RunView, name: str) -> Ref:
    """The transition ``name`` of the run, which a command appended."""
    found = run.last
    if name != found.body["artifact"]["id"]:
        after = int(name.rpartition("/")[2]) - 1
        [found], _ = repair_history(conn, context, run.run_id, after, 1, witnessed=False)
    return exact(found.body["artifact"])


def _disposed(
    held: Mapping[str, Any], asked: WorkDisposition, owner: str, evidence: list[Any], now: datetime
) -> dict[str, Any]:
    """The obligation as the disposition states it, with the evidence that it had. Giving it to
    somebody, or waiting, does not stop the work that a worker said is running."""
    by = wire_time(asked.next_due_at)
    state, then = {
        "assigned": ("pending", f"do the work by {by}"),
        "waiting": ("pending", f"it waits: look at it again by {by}"),
        "escalated": ("requires_decision", f"decide what becomes of it by {by}"),
        "failed": ("failed", f"the work failed: try it again by {by}"),
        "completed_with_evidence": ("completed", None),
    }[asked.disposition]
    if state == "pending" and held["state"] == "running":
        state = "running"
    kept = list(held["evidence_refs"])
    return dict(held) | {
        "state": state, "owner": owner, "next_action": then,
        "evidence_refs": kept + [one for one in evidence if one not in kept],
        "completed_at": wire_time(now) if state == "completed" else None,
    }  # fmt: skip


def _absent_as[Found](code: str, read: Callable[[], Found]) -> Found:
    try:
        return read()
    except CommitRefusal as refusal:
        if refusal.disposition == "absent":
            raise refused("invalid_semantics", 422, code) from None
        raise


# --- what is answered ----------------------------------------------------------------------------


# A run as it is now, the command's target as it is now, and what the command did.
_Told = tuple[RunView, Ref, Ref]


def _result(
    invocation: Invocation, command: RepairCommand, run: RunView, target: Ref, result: Ref
) -> OwnerResult:
    """The step stands with its job when this is told, and the job is over."""
    done, left = run.body["processed_effect_count"], run.body["remaining_effect_count"]
    return OwnerResult(
        target_ref=target, job_id=command.job_id, producer_state="succeeded",
        progress=Progress(done, None if left is None else done + left,
                          "obligation settled at this revision", exact(run.plan_ref)),
        result_refs=(result,), audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
    )  # fmt: skip


def read_repairs(
    service: CommandService,
    owner: RepairsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one repair read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, REPAIRS_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "repairs_unavailable")
    body = owner.read(operation_id, grant, identifier, query, service.clock())
    again = service.scope_for(context, REPAIRS_PURPOSE, operation_id, service.clock())
    if again.policy_epoch != grant.policy_epoch:  # of the same tenant, as both were checked
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = ["COMMANDS", "READS", "REPAIRS_PURPOSE", "PlannedRepairs", "RepairsOwner", "read_repairs"]
