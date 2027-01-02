"""The SEM-C07 charter and run owner, the E201-EVAL readout reads and the C201-UI18 plan surface.

``EvaluationRunsOwner`` installs the handlers of ``sem_c07_11`` (author a charter), ``sem_c07_12``
(revise one under its exact head), ``c201_ui18_3`` (an acquisition evaluation plan: the same
charter) and ``sem_c07_4`` (admit a run) on the shared command registry (``with_handler`` only)
under the ``evaluation runs`` purpose, so each runs after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. ``read_evaluation_runs`` serves the ten reads after the same
current-scope check.

``sem_c07_4`` is SP-RUN (``engine.evaluation_runs``), then MP-RUN through the one BR-PROOF guard
(``MilestonePhases.admit`` with the stored charter's milestone protocol, task kind and the run's
role; a milestone-bound run is 503 until the role-chain owner exists, D-PROOF03A-3); the run is
admitted as a kernel job of the admitted root before it is recorded. The readouts are produced
only by the trusted run owner inside the run's kernel attempt (``EvaluationRunHandler``) and are
served only after the kernel committed that attempt (``EvaluationRuns.settle``, run by every read
before it answers; ADR-247): no route authors a binding or a readout. ``sem_c07_2`` serves the
C202 ``EvaluationBinding``, the E201 ``StudyReadout`` of a protocol-bound run with its current
eligibility judged now (SP-READ), and the BR-PROOF read phase's pending states as omissions;
``milestone_readout`` is PROOF03B's and is never served (``milestone_readout_unavailable``).
Refusals map to absent 404, conflict 409, forbidden 403, invalid meaning 422, stale 412, exhausted
429 and unknown authority 503. A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10).
Nothing is connected in the shipped runtime (``Runtime.evaluation_runs`` is ``None``): every route
is a typed 503 (ADR-246).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.evaluation_runs import EvaluationRuns, RunRefusal, RunState
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    ReadInvocation,
    Ref,
    TargetHead,
)
from ..evaluation_design import MilestonePhases
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters, servable
from . import projection

EVALUATION_RUNS_PURPOSE: Final = "evaluation runs"
CREATE: Final = "sem_c07_11"
REVISE: Final = "sem_c07_12"
PLAN: Final = "c201_ui18_3"
RUN: Final = "sem_c07_4"
COMMANDS: Final = (CREATE, REVISE, PLAN, RUN)
_READS: Final = {
    "sem_c07_1": "evaluations",
    "sem_c07_2": "evaluation",
    "sem_c07_3": "evaluation_history",
    "sem_c07_8": "charters",
    "sem_c07_9": "charter",
    "sem_c07_10": "charter_history",
    "e201_eval_4": "evaluations",
    "e201_eval_5": "readout",
    "e201_eval_6": "evaluation_history",
    "c201_ui18_1": "acquisition_evaluations",
}
READS: Final = tuple(_READS)
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "exhausted": ("budget_exhausted", 429),
    "unavailable": ("current_authority_unknown", 503),
}
_SPECIFIC: Final = {"nul_character": ("invalid_request", 400)}
_ID_MAX: Final = 256


def _refused(refusal: RunRefusal) -> CommandRefusal:
    code, status = _SPECIFIC.get(refusal.code) or _STATUS[refusal.kind]
    errors = []
    if refusal.pointer is not None:
        errors = [FieldError(f"/input{refusal.pointer.rstrip('/')}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(path_parameters: tuple[PathParameter, ...]) -> str:
    return next((p.value for p in path_parameters if p.name == "id"), "")


class EvaluationRunsOwner:
    """The owner of the SEM-C07 charter and run handlers and the ten reads (module docstring)."""

    def __init__(
        self,
        runs: EvaluationRuns,
        operations: Catalog,
        milestones: MilestonePhases | None = None,
        *,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.runs = runs
        self.operations = operations
        self.milestones = milestones or MilestonePhases(runs.designs, operations)
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        for operation_id in COMMANDS:
            handler: CommandHandler = self._handler(operation_id)
            registry = registry.with_handler(operation_id, handler, purpose=EVALUATION_RUNS_PURPOSE)
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The charter's current head for a revision."""
        if operation_id != REVISE or scope.tenant_id is None:
            return None
        state = self.runs.charter(
            scope.realm, _identifier(path_parameters), tenant_id=scope.tenant_id
        )
        if state is None:
            return None
        return TargetHead(projection.etag(state.head.ref), (projection.wire_ref(state.head.ref),))

    # --- command handlers -----------------------------------------------------------------------

    def _handler(self, operation_id: str) -> CommandHandler:
        def handle(invocation: Invocation) -> OwnerResult:
            tenant = _tenant(invocation.tenant_id)
            common: dict[str, Any] = {
                "tenant_id": tenant,
                "actor": invocation.principal_id,
                "command_id": invocation.command_id,
                "operation_id": operation_id,
                "now": invocation.now,
            }
            realm = invocation.realm
            audit = Ref(E201, "AuditRecord", invocation.command_id)
            try:
                if operation_id == RUN:
                    run = self._run(invocation, tenant, common)
                    target = projection.wire_ref(run.request.ref)
                    progress = Progress(0, 1, "evaluation run", None)
                    return OwnerResult(target, run.job_id, "ready", progress, (target,), audit)
                if operation_id == REVISE:
                    identifier = _identifier(invocation.path_parameters)
                    current = self.runs.charter(realm, identifier, tenant_id=tenant)
                    # The head read now, as the task configuration owner does (D-SEM03A-8).
                    state = self.runs.revise_charter(
                        realm, identifier, invocation.input,
                        expected=None if current is None else current.head.ref, **common,
                    )  # fmt: skip
                else:
                    state = self.runs.create_charter(realm, invocation.input, **common)
            except RunRefusal as refusal:
                raise _refused(refusal) from None
            target = projection.wire_ref(state.head.ref)
            return OwnerResult(target, None, "succeeded", Progress(1, 1, "charter version", None),
                               (target,), audit)  # fmt: skip

        return handle

    def _run(self, invocation: Invocation, tenant: str, common: dict[str, Any]) -> RunState:
        """MP-RUN on the stored charter the request cites (a no-op for a charter with no
        milestone binding), then SP-RUN, which records the run only after it is a kernel job."""
        raw = invocation.input
        cited = raw.get("charter_ref") if type(raw) is dict else None
        stored: Mapping[str, Any] = {}
        if type(cited) is dict:
            state = self.runs.charter(invocation.realm, str(cited.get("id")), tenant_id=tenant)
            found = None if state is None else state.version(str(cited.get("version")))
            stored = {} if found is None else found.body
        self.milestones.admit(
            invocation,
            stored_protocol_ref=stored.get("milestone_protocol_ref"),
            stored_task_kind=stored.get("task_kind"),
            submitted_role=raw.get("milestone_role") if type(raw) is dict else None,
        )
        root = str(invocation.context.guard.budget_root_id)
        return self.runs.admit_run(invocation.realm, raw, admitted_root=root, **common)

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
        invocation: ReadInvocation | None,
    ) -> dict[str, Any]:
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        shape = _READS[operation_id]
        try:
            # A staged result is served only once the kernel committed its attempt.
            self.runs.settle_pending(realm, tenant, now=now)
            body = self._read(realm, tenant, shape, grant, identifier, query, now, invocation)
        except RunRefusal as refusal:
            raise _refused(refusal) from None
        served: dict[str, Any] = servable(body)
        return served

    def _bindings(
        self, realm: str, tenant: str, acquisition: bool, now: datetime
    ) -> tuple[list[tuple[str, Any]], list[str]]:
        """The served bindings and, for each one current reliance invalidates now (SP-READ,
        as ``sem_c07_2`` judges it; ADR-248 §6), the omission ``invalidated:<evaluation id>``."""
        items, invalidated = [], []
        for run in self.runs.runs(realm, tenant_id=tenant):
            charter = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=tenant)
            if acquisition and (charter is None or charter.events[0].operation_id != PLAN):
                continue
            for outcome in run.outcomes:
                identifier = str(outcome.binding.ref["id"])
                items.append((identifier, outcome.binding.document()))
                reasons = self.runs.current_reliance(realm, tenant, run, outcome, now)
                if any(r.startswith("invalidated:") for r in reasons):
                    invalidated.append(f"invalidated:{identifier}")
        return items, invalidated

    def _read(
        self, realm: str, tenant: str, shape: str, grant: GrantScope, identifier: str,
        query: Mapping[str, str], now: datetime, invocation: ReadInvocation | None,
    ) -> dict[str, Any]:  # fmt: skip
        if shape in ("evaluation", "charter", "readout") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        cursor, limit, only = query_parameters(query)
        if shape in ("evaluations", "acquisition_evaluations"):
            items, invalidated = self._bindings(
                realm, tenant, shape == "acquisition_evaluations", now
            )
            pending = sum(r.state == "admitted" for r in self.runs.runs(realm, tenant_id=tenant))
            held = ([f"runs_pending:{pending}"] if pending else []) + invalidated
            return _paged(items, cursor, limit, only, grant, "EvaluationBindingPage", held)
        if shape == "charters":
            charters = [(s.charter_id, s.head.document())
                        for s in self.runs.charters(realm, tenant_id=tenant)]  # fmt: skip
            return _paged(charters, cursor, limit, only, grant, "EvaluationCharterPage", [])
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        if shape in ("charter", "charter_history"):
            charter = self.runs.charter(realm, identifier, tenant_id=tenant)
            if charter is None:
                raise CommandRefusal("absent", 404, "charter_absent")
            if shape == "charter_history":
                entries = projection.history(charter.events, grant, self.pseudonyms)
                return history_page(entries, cursor, limit, only, grant, "HistoryPage")
            state = projection.charter_state(charter, grant, self.operations, now)
            return {"state": state, "document": charter.head.document()}
        found = self.runs.evaluation(realm, identifier, tenant_id=tenant)
        if found is None:
            raise CommandRefusal("absent", 404, "evaluation_absent")
        run, outcome = found
        if shape == "evaluation_history":
            entries = projection.history(run.events, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        omissions: list[str] = []
        body: dict[str, Any] = {"document": outcome.binding.document()}
        if shape == "evaluation":
            assert invocation is not None
            omissions += self._read_guard(realm, tenant, run, invocation)
        if shape == "evaluation" and outcome.readout is not None:
            readout, reasons = self.runs.current_readout(realm, tenant, run, outcome, now)
            body["study_readout"] = readout
            omissions += reasons
        else:
            # A protocol-less result and the readout alias are re-judged too (ADR-248 §6).
            omissions += self.runs.current_reliance(realm, tenant, run, outcome, now)
        if shape == "evaluation":
            omissions.append("milestone_readout_unavailable")
        body["state"] = projection.evaluation_state(run, outcome, grant, now, omissions)
        return body

    def _read_guard(
        self, realm: str, tenant: str, run: RunState, invocation: ReadInvocation
    ) -> list[str]:
        charter = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=tenant)
        version = None if charter is None else charter.version(str(run.charter_ref["version"]))
        stored = {} if version is None else version.body
        admission = self.milestones.admit(
            invocation,
            stored_protocol_ref=stored.get("milestone_protocol_ref"),
            stored_task_kind=stored.get("task_kind"),
            submitted_role=run.request.body.get("milestone_role"),
        )
        return list(admission.pending)


def _paged(
    items: list[tuple[str, dict[str, Any]]], cursor: str | None, limit: int, only: str | None,
    grant: GrantScope, kind: str, omissions: list[str],
) -> dict[str, Any]:  # fmt: skip
    kept = [(k, d) for k, d in items if only is None or k == only]
    start = 0
    if cursor is not None:
        found = [i for i, (k, _) in enumerate(kept) if k == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = shown[-1][0] if shown and start + limit < len(kept) else None
    return page([d for _, d in shown], more, omissions, grant, kind)


def read_evaluation_runs(
    service: CommandService,
    owner: EvaluationRunsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C07 / E201-EVAL / C201-UI18 evaluation read under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, EVALUATION_RUNS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "evaluation_runs_unavailable")
    invocation = None
    if _READS[operation_id] == "evaluation":
        invocation = service.registry.read_invocation(
            operation_id,
            principal_id=context.principal_id,
            tenant_id=grant.tenant_id,
            realm=grant.realm,
            purpose=EVALUATION_RUNS_PURPOSE,
            scope=grant,
            now=now,
        )
    return owner.read(operation_id, grant, identifier, query, now, invocation)
