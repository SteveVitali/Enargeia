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
    Action,
    ActionUpdate,
    Actor,
    CommandStanding,
    NewPlan,
    RepairCommand,
    RepairRuns,
    Replan,
    Request,
    RunDetail,
    RunView,
    Step,
    act_as_job,
    action_names,
    planned_containment,
    read_named_actions,
    read_repair,
    read_run,
    repair_history,
    repair_names,
)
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
    NO_PAUSE,
    OBLIGATION,
    OBLIGATION_HISTORY,
    OBLIGATION_UNREAD,
    OBLIGATIONS,
    OPENED_FROM_RUN,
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
    inspection,
    obligation_etag,
    obligation_history,
    obligation_id,
    obligation_of,
    obligation_ref,
    obligation_state,
    person,
    require_fits,
    run_etag,
    run_of,
    run_ref,
    run_state,
)
from .store import RepairStore

REPAIRS_PURPOSE: Final = "repairs"
READS: Final = (RUNS, RUN, TRANSITIONS, OBLIGATIONS, OBLIGATION, OBLIGATION_HISTORY, OWED_BY_RUN)
COMMANDS: Final = (REQUEST, PAUSE, RESUME, CANCEL, REPLAN, DISPOSE)
WORKS_ON_IT: Final = "repair orchestration"  # who has the next step of a repair
_PAGE: Final = 100  # transitions of one read
_STATUS: Final[Mapping[str, tuple[str, int]]] = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("dependency_unavailable", 503),
}
_CODES: Final[Mapping[str, tuple[str, int]]] = {
    "budget_exhausted": ("budget_exhausted", 429),
    "budget_expired": ("budget_exhausted", 429),
    "control_unavailable": ("current_authority_unknown", 503),
    # Each is of something else that the caller named than the target of the path.
    "repair_root_absent": ("conflict", 409),
    "repair_root_differs": ("conflict", 409),
    "replacement_absent": ("invalid_semantics", 422),
    "lease_held": ("conflict", 409),
    "cancelled": ("conflict", 409),
    "deadline": ("conflict", 409),
}
_DETAILS: Final[Mapping[str, str]] = {
    "repair_planner_unavailable": "Nothing that makes repair plans is connected.",
    "containment_unresolved": "Nobody here has the containment record that the plan names.",
    "plan_unresolved": "The planner does not have this exact plan version.",
    "barrier_missing": "The repair has to stand behind a serving barrier: name the current one.",
    "stale_plan_needs_new_version": "The plan is stale: replan the repair.",
    "serialization_exhausted": "Others changed the same records at this moment: send it again.",
    "action_kept": "What is settled is not opened again by a disposition.",
}


class PlannedRepairs(Protocol):
    """The planner of repairs (RES04C). It gives back only what it made and sealed itself."""

    def containment(self, conn: Connection, tenant_id: str, ref: VersionRef) -> Any | None:
        """The exact containment record, or ``None``."""
        ...

    def plan(self, conn: Connection, tenant_id: str, ref: VersionRef) -> NewPlan | None: ...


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
        """The present head of the run or obligation of the path, as its inspection gives it."""
        if operation_id not in COMMANDS or operation_id == REQUEST:
            return None
        tenant, identifier = _tenant(scope.tenant_id), _identifier(path_parameters)

        def view(conn: Connection, context: CurrentContext) -> TargetHead:
            if operation_id == DISPOSE:
                detail, key = _obligation(conn, context, identifier)
                ref = obligation_ref(identifier, detail.run, detail.actions[key])
                return TargetHead(obligation_etag(ref, detail.run), (ref,))
            detail = read_repair(conn, context, identifier, witnessed=False)
            shown = inspection(detail, self._root_state(conn, tenant, detail.run))
            return TargetHead(run_etag(shown), (run_ref(detail.run),))

        try:
            return self._read(tenant, view)
        except CommandRefusal as refusal:
            if refusal.status == 404:
                return None
            raise

    # --- commands -------------------------------------------------------------------------------

    def request(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_4``. The run and its effect are named by the plan and the root, so that the
        same plan under the same root is one repair, whoever asks and however often."""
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
            raise CommandRefusal(
                "conflict", 409, "budget_root_differs",
                field_errors=[FieldError("/input/limits/binding_ref", "budget_root_differs")],
            )  # fmt: skip
        name = digest_of({"tenant_id": tenant, "root": root, "plan": ref.to_json()})

        def step(conn: Connection, actor: Actor, evidence: list[Any]) -> RunView:
            held = planned_containment(conn, actor.context, scope)
            if held is None and self.planner is not None:
                held = self.planner.containment(conn, tenant, scope)
            if held is None:
                raise CommandRefusal(
                    "invalid_semantics", 422, "containment_unresolved",
                    field_errors=[FieldError("/input/affected_scope_ref", "unresolved")],
                    detail=_DETAILS["containment_unresolved"],
                )  # fmt: skip
            asked = Request(f"repair-{name}", f"repair-effect-{name}", NewPlan(plan, held),
                            [*evidence, seen.to_json()], WORKS_ON_IT,
                            "install the containment that the plan asks for")  # fmt: skip
            return self.runs.request(conn, actor, asked)

        return self._act(invocation, f"repair-{name}", {"plan": ref.to_json()}, (), step)

    def pause(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_5``: the command is refused once its target was found, whatever its state."""
        tenant, asked = _tenant(invocation.tenant_id), decode_control_input(invocation.input)
        run_id = _identifier(invocation.path_parameters)

        def view(conn: Connection, context: CurrentContext) -> None:
            _require_target(asked.target_ref, run_ref(read_run(conn, context, run_id)))

        self._read(tenant, view)
        raise CommandRefusal("invalid_semantics", 422, NO_PAUSE,
                             detail="No transition of a repair is a pause.")  # fmt: skip

    def resume(self, invocation: Invocation) -> OwnerResult:
        """``res_c09_6``."""
        asked = decode_control_input(invocation.input)
        barrier, basis = _taken(asked, BARRIER_KIND)
        frontier = None if asked.checkpoint_ref is None else _exact(asked.checkpoint_ref)

        def step(conn: Connection, actor: Actor, run: RunView, evidence: list[Any]) -> RunView:
            if run.state not in ("requested", *INTERRUPTED):
                raise CommandRefusal("conflict", 409, "repair_not_interrupted")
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
                    raise CommandRefusal("stale_version", 412, "replacement_head_differs")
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
            raise CommandRefusal("invalid_semantics", 422, "plan_missing",
                                 field_errors=[FieldError("/input/basis_refs", "plan")]
                                 )  # fmt: skip

        def step(conn: Connection, actor: Actor, run: RunView, evidence: list[Any]) -> RunView:
            if self.planner is None:
                raise _unconnected("repair_planner_unavailable")
            new = self.planner.plan(conn, actor.context.tenant_id, wanted)
            if new is None:
                raise CommandRefusal("invalid_semantics", 422, "plan_unresolved",
                                     detail=_DETAILS["plan_unresolved"])  # fmt: skip
            if new.plan.get("artifact") != wanted.to_json():
                raise _unconnected("repair_planner_unavailable")
            if run.state not in INTERRUPTED and run.state != "requested":
                run = self.runs.advance(conn, actor, Step(
                    run.run_id, run.revision, "stale", evidence, WORKS_ON_IT,
                    "go on with the new plan",
                ))  # fmt: skip
            effect = digest_of({"run_id": run.run_id, "plan": wanted.to_json()})
            return self.runs.advance(conn, actor, Step(
                run.run_id, run.revision, "contained", evidence, WORKS_ON_IT, "plan the repair",
                barrier=barrier, replan=Replan(f"repair-effect-{effect}", new),
            ))  # fmt: skip

        return self._control(invocation, asked, basis, step)

    def dispose(self, invocation: Invocation) -> OwnerResult:
        """``res_c14_5``: one obligation, at the state that the person saw."""
        tenant, asked = _tenant(invocation.tenant_id), decode_disposition(invocation.input)
        identifier = _identifier(invocation.path_parameters)
        run_id = run_of(identifier)
        if run_id is None:
            raise CommandRefusal("absent", 404, "obligation_absent")
        if asked.remaining_children:
            raise CommandRefusal("invalid_semantics", 422, "obligation_has_no_children")
        if asked.disposition == "completed_with_evidence" and not asked.effect_receipt_refs:
            raise CommandRefusal("invalid_semantics", 422, "completion_without_receipt")
        if asked.next_due_at <= invocation.now:
            raise CommandRefusal("invalid_semantics", 422, "next_due_at_past")

        def step(conn: Connection, actor: Actor, evidence: list[Any]) -> RunView:
            detail, key = _obligation(conn, actor.context, identifier)
            held = detail.actions[key]
            _require_target(asked.obligation_ref, obligation_ref(identifier, detail.run, held))
            if held["state"] in SETTLED:
                raise CommandRefusal("conflict", 409, "action_kept", detail=_DETAILS["action_kept"])
            if not self.store.is_member(conn, asked.owner_id, tenant):
                raise CommandRefusal("invalid_semantics", 422, "obligation_owner_ineligible")
            new = _disposed(held, asked, person(tenant, asked.owner_id), evidence, invocation.now)
            update = ActionUpdate(run_id, detail.run.revision, held["state"], new)
            self.runs.record_action(conn, actor, update)
            return read_run(conn, actor.context, run_id)

        def target(conn: Connection, context: CurrentContext, run: RunView) -> Ref:
            detail, key = _obligation(conn, context, identifier)
            return obligation_ref(identifier, detail.run, detail.actions[key])

        return self._act(
            invocation, run_id, invocation.input, asked.effect_receipt_refs, step, target
        )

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

        return self._act(invocation, run_id, invocation.input, basis, on_target)

    def _act(
        self, invocation: Invocation, run_id: str, said: Any, refs: Sequence[Ref],
        step: Callable[[Connection, Actor, list[Any]], RunView],
        target: Callable[[Connection, CurrentContext, RunView], Ref] | None = None,
    ) -> OwnerResult:  # fmt: skip
        """``step`` as the job of this command. One that was done before is answered with its
        target as it is now: the run, or what ``target`` finds."""
        tenant, context = _tenant(invocation.tenant_id), invocation.context
        command = RepairCommand(
            tenant, run_id, person(tenant, invocation.principal_id), context.guard.budget_root_id,
            {"operation": invocation.operation_id, "reason": context.reason, "input": said,
             "evidence": [ref.wire() for ref in context.evidence_refs],
             "authority": [ref.wire() for ref in context.guard.authority_refs]},
        )  # fmt: skip
        stated = dict.fromkeys(_exact(ref) for ref in (*refs, *context.evidence_refs))
        evidence = [command.ref.to_json(), *(ref.to_json() for ref in stated)]

        def work(conn: Connection, current: CurrentContext) -> OwnerResult:
            def acted(actor: Actor) -> tuple[RunView, str]:
                run = step(conn, actor, evidence)
                return run, str(run.last.body["artifact"]["id"])

            done = act_as_job(conn, current, self.standing, command, acted)
            run = done or read_run(conn, current, run_id)
            named = run_ref(run) if target is None else target(conn, current, run)
            return _result(invocation, command, run, named)

        try:
            return self.store.act(tenant, work)
        except CommitRefusal as refusal:
            raise _refusal(refusal, of_plan=invocation.operation_id == REQUEST) from None

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        """One of the seven reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if any("\x00" in text for text in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id in (RUN, OBLIGATION):
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            read = self._run if operation_id == RUN else self._one_obligation
            body: dict[str, Any] = servable(read(tenant, grant, identifier, now))
            require_fits(body)
            return body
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
            raise _refusal(refusal) from None

    def _root_state(self, conn: Connection, tenant: str, run: RunView) -> str:
        state = self.store.root_job_state(conn, tenant, str(run.body["root_job_id"]))
        if state is None:
            raise CommandRefusal("dependency_unavailable", 503, "repair_rows_differ")
        return state

    def _run(self, tenant: str, grant: GrantScope, run_id: str, now: datetime) -> dict[str, Any]:
        def view(conn: Connection, context: CurrentContext) -> tuple[RunDetail, str]:
            detail = read_repair(conn, context, run_id, witnessed=False)
            return detail, self._root_state(conn, tenant, detail.run)

        detail, job_state = self._read(tenant, view)
        planner = self.planner is not None
        return {"state": run_state(detail, job_state, grant, now, self.catalog, planner=planner),
                "document": inspection(detail, job_state)}  # fmt: skip

    def _one_obligation(
        self, tenant: str, grant: GrantScope, identifier: str, now: datetime
    ) -> dict[str, Any]:
        detail, key = self._read(
            tenant, lambda conn, context: _obligation(conn, context, identifier)
        )
        return {"state": obligation_state(detail, key, identifier, grant, now, self.catalog),
                "document": detail.actions[key]}  # fmt: skip

    def _runs(
        self, conn: Connection, context: CurrentContext, asked: ListQuery
    ) -> dict[str, Any]:  # fmt: skip
        """``filter_ref`` takes a run, a state, a plan or a present effect key."""
        listed = repair_names(conn, context, asked.filter_ref)
        frame = self.cursors.frame(asked, listed.names)
        rows, said = [], {CUT} if listed.more else set[str]()
        for name in frame.window:
            try:
                rows.append(read_run(conn, context, name).body)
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
        state or, among all, a run."""
        only, run_id = asked.filter_ref, None
        if asked.operation_id == OWED_BY_RUN:
            run_id = read_run(conn, context, asked.resource_id).run_id
        named = None if only is None else run_of(only)
        if named is None:
            listed = action_names(conn, context, only, run_id)
        else:
            listed = action_names(conn, context, None, named)
        by_id: dict[str, Action] = {
            obligation_id(name) or repr(name): name for name in listed.names
        }
        if named is not None:
            by_id = {
                i: name for i, name in by_id.items() if i == only and run_id in (None, name[0])
            }
        frame = self.cursors.frame(asked, list(by_id))
        window = [by_id[i] for i in frame.window]
        found = read_named_actions(conn, context, window)
        said = {OPENED_FROM_RUN, *([CUT] if listed.more else ())}
        if any(found.get(name) is None for name in window):
            said.add(OBLIGATION_UNREAD)
        rows = [None if (row := found.get(name)) is None else dict(row) for name in window]
        served = serve_page(frame, rows, sorted(said), "RepairObligationPage")
        whole = served["omission_codes"] == [OPENED_FROM_RUN]  # which is said of every page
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


def _exact(ref: Ref) -> VersionRef:
    """What a repair rests on is kept by its exact name."""
    if ref.version is None or ref.digest is None:
        raise CommandRefusal("invalid_semantics", 422, "reference_not_exact")
    return VersionRef(ref.kind, ref.id, ref.version, ref.digest)


def _member(plan: Mapping[str, Any], name: str, kind: str | None) -> VersionRef:
    """An exact reference in the plan. The rest of the plan is judged as a whole by the writer."""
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
        raise CommandRefusal("invalid_semantics", 422, "basis_ambiguous",
                             field_errors=[FieldError("/input/basis_refs", kind)])  # fmt: skip
    rest = tuple(ref for ref in asked.basis_refs if ref.kind != kind)
    return (_exact(of_kind[0]) if of_kind else None), rest


def _no_checkpoint(asked: ControlInput) -> None:
    if asked.checkpoint_ref is not None:
        raise CommandRefusal("invalid_semantics", 422, "checkpoint_not_used",
                             field_errors=[FieldError("/input/checkpoint_ref", "unused")]
                             )  # fmt: skip


def _require_target(named: Ref, present: Ref) -> None:
    """The command was made for what stands now."""
    if (named.schema_uri, named.kind, named.id) != (present.schema_uri, present.kind, present.id):
        raise CommandRefusal("invalid_semantics", 422, "target_differs")
    if named != present:
        raise CommandRefusal("stale_version", 412, "repair_head_differs")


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


def _disposed(
    held: Mapping[str, Any], asked: WorkDisposition, owner: str, evidence: list[Any], now: datetime
) -> dict[str, Any]:
    """The obligation as the disposition states it, with the evidence that it had."""
    by = wire_time(asked.next_due_at)
    state, then = {
        "assigned": ("pending", f"do the work by {by}"),
        "waiting": ("pending", f"it waits: look at it again by {by}"),
        "escalated": ("requires_decision", f"decide what becomes of it by {by}"),
        "failed": ("failed", f"the work failed: try it again by {by}"),
        "completed_with_evidence": ("completed", None),
    }[asked.disposition]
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
            raise CommandRefusal("invalid_semantics", 422, code) from None
        raise


# --- what is answered ----------------------------------------------------------------------------


def _unconnected(code: str) -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, code, detail=_DETAILS.get(code))


def _refusal(refusal: CommitRefusal, *, of_plan: bool = False) -> CommandRefusal:
    """The closed Problem of a refusal. One of the plan that was sent names the place in it."""
    default = _STATUS.get(refusal.disposition, _STATUS["unavailable"])
    code, status = _CODES.get(refusal.code, default)
    errors = []
    if of_plan and refusal.detail.startswith("/"):
        errors = [FieldError(f"/input{refusal.detail}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors,
                          detail=_DETAILS.get(refusal.code))  # fmt: skip


def _result(
    invocation: Invocation, command: RepairCommand, run: RunView, target: Ref
) -> OwnerResult:
    """The step stands with its job when this is told, and the job is over."""
    done, left = run.body["processed_effect_count"], run.body["remaining_effect_count"]
    return OwnerResult(
        target_ref=target, job_id=command.job_id, producer_state="succeeded",
        progress=Progress(done, None if left is None else done + left,
                          "obligation settled at this revision", exact(run.plan_ref)),
        result_refs=(exact(run.last.body["artifact"]),),
        audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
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
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = ["COMMANDS", "READS", "REPAIRS_PURPOSE", "PlannedRepairs", "RepairsOwner", "read_repairs"]
