"""The bounded broker: one attempt of one task under its frozen reservation (07 §6.1, §6.3).

``run_method`` runs the method the registry selected (never another) inside a ``Meter`` of the
attempt's reservation. Every model call, tool call, byte read and output record is taken from the
meter *before* it happens, so nothing dispatches past a ceiling: a zero model-call cap dispatches
no model call at all (``budget_exhausted``), an unknown maximum charge blocks the call
(``price_unknown``) and a paid call needs an authorized cash ceiling (``paid_dispatch_blocked``;
C202 "unknown payable price/max charge blocks paid dispatch").

* Tools: only the effective tools (the policy's, narrowed by the invocation) are callable, with a
  flat object of strings as arguments; ``read_packet_section`` answers one closed section of the
  exact packet as a bounded data envelope and every other tool goes to ``ToolServices``. A
  section's text is data: nothing in it can change the method, tools, sink, thresholds or labels.
* Model calls go through the ``ModelGateway`` seam only. Each answered call's observables are
  recorded through ``TaskConfigurations.record_receipt`` (the server judges them): a receipt that
  requires revalidation stops the attempt (``model_revalidation_required``), so a changed model
  is never dispatched again silently. A call that failed before sending is a known no-effect
  ``failed_transient``; one that may have been sent is ``outcome_unknown`` and its whole
  reservation stays held (no timeout-as-zero-cost).
* Output: the structured-output envelope (``decode_output``): an invalid one is
  ``failed_contract`` (never coerced into a positive), a provider refusal is ``abstained``
  (``provider_refusal``), a proposal without support is ``needs_evidence``. Drafts are sealed with
  the server's identity (``engine.task_configuration.seal``); a profile must cite the task's exact
  packet and a mapping proposal is authored by the task.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from engine.codec import JsonValue, encode
from engine.task_configuration import TaskConfigurations, seal

from .documents import OutputProblem, decode_output, digest_of, plain, scoped_id, wire_time
from .records import (
    DeterministicProcedures,
    GatewayFailure,
    ModelGateway,
    ModelRequest,
    ModelResponse,
    ToolCall,
    ToolServices,
)
from .vocabulary import (
    OUTPUT_KINDS,
    PACKET_SECTIONS,
    PACKET_TOOL,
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

    def charge(self, amount: int | None) -> None:
        if amount is None or self.cash_used is None:
            self.cash_used = None
            return
        self.cash_used += amount
        self.cash_remaining -= amount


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
    cash: int = 0


@dataclass
class AttemptReport:
    """What one attempt did: its status, sealed drafts, evidence, trace and actual usage."""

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
    ) -> AttemptReport:
        meter = Meter(dict(context.reservation), context.cash)
        steps: list[dict[str, Any]] = []
        receipts: list[dict[str, Any]] = []
        unknown = False
        output: dict[str, Any] | None = None
        status: str = "failed_contract"
        code: str | None = "no_output"
        try:
            if context.method == "deterministic":
                raw = self._deterministic(context, meter, steps)
            else:
                raw = self._model(context, meter, steps, receipts, clock, cancelled, command_id)
            output, status, code = self._finish(context, meter, raw)
        except Stop as stop:
            status, code = stop.status, stop.code
            unknown = stop.status == "outcome_unknown"
        return AttemptReport(
            status, code, output, steps, receipts, dict(meter.used), meter.cash_used, unknown
        )

    # --- tools ---------------------------------------------------------------------------------

    def _reader(
        self, context: AttemptContext, meter: Meter, steps: list[dict[str, Any]]
    ) -> Callable[[ToolCall], dict[str, Any]]:
        def read(call: ToolCall) -> dict[str, Any]:
            tool, arguments = call.tool, call.arguments
            if type(tool) is not str or tool not in context.tools:
                raise Stop("blocked_policy", f"tool_not_permitted:{tool}"[:256])
            if tool in SINK_TOOLS:
                raise Stop("blocked_policy", f"sink_escape_refused:{tool}")
            if (
                not isinstance(arguments, Mapping)
                or any(type(k) is not str or type(v) is not str for k, v in arguments.items())
                or len(encode(cast_json(dict(arguments)))) > TOOL_ARGUMENT_MAX
            ):
                raise Stop("failed_contract", "tool_arguments_invalid")
            if not meter.take("tool_calls", 1):
                raise Stop("budget_exhausted", "tool_calls_exhausted")
            if tool == PACKET_TOOL:
                section = arguments.get("section")
                if set(arguments) != {"section"} or section not in PACKET_SECTIONS:
                    raise Stop("failed_contract", "packet_section_invalid")
                result: dict[str, Any] = {
                    "tool": tool,
                    "section": section,
                    "data": plain(context.packet[section]),
                }
            else:
                found = (
                    None
                    if self.tools is None
                    else self.tools.invoke(context.realm, context.tenant_id, tool, dict(arguments))
                )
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
                raise Stop("budget_exhausted", "input_bytes_exhausted")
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
        self, context: AttemptContext, meter: Meter, steps: list[dict[str, Any]]
    ) -> Any:
        if self.procedures is None:
            raise Stop("blocked_policy", "procedure_unavailable")
        reader = self._reader(context, meter, steps)
        raw = self.procedures.run(context.task_kind, reader, context.tools)
        if raw is None:
            raise Stop("blocked_policy", "procedure_unavailable")
        return raw

    def _model(
        self,
        context: AttemptContext,
        meter: Meter,
        steps: list[dict[str, Any]],
        receipts: list[dict[str, Any]],
        clock: Callable[[], datetime],
        cancelled: Callable[[], bool],
        command_id: str,
    ) -> Any:
        program, prompt = context.program, context.prompt
        if program is None or prompt is None or self.gateway is None:
            raise Stop("blocked_policy", "model_gateway_unavailable")
        reader = self._reader(context, meter, steps)
        transcript: list[dict[str, Any]] = []
        while True:
            if cancelled():
                raise Stop("cancelled", "cancel_requested")
            if not meter.take("model_calls", 1):
                raise Stop("budget_exhausted", "model_calls_exhausted")
            bound = self.gateway.max_charge(program)
            if bound is None:
                meter.give_back("model_calls", 1)
                raise Stop("blocked_policy", "price_unknown")
            if bound > 0 and bound > meter.cash_remaining:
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
            request = ModelRequest(
                program, prompt, tuple(transcript), context.tools, max_in, max_out
            )
            try:
                response = self.gateway.call(request)
            except GatewayFailure as failure:
                if not failure.sent:
                    meter.give_back("model_calls", 1)
                    raise Stop("failed_transient", failure.code[:256]) from None
                meter.charge(None)
                raise Stop("outcome_unknown", failure.code[:256]) from None
            self._account(meter, response, max_in, max_out, bound)
            receipt = self._receipt(context, response, clock, command_id, len(receipts) + 1)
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
            if receipt.document()["revalidation_state"] == "required":
                raise Stop("blocked_policy", "model_revalidation_required")
            if response.refusal is not None:
                raise Stop("abstained", "provider_refusal")
            if response.tool_call is not None:
                transcript.append(reader(response.tool_call))
                continue
            return response.output

    @staticmethod
    def _account(
        meter: Meter, response: ModelResponse, max_in: int, max_out: int, bound: int
    ) -> None:
        tokens_in, tokens_out = response.input_tokens, response.output_tokens
        if type(tokens_in) is not int or type(tokens_out) is not int:
            meter.charge(None)
            raise Stop("outcome_unknown", "usage_unreported")
        over = tokens_in > max_in or tokens_out > max_out
        if response.charge is not None and (response.charge < 0 or response.charge > bound):
            over = True
        meter.take("input_tokens", min(tokens_in, max_in))
        meter.take("output_tokens", min(tokens_out, max_out))
        if over:
            # The provider exceeded what was reserved: its actual usage is not within the
            # reservation, so the attempt's spend is unknown and its whole reservation is held.
            meter.charge(None)
            raise Stop("outcome_unknown", "usage_exceeds_reservation")
        meter.charge(response.charge)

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
        for member, kind in OUTPUT_KINDS.items():
            sealed = []
            for i, item in enumerate(output[member]):
                if kind == "SemanticMappingProfile" and dict(item["packet_ref"]) != dict(
                    context.packet_ref
                ):
                    raise Stop("failed_contract", f"profile_packet_mismatch:/{member}/{i}")
                if kind == "MappingProposal":
                    item = item | {"author_task_id": context.task_id}
                identifier = scoped_id(
                    kind,
                    context.realm,
                    context.tenant_id,
                    context.task_id,
                    str(context.attempt),
                    member,
                    str(i),
                )
                sealed.append(seal(item, identifier, "1", kind))
            output[member] = sealed
        status, code = output["status"], None
        if status == "proposed" and not output["support"]:
            status, code = "needs_evidence", "support_missing"
        return output, status, code


def cast_json(value: Any) -> JsonValue:
    value_json: JsonValue = value
    return value_json


__all__: Sequence[str] = ("AttemptContext", "AttemptReport", "Broker", "Meter", "Stop")
