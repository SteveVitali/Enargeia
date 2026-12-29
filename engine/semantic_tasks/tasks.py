"""``SemanticTasks``: the in-process registry of bounded semantic task invocations (07 §§5-6).

``invoke`` is the trusted orchestrator's admission of one C202 ``TaskInvocation``. In this order,
and before any untrusted input is read (AC1):

1. the invocation decodes closed (``decode_invocation``); ``canonical_write_authority`` is false;
2. its exact policy resolves and is the policy's current head with nothing omitted now
   (``TaskConfigurations.policy_omissions``); the method is the policy's own and is brokered (a
   ``human_authored`` method is a person's work); the invocation's tools are a subset of the
   policy's, its sink, scope, result schema and budget profile are the policy's, its model
   program is null for a non-model method and one of the policy's exact allowed programs
   otherwise, available now (``TaskConfigurations.availability``); its deadline is in the future
   and within the policy's expiry and the budget's;
3. only then is the exact packet read through ``Packets`` (an accepted consumer receipt of that
   packet under current use) and the package and current-authority refs checked as cited refs;
4. the server assigns the task's identity, effect fingerprint and generation and admits the
   first attempt as a kernel child job of ``budget_root_id`` (``TaskJobs``) **before** recording
   anything: a refusal records nothing; an unknown answer re-raises after recording the task
   with its attempt ``admission_unknown`` (the same command finds it again).

An attempt's reservation is what remains of the task's profile (``KernelCeiling``) after every
earlier attempt: committed attempts count their actual usage, an attempt whose outcome is unknown
counts its whole reservation (conservative), so retries and challengers never draw past the one
profile and one root. ``run_attempt`` is what the kernel's handler calls for the job: it judges
policy, program and packet again (a change blocks without dispatch), honours the cancellation
generation, runs the ``Broker`` inside the reservation and records the ``TaskResult``, its trace
and usage records and, from those actual records only, the trusted O207 ``DraftProductionV1``
(AC3). No client value is ever a production record: the workbench offers no route that writes one.

``cancel`` raises the generation (a queued task is cancelled at once and its job is a known
no-effect when claimed; a running one stops at its next step). ``retry`` admits a new attempt of
a ``failed_transient`` task under the same effect identity and root; an unknown outcome, a
spent attempt allowance or a changed policy is refused.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from engine.task_configuration import (
    MODEL_METHODS,
    POLICY_KIND,
    PROGRAM_KIND,
    PROMPT_KIND,
    ConfigurationRefusal,
    KernelCeiling,
    TaskConfigurations,
)

from .broker import AttemptContext, AttemptReport, Broker
from .documents import (
    artifact,
    decode_invocation,
    digest_of,
    e201_ref,
    effect_fingerprint,
    exact_ref,
    freeze,
    implementation_ref,
    parse_time,
    plain,
    same,
    scoped_id,
    wire_time,
)
from .records import (
    AttemptAdmission,
    DeterministicProcedures,
    Event,
    ModelGateway,
    Packets,
    PacketView,
    TaskJobs,
    TaskRefusal,
    ToolServices,
)
from .vocabulary import (
    BROKERED,
    C202_SCHEMA,
    DISCRETION,
    DRAFT_KIND,
    INVOCATION_KIND,
    O207_SCHEMA,
    ORIGIN,
    OUTPUT_KINDS,
    RETRYABLE,
    TRACE_KIND,
    USAGE_KIND,
)

C201_SCHEMA = "urn:enargeia:phase2:c201:candidate:1"
# The owner-local identity of this owner's trace and usage records (not contract definitions).
RECORDS_SCHEMA = "urn:enargeia:engine:semantic-tasks:records:1"
KERNEL_JOB_KIND = "KernelJob"

# The G4 job state of a task (the semantic result status is separate): ``ready`` while the attempt
# is admitted, ``reconciliation_hold`` while an outcome is unknown.
QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED, UNKNOWN = (
    "ready",
    "running",
    "succeeded",
    "failed",
    "cancelled",
    "reconciliation_hold",
)
TERMINAL = (SUCCEEDED, FAILED, CANCELLED)
_STATE_OF = {"cancelled": CANCELLED, "outcome_unknown": UNKNOWN, "failed_transient": FAILED}


def _refuse(kind: Any, code: str, pointer: str | None = None) -> TaskRefusal:
    return TaskRefusal(kind, code, pointer)


@dataclass
class _Attempt:
    ordinal: int
    job_id: str | None
    reservation: dict[str, int]
    cash: int
    admitted_at: datetime
    state: str = "admitted"  # admitted | running | recorded | no_effect | unknown
    report: AttemptReport | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    trace_ref: dict[str, Any] | None = None
    usage_ref: dict[str, Any] | None = None


@dataclass
class _Task:
    realm: str
    tenant_id: str
    task_id: str
    command_id: str
    invocation: dict[str, Any]
    policy: dict[str, Any]
    policy_ref: dict[str, Any]
    program: dict[str, Any] | None
    prompt: dict[str, Any] | None
    packet: PacketView
    ceiling: KernelCeiling
    submitted: dict[str, Any]
    state: str = QUEUED
    revision: int = 1
    result: dict[str, Any] | None = None
    result_ref: dict[str, Any] | None = None
    draft: dict[str, Any] | None = None
    draft_ref: dict[str, Any] | None = None
    attempts: list[_Attempt] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    receipts: list[dict[str, Any]] = field(default_factory=list)
    records: dict[str, dict[str, Any]] = field(default_factory=dict)

    def ref(self) -> dict[str, Any]:
        head = {
            "invocation": self.invocation,
            "state": self.state,
            "revision": self.revision,
            "result_ref": self.result_ref,
        }
        return {
            "schema_uri": C202_SCHEMA,
            "kind": INVOCATION_KIND,
            "id": self.task_id,
            "version": str(self.revision),
            "digest": digest_of(head),
        }

    def event(
        self,
        at: datetime,
        actor: str,
        action: str,
        operation_id: str,
        before: Mapping[str, Any] | None,
        *evidence: Mapping[str, Any],
    ) -> None:
        self.events.append(
            Event(
                len(self.events) + 1,
                at,
                actor,
                action,
                operation_id,
                None if before is None else freeze(dict(before)),
                freeze(self.ref()),
                tuple(freeze(dict(e)) for e in evidence),
            )
        )


@dataclass(frozen=True, slots=True)
class AttemptView:
    ordinal: int
    job_id: str | None
    state: str
    status: str | None
    reservation: Mapping[str, int] = field(repr=False)
    used: Mapping[str, int] | None = field(repr=False)
    cash_used: int | None


@dataclass(frozen=True, slots=True)
class TaskState:
    """One task as its tenant sees it now (frozen copies)."""

    task_id: str
    tenant_id: str
    state: str
    ref: Mapping[str, Any] = field(repr=False)
    events: tuple[Event, ...] = field(repr=False)
    attempts: tuple[AttemptView, ...] = field(repr=False)
    receipts: tuple[Mapping[str, Any], ...] = field(repr=False)
    draft_ref: Mapping[str, Any] | None = field(repr=False)
    _invocation: Mapping[str, Any] = field(repr=False)
    _result: Mapping[str, Any] | None = field(repr=False)
    _draft: Mapping[str, Any] | None = field(repr=False)
    _records: Mapping[str, Mapping[str, Any]] = field(repr=False)

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._invocation)
        return body

    def result(self) -> dict[str, Any] | None:
        return None if self._result is None else plain(self._result)

    def draft(self) -> dict[str, Any] | None:
        return None if self._draft is None else plain(self._draft)

    def record(self, record_id: str) -> dict[str, Any] | None:
        found = self._records.get(record_id)
        return None if found is None else plain(found)

    @property
    def status(self) -> str | None:
        return None if self._result is None else str(self._result["status"])


class SemanticTasks:
    """The registry (module docstring)."""

    def __init__(
        self,
        configurations: TaskConfigurations,
        packets: Packets,
        jobs: TaskJobs,
        *,
        gateway: ModelGateway | None = None,
        procedures: DeterministicProcedures | None = None,
        tools: ToolServices | None = None,
    ) -> None:
        self.configurations = configurations
        self.packets = packets
        self.jobs = jobs
        self.broker = Broker(configurations, gateway, procedures, tools)
        self._lock = threading.RLock()
        self._tasks: dict[tuple[str, str, str], _Task] = {}
        self._commands: dict[tuple[str, str, str], str] = {}

    # --- reads ---------------------------------------------------------------------------------

    def task(self, realm: str, task_id: str, *, tenant_id: str) -> TaskState | None:
        with self._lock:
            entry = self._tasks.get((realm, tenant_id, task_id))
            return None if entry is None else _state(entry)

    def tasks(self, realm: str, *, tenant_id: str) -> tuple[TaskState, ...]:
        with self._lock:
            keys = sorted(k for k in self._tasks if k[:2] == (realm, tenant_id))
            return tuple(_state(self._tasks[k]) for k in keys)

    def reservation(self, realm: str, tenant_id: str, task_id: str, job_id: str) -> Any:
        """``(reserved counts, cash)`` frozen for the attempt the job runs, else ``None``."""
        with self._lock:
            entry = self._tasks.get((realm, tenant_id, task_id))
            attempt = None if entry is None else _attempt_of(entry, job_id)
            return None if attempt is None else (dict(attempt.reservation), attempt.cash)

    # --- admission -----------------------------------------------------------------------------

    def invoke(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> TaskState:
        """Admit one task (module docstring); the same command returns the same task."""
        body = decode_invocation(raw)
        key = (realm, tenant_id, command_id)
        with self._lock:
            known = self._commands.get(key)
            if known is not None:
                entry = self._tasks[(realm, tenant_id, known)]
                if entry.submitted != body:
                    raise _refuse("conflict", "command_reused")
                return _state(entry)
            policy_ref, policy, program, prompt, ceiling = self._judge(realm, tenant_id, body, now)
            packet = self._packet(realm, tenant_id, body, now)
            for name in ("package_ref", "current_authority_ref"):
                if not self.configurations.references.resolves(realm, tenant_id, name, body[name]):
                    raise _refuse("invalid", "reference_unresolved", f"/{name}")
            submitted = plain(body)
            task_id = scoped_id("task", realm, tenant_id, command_id)
            body["task_id"] = task_id
            body["cancellation_generation"] = 0
            body["effect_fingerprint"] = effect_fingerprint(body, policy["task_kind"], operation_id)
            entry = _Task(
                realm,
                tenant_id,
                task_id,
                command_id,
                body,
                policy,
                policy_ref,
                program,
                prompt,
                packet,
                ceiling,
                submitted,
            )
            self._admit(entry, actor, now, operation_id, "invoked")
            self._commands[key] = task_id
            return _state(entry)

    def _judge(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime
    ) -> tuple[
        dict[str, Any], dict[str, Any], dict[str, Any] | None, dict[str, Any] | None, KernelCeiling
    ]:
        """The trusted orchestrator's selection (module docstring, step 2): no packet, package
        or source input is read here."""
        configs = self.configurations
        try:
            found = configs.resolve(
                realm, POLICY_KIND, body["task_policy_ref"], tenant_id=tenant_id
            )
            if found is None:
                raise _refuse("invalid", "policy_unresolved", "/task_policy_ref")
            state, version = found
            if version.version != state.head.version:
                raise _refuse("stale", "policy_not_current", "/task_policy_ref")
            omissions = configs.policy_omissions(realm, state, now)
            if omissions:
                raise _refuse(
                    "conflict", f"policy_omitted:{omissions[0]}"[:256], "/task_policy_ref"
                )
            policy = version.document()
            method = policy["method"]
            if method not in BROKERED or method not in DISCRETION:
                raise _refuse("invalid", "method_not_brokered", "/task_policy_ref")
            tools = body["allowed_tool_operations"]
            for i, tool in enumerate(tools):
                if tool in tools[:i]:
                    raise _refuse("invalid", "tool_repeated", f"/allowed_tool_operations/{i}")
                if tool not in policy["allowed_tools"]:
                    raise _refuse(
                        "forbidden", "tool_not_permitted", f"/allowed_tool_operations/{i}"
                    )
            if body["output_sink"] != policy["output_sink"]:
                raise _refuse("invalid", "sink_not_policy", "/output_sink")
            if body["scope"] != policy["scope"]:
                raise _refuse("invalid", "scope_not_policy", "/scope")
            if not exact_ref(body["result_schema_ref"], policy["result_schema_ref"]):
                raise _refuse("invalid", "result_schema_not_policy", "/result_schema_ref")
            if not exact_ref(body["budget_profile_ref"], policy["budget_ref"]):
                raise _refuse("invalid", "budget_not_policy", "/budget_profile_ref")
            program, prompt = self._program(realm, tenant_id, body, policy, now)
            ceiling = configs.ceiling(realm, tenant_id, policy, now)
        except ConfigurationRefusal as refusal:
            raise _refuse(refusal.kind, refusal.code, refusal.pointer) from None
        deadline = parse_time(body["deadline"])
        expiry = parse_time(policy["expiry"])
        if deadline is None or deadline <= now:
            raise _refuse("invalid", "deadline_passed", "/deadline")
        if expiry is None or deadline > expiry or deadline > ceiling.expires_at:
            raise _refuse("invalid", "deadline_beyond_policy", "/deadline")
        return plain(version.ref), policy, program, prompt, ceiling

    def _program(
        self,
        realm: str,
        tenant_id: str,
        body: Mapping[str, Any],
        policy: Mapping[str, Any],
        now: datetime,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        ref = body["model_program_ref"]
        if policy["method"] not in MODEL_METHODS:
            if ref is not None:
                raise _refuse("invalid", "model_program_not_allowed", "/model_program_ref")
            return None, None
        if ref is None:
            raise _refuse("invalid", "model_program_required", "/model_program_ref")
        if not any(exact_ref(ref, allowed) for allowed in policy["allowed_model_program_refs"]):
            raise _refuse("forbidden", "model_program_not_policy", "/model_program_ref")
        configs = self.configurations
        found = configs.resolve(realm, PROGRAM_KIND, ref, tenant_id=tenant_id)
        if found is None:
            raise _refuse("invalid", "model_program_unresolved", "/model_program_ref")
        state, version = found
        availability, reasons = configs.availability(realm, state, now, version)
        if availability == "unknown":
            raise _refuse("unavailable", "processor_authority_unknown", "/model_program_ref")
        if availability != "available":
            code = f"model_program_unavailable:{reasons[0] if reasons else availability}"
            raise _refuse("conflict", code[:256], "/model_program_ref")
        program = version.document()
        prompt_found = configs.resolve(
            realm, PROMPT_KIND, program["prompt_artifact_ref"], tenant_id=tenant_id
        )
        if prompt_found is None:
            raise _refuse("conflict", "prompt_unresolved", "/model_program_ref")
        return program, prompt_found[1].document()

    def _packet(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime
    ) -> PacketView:
        found = self.packets.packet(realm, tenant_id, body["packet_ref"], now)
        if isinstance(found, str):
            raise _refuse("conflict", f"packet_{found}"[:256], "/packet_ref")
        packet, receipt, ref = found.packet, found.receipt, body["packet_ref"]
        if (
            ref["kind"] != packet["kind"]
            or ref["id"] != packet["envelope"]["id"]
            or ref["version"] != packet["packet_schema_version"]
            or ref["digest"] != packet["fingerprint"]["hex"]
        ):
            raise _refuse("conflict", "packet_not_exact", "/packet_ref")
        if (
            receipt["status"] != "accepted"
            or receipt["packet_id"] != packet["envelope"]["id"]
            or receipt["packet_fingerprint"] != packet["fingerprint"]
            or receipt["semantic_activation_claim"] is not False
        ):
            raise _refuse("conflict", "receipt_not_packet", "/packet_ref")
        return PacketView(freeze(plain(packet)), freeze(plain(receipt)))

    def _remaining(self, entry: _Task) -> tuple[dict[str, int], int, int]:
        """What the profile still allows after every earlier attempt (module docstring):
        ``(counts without attempts, cash, attempts left)``."""
        counts = dict(entry.ceiling.usage.counts)
        cash = int(entry.ceiling.usage.cash_minor_units or 0)
        attempts = counts.pop("attempts")
        for attempt in entry.attempts:
            attempts -= 1
            if attempt.state in ("recorded", "no_effect") and attempt.report is not None:
                spent, spent_cash = attempt.report.used, attempt.report.cash_used
                if attempt.report.usage_unknown or spent_cash is None:
                    spent, spent_cash = attempt.reservation, attempt.cash
            elif attempt.state == "no_effect":
                spent, spent_cash = {}, 0
            else:  # admitted, running, unknown: held at its whole reservation
                spent, spent_cash = attempt.reservation, attempt.cash
            for name, amount in spent.items():
                if name in counts:
                    counts[name] = max(0, counts[name] - amount)
            cash = max(0, cash - spent_cash)
        counts["child_jobs"] = 0  # an attempt opens no children of its own
        return counts, cash, attempts

    def _admit(
        self, entry: _Task, actor: str, now: datetime, operation_id: str, action: str
    ) -> None:
        """Admit the next attempt at the kernel, then record it (module docstring, step 4)."""
        counts, cash, attempts = self._remaining(entry)
        if attempts < 1:
            raise _refuse("exhausted", "attempts_exhausted")
        deadline = parse_time(entry.invocation["deadline"])
        assert deadline is not None
        ordinal = len(entry.attempts) + 1
        admission = AttemptAdmission(
            entry.realm,
            entry.tenant_id,
            entry.task_id,
            ordinal,
            entry.invocation["budget_root_id"],
            entry.command_id,
            deadline,
        )
        before = entry.ref() if entry.events else None
        attempt = _Attempt(ordinal, None, counts, cash, now)
        try:
            attempt.job_id = self.jobs.register(admission)
        except TaskRefusal:
            raise
        except Exception:
            attempt.state = "unknown"
            entry.attempts.append(attempt)
            entry.state = UNKNOWN
            self._tasks[(entry.realm, entry.tenant_id, entry.task_id)] = entry
            entry.event(now, actor, f"{action}:admission_unknown", operation_id, before)
            raise
        entry.attempts.append(attempt)
        entry.state = QUEUED
        if before is not None:
            entry.revision += 1
        self._tasks[(entry.realm, entry.tenant_id, entry.task_id)] = entry
        job = {
            "schema_uri": RECORDS_SCHEMA,
            "kind": KERNEL_JOB_KIND,
            "id": attempt.job_id,
            "version": str(ordinal),
            "digest": digest_of([attempt.job_id, ordinal]),
        }
        entry.event(now, actor, action, operation_id, before, job)

    # --- controls ------------------------------------------------------------------------------

    def cancel(
        self,
        realm: str,
        task_id: str,
        *,
        tenant_id: str,
        actor: str,
        expected: Mapping[str, Any],
        operation_id: str,
        now: datetime,
    ) -> TaskState:
        """Raise the cancellation generation (module docstring)."""
        with self._lock:
            entry = self._require(realm, tenant_id, task_id, expected)
            if entry.state in TERMINAL:
                raise _refuse("conflict", "task_terminal")
            if entry.state == UNKNOWN:
                raise _refuse("conflict", "outcome_unknown")
            before = entry.ref()
            entry.invocation["cancellation_generation"] += 1
            entry.revision += 1
            entry.event(now, actor, "cancel_requested", operation_id, before)
            current = entry.attempts[-1] if entry.attempts else None
            if current is None or current.state == "admitted":
                if current is not None:
                    current.state = "no_effect"
                self._record_result(entry, current, "cancelled", "cancel_requested", None, now)
            return _state(entry)

    def retry(
        self,
        realm: str,
        task_id: str,
        *,
        tenant_id: str,
        actor: str,
        expected: Mapping[str, Any],
        operation_id: str,
        now: datetime,
    ) -> TaskState:
        """Admit a new attempt under the same effect identity and root (module docstring)."""
        with self._lock:
            entry = self._require(realm, tenant_id, task_id, expected)
            if entry.state == UNKNOWN:
                raise _refuse("conflict", "outcome_unknown")
            if (
                entry.state != FAILED
                or entry.result is None
                or (entry.result["status"] not in RETRYABLE)
            ):
                raise _refuse("conflict", "task_not_retryable")
            self._judge(realm, tenant_id, entry.invocation, now)
            self._admit(entry, actor, now, operation_id, "retried")
            return _state(entry)

    def _require(
        self, realm: str, tenant_id: str, task_id: str, expected: Mapping[str, Any]
    ) -> _Task:
        entry = self._tasks.get((realm, tenant_id, task_id))
        if entry is None:
            raise _refuse("absent", "task_absent")
        if not same(expected, entry.ref()):
            raise _refuse("stale", "task_head_changed", "/target_ref")
        return entry

    # --- the attempt ---------------------------------------------------------------------------

    def run_attempt(
        self,
        realm: str,
        tenant_id: str,
        task_id: str,
        job_id: str,
        *,
        clock: Callable[[], datetime],
    ) -> AttemptReport | None:
        """Run the job's attempt (module docstring); ``None``: nothing to run (a known no-effect:
        unknown job, cancelled before start or already run)."""
        with self._lock:
            entry = self._tasks.get((realm, tenant_id, task_id))
            attempt = None if entry is None else _attempt_of(entry, job_id)
            if entry is None or attempt is None or attempt.state != "admitted":
                return None
            if entry.state == CANCELLED:
                attempt.state = "no_effect"
                return None
            now = clock()
            attempt.state, attempt.started_at = "running", now
            entry.state = RUNNING
            before = entry.ref()
            entry.revision += 1
            entry.event(now, "semantic task broker", "started", "sem_c06_4", before)
            blocked = self._current(entry, now)
            generation = entry.invocation["cancellation_generation"]
        if blocked is not None:
            report = AttemptReport("blocked_policy", blocked, None, [], [], {}, 0)
        else:
            context = AttemptContext(
                realm,
                tenant_id,
                task_id,
                attempt.ordinal,
                entry.policy["method"],
                entry.policy["task_kind"],
                tuple(entry.invocation["allowed_tool_operations"]),
                entry.packet.packet,
                entry.invocation["packet_ref"],
                entry.program,
                entry.prompt,
                dict(attempt.reservation),
                attempt.cash,
            )

            def cancelled() -> bool:
                with self._lock:
                    return bool(entry.invocation["cancellation_generation"] != generation)

            report = self.broker.run_method(
                context, clock=clock, cancelled=cancelled, command_id=entry.command_id
            )
        with self._lock:
            attempt.report = report
            entry.receipts += report.receipt_refs
            if report.status == "outcome_unknown":
                attempt.state = "unknown"
                entry.state = UNKNOWN
                before = entry.ref()
                entry.revision += 1
                entry.event(clock(), "semantic task broker", "outcome_unknown", "sem_c06_4", before)
                return report
            attempt.state = "recorded"
            self._record_result(entry, attempt, report.status, report.error_code, report, clock())
            return report

    def _current(self, entry: _Task, now: datetime) -> str | None:
        """Why the admitted selection no longer holds now (``None``: it holds)."""
        try:
            self._judge(entry.realm, entry.tenant_id, entry.invocation, now)
            self._packet(entry.realm, entry.tenant_id, entry.invocation, now)
        except TaskRefusal as refusal:
            if refusal.kind == "unavailable":
                return f"authority_unknown:{refusal.code}"[:256]
            return f"not_current:{refusal.code}"[:256]
        return None

    # --- records -------------------------------------------------------------------------------

    def _record_result(
        self,
        entry: _Task,
        attempt: _Attempt | None,
        status: str,
        code: str | None,
        report: AttemptReport | None,
        now: datetime,
    ) -> None:
        """Record the attempt's ``TaskResult``, trace and usage records and, from them, the
        trusted ``DraftProductionV1`` (module docstring)."""
        ordinal = 0 if attempt is None else attempt.ordinal
        realm, tenant, task_id = entry.realm, entry.tenant_id, entry.task_id
        output = None if report is None else report.output
        trace = {
            "task_id": task_id,
            "attempt": ordinal,
            "job_id": None if attempt is None else attempt.job_id,
            "method": entry.policy["method"],
            "tools": list(entry.invocation["allowed_tool_operations"]),
            "steps": [] if report is None else plain(report.steps),
            "model_call_receipt_refs": [] if report is None else plain(report.receipt_refs),
        }
        usage = {
            "task_id": task_id,
            "attempt": ordinal,
            "budget_root_id": entry.invocation["budget_root_id"],
            "reserved": {} if attempt is None else dict(attempt.reservation),
            "reserved_cash_minor_units": 0 if attempt is None else attempt.cash,
            "used": {} if report is None else dict(report.used),
            "cash_minor_units": 0 if report is None else report.cash_used,
        }
        trace_id = scoped_id(TRACE_KIND, realm, tenant, task_id, str(ordinal))
        usage_id = scoped_id(USAGE_KIND, realm, tenant, task_id, str(ordinal))
        trace_ref, usage_ref = (
            artifact(TRACE_KIND, trace_id, trace),
            artifact(USAGE_KIND, usage_id, usage),
        )
        entry.records[trace_id], entry.records[usage_id] = trace, usage
        rationale = (
            output["checkable_rationale"]
            if output is not None and code is None
            else f"semantic task broker: {code or status}"
        )
        refs = (
            [plain(i["artifact"]) for m in OUTPUT_KINDS for i in output[m]]
            if output is not None and status in ("proposed", "completed_typed_judgment")
            else []
        )
        result = {
            "task_id": task_id,
            "status": status,
            "output_refs": refs,
            "support": [] if output is None else plain(output["support"]),
            "contrary": [] if output is None else plain(output["contrary"]),
            "checkable_rationale": rationale,
            "unresolveds": [] if output is None else plain(output["unresolveds"]),
            "trace_manifest_ref": trace_ref,
            "usage_receipt_ref": usage_ref,
            "error_code": code,
            "accepted_by": None,
        }
        before = entry.ref()
        entry.result = result
        entry.result_ref = artifact("TaskResult", task_id, result, str(ordinal or 1))
        entry.state = _STATE_OF.get(status, SUCCEEDED)
        if attempt is not None:
            attempt.trace_ref, attempt.usage_ref, attempt.completed_at = trace_ref, usage_ref, now
        if attempt is not None and attempt.started_at is not None:
            self._produce(entry, attempt, result, output, trace_ref, usage_ref, now)
        entry.revision += 1
        entry.event(
            now,
            "semantic task broker",
            f"result:{status}",
            "sem_c06_4",
            before,
            e201_ref(entry.result_ref, C202_SCHEMA),
        )

    def _produce(
        self,
        entry: _Task,
        attempt: _Attempt,
        result: Mapping[str, Any],
        output: Mapping[str, Any] | None,
        trace_ref: Mapping[str, Any],
        usage_ref: Mapping[str, Any],
        now: datetime,
    ) -> None:
        packet, receipt = entry.packet.packet, entry.packet.receipt
        role = (
            "admitted_sample" if packet["kind"] == "native_batch_ready" else "source_documentation"
        )
        packet_ref = {
            "schema_uri": C201_SCHEMA,
            "kind": packet["kind"],
            "id": packet["envelope"]["id"],
            "version": packet["packet_schema_version"],
            "digest": packet["fingerprint"]["hex"],
        }
        receipt_ref = {
            "schema_uri": C201_SCHEMA,
            "kind": "ConsumerReceipt",
            "id": receipt["envelope"]["id"],
            "version": "1",
            "digest": digest_of(receipt),
        }
        assert attempt.started_at is not None and attempt.job_id is not None
        job_ref = {
            "schema_uri": RECORDS_SCHEMA,
            "kind": KERNEL_JOB_KIND,
            "id": attempt.job_id,
            "version": str(attempt.ordinal),
            "digest": digest_of([attempt.job_id, attempt.ordinal]),
        }
        draft = {
            "task_invocation": plain(entry.invocation),
            "task_policy": plain(entry.policy),
            "producer_implementation_ref": implementation_ref(),
            "inputs": [
                {
                    "artifact_ref": packet_ref,
                    "role": role,
                    "access_receipt_ref": receipt_ref,
                    "exposure_ref": e201_ref(trace_ref, RECORDS_SCHEMA),
                }
            ],
            "packet": plain(packet),
            "consumer_receipt": plain(receipt),
            "started_at": wire_time(attempt.started_at),
            "completed_at": wire_time(now),
            "result": plain(result),
            **{m: [] if output is None else plain(output[m]) for m in OUTPUT_KINDS},
            "emission_execution_refs": [],
            "accepted_effect_refs": [],
            "accounting_refs": [e201_ref(usage_ref, RECORDS_SCHEMA), job_ref],
            "origin": ORIGIN,
        }
        if result["status"] not in ("proposed", "completed_typed_judgment"):
            for member in OUTPUT_KINDS:
                draft[member] = []
        identifier = scoped_id(
            DRAFT_KIND, entry.realm, entry.tenant_id, entry.task_id, str(attempt.ordinal)
        )
        entry.draft = draft
        entry.draft_ref = {
            "schema_uri": O207_SCHEMA,
            "kind": DRAFT_KIND,
            "id": identifier,
            "version": "1",
            "digest": digest_of(draft),
        }


def _attempt_of(entry: _Task, job_id: str) -> _Attempt | None:
    return next((a for a in entry.attempts if a.job_id == job_id), None)


def _state(entry: _Task) -> TaskState:
    attempts = tuple(
        AttemptView(
            a.ordinal,
            a.job_id,
            a.state,
            None if a.report is None else a.report.status,
            freeze(dict(a.reservation)),
            None if a.report is None else freeze(dict(a.report.used)),
            None if a.report is None else a.report.cash_used,
        )
        for a in entry.attempts
    )
    return TaskState(
        entry.task_id,
        entry.tenant_id,
        entry.state,
        freeze(entry.ref()),
        tuple(entry.events),
        attempts,
        tuple(freeze(r) for r in entry.receipts),
        None if entry.draft_ref is None else freeze(entry.draft_ref),
        freeze(plain(entry.invocation)),
        None if entry.result is None else freeze(entry.result),
        None if entry.draft is None else freeze(entry.draft),
        freeze({k: plain(v) for k, v in entry.records.items()}),
    )


__all__: Sequence[str] = ("AttemptView", "SemanticTasks", "TaskState")
