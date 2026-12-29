"""AC2, 07 §6.3: a call whose actual charge is unknown holds its whole declared bound, so the next
paid call is judged against what remains; an attempt with an unknown charge is never a success, a
proposal or a trusted draft: the task store holds it as the kernel job does
(``reconciliation_hold``) until it is reconciled. Provider-reported negatives are refused."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.semantic_tasks import (
    AttemptReport,
    Broker,
    OutcomeUnknown,
    SemanticTaskHandler,
    ToolCall,
)
from tests.support.semantic_tasks import (
    ScriptedGateway,
    SemanticTaskWorld,
    attempt_context,
    envelope,
    response,
)
from tests.support.task_configuration import REALM, TENANT

READ = ToolCall("read_packet_section", {"section": "catalog_refs"})
FULL = {"model_calls": 3, "input_tokens": 4000, "output_tokens": 1000, "tool_calls": 4,
        "input_bytes": 100000, "records": 10}  # fmt: skip


def broker_run(world: SemanticTaskWorld, gateway: ScriptedGateway, *, cash: int,
               method: str = "adaptive_proposal") -> Any:  # fmt: skip
    program = world.program(tool_schema_refs=[]).head.document()
    prompt = world.configs.configurations.resolve(
        REALM, "PromptVersion", program["prompt_artifact_ref"], tenant_id=TENANT
    )
    assert prompt is not None
    ctx = attempt_context(world, program, prompt[1].document(), method=method,
                          reservation=FULL, cash=cash)  # fmt: skip
    broker = Broker(world.configs.configurations, gateway, None, None)
    return broker.run_method(ctx, clock=world.tick, cancelled=lambda: False, command_id="c")


@pytest.mark.parametrize(("cash", "bound"), [(5, 5), (100, 60)])
def test_an_unknown_charge_holds_its_bound_for_the_next_paid_call(
    world: SemanticTaskWorld, cash: int, bound: int
) -> None:
    gateway = ScriptedGateway(
        [response(tool_call=READ, charge=None, provider_response_id="u-1"),
         response(envelope(world), charge=bound, provider_response_id="u-2")],
        charge_bound=bound,
    )  # fmt: skip
    report = broker_run(world, gateway, cash=cash)
    assert len(gateway.requests) == 1  # the second paid call no longer fits what remains
    assert report.status == "outcome_unknown" and report.cash_used is None
    assert report.output is None and len(report.receipt_refs) == 1


def test_a_known_charge_leaves_the_rest_for_the_next_call(world: SemanticTaskWorld) -> None:
    gateway = ScriptedGateway(
        [response(tool_call=READ, charge=30, provider_response_id="k-1"),
         response(envelope(world), charge=30, provider_response_id="k-2")],
        charge_bound=60,
    )  # fmt: skip
    report = broker_run(world, gateway, cash=100)
    assert len(gateway.requests) == 2 and report.status == "proposed"
    assert report.cash_used == 60


def test_an_answered_call_of_unknown_charge_is_never_a_success(world: SemanticTaskWorld) -> None:
    gateway = ScriptedGateway([response(envelope(world), charge=None)], charge_bound=0)
    report = broker_run(world, gateway, cash=0)
    assert (report.status, report.error_code) == ("outcome_unknown", "charge_unknown")
    assert report.output is None and report.usage_unknown


def test_the_task_store_holds_an_unknown_charge_with_no_draft(world: SemanticTaskWorld) -> None:
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy))
    world.gateway.script = [response(envelope(world), charge=None)]
    report = world.run(task)
    held = world.current(task)
    assert report.status == "outcome_unknown"
    assert held.state == "reconciliation_hold" and held.attempts[0].state == "unknown"
    assert held.result() is None and held.draft() is None and held.draft_ref is None
    assert held.receipts  # the answered call was still recorded through record_receipt
    assert [e.action for e in held.events][-1] == "outcome_unknown:charge_unknown"


class _Reports:
    """A task store stand-in whose attempt reports whatever it is given."""

    def __init__(self, report: AttemptReport) -> None:
        self.report = report

    def reservation(self, realm: str, tenant: str, task: str, job: str) -> Any:
        return ({"model_calls": 1}, 5)

    def run_attempt(
        self, realm: str, tenant: str, task: str, job: str, *, clock: Any, heartbeat: Any = None
    ) -> Any:
        return self.report


def _job(task_id: str, job_id: str) -> Any:
    return SimpleNamespace(
        job_id=job_id, spec={"payload_ref": f"semantic-task:{REALM}/{TENANT}/{task_id}"}
    )


@pytest.mark.parametrize(
    "report",
    [
        AttemptReport("proposed", None, None, [], [], {"model_calls": 1}, None),
        AttemptReport("proposed", None, None, [], [], {"model_calls": 1}, 0, usage_unknown=True),
        AttemptReport("outcome_unknown", "x", None, [], [], {}, 0),
    ],
)
def test_the_handler_never_commits_an_unknown_spend(report: AttemptReport) -> None:
    handler = SemanticTaskHandler(_Reports(report))  # type: ignore[arg-type]
    with pytest.raises(OutcomeUnknown):
        handler.run(_job("task-1", "job-1"), SimpleNamespace(attempt_id="a"), lambda: None)  # type: ignore[arg-type,return-value]


def test_the_handler_commits_a_known_spend() -> None:
    report = AttemptReport("proposed", None, None, [], [], {"model_calls": 1}, 3)
    outcome = SemanticTaskHandler(_Reports(report)).run(  # type: ignore[arg-type]
        _job("task-1", "job-1"),
        SimpleNamespace(attempt_id="a"),
        lambda: None,  # type: ignore[arg-type,return-value]
    )
    assert outcome.effect_state == "committed"


@pytest.mark.parametrize("bound", [-1, True, 1.5])
def test_an_invalid_charge_bound_blocks_dispatch(world: SemanticTaskWorld, bound: Any) -> None:
    gateway = ScriptedGateway([response(envelope(world), charge=None)], charge_bound=bound)
    report = broker_run(world, gateway, cash=0)
    assert (report.status, report.error_code) == ("blocked_policy", "price_invalid")
    assert gateway.requests == []


@pytest.mark.parametrize(
    "usage",
    [{"input_tokens": -500}, {"output_tokens": -1}, {"input_tokens": True}],
)
def test_negative_or_untyped_usage_is_unreported(world: SemanticTaskWorld,
                                                 usage: dict[str, Any]) -> None:  # fmt: skip
    gateway = ScriptedGateway([response(envelope(world), **usage)])
    report = broker_run(world, gateway, cash=0)
    assert (report.status, report.error_code) == ("outcome_unknown", "usage_unreported")
    assert report.cash_used is None and len(report.receipt_refs) == 1


@pytest.mark.parametrize("charge", [-1, True, 2.5])
def test_a_negative_or_untyped_charge_is_an_unknown_spend(world: SemanticTaskWorld,
                                                          charge: Any) -> None:  # fmt: skip
    gateway = ScriptedGateway([response(envelope(world), charge=charge)], charge_bound=5)
    report = broker_run(world, gateway, cash=5)
    assert (report.status, report.error_code) == ("outcome_unknown", "usage_exceeds_reservation")


@pytest.mark.parametrize(
    ("cash_used", "usage_unknown"), [(None, False), (0, True)]
)  # fmt: skip
def test_the_task_store_never_trusts_a_report_of_unknown_spend(
    world: SemanticTaskWorld, cash_used: int | None, usage_unknown: bool
) -> None:
    """The store's own rule, whatever the broker says: a report whose spend or usage is unknown
    is held, even when its status claims a proposal."""
    task = world.invoke(world.invocation(world.policy()))
    claimed = AttemptReport("proposed", None, envelope(world), [], [], {"records": 1},
                            cash_used, usage_unknown)  # fmt: skip
    world.tasks.broker.run_method = lambda *a, **k: claimed  # type: ignore[method-assign]
    world.run(task)
    held = world.current(task)
    assert held.state == "reconciliation_hold" and held.result() is None and held.draft() is None
