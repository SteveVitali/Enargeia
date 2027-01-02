"""AC1: the current processor permission of a model program is the admission desk's recorded
use review of the external processing act, bound to the program's provider and to a declared
task-processing purpose, and judged again now by the one evaluator (ADR-183 §2). These tests
compose the production ``DeskProcessorAuthority`` with the real admission desk, never only the
fixture processor."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from engine.control import CONTROL_UNAVAILABLE
from engine.task_configuration import (
    PROCESSOR_SCOPE_VERSION,
    PROGRAM_KIND,
    PROMPT_KIND,
    ConfigurationRefusal,
    DeskProcessorAuthority,
    TaskConfigurations,
    processor_authority_ref,
)
from engine.use_policy import SourceHold, body_sha256
from tests.engine.task_configuration.support import refusal
from tests.support.admission import PURPOSE
from tests.support.native_contracts import REALM, ContractWorld, contract_world
from tests.support.task_configuration import TaskWorld, program_body, prompt_body, task_world
from tests.support.use_policy import R1

PROVIDER = "first-party"  # the processor the fixture desk's reviews name


def desk(acts: tuple[str, ...] = ("process_external", "store")) -> tuple[ContractWorld, Any]:
    world = contract_world(datetime.now(UTC), native_acts=acts)
    review = world.desk.review(REALM, world.native_reviews["process_external"])
    assert review is not None
    return world, review


def program(review: Any, **changes: Any) -> dict[str, Any]:
    return {"processor_authority_ref": processor_authority_ref(review), "provider": PROVIDER} | (
        changes
    )


def hold(world: ContractWorld, at: datetime) -> None:
    """A source hold on R1, recorded after the review: every review over R1 is denied now."""
    world.desk.policy.install_hold(
        SourceHold("H-1", frozenset({R1}), frozenset(), "protected", True, "operator", at), now=at
    )


def test_the_desk_review_of_external_processing_permits_exactly() -> None:
    world, review = desk()
    authority = DeskProcessorAuthority(world.desk, {PURPOSE})
    exact = processor_authority_ref(review)
    assert exact == {
        "id": review.evaluation.id,
        "version": PROCESSOR_SCOPE_VERSION,
        "kind": "UseScope",
        "schema_version": "1",
        "digest": body_sha256(review.scope),
    }
    now = review.at
    assert authority.judge(REALM, world.tenant, program(review), now) == "permit"
    for wrong, reason in (
        (exact | {"digest": "f" * 64}, "processor_not_exact"),
        (exact | {"version": "2"}, "processor_not_exact"),
        (exact | {"kind": "Other"}, "processor_wrong_kind"),
        (exact | {"id": "use-eval-absent"}, "processor_unknown"),
    ):
        judged = authority.judge(REALM, world.tenant, program(review) | {
            "processor_authority_ref": wrong
        }, now)  # fmt: skip
        assert judged == reason
    assert authority.judge(REALM, "tenant-other", program(review), now) == "processor_unknown"


def test_a_review_of_another_act_is_no_processor_permission() -> None:
    world, _ = desk()
    authority = DeskProcessorAuthority(world.desk, {PURPOSE})
    review = world.desk.review(REALM, world.native_reviews["store"])
    assert review is not None
    judged = authority.judge(REALM, world.tenant, program(review), review.at)
    assert judged == "processor_act_store"


def test_the_review_permits_only_the_providers_it_names() -> None:
    world, review = desk()
    assert [p["value"] for p in review.scope["processors"]] == [PROVIDER]
    authority = DeskProcessorAuthority(world.desk, {PURPOSE})
    for vendor in ("hosted-vendor-x", "hosted-vendor-y", "First-Party"):
        judged = authority.judge(REALM, world.tenant, program(review, provider=vendor), review.at)
        assert judged == "processor_provider_not_reviewed"


def test_the_review_purpose_must_be_a_declared_task_processing_purpose() -> None:
    world, review = desk()
    assert review.scope["purpose"] == PURPOSE
    for declared in ((), ("model-task-processing",)):
        authority = DeskProcessorAuthority(world.desk, declared)
        judged = authority.judge(REALM, world.tenant, program(review), review.at)
        assert judged == "processor_purpose_not_task"


def test_a_hold_after_the_review_denies_through_the_one_evaluator() -> None:
    world, review = desk()
    authority = DeskProcessorAuthority(world.desk, {PURPOSE})
    assert authority.judge(REALM, world.tenant, program(review), review.at) == "permit"
    later = review.at + timedelta(seconds=1)
    hold(world, later)
    judged = authority.judge(REALM, world.tenant, program(review), later)
    assert judged.startswith("processor_") and judged != "permit"


def test_unavailable_control_is_unknown_never_a_permit() -> None:
    world, review = desk()
    authority = DeskProcessorAuthority(world.desk, {PURPOSE})
    world.desk.control = CONTROL_UNAVAILABLE
    found = refusal(lambda: authority.judge(REALM, world.tenant, program(review), review.at))
    assert (found.kind, found.code) == ("unavailable", "policy_service_unavailable")


def composed(world: ContractWorld, at: datetime) -> TaskWorld:
    """A task world whose registry judges processor permission with the production authority
    over the real admission desk (``DeskProcessorAuthority``, the declared purpose)."""
    tasks = task_world(at)
    tasks.tenant = world.tenant
    tasks.admit_for(world.tenant)
    tasks.configurations = TaskConfigurations(
        tasks.budgets,
        DeskProcessorAuthority(world.desk, {PURPOSE}),
        tasks.references,
        tasks.knowledge.packages,
    )
    return tasks


def record(tasks: TaskWorld, review: Any, at: datetime, tag: str, **changes: Any) -> Any:
    prompt = tasks.configurations.create(
        REALM, PROMPT_KIND, prompt_body(), tenant_id=tasks.tenant, actor="a",
        command_id=f"p-{tag}", operation_id="t", now=at,
    )  # fmt: skip
    body = program_body(
        prompt.head.ref, processor_authority_ref=processor_authority_ref(review), **changes
    )
    return tasks.configurations.create(
        REALM, PROGRAM_KIND, body, tenant_id=tasks.tenant, actor="a", command_id=f"m-{tag}",
        operation_id="t", now=at,
    )  # fmt: skip


def test_the_registry_records_only_programs_of_the_reviewed_provider() -> None:
    world, review = desk(("process_external",))
    tasks = composed(world, review.at)
    state = record(tasks, review, review.at, "own", provider=PROVIDER)
    assert tasks.configurations.availability(REALM, state, review.at) == ("available", [])
    for vendor in ("hosted-vendor-x", "hosted-vendor-y"):
        found = refusal(lambda v=vendor: record(tasks, review, review.at, v, provider=v))
        assert (found.kind, found.code) == ("forbidden", "processor_not_current")


def test_a_recorded_program_is_disabled_once_the_review_no_longer_permits() -> None:
    world, review = desk(("process_external",))
    tasks = composed(world, review.at)
    state = record(tasks, review, review.at, "own", provider=PROVIDER)
    later = review.at + timedelta(seconds=1)
    hold(world, later)
    availability, reasons = tasks.configurations.availability(REALM, state, later)
    assert availability == "disabled"
    assert [r for r in reasons if r.startswith("processor_not_current:")] == reasons
    world.desk.control = CONTROL_UNAVAILABLE
    assert tasks.configurations.availability(REALM, state, later) == (
        "unknown",
        ["processor_authority_unknown"],
    )
    assert isinstance(refusal(lambda: record(tasks, review, later, "x")), ConfigurationRefusal)
