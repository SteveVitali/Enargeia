"""The C201-UI08 refresh schedule, C201-UI09 run and C201-UI11 evidence owner on the shared
protocol.

``AcquisitionOwner`` installs the handlers of ``c201_ui08_4`` (create a refresh schedule),
``c201_ui08_5`` (revise it at its exact head), ``c201_ui08_6``/``7`` (pause, resume),
``c201_ui08_8`` (run now), ``c201_ui09_8``/``9``/``10`` (cancel, resume, retry a run),
``c201_ui11_5`` (propose a replay plan) and ``c201_ui11_6`` (propose a retention action) on the
shared command registry (``with_handler`` only), each under the ``source acquisition`` purpose, so
every one runs after the shared protocol's admission, idempotency, scope, policy-epoch,
control-generation and budget-root checks and the browser and API clients reach the same
handler. ``read_acquisition`` serves the fourteen reads after the same current-scope check.

Each handler decodes its closed E201 input (malformed: 400 with every field pointer) and hands it,
with the caller's realm and server-derived principal and tenant, to ``engine.acquisition``, whose
refusal comes before any change: absent 404 (another tenant's record is absent), forbidden 403,
stale head 409, invalid meaning 422, a refused budget or origin 429, unknown current authority
503. A schedule's budget root must be the guard's root, and every run control names the run's
own root; a pause or a cancellation (``EXHAUSTED_ROOT_COMMANDS``) is admitted when that root is
recorded but exhausted (they stop spending; ADR-128 §1 as read by ADR-152). A run's attempts are
admitted as kernel jobs through ``jobs`` (the kernel bridge); without one, run now, resume and
retry are a typed 503 before anything is planned or changed. The admission is the library's
``admit`` callback: run now, resume and retry change nothing (no run, no reopened partition, no
charged retry, no triggered slot) unless the kernel admits the attempt; a refused admission is
the kernel's typed refusal (ADR-153 §9). ``tick`` (the refresh wake-up) admits each due slot's
first attempt the same way and continues every run whose last attempt ended with work left, no
earlier than its ``Retry-After``.

Nothing is connected in the shipped runtime (``Runtime.acquisition`` is ``None``): every
UI08/UI09/UI11 route refuses with a typed 503 (ADR-152).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final, Protocol

from engine.acquisition import (
    EVIDENCE_KIND,
    MAX_SCHEDULE_SECONDS,
    REPLAY_KIND,
    RETENTION_KIND,
    RUN_KIND,
    SCHEDULE_KIND,
    SCHEMA_OF,
    AcquisitionRefusal,
    AcquisitionRuns,
    RefreshSchedules,
    RunView,
    ScheduleInput,
    ScheduleVersion,
    SlotRecord,
)
from engine.native_contracts import STREAM_KIND, STREAM_SCHEMA
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from . import projection

ACQUISITION_PURPOSE: Final = "source acquisition"
READS: Final = (
    "c201_ui08_1",
    "c201_ui08_2",
    "c201_ui08_3",
    "c201_ui09_1",
    "c201_ui09_2",
    "c201_ui09_3",
    "c201_ui09_4",
    "c201_ui09_5",
    "c201_ui09_6",
    "c201_ui09_7",
    "c201_ui11_1",
    "c201_ui11_2",
    "c201_ui11_3",
    "c201_ui11_4",
)
COMMANDS: Final = (
    "c201_ui08_4",
    "c201_ui08_5",
    "c201_ui08_6",
    "c201_ui08_7",
    "c201_ui08_8",
    "c201_ui09_8",
    "c201_ui09_9",
    "c201_ui09_10",
    "c201_ui11_5",
    "c201_ui11_6",
)
SCHEDULE_HEAD_OPERATIONS: Final = frozenset(
    {"c201_ui08_5", "c201_ui08_6", "c201_ui08_7", "c201_ui08_8"}
)
RUN_HEAD_OPERATIONS: Final = frozenset({"c201_ui09_8", "c201_ui09_9", "c201_ui09_10"})
# The controls that stop spending and charge nothing: admitted under the record's own root when
# that root is recorded but exhausted (ADR-128 §1, read for acquisition by ADR-152).
EXHAUSTED_ROOT_COMMANDS: Final = ("c201_ui08_6", "c201_ui09_8")
SCHEDULE_MEMBERS: Final = (
    "stream_ref",
    "interval_seconds",
    "start_at",
    "coalesce_missed",
    "max_lag_seconds",
    "budget_root_id",
    "expected_previous",
)
REPLAY_MEMBERS: Final = (
    "input_manifest_ref",
    "program_refs",
    "resolution_ref",
    "mode",
    "comparison_query_refs",
    "output_retention_ref",
    "max_output_rows",
    "engine_delivery_ref",
)
REPLAY_MODES: Final = (
    "retained_native",
    "retained_projection",
    "recomputed_history",
    "as_delivered_comparison",
)
# Replay modes whose owner (a semantic program or a strict D201 delivery) is not connected.
REPLAY_OWNERLESS: Final = frozenset({"recomputed_history", "as_delivered_comparison"})
DISPOSITION_MEMBERS: Final = (
    "target_refs",
    "disposition",
    "legal_basis_refs",
    "copy_manifest_ref",
    "impact_ref",
    "barrier_ref",
    "deadline",
    "residual_policy",
    "conflicting_hold_refs",
    "approval_refs",
)
DISPOSITIONS: Final = ("retain", "restrict", "delete", "rebuild")
RESIDUALS: Final = ("permitted_subject_receipt", "coarse_only", "no_residual")
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
    "exhausted": ("budget_exhausted", 429),
}


class RunJobs(Protocol):
    """The kernel bridge: admits a run's attempt ``ordinal`` as a kernel job (its job ID)."""

    def register(self, realm: str, run_id: str, ordinal: int, authority_ref: str) -> str: ...


def _refused(refusal: AcquisitionRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    return CommandRefusal(code, status, refusal.code)


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _identifier(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _exact(value: Ref, kind: str, identifier: str | None, code: str) -> tuple[str, str, str]:
    """The exact ``(id, version, digest)`` a control names, of ``kind`` (422 otherwise)."""
    if (
        value.version is None
        or value.digest is None
        or value.kind != kind
        or value.schema_uri != SCHEMA_OF[kind]
    ):
        raise CommandRefusal("invalid_semantics", 422, f"{code}_not_exact")
    if identifier is not None and value.id != identifier:
        raise CommandRefusal("invalid_semantics", 422, f"{code}_differs")
    return (value.id, value.version, value.digest)


_DATE_TIME: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,9})?([Zz]|[+-][0-9]{2}:[0-9]{2})"
)


def parse_instant(text: str) -> datetime:
    """An RFC 3339 ``date-time`` with its offset (``ValueError`` otherwise; ``-00:00``, the
    unknown local offset, is no actual instant)."""
    if not _DATE_TIME.fullmatch(text) or text.endswith("-00:00"):
        raise ValueError("not an RFC 3339 date-time")
    moment = datetime.fromisoformat(text.upper().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("no offset")
    return moment


def decode_schedule(plain: object) -> ScheduleInput:
    """A closed E201 ``ScheduleDraft`` at ``/input`` (400 with every field error)."""
    reader = FieldReader()
    got = reader.members(plain, "/input", SCHEDULE_MEMBERS)
    stream = reader.ref(got.get("stream_ref"), "/input/stream_ref")
    interval = got.get("interval_seconds")
    if "interval_seconds" in got and (type(interval) is not int or interval < 60):
        reader.fail("/input/interval_seconds", "minimum")
    elif type(interval) is int and interval > MAX_SCHEDULE_SECONDS:
        reader.fail("/input/interval_seconds", "maximum")
    lag = got.get("max_lag_seconds")
    if "max_lag_seconds" in got and (type(lag) is not int or lag < 0):
        reader.fail("/input/max_lag_seconds", "minimum")
    elif type(lag) is int and lag > MAX_SCHEDULE_SECONDS:
        reader.fail("/input/max_lag_seconds", "maximum")
    if "coalesce_missed" in got and got["coalesce_missed"] is not True:
        reader.fail("/input/coalesce_missed", "const")
    root = reader.text(got.get("budget_root_id"), "/input/budget_root_id", 256)
    start_at = None
    raw_start = got.get("start_at")
    if type(raw_start) is not str:
        if "start_at" in got:
            reader.fail("/input/start_at", "type")
    else:
        try:
            start_at = parse_instant(raw_start)
        except ValueError:
            reader.fail("/input/start_at", "format")
    previous_raw = got.get("expected_previous")
    previous = (
        None if previous_raw is None else reader.ref(previous_raw, "/input/expected_previous")
    )
    reader.done("schedule_draft_shape")
    if (
        stream.version is None
        or stream.digest is None
        or stream.kind != STREAM_KIND
        or (stream.schema_uri != STREAM_SCHEMA)
    ):
        raise CommandRefusal("invalid_semantics", 422, "stream_ref_not_exact")
    expected = (
        None if previous is None else _exact(previous, SCHEDULE_KIND, None, "expected_previous")
    )
    if start_at is None or type(interval) is not int or type(lag) is not int:
        raise CommandRefusal("invalid_request", 400, "schedule_draft_shape")
    return ScheduleInput(
        stream={
            "kind": stream.kind,
            "id": stream.id,
            "version": stream.version,
            "digest": stream.digest,
        },
        interval_seconds=interval,
        start_at=start_at,
        max_lag_seconds=lag,
        budget_root_id=root,
        expected_previous=expected,
        body=dict(plain),  # type: ignore[call-overload]
    )


def _decode_refs(reader: Any, got: Mapping[str, Any], names: Sequence[str]) -> None:
    for name in names:
        if name in got:
            reader.refs(got[name], f"/input/{name}")


def decode_replay(plain: object) -> tuple[Ref, str]:
    """A closed E201 ``ReplayRequest`` at ``/input``: its input manifest and mode."""
    reader = FieldReader()
    names = (
        REPLAY_MEMBERS
        if type(plain) is dict and "engine_delivery_ref" in plain
        else (REPLAY_MEMBERS[:-1])
    )
    got = reader.members(plain, "/input", names)
    manifest = reader.ref(got.get("input_manifest_ref"), "/input/input_manifest_ref")
    reader.ref(got.get("resolution_ref"), "/input/resolution_ref")
    reader.ref(got.get("output_retention_ref"), "/input/output_retention_ref")
    _decode_refs(reader, got, ("program_refs", "comparison_query_refs"))
    mode = got.get("mode")
    if "mode" in got and mode not in REPLAY_MODES:
        reader.fail("/input/mode", "enum")
    rows = got.get("max_output_rows")
    if "max_output_rows" in got and (type(rows) is not int or not 1 <= rows <= 1_000_000):
        reader.fail("/input/max_output_rows", "range")
    delivery = got.get("engine_delivery_ref")
    if mode == "as_delivered_comparison" and delivery is None:
        reader.fail("/input/engine_delivery_ref", "required")
    if mode != "as_delivered_comparison" and delivery is not None:
        reader.fail("/input/engine_delivery_ref", "const")
    reader.done("replay_request_shape")
    return manifest, str(mode)


def decode_disposition(plain: object) -> tuple[tuple[Ref, ...], str]:
    """A closed E201 ``DispositionRequest`` at ``/input``: its targets and disposition."""
    reader = FieldReader()
    got = reader.members(plain, "/input", DISPOSITION_MEMBERS)
    targets = reader.refs(got.get("target_refs"), "/input/target_refs")
    _decode_refs(reader, got, ("legal_basis_refs", "conflicting_hold_refs", "approval_refs"))
    for name in ("copy_manifest_ref", "impact_ref", "barrier_ref"):
        reader.ref(got.get(name), f"/input/{name}")
    disposition = got.get("disposition")
    if "disposition" in got and disposition not in DISPOSITIONS:
        reader.fail("/input/disposition", "enum")
    if "residual_policy" in got and got["residual_policy"] not in RESIDUALS:
        reader.fail("/input/residual_policy", "enum")
    deadline = got.get("deadline")
    try:
        if type(deadline) is not str:
            raise ValueError(deadline)
        parse_instant(deadline)
    except ValueError:
        if "deadline" in got:
            reader.fail("/input/deadline", "format")
    reader.done("disposition_request_shape")
    if not targets:
        raise CommandRefusal("invalid_semantics", 422, "target_refs_empty")
    return targets, str(disposition)


class AcquisitionOwner:
    """The owner of the C201-UI08/UI09/UI11 handlers and reads (module docstring)."""

    def __init__(
        self,
        schedules: RefreshSchedules,
        runs: AcquisitionRuns,
        operations: Catalog,
        jobs: RunJobs | None = None,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.schedules = schedules
        self.runs = runs
        self.operations = operations
        self.jobs = jobs
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's command handlers, each under the acquisition purpose
        only; pause and cancel accept the record's own exhausted root."""
        handlers: dict[str, CommandHandler] = {
            "c201_ui08_4": self.create_schedule,
            "c201_ui08_5": self.revise_schedule,
            "c201_ui08_6": self.control_schedule,
            "c201_ui08_7": self.control_schedule,
            "c201_ui08_8": self.run_now,
            "c201_ui09_8": self.cancel_run,
            "c201_ui09_9": self.resume_run,
            "c201_ui09_10": self.retry_run,
            "c201_ui11_5": self.propose_replay,
            "c201_ui11_6": self.propose_retention,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id,
                handlers[operation_id],
                purpose=ACQUISITION_PURPOSE,
                accepts_exhausted_root=operation_id in EXHAUSTED_ROOT_COMMANDS,
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The schedule's or run's current transport head for an item command."""
        names = {p.name: p.value for p in path_parameters}
        identifier = names.get("id", "")
        tenant = scope.tenant_id
        if tenant is None:
            return None
        if operation_id in SCHEDULE_HEAD_OPERATIONS:
            state = self.schedules.schedule(scope.realm, identifier, tenant_id=tenant)
            if state is None:
                return None
            return TargetHead(state.etag, (projection.schedule_ref(state.head),))
        if operation_id in RUN_HEAD_OPERATIONS:
            run = self.runs.run(scope.realm, identifier, tenant_id=tenant)
            if run is None:
                return None
            return TargetHead(run.etag, (projection.run_ref(run),))
        return None

    # --- schedule commands ------------------------------------------------------------------

    def create_schedule(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui08_4``: a new refresh schedule from a closed E201 ``ScheduleDraft``."""
        tenant = _tenant(invocation)
        given = decode_schedule(invocation.input)
        self._same_root(invocation, given.budget_root_id)
        try:
            version = self.schedules.create(
                invocation.realm,
                given,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.schedule_ref(version)
        return self._result(invocation, result, (result,), "schedule version")

    def revise_schedule(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui08_5``: a revision whose ``expected_previous`` is the exact current head."""
        tenant = _tenant(invocation)
        given = decode_schedule(invocation.input)
        self._same_root(invocation, given.budget_root_id)
        if given.expected_previous is None:
            raise CommandRefusal("invalid_semantics", 422, "expected_previous_required")
        if given.expected_previous[0] != _identifier(invocation):
            raise CommandRefusal("invalid_semantics", 422, "expected_previous_differs")
        try:
            version = self.schedules.revise(
                invocation.realm,
                _identifier(invocation),
                given,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.schedule_ref(version)
        return self._result(invocation, result, (result,), "schedule version")

    def control_schedule(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui08_6``/``7``: pause or resume at the exact head."""
        tenant = _tenant(invocation)
        control = decode_control_input(invocation.input)
        identifier = _identifier(invocation)
        target = _exact(control.target_ref, SCHEDULE_KIND, identifier, "schedule_ref")
        self._schedule_root(invocation, identifier, tenant)
        action = "pause" if invocation.operation_id == "c201_ui08_6" else "resume"
        try:
            state = self.schedules.control(
                invocation.realm,
                identifier,
                action,
                target,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
                basis=tuple(r.wire() for r in control.basis_refs),
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.schedule_ref(state.head)
        return self._result(invocation, result, (result,), f"schedule {action}")

    def run_now(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui08_8``: plan one run of the schedule's stream outside the cadence and admit
        its first attempt as a kernel job (nothing is triggered or planned unless admitted)."""
        tenant = _tenant(invocation)
        control = decode_control_input(invocation.input)
        identifier = _identifier(invocation)
        target = _exact(control.target_ref, SCHEDULE_KIND, identifier, "schedule_ref")
        self._schedule_root(invocation, identifier, tenant)
        jobs = self._jobs()
        admitted: list[str] = []
        try:
            slot = self.schedules.run_now(
                invocation.realm,
                identifier,
                target,
                self._starter(
                    invocation.realm,
                    tenant,
                    invocation.principal_id,
                    invocation.command_id,
                    invocation.now,
                    jobs,
                    lambda _slot: invocation.command_id,
                    admitted,
                ),
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        run = self._run(invocation.realm, str(slot.run_id), tenant)
        return self._job_result(invocation, run, self._job_of(run, admitted))

    def tick(self, realm: str, tenant_id: str, actor: str, now: datetime) -> tuple[str, ...]:
        """Trigger every due refresh slot of the tenant and admit each run's first attempt, then
        continue every run whose last attempt ended with work left (the refresh scheduler's
        wake-up; not a route). A refused admission leaves the slot pending, or the run due.
        Returns the admitted job IDs."""
        jobs = self._jobs()
        admitted: list[str] = []
        self.schedules.tick(
            realm,
            now,
            self._starter(
                realm,
                tenant_id,
                actor,
                "tick",
                now,
                jobs,
                lambda slot: f"refresh:{slot.identity}",
                admitted,
            ),
            tenant_id=tenant_id,
        )
        for view in self.runs.continuations(realm, tenant_id=tenant_id, now=now):
            got: list[str] = []
            try:
                self.runs.continue_run(
                    realm,
                    view.run_id,
                    now,
                    self._admission(jobs, realm, f"continue:{view.run_id}", got),
                    tenant_id=tenant_id,
                )
            except AcquisitionRefusal:
                continue  # still due: asked again on the next tick
            admitted += got
        return tuple(admitted)

    @staticmethod
    def _admission(
        jobs: RunJobs, realm: str, authority: str, admitted: list[str]
    ) -> Callable[[RunView], str]:
        """The library's ``admit``: the run's next attempt as a kernel job (its ordinal follows
        the run's admitted jobs), recorded in ``admitted``."""

        def admit(view: RunView) -> str:
            job = jobs.register(realm, view.run_id, len(view.job_ids) + 1, authority)
            admitted.append(job)
            return job

        return admit

    def _starter(
        self,
        realm: str,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        jobs: RunJobs,
        authority: Callable[[SlotRecord], str],
        admitted: list[str],
    ) -> Callable[[ScheduleVersion, SlotRecord], str]:
        def start(version: ScheduleVersion, slot: SlotRecord) -> str:
            given = version.given
            stream = given.stream
            record = self.runs.contracts.record(realm, str(stream["id"]), tenant_id=tenant_id)
            expected = None if record is None else record.head.ref
            if expected is not None and (expected.version, expected.digest) != (
                stream["version"],
                stream["digest"],
            ):
                raise AcquisitionRefusal("conflict", "stream_not_head")
            run = self.runs.plan_run(
                realm,
                str(stream["id"]),
                tenant_id=tenant_id,
                budget_root_id=given.budget_root_id,
                actor=actor,
                command_id=command_id,
                now=now,
                trigger=slot.identity,
                schedule_id=version.schedule_id,
                expected=expected,
                admit=self._admission(jobs, realm, authority(slot), admitted),
            )
            return run.run_id

        return start

    # --- run commands -----------------------------------------------------------------------

    def cancel_run(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui09_8``: cancel at the exact plan; its next commit is refused."""
        tenant, identifier, target, control = self._run_control(invocation)
        try:
            run = self.runs.cancel(
                invocation.realm,
                identifier,
                target,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
                basis=tuple(r.wire() for r in control.basis_refs),
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.run_ref(run)
        return self._result(invocation, result, (result,), "run cancel")

    def resume_run(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui09_9``: continue from the checkpoints when every binding holds."""
        tenant, identifier, target, control = self._run_control(invocation)
        jobs = self._jobs()
        checkpoint = None if control.checkpoint_ref is None else control.checkpoint_ref.id
        admitted: list[str] = []
        try:
            run = self.runs.resume(
                invocation.realm,
                identifier,
                target,
                checkpoint,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
                basis=tuple(r.wire() for r in control.basis_refs),
                admit=self._admission(jobs, invocation.realm, invocation.command_id, admitted),
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        return self._job_result(invocation, run, self._job_of(run, admitted))

    def retry_run(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui09_10``: a bounded new attempt of the failed partitions, same identity."""
        tenant, identifier, target, control = self._run_control(invocation)
        jobs = self._jobs()
        admitted: list[str] = []
        try:
            run = self.runs.retry(
                invocation.realm,
                identifier,
                target,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
                basis=tuple(r.wire() for r in control.basis_refs),
                admit=self._admission(jobs, invocation.realm, invocation.command_id, admitted),
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        return self._job_result(invocation, run, self._job_of(run, admitted))

    def _run_control(self, invocation: Invocation) -> tuple[str, str, tuple[str, str, str], Any]:
        tenant = _tenant(invocation)
        control = decode_control_input(invocation.input)
        identifier = _identifier(invocation)
        target = _exact(control.target_ref, RUN_KIND, identifier, "run_ref")
        run = self.runs.run(invocation.realm, identifier, tenant_id=tenant)
        if run is not None and run.budget_root_id != invocation.context.guard.budget_root_id:
            raise CommandRefusal("invalid_semantics", 422, "budget_root_differs")
        if control.checkpoint_ref is not None and (
            control.checkpoint_ref.kind != "Checkpoint"
            or control.checkpoint_ref.schema_uri != SCHEMA_OF["Checkpoint"]
        ):
            raise CommandRefusal("invalid_semantics", 422, "checkpoint_ref_not_a_checkpoint")
        return tenant, identifier, target, control

    # --- evidence commands ------------------------------------------------------------------

    def propose_replay(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui11_5``: an immutable replay-plan proposal over retained evidence."""
        tenant = _tenant(invocation)
        manifest, mode = decode_replay(invocation.input)
        if mode in REPLAY_OWNERLESS:
            raise CommandRefusal("dependency_unavailable", 503, "replay_mode_owner_unavailable")
        targets = self._evidence_targets(invocation.realm, tenant, (manifest,))
        return self._propose(invocation, tenant, REPLAY_KIND, targets)

    def propose_retention(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui11_6``: an immutable retention-action proposal (nothing is deleted here)."""
        tenant = _tenant(invocation)
        refs, _ = decode_disposition(invocation.input)
        targets = self._evidence_targets(invocation.realm, tenant, refs)
        return self._propose(invocation, tenant, RETENTION_KIND, targets)

    def _evidence_targets(self, realm: str, tenant: str, refs: Sequence[Ref]) -> tuple[str, ...]:
        """The exact evidence objects named (a run names all of its own; 422 for any other
        kind, 404 for one the tenant does not hold)."""
        found: list[str] = []
        for ref in refs:
            if ref.kind == RUN_KIND and ref.schema_uri == SCHEMA_OF[RUN_KIND]:
                run = self.runs.run(realm, ref.id, tenant_id=tenant)
                if run is None:
                    raise CommandRefusal("absent", 404, "run_absent")
                if (ref.version, ref.digest) != ("1", run.digest):
                    raise CommandRefusal("conflict", 409, "run_ref_differs")
                found += [
                    e.evidence_id
                    for e in self.runs.evidence_list(realm, tenant_id=tenant)
                    if e.run_id == run.run_id
                ]
                continue
            if ref.kind != EVIDENCE_KIND or ref.schema_uri != SCHEMA_OF[EVIDENCE_KIND]:
                raise CommandRefusal("invalid_semantics", 422, "target_not_evidence")
            evidence = self.runs.evidence(realm, ref.id, tenant_id=tenant)
            if evidence is None:
                raise CommandRefusal("absent", 404, "evidence_absent")
            if ref.digest is not None and ref.digest != projection.evidence_ref(evidence).digest:
                raise CommandRefusal("conflict", 409, "evidence_ref_differs")
            found.append(evidence.evidence_id)
        if not found:
            raise CommandRefusal("invalid_semantics", 422, "no_retained_evidence")
        return tuple(dict.fromkeys(found))

    def _propose(
        self, invocation: Invocation, tenant: str, kind: str, targets: tuple[str, ...]
    ) -> OwnerResult:
        try:
            proposal = self.runs.propose(
                invocation.realm,
                kind,
                invocation.input,
                targets,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=tenant,
            )
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        result = Ref(SCHEMA_OF[kind], kind, proposal.proposal_id)
        return OwnerResult(
            target_ref=result,
            job_id=None,
            # The proposal is recorded either way; one over unretained evidence is blocked.
            producer_state="succeeded" if proposal.state == "requested" else "blocked",
            progress=Progress(1, 1, f"{kind} {proposal.state}", None),
            result_refs=(result,),
            audit_ref=_audit(invocation),
        )

    # --- helpers ----------------------------------------------------------------------------

    def _jobs(self) -> RunJobs:
        if self.jobs is None:
            raise CommandRefusal("dependency_unavailable", 503, "run_jobs_unavailable")
        return self.jobs

    def _run(self, realm: str, run_id: str, tenant: str) -> RunView:
        run = self.runs.run(realm, run_id, tenant_id=tenant)
        if run is None:  # just planned under the same tenant: never absent
            raise CommandRefusal("outcome_unknown", 503, "run_unreadable")
        return run

    @staticmethod
    def _job_of(run: RunView, admitted: Sequence[str]) -> str:
        """The job this command admitted, or (the same command again) the run's latest one."""
        if admitted:
            return admitted[-1]
        if run.job_ids:
            return run.job_ids[-1]
        raise CommandRefusal("outcome_unknown", 503, "run_job_unknown")

    def _job_result(self, invocation: Invocation, run: RunView, job: str) -> OwnerResult:
        head = projection.run_ref(run)
        return OwnerResult(
            target_ref=head,
            job_id=job,
            producer_state="ready",
            progress=Progress(0, None, "pages", None),
            result_refs=(head,),
            audit_ref=_audit(invocation),
        )

    @staticmethod
    def _same_root(invocation: Invocation, root: str) -> None:
        if root != invocation.context.guard.budget_root_id:
            raise CommandRefusal("invalid_semantics", 422, "budget_root_differs")

    def _schedule_root(self, invocation: Invocation, identifier: str, tenant: str) -> None:
        state = self.schedules.schedule(invocation.realm, identifier, tenant_id=tenant)
        if state is not None:
            self._same_root(invocation, state.head.given.budget_root_id)

    @staticmethod
    def _result(
        invocation: Invocation, target: Ref, results: tuple[Ref, ...], unit: str
    ) -> OwnerResult:
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=results,
            audit_ref=_audit(invocation),
        )

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the fourteen reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        realm, tenant = grant.realm, grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if operation_id == "c201_ui08_1":
            states = self.schedules.schedules(realm, tenant_id=tenant)
            return _list(
                states,
                lambda s: s.schedule_id,
                lambda s: s.head.document(),
                cursor,
                limit,
                only,
                grant,
                "SchedulePage",
            )
        if operation_id == "c201_ui09_1":
            runs = self.runs.runs(realm, tenant_id=tenant)
            return _list(
                runs,
                lambda r: r.run_id,
                lambda r: dict(r.plan),
                cursor,
                limit,
                only,
                grant,
                "RunPage",
            )
        if operation_id == "c201_ui11_1":
            found = self.runs.evidence_list(realm, tenant_id=tenant)
            return _list(
                found,
                lambda e: e.evidence_id,
                lambda e: dict(e.document),
                cursor,
                limit,
                only,
                grant,
                "EvidencePage",
            )
        if operation_id.startswith("c201_ui08_"):
            return self._schedule_read(
                operation_id, grant, identifier, cursor, limit, only, receipt, now
            )
        if operation_id.startswith("c201_ui09_"):
            return self._run_read(
                operation_id, grant, identifier, cursor, limit, only, receipt, now
            )
        return self._evidence_read(
            operation_id, grant, identifier, cursor, limit, only, receipt, now
        )

    def _schedule_read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        cursor: str | None,
        limit: int,
        only: str | None,
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        tenant = grant.tenant_id or ""
        state = self.schedules.schedule(grant.realm, identifier, tenant_id=tenant)
        if state is None:
            raise CommandRefusal("absent", 404, "schedule_absent")
        if operation_id == "c201_ui08_3":
            entries = projection.schedule_history(state, receipt, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "ScheduleHistory")
        runs = [
            r
            for r in self.runs.runs(grant.realm, tenant_id=tenant)
            if r.schedule_id == state.schedule_id
        ]
        return {
            "state": projection.schedule_state(state, runs, grant, self.operations, now),
            "document": state.head.document(),
        }

    def _run_read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        cursor: str | None,
        limit: int,
        only: str | None,
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        run = self.runs.run(grant.realm, identifier, tenant_id=grant.tenant_id or "")
        if run is None:
            raise CommandRefusal("absent", 404, "run_absent")
        if operation_id == "c201_ui09_3":
            entries = projection.run_history(run, receipt, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "RunHistory")
        state = projection.run_state(run, grant, self.operations, now)
        if operation_id in ("c201_ui09_2", "c201_ui09_4"):
            return {"state": state, "document": dict(run.plan)}
        if cursor is not None:
            raise CommandRefusal("invalid_request", 400, "cursor_parameter")
        members: Sequence[Mapping[str, Any]]
        if operation_id == "c201_ui09_5":
            members = run.partitions
            chosen = _choose(members, only, lambda d: str(d["id"]), first=True)
        elif operation_id == "c201_ui09_6":
            members = run.attempts
            chosen = _choose(members, only, lambda d: str(d["id"]), first=False)
        else:
            members = run.checkpoints
            chosen = _choose(members, only, lambda d: str(d["envelope"]["id"]), first=False)
        if chosen is None:
            raise CommandRefusal("absent", 404, "member_absent")
        return {"state": state, "document": dict(chosen)}

    def _evidence_read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        cursor: str | None,
        limit: int,
        only: str | None,
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        tenant = grant.tenant_id or ""
        evidence = self.runs.evidence(grant.realm, identifier, tenant_id=tenant)
        if evidence is None:
            raise CommandRefusal("absent", 404, "evidence_absent")
        retained = self.runs.retained_bytes(evidence) is not None
        if operation_id == "c201_ui11_3":
            proposals = self.runs.proposals(grant.realm, evidence.evidence_id, tenant_id=tenant)
            entries = projection.evidence_history(
                evidence, proposals, grant, self.pseudonyms, receipt
            )
            return history_page(entries, cursor, limit, only, grant, "EvidenceHistory")
        state = projection.evidence_state(evidence, retained, grant, now)
        if operation_id == "c201_ui11_2":
            return {"state": state, "document": dict(evidence.document)}
        try:
            document = self.runs.availability(grant.realm, identifier, tenant_id=tenant)
        except AcquisitionRefusal as refusal:
            raise _refused(refusal) from None
        return {"state": state, "document": document}


def _choose(
    members: Sequence[Mapping[str, Any]],
    only: str | None,
    key: Callable[[Any], str],
    *,
    first: bool,
) -> Mapping[str, Any] | None:
    if only is not None:
        return next((m for m in members if key(m) == only), None)
    if not members:
        return None
    return members[0] if first else members[-1]


def _list(
    records: Sequence[Any],
    key: Callable[[Any], str],
    document: Callable[[Any], dict[str, Any]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
) -> dict[str, Any]:
    kept = [r for r in records if only is None or key(r) == only]
    start = 0
    if cursor is not None:
        found = [i for i, r in enumerate(kept) if key(r) == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = key(shown[-1]) if shown and start + limit < len(kept) else None
    return page([document(r) for r in shown], more, [], grant, kind)


def read_acquisition(
    service: CommandService,
    owner: AcquisitionOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI08/UI09/UI11 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, ACQUISITION_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "source_acquisition_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> str | None:
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        return entry.operation.operation_id

    return owner.read(operation_id, grant, identifier, query, receipt, now)
