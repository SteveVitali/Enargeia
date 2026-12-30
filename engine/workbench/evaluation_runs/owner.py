"""The SEM-C07 charter and run owner, the E201-EVAL readout reads and the C201-UI18 plan surface.

``EvaluationRunsOwner`` installs the handlers of ``sem_c07_11`` (author a charter), ``sem_c07_12``
(revise one under its exact head), ``c201_ui18_3`` (an acquisition evaluation plan: the same
charter) and ``sem_c07_4`` (admit a run) on the shared command registry (``with_handler`` only)
under the ``evaluation runs`` purpose, so each runs after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. ``read_evaluation_runs`` serves the ten reads after the same
current-scope check.

``sem_c07_6`` (lock a readout) is MP-LOCK through the same guard, then SP-LOCK
(``EvaluationRuns.lock_readout``); ``sem_c07_7`` ends reliance on a result for good. The stored
charter, never the request, selects which of the three lock shapes is required (ADR-254). Each
served evaluation is judged on one unchanged stored state (``EvaluationRuns.judged``); an owner
that raises is unknown authority (503), and an act that recorded nothing releases its key; a list
names a row whose reliance cannot be judged (``reliance_unknown:<evaluation id>``) and still
serves the others (ADR-256).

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

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import O207
from engine.evaluation_runs import (
    EARLIER_COUNT,
    MILESTONE_PROTOCOL_KIND,
    MILESTONE_READOUT_KIND,
    MILESTONE_ROLES,
    READOUT_KIND,
    STUDY_PROTOCOL_KIND,
    ArmOutcome,
    EvaluationRuns,
    LockRequest,
    RunRefusal,
    RunState,
    act_reasons,
    check_branch,
    lock_omissions,
)
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    ReadInvocation,
    Ref,
    TargetHead,
    decode_control_input,
    decode_review_input,
)
from ..evaluation_design import MilestoneAdmission, MilestonePhases
from ..registration import GrantScope
from ..resources import (
    E201,
    actor_display,
    history_page,
    page,
    page_window,
    query_parameters,
    servable,
)
from . import projection

EVALUATION_RUNS_PURPOSE: Final = "evaluation runs"
CREATE: Final = "sem_c07_11"
REVISE: Final = "sem_c07_12"
PLAN: Final = "c201_ui18_3"
RUN: Final = "sem_c07_4"
LOCK: Final = "sem_c07_6"
INVALIDATE: Final = "sem_c07_7"
COMMANDS: Final = (CREATE, REVISE, PLAN, RUN, LOCK, INVALIDATE)
# Ending reliance spends nothing, so an exhausted root never keeps a bad result relied on.
EXHAUSTED_ROOT_COMMANDS: Final = frozenset({INVALIDATE})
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


def refused(refusal: RunRefusal) -> CommandRefusal:
    """The wire refusal of an evaluation run or method comparison refusal."""
    code, status = _SPECIFIC.get(refusal.code) or _STATUS[refusal.kind]
    errors = []
    if refusal.pointer is not None:
        errors = [FieldError(f"/input{refusal.pointer.rstrip('/')}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def tenant_of(tenant_id: str | None) -> str:
    """The grant's tenant, else 403 (D-OPS03-10)."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(path_parameters: tuple[PathParameter, ...]) -> str:
    return next((p.value for p in path_parameters if p.name == "id"), "")


def _typed_ref(reader: FieldReader, raw: object, pointer: str, schema: str, kind: str) -> Ref:
    """An exact versioned ref of the one schema and kind its contract member allows (``const``)."""
    ref = reader.ref(raw, pointer)
    if type(raw) is dict and {"schema_uri", "kind", "id"} <= raw.keys():
        if ref.version is None:
            reader.fail(f"{pointer}/version", "required")
        for member, required in (("schema_uri", schema), ("kind", kind)):
            if raw[member] != required:
                reader.fail(f"{pointer}/{member}", "const")
    return ref


def decode_lock_request(raw: Any) -> LockRequest:
    """The closed ``Input_sem_c07_6``: a ``ReviewInput``, an E201 ``EvaluationProtocolLockRequest``
    or an O207 ``MilestoneLockRequest`` (400 with every field error otherwise). The members only
    say what was sent; the stored charter decides which of the three it had to be."""
    members = frozenset(raw) if type(raw) is dict else frozenset()
    reader, at = FieldReader(), "/input"
    study, protocol, readout, role = raw, None, None, None
    if members & {"study_lock", "milestone_protocol_ref", "milestone_readout_ref", "study_role"}:
        names = ("study_lock", "milestone_protocol_ref", "milestone_readout_ref", "study_role")
        got = reader.members(raw, at, names)
        name = "milestone_protocol_ref"
        protocol = _typed_ref(reader, got.get(name), f"{at}/{name}", O207, MILESTONE_PROTOCOL_KIND)
        name = "milestone_readout_ref"
        readout = _typed_ref(reader, got.get(name), f"{at}/{name}", O207, MILESTONE_READOUT_KIND)
        role = got.get("study_role")
        if type(role) is not str or role not in MILESTONE_ROLES:
            reader.fail(f"{at}/study_role", "enum")
        reader.done("lock_request_shape")
        study, at = got["study_lock"], f"{at}/study_lock"
    elif not members & {"review", "study_protocol_ref", "study_readout_ref"}:
        return LockRequest(review_body(raw, at))
    got = reader.members(study, at, ("review", "study_protocol_ref", "study_readout_ref"))
    cited = [
        _typed_ref(reader, got.get(name), f"{at}/{name}", E201, kind)
        for name, kind in (
            ("study_protocol_ref", STUDY_PROTOCOL_KIND),
            ("study_readout_ref", READOUT_KIND),
        )
    ]
    reader.done("lock_request_shape")
    return LockRequest(
        review_body(got["review"], f"{at}/review"), cited[0].wire(), cited[1].wire(),
        None if protocol is None else protocol.wire(),
        None if readout is None else readout.wire(), role,
    )  # fmt: skip


def review_body(raw: Any, pointer: str) -> dict[str, Any]:
    """The closed E201 ``ReviewInput`` as its exact wire members (400 with every field error)."""
    review = decode_review_input(raw, pointer)
    return {
        "candidate_ref": review.candidate_ref.wire(),
        "decision": review.decision,
        "rubric_ref": review.rubric_ref.wire(),
        "readout_refs": [r.wire() for r in review.readout_refs],
        "impact_ref": review.impact_ref.wire(),
        "remaining_obligation_refs": [r.wire() for r in review.remaining_obligation_refs],
    }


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
            registry = registry.with_handler(
                operation_id,
                handler,
                purpose=EVALUATION_RUNS_PURPOSE,
                accepts_exhausted_root=operation_id in EXHAUSTED_ROOT_COMMANDS,
                stored_subject=self._run_author if operation_id == LOCK else None,
            )
        return registry

    def _run_author(
        self, realm: str, tenant_id: str | None, path_parameters: tuple[PathParameter, ...]
    ) -> str:
        """The stored author of the evaluation's run, whom the shared protocol refuses as its
        locker; the registry then bars every other recorded author."""
        found = self.runs.evaluation(
            realm, _identifier(path_parameters), tenant_id=tenant_of(tenant_id)
        )
        if found is None:
            raise CommandRefusal("absent", 404, "evaluation_absent")
        return found[0].request.author_id

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The charter's current head for a revision; for a lock or invalidation the evaluation's
        (it changes with either act), naming its exact binding and latest readout."""
        if scope.tenant_id is None:
            return None
        if operation_id in (LOCK, INVALIDATE):
            found = self.runs.evaluation(
                scope.realm, _identifier(path_parameters), tenant_id=scope.tenant_id
            )
            if found is None:
                return None
            return TargetHead(
                projection.evaluation_etag(found[1]), projection.evaluation_heads(found[1])
            )
        if operation_id != REVISE:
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
            tenant = tenant_of(invocation.tenant_id)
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
                if operation_id in (LOCK, INVALIDATE):
                    act = self._lock if operation_id == LOCK else self._invalidate
                    outcome = self._act(act, invocation, tenant, common)
                    refs = projection.evaluation_heads(outcome)
                    acted = Progress(1, 1, "evaluation act", None)
                    return OwnerResult(refs[0], None, "succeeded", acted, refs, audit)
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
                raise refused(refusal) from None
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
        self._guarded(
            invocation,
            stored_protocol_ref=stored.get("milestone_protocol_ref"),
            stored_task_kind=stored.get("task_kind"),
            submitted_role=raw.get("milestone_role") if type(raw) is dict else None,
        )
        root = str(invocation.context.guard.budget_root_id)
        return self.runs.admit_run(invocation.realm, raw, admitted_root=root, **common)

    def _act(
        self, act: Callable[[Invocation, str, str, dict[str, Any]], ArmOutcome],
        invocation: Invocation, tenant: str, common: dict[str, Any],
    ) -> ArmOutcome:  # fmt: skip
        """One lock or invalidation. An untyped failure that recorded nothing had no effect: it is
        a typed 503, which releases the key (its outcome is known); one after the act was
        recorded stays unknown until its lookup."""
        identifier = _identifier(invocation.path_parameters)
        try:
            return act(invocation, identifier, tenant, common)
        except (CommandRefusal, RunRefusal):
            raise
        except Exception:
            if self.runs.act_recorded(
                invocation.realm, identifier, tenant_id=tenant, command_id=invocation.command_id
            ):
                raise
            raise refused(RunRefusal("unavailable", "evaluation_authority_unknown")) from None

    def _lock(
        self, invocation: Invocation, identifier: str, tenant: str, common: dict[str, Any]
    ) -> ArmOutcome:
        """MP-LOCK then SP-LOCK. The stored run and charter select the branch and are what the
        one BR-PROOF guard is given; the registry judges every rule again as it records."""
        request = decode_lock_request(invocation.input)
        found = self.runs.evaluation(invocation.realm, identifier, tenant_id=tenant)
        if found is None:
            raise CommandRefusal("absent", 404, "evaluation_absent")
        run = found[0]
        stored = self._stored_charter(invocation.realm, tenant, run)
        check_branch(request, stored, run)
        admission = self._guarded(
            invocation,
            stored_protocol_ref=stored.get("milestone_protocol_ref"),
            stored_task_kind=stored.get("task_kind"),
            submitted_role=request.study_role,
            stored_run_admitted_at=run.request.at,
        )
        root = str(invocation.context.guard.budget_root_id)
        return self.runs.lock_readout(
            invocation.realm, identifier, request, admitted_root=root,
            reason=invocation.context.reason, pending=admission.pending, **common,
        )[1]  # fmt: skip

    def _invalidate(
        self, invocation: Invocation, identifier: str, tenant: str, common: dict[str, Any]
    ) -> ArmOutcome:
        control = decode_control_input(invocation.input)
        checkpoint = control.checkpoint_ref
        body = {
            "target_ref": control.target_ref.wire(),
            "checkpoint_ref": None if checkpoint is None else checkpoint.wire(),
            "basis_refs": [r.wire() for r in control.basis_refs],
        }
        root = str(invocation.context.guard.budget_root_id)
        return self.runs.invalidate(
            invocation.realm, identifier, body, reason=invocation.context.reason,
            admitted_root=root, **common,
        )[1]  # fmt: skip

    def _stored_charter(self, realm: str, tenant: str, run: RunState) -> Mapping[str, Any]:
        """The exact charter version the stored run is bound to."""
        charter = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=tenant)
        version = None if charter is None else charter.version(str(run.charter_ref["version"]))
        return {} if version is None else version.body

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
        realm, tenant = grant.realm, tenant_of(grant.tenant_id)
        shape = _READS[operation_id]
        try:
            # A staged result is served only once the kernel committed its attempt.
            self.runs.settle_pending(realm, tenant, now=now)
            body = self._read(realm, tenant, shape, grant, identifier, query, now, invocation)
        except RunRefusal as refusal:
            raise refused(refusal) from None
        served: dict[str, Any] = servable(body)
        return served

    def _bindings(
        self, realm: str, tenant: str, acquisition: bool, now: datetime
    ) -> tuple[list[tuple[str, Any]], list[str]]:
        """The served bindings and, for each one current reliance invalidates now (SP-READ,
        as ``sem_c07_2`` judges it; ADR-248 §6), the omission ``invalidated:<evaluation id>``; one
        whose reliance an owner cannot answer is ``reliance_unknown:<evaluation id>``: its own
        row's state, never the list's (ADR-256 §8); one whose lock an earlier rule of independent
        groups counted is ``lock_counted_by_earlier_rule:<evaluation id>`` (ADR-264 §2)."""
        items, named = [], []
        for run in self.runs.runs(realm, tenant_id=tenant):
            charter = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=tenant)
            if acquisition and (charter is None or charter.events[0].operation_id != PLAN):
                continue
            for outcome in run.outcomes:
                identifier = str(outcome.binding.ref["id"])
                items.append((identifier, outcome.binding.document()))
                try:
                    reasons = self.runs.current_reliance(realm, tenant, run, outcome, now)
                except RunRefusal as refusal:
                    if refusal.kind != "unavailable":
                        raise
                    named.append(f"reliance_unknown:{identifier}")
                    continue
                if any(r.startswith("invalidated:") for r in reasons):
                    named.append(f"invalidated:{identifier}")
                if any(r.startswith(EARLIER_COUNT) for r in reasons):
                    named.append(f"{EARLIER_COUNT}{identifier}")
        return items, named

    def _read(
        self, realm: str, tenant: str, shape: str, grant: GrantScope, identifier: str,
        query: Mapping[str, str], now: datetime, invocation: ReadInvocation | None,
    ) -> dict[str, Any]:  # fmt: skip
        if shape in ("evaluation", "charter", "readout") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        cursor, limit, only = query_parameters(query)
        if shape in ("evaluations", "acquisition_evaluations"):
            items, named = self._bindings(realm, tenant, shape == "acquisition_evaluations", now)
            pending = sum(r.state == "admitted" for r in self.runs.runs(realm, tenant_id=tenant))
            held = ([f"runs_pending:{pending}"] if pending else []) + named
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
        run = found[0]
        if shape == "evaluation_history":
            events = [e for e in run.events if e.evaluation_id in (None, identifier)]
            entries = projection.history(events, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        guarded: list[str] = []
        if shape == "evaluation":
            assert invocation is not None
            guarded = self._read_guard(realm, tenant, run, invocation)
        judged = self.runs.judged(
            realm, identifier, tenant_id=tenant, actor=grant.principal_id, now=now
        )
        run, outcome = judged.run, judged.outcome
        body: dict[str, Any] = {"document": outcome.binding.document()}
        if shape == "evaluation" and judged.readout is not None:
            readout = dict(judged.readout)
            if readout["locked_by"] is not None:
                readout["locked_by"] = actor_display(readout["locked_by"], grant, self.pseudonyms)
            body["study_readout"] = readout
        # A protocol-less result and the readout alias are re-judged too (ADR-248 §6).
        omissions = [*guarded, *judged.reasons]
        if shape == "evaluation":
            omissions.append("milestone_readout_unavailable")
        omissions += [*lock_omissions(outcome, judged.reasons), *act_reasons(outcome)]
        blocked = judged.lock_blocker or self._chain_blocked(realm, tenant, run)
        body["state"] = projection.evaluation_state(
            run, outcome, grant, now, omissions, self.operations, blocked
        )
        return body

    def _guarded(
        self, invocation: Invocation | ReadInvocation, **stored: Any
    ) -> MilestoneAdmission:
        """The BR-PROOF guard. It records nothing, so an owner it asks that raises is unknown
        authority (503), never an unknown outcome."""
        try:
            return self.milestones.admit(invocation, **stored)
        except CommandRefusal:
            raise
        except Exception:
            raise refused(RunRefusal("unavailable", "milestone_authority_unknown")) from None

    def _read_guard(
        self, realm: str, tenant: str, run: RunState, invocation: ReadInvocation
    ) -> list[str]:
        stored = self._stored_charter(realm, tenant, run)
        admission = self._guarded(
            invocation,
            stored_protocol_ref=stored.get("milestone_protocol_ref"),
            stored_task_kind=stored.get("task_kind"),
            submitted_role=run.request.body.get("milestone_role"),
        )
        return list(admission.pending)

    def _chain_blocked(self, realm: str, tenant: str, run: RunState) -> str | None:
        """Why no reader could lock a milestone-bound evaluation now, whatever the registry says
        (shown, never relied on)."""
        if self.milestones.role_chain is not None:
            return None
        bound = self._stored_charter(realm, tenant, run).get("milestone_protocol_ref")
        return None if bound is None else "milestone_role_chain_unavailable"


def _paged(
    items: list[tuple[str, dict[str, Any]]], cursor: str | None, limit: int, only: str | None,
    grant: GrantScope, kind: str, omissions: list[str],
) -> dict[str, Any]:  # fmt: skip
    documents = dict(items)
    shown, more = page_window(list(documents), cursor, limit, only)
    return page([documents[key] for key in shown], more, omissions, grant, kind)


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
