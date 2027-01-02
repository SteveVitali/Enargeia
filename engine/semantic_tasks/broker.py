"""The bounded broker: one attempt of one task under its frozen reservation (07 §6.1, §6.3).

``run_method`` runs the method the registry selected (never another) inside a ``Meter`` of the
attempt's reservation. Every model call, tool call, byte read and output record is taken from the
meter *before* it happens, so nothing dispatches past a ceiling: a zero model-call cap dispatches
no model call at all (``budget_exhausted``), an unknown or invalid maximum charge blocks the call
(``price_unknown``, ``price_invalid``) and a paid call's bound must fit the cash still left
(``paid_dispatch_blocked``; C202 "unknown payable price/max charge blocks paid dispatch").

* Cash: a call whose actual charge is unknown (``None``, unreported usage, usage past the
  reservation, a lost answer) holds its whole declared bound: the next paid call is judged
  against what remains after it (no timeout-as-zero-cost). An attempt with any unknown charge
  ends ``outcome_unknown`` (``charge_unknown``) whatever its method returned: it is never a
  success, a proposal or a trusted draft until reconciled (ADR-243 §1).
* Limits and cancel: before every model call, every tool call and the output, the broker first
  renews the attempt's kernel claim through the worker's ``heartbeat`` (when the kernel runs the
  attempt), then asks the cancellation generation (``cancelled``) and the attempt's deadline (the
  invocation's deadline and the profile's remaining wall time, ``AttemptContext.deadline``). A
  refused heartbeat (an expired or reclaimed claim, or a cancel of the root's cancellation scope:
  ``LeaseLost``) or one that fails stops the attempt ``outcome_unknown`` (``lease_lost:<code>``,
  ``lease_unknown:<type>``): the kernel holds that job, so the task is held too (ADR-244 §1).
  A cancel or the deadline stops it ``cancelled``, ``budget_exhausted``/``deadline_reached``.
* Tools: only the effective tools (the policy's, narrowed by the invocation; never the sink tool,
  which the registry refuses at invoke) are callable, with a flat object of strings as
  arguments; ``read_packet_section`` answers one closed section of the exact packet as a bounded
  data envelope and every other tool goes to ``ToolServices``. A section's text is data. Only an
  ``adaptive_proposal`` method chooses tools at runtime (``ADAPTIVE``): a fixed model is offered
  none and a tool request from it is ``tool_choice_not_permitted`` (07 §8.1 D2, ADR-243 §5).
* Model calls go through the ``ModelGateway`` seam only. Each answered call's observables are
  recorded through ``TaskConfigurations.record_receipt`` **before** its usage is accounted, so
  an over-running call is still judged; a receipt that requires revalidation stops the attempt
  (``model_revalidation_required``). A call that failed before sending is a known no-effect
  ``failed_transient``; one that may have been sent, any other gateway exception and a receipt
  that could not be recorded are ``outcome_unknown`` with the call's bound held.
* Exceptions: a procedure or tool exception is ``failed_transient`` (a known no-effect read);
  nothing escapes ``run_method`` (an attempt is never left running).
* Output: the structured-output envelope (``decode_output``): an invalid one is
  ``failed_contract`` (never coerced into a positive), a provider refusal is ``abstained``
  (``provider_refusal``). Each draft's scope is the task's, a profile cites the task's exact
  packet and claims no review or activation (``self_claimed_review``); a profile claim's and a
  mapping edge's own ``scope`` lies within the task's (``scope_within``, else
  ``scope_not_task``). Every ``EvidenceRef`` a draft can hold is resolved against the packet and
  its receipt (``resolve_evidence``, each against one packet evidence item for its role): the
  envelope's support and contrary, each join's ``namespace_evidence``, and each profile claim's
  and mapping edge's ``support`` and ``contrary`` (ADR-244 §2). The evidence class is derived
  from where the capture came from, and evidence that does not resolve is dropped, named in
  ``unresolveds`` and keeps the result at ``needs_evidence``.
  Drafts are sealed by the registry (``seal_outputs``) once the attempt's trace exists.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from engine.codec import JsonValue, encode
from engine.task_configuration import ConfigurationRefusal, TaskConfigurations, seal

from .documents import (
    OutputProblem,
    decode_output,
    digest_of,
    plain,
    resolve_evidence,
    scope_within,
    scoped_id,
    wire_time,
)
from .records import (
    DeterministicProcedures,
    GatewayFailure,
    LeaseLost,
    ModelGateway,
    ModelRequest,
    ModelResponse,
    ToolCall,
    ToolServices,
)
from .vocabulary import (
    ADAPTIVE,
    JOIN_STATUSES,
    MAPPING_STATUSES,
    NESTED_EVIDENCE,
    OUTPUT_KINDS,
    PACKET_SECTIONS,
    PACKET_TOOL,
    PROFILE_REVIEW_STATES,
    SINK_TOOLS,
    TOOL_ARGUMENT_MAX,
    TOOL_RESULT_MAX,
)


class Stop(Exception):
    """The attempt ends with a broker status (``status``, ``code``)."""

    def __init__(self, status: str, code: str) -> None:
        super().__init__(f"{status}: {code}")
        self.status = status
        self.code = code


@dataclass
class Meter:
    """What remains of one attempt's reservation and what it used (cash ``None``: unknown)."""

    remaining: dict[str, int]
    cash_remaining: int
    used: dict[str, int] = field(default_factory=dict)
    cash_used: int | None = 0

    def take(self, dimension: str, amount: int) -> bool:
        if amount < 0 or self.remaining.get(dimension, 0) < amount:
            return False
        self.remaining[dimension] -= amount
        self.used[dimension] = self.used.get(dimension, 0) + amount
        return True

    def give_back(self, dimension: str, amount: int) -> None:
        self.remaining[dimension] += amount
        self.used[dimension] -= amount

    def charge(self, amount: int) -> None:
        """A known actual charge (never above the call's bound: the caller checked)."""
        if self.cash_used is not None:
            self.cash_used += amount
        self.cash_remaining -= amount

    def hold(self, bound: int) -> None:
        """A call whose actual charge is unknown: its whole bound stays taken from the cash
        left and the attempt's spend is unknown."""
        self.cash_used = None
        self.cash_remaining = max(0, self.cash_remaining - bound)


@dataclass(frozen=True, slots=True)
class AttemptContext:
    """Everything one attempt runs under, resolved and judged by the registry beforehand."""

    realm: str
    tenant_id: str
    task_id: str
    attempt: int
    method: str
    task_kind: str
    tools: tuple[str, ...]
    packet: Mapping[str, Any] = field(repr=False)
    packet_ref: Mapping[str, Any] = field(repr=False)
    program: Mapping[str, Any] | None = field(repr=False)
    prompt: Mapping[str, Any] | None = field(repr=False)
    reservation: Mapping[str, int] = field(repr=False)
    cash: int
    # The deadline of this attempt: the invocation's and the profile's remaining wall time.
    deadline: datetime
    # The task's scope, the packet's accepted consumer receipt and that receipt's ArtifactRef.
    scope: Mapping[str, Any] = field(repr=False)
    receipt: Mapping[str, Any] = field(repr=False)
    receipt_ref: Mapping[str, Any] = field(repr=False)


@dataclass
class AttemptReport:
    """What one attempt did: its status, (unsealed) outputs, evidence, trace and actual usage."""

    status: str
    error_code: str | None
    output: dict[str, Any] | None
    steps: list[dict[str, Any]]
    receipt_refs: list[dict[str, Any]]
    used: dict[str, int]
    cash_used: int | None
    usage_unknown: bool = False


class Broker:
    """The executor of one attempt (module docstring)."""

    def __init__(
        self,
        configurations: TaskConfigurations,
        gateway: ModelGateway | None,
        procedures: DeterministicProcedures | None,
        tools: ToolServices | None,
    ) -> None:
        self.configurations = configurations
        self.gateway = gateway
        self.procedures = procedures
        self.tools = tools

    def run_method(
        self,
        context: AttemptContext,
        *,
        clock: Callable[[], datetime],
        cancelled: Callable[[], bool],
        command_id: str,
        heartbeat: Callable[[], object] | None = None,
    ) -> AttemptReport:
        meter = Meter(dict(context.reservation), context.cash)
        steps: list[dict[str, Any]] = []
        receipts: list[dict[str, Any]] = []
        unknown = False
        output: dict[str, Any] | None = None
        status: str = "failed_contract"
        code: str | None = "no_output"
        guard = _Guard(context, clock, cancelled, heartbeat)
        try:
            if context.method == "deterministic":
                raw = self._deterministic(context, meter, steps, guard)
            else:
                raw = self._model(context, meter, steps, receipts, guard, clock, command_id)
            guard.check()
            output, status, code = self._finish(context, meter, raw)
        except Stop as stop:
            status, code = stop.status, stop.code
            unknown = stop.status == "outcome_unknown"
        except Exception as error:  # a broker bug: whatever may have been sent stays held
            status, code = "outcome_unknown", f"broker_error:{type(error).__name__}"[:256]
            meter.cash_used = None
            unknown = True
        if meter.cash_used is None and status != "outcome_unknown":
            # An unknown charge is never a success: the attempt is held for reconciliation.
            status, code, unknown = "outcome_unknown", "charge_unknown", True
        if status == "outcome_unknown":
            output = None
        return AttemptReport(
            status, code, output, steps, receipts, dict(meter.used), meter.cash_used, unknown
        )

    # --- tools ---------------------------------------------------------------------------------

    def _reader(
        self,
        context: AttemptContext,
        meter: Meter,
        steps: list[dict[str, Any]],
        guard: _Guard,
    ) -> Callable[[ToolCall], dict[str, Any]]:
        def read(call: ToolCall) -> dict[str, Any]:
            guard.check()
            tool, arguments = call.tool, call.arguments
            if type(tool) is not str or tool not in context.tools:
                raise guard.stop("blocked_policy", f"tool_not_permitted:{tool}"[:256])
            if tool in SINK_TOOLS:
                raise guard.stop("blocked_policy", f"sink_escape_refused:{tool}")
            if (
                not isinstance(arguments, Mapping)
                or any(type(k) is not str or type(v) is not str for k, v in arguments.items())
                or len(encode(cast_json(dict(arguments)))) > TOOL_ARGUMENT_MAX
            ):
                raise guard.stop("failed_contract", "tool_arguments_invalid")
            if not meter.take("tool_calls", 1):
                raise guard.stop("budget_exhausted", "tool_calls_exhausted")
            if tool == PACKET_TOOL:
                section = arguments.get("section")
                if set(arguments) != {"section"} or section not in PACKET_SECTIONS:
                    raise guard.stop("failed_contract", "packet_section_invalid")
                result: dict[str, Any] = {
                    "tool": tool,
                    "section": section,
                    "data": plain(context.packet[section]),
                }
            else:
                try:
                    found = (
                        None
                        if self.tools is None
                        else self.tools.invoke(
                            context.realm, context.tenant_id, tool, dict(arguments)
                        )
                    )
                except Exception as error:
                    raise guard.stop(
                        "failed_transient", f"tool_error:{type(error).__name__}"[:256]
                    ) from None
                result = (
                    {"tool": tool, "unavailable": True}
                    if found is None
                    else {"tool": tool, "data": plain(found)}
                )
            size = len(encode(cast_json(result)))
            if size > TOOL_RESULT_MAX:
                result = {"tool": tool, "error": "result_too_large"}
                size = len(encode(cast_json(result)))
            if not meter.take("input_bytes", size):
                raise guard.stop("budget_exhausted", "input_bytes_exhausted")
            steps.append(
                {
                    "step": len(steps) + 1,
                    "kind": "tool",
                    "tool": tool,
                    "arguments_digest": digest_of(dict(arguments)),
                    "result_digest": digest_of(result),
                    "bytes": size,
                }
            )
            return result

        return read

    # --- methods -------------------------------------------------------------------------------

    def _deterministic(
        self,
        context: AttemptContext,
        meter: Meter,
        steps: list[dict[str, Any]],
        guard: _Guard,
    ) -> Any:
        if self.procedures is None:
            raise Stop("blocked_policy", "procedure_unavailable")
        reader = self._reader(context, meter, steps, guard)
        try:
            raw = self.procedures.run(context.task_kind, reader, context.tools)
        except Stop:
            raise
        except Exception as error:
            guard.stop("failed_transient", f"procedure_error:{type(error).__name__}"[:256])
            raw = None
        guard.reraise()  # a procedure that swallowed a refusal never continues past it
        if raw is None:
            raise Stop("blocked_policy", "procedure_unavailable")
        return raw

    def _model(
        self,
        context: AttemptContext,
        meter: Meter,
        steps: list[dict[str, Any]],
        receipts: list[dict[str, Any]],
        guard: _Guard,
        clock: Callable[[], datetime],
        command_id: str,
    ) -> Any:
        program, prompt = context.program, context.prompt
        if program is None or prompt is None or self.gateway is None:
            raise Stop("blocked_policy", "model_gateway_unavailable")
        reader = self._reader(context, meter, steps, guard)
        chooses = context.method == ADAPTIVE
        offered = tuple(t for t in context.tools if t not in SINK_TOOLS) if chooses else ()
        transcript: list[dict[str, Any]] = []
        while True:
            guard.check()
            if not meter.take("model_calls", 1):
                raise Stop("budget_exhausted", "model_calls_exhausted")
            bound = self.gateway.max_charge(program)
            if bound is None:
                meter.give_back("model_calls", 1)
                raise Stop("blocked_policy", "price_unknown")
            if type(bound) is not int or bound < 0:
                meter.give_back("model_calls", 1)
                raise Stop("blocked_policy", "price_invalid")
            if bound > meter.cash_remaining:
                meter.give_back("model_calls", 1)
                raise Stop("blocked_policy", "paid_dispatch_blocked")
            max_in = meter.remaining.get("input_tokens", 0)
            max_out = min(
                int(program["generation"]["max_output_tokens"]),
                meter.remaining.get("output_tokens", 0),
            )
            if max_in < 1 or max_out < 1:
                meter.give_back("model_calls", 1)
                raise Stop("budget_exhausted", "tokens_exhausted")
            request = ModelRequest(program, prompt, tuple(transcript), offered, max_in, max_out)
            try:
                response = self.gateway.call(request)
            except GatewayFailure as failure:
                if not failure.sent:
                    meter.give_back("model_calls", 1)
                    raise Stop("failed_transient", failure.code[:256]) from None
                meter.hold(bound)
                raise Stop("outcome_unknown", failure.code[:256]) from None
            except Exception as error:  # may have been sent: its effect and charge are unknown
                meter.hold(bound)
                code = f"gateway_error:{type(error).__name__}"[:256]
                raise Stop("outcome_unknown", code) from None
            try:
                receipt = self._receipt(context, response, clock, command_id, len(receipts) + 1)
            except Exception as error:
                meter.hold(bound)
                reason = (
                    error.code if isinstance(error, ConfigurationRefusal) else type(error).__name__
                )
                raise Stop("outcome_unknown", f"receipt_unrecorded:{reason}"[:256]) from None
            receipts.append(dict(receipt.ref))
            steps.append(
                {
                    "step": len(steps) + 1,
                    "kind": "model_call",
                    "receipt_ref": dict(receipt.ref),
                    "input_tokens": response.input_tokens,
                    "output_tokens": response.output_tokens,
                }
            )
            self._account(meter, response, max_in, max_out, bound)
            if receipt.document()["revalidation_state"] == "required":
                raise Stop("blocked_policy", "model_revalidation_required")
            if response.refusal is not None:
                raise Stop("abstained", "provider_refusal")
            if response.tool_call is not None:
                if not chooses:
                    raise Stop("blocked_policy", "tool_choice_not_permitted")
                transcript.append(reader(response.tool_call))
                continue
            return response.output

    @staticmethod
    def _account(
        meter: Meter, response: ModelResponse, max_in: int, max_out: int, bound: int
    ) -> None:
        tokens_in, tokens_out = response.input_tokens, response.output_tokens
        if (
            type(tokens_in) is not int
            or type(tokens_out) is not int
            or tokens_in < 0
            or tokens_out < 0
        ):
            meter.hold(bound)
            raise Stop("outcome_unknown", "usage_unreported")
        charge = response.charge
        over = tokens_in > max_in or tokens_out > max_out
        if charge is not None and (type(charge) is not int or charge < 0 or charge > bound):
            over = True
        meter.take("input_tokens", min(tokens_in, max_in))
        meter.take("output_tokens", min(tokens_out, max_out))
        if over:
            # The provider exceeded what was reserved: its actual usage is not within the
            # reservation, so the attempt's spend is unknown and the call's bound is held.
            meter.hold(bound)
            raise Stop("outcome_unknown", "usage_exceeds_reservation")
        if charge is None:
            meter.hold(bound)  # answered, charge unknown: held, the next call sees what remains
        else:
            meter.charge(charge)

    def _receipt(
        self,
        context: AttemptContext,
        response: ModelResponse,
        clock: Callable[[], datetime],
        command_id: str,
        ordinal: int,
    ) -> Any:
        assert context.program is not None
        now = clock()
        observation = {
            "model_program_ref": plain(context.program["artifact"]),
            "provider_response_id": response.provider_response_id,
            "returned_model_id": response.returned_model_id,
            "reported_revision": response.reported_revision,
            "reported_fingerprint": response.reported_fingerprint,
            "observed_at": wire_time(now),
            "output_digest": hashlib.sha256(response.raw).hexdigest(),
        }
        return self.configurations.record_receipt(
            context.realm,
            observation,
            tenant_id=context.tenant_id,
            actor="semantic task broker",
            command_id=f"{command_id}/attempt-{context.attempt}/call-{ordinal}",
            operation_id="sem_c06_4",
            now=now,
        )

    # --- output --------------------------------------------------------------------------------

    def _finish(
        self, context: AttemptContext, meter: Meter, raw: Any
    ) -> tuple[dict[str, Any], str, str | None]:
        try:
            output = decode_output(raw)
        except OutputProblem as problem:
            raise Stop("failed_contract", f"{problem.code}:{problem.pointer}"[:256]) from None
        count = sum(len(output[m]) for m in OUTPUT_KINDS)
        if not meter.take("records", count):
            raise Stop("budget_exhausted", "records_exhausted")
        unverified: list[str] = []
        for member, kind in OUTPUT_KINDS.items():
            for i, item in enumerate(output[member]):
                where = f"/{member}/{i}"
                if dict(item["scope"]) != dict(context.scope):
                    raise Stop("failed_contract", f"scope_not_task:{where}")
                if kind == "SemanticMappingProfile":
                    if dict(item["packet_ref"]) != dict(context.packet_ref):
                        raise Stop("failed_contract", f"profile_packet_mismatch:{where}")
                    if (
                        item["review_state"] not in PROFILE_REVIEW_STATES
                        or item["review_decision_ref"] is not None
                        or item["activation_binding_ref"] is not None
                    ):
                        raise Stop("failed_contract", f"self_claimed_review:{where}")
                elif kind == "MappingProposal":
                    if item["status"] not in MAPPING_STATUSES:
                        raise Stop("failed_contract", f"self_claimed_review:{where}")
                else:
                    if item["status"] not in JOIN_STATUSES:
                        raise Stop("failed_contract", f"self_claimed_review:{where}")
                    item["namespace_evidence"] = self._resolved(
                        context, item["namespace_evidence"], f"{where}/namespace_evidence",
                        unverified, "support",
                    )  # fmt: skip
                nested = NESTED_EVIDENCE.get(kind)
                for j, part in enumerate(item[nested] if nested else ()):
                    at = f"{where}/{nested}/{j}"
                    if not scope_within(part["scope"], context.scope):
                        raise Stop("failed_contract", f"scope_not_task:{at}")
                    for role in ("support", "contrary"):
                        part[role] = self._resolved(
                            context, part[role], f"{at}/{role}", unverified, role
                        )
        for member in ("support", "contrary"):
            output[member] = self._resolved(
                context, output[member], f"/{member}", unverified, member
            )
        output["unresolveds"] = [*output["unresolveds"], *unverified]
        status, code = output["status"], None
        if status in ("proposed", "completed_typed_judgment") and unverified:
            status, code = "needs_evidence", "evidence_unverified"
        elif status == "proposed" and not output["support"]:
            status, code = "needs_evidence", "support_missing"
        return output, status, code

    @staticmethod
    def _resolved(
        context: AttemptContext,
        items: Sequence[Any],
        pointer: str,
        unverified: list[str],
        role: str,
    ) -> list[dict[str, Any]]:
        kept = []
        for i, item in enumerate(items):
            resolved, reason = resolve_evidence(item, context.packet, context.receipt_ref, role)
            if resolved is None:
                unverified.append(f"evidence_unverified:{pointer}/{i}:{reason}"[:256])
            else:
                kept.append(resolved)
        return kept


class _Guard:
    """The attempt's cancel and deadline checks, and the first stop the reader raised (a
    procedure that catches it still ends there)."""

    def __init__(
        self,
        context: AttemptContext,
        clock: Callable[[], datetime],
        cancelled: Callable[[], bool],
        heartbeat: Callable[[], object] | None,
    ) -> None:
        self.context, self.clock, self.cancelled = context, clock, cancelled
        self.heartbeat = heartbeat
        self.first: Stop | None = None

    def stop(self, status: str, code: str) -> Stop:
        found = Stop(status, code)
        if self.first is None:
            self.first = found
        return found

    def reraise(self) -> None:
        if self.first is not None:
            raise self.first

    def check(self) -> None:
        self.reraise()
        if self.heartbeat is not None:
            # The kernel's claim first: once it is lost the kernel holds the job, so nothing more
            # is dispatched and the attempt is held too, whatever the task's own state.
            try:
                self.heartbeat()
            except LeaseLost as lost:
                raise self.stop("outcome_unknown", f"lease_lost:{lost.code}"[:256]) from None
            except Exception as error:
                code = f"lease_unknown:{type(error).__name__}"[:256]
                raise self.stop("outcome_unknown", code) from None
        if self.cancelled():
            raise self.stop("cancelled", "cancel_requested")
        if self.clock() >= self.context.deadline:
            raise self.stop("budget_exhausted", "deadline_reached")


def seal_outputs(
    realm: str,
    tenant_id: str,
    task_id: str,
    attempt: int,
    output: Mapping[str, Any],
    trace_ref: Mapping[str, Any],
) -> dict[str, Any]:
    """``output`` with every draft sealed with the server's identity: a mapping proposal is
    authored by the task and its production trace is the attempt's recorded trace."""
    sealed_output: dict[str, Any] = plain(output)
    for member, kind in OUTPUT_KINDS.items():
        sealed = []
        for i, item in enumerate(sealed_output[member]):
            if kind == "MappingProposal":
                item = item | {
                    "author_task_id": task_id,
                    "production_trace_refs": [plain(trace_ref)],
                }
            identifier = scoped_id(kind, realm, tenant_id, task_id, str(attempt), member, str(i))
            sealed.append(seal(item, identifier, "1", kind))
        sealed_output[member] = sealed
    return sealed_output


def cast_json(value: Any) -> JsonValue:
    value_json: JsonValue = value
    return value_json


__all__: Sequence[str] = (
    "AttemptContext",
    "AttemptReport",
    "Broker",
    "Meter",
    "Stop",
    "seal_outputs",
)
