"""A normalization job is admitted for exactly one request and stays bound to it."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from engine.execution import JobPlan
from engine.normalization import NormalizationRefusal, job_plan, payload_of
from tests.support.execution import limits
from tests.support.normalization import (
    AT,
    NormalizationWorld,
    later,
    refingerprinted,
    request_document,
)
from tests.support.semantic_eligibility import TENANT

from .support import refused

Doc = dict[str, Any]


def planned(request: Doc) -> JobPlan:
    return job_plan(
        request, tenant_id=TENANT, scope_id="A", authority_ref="authority:fixture",
        limits=limits(), created_at=AT, not_before=AT, deadline_at=later(60),
        lease_key="lease-job-A", parent_job_id="native-job-A",
    )  # fmt: skip


def test_the_payload_is_the_requests_own_fingerprint() -> None:
    request = request_document()
    plan = planned(request)
    assert plan.payload_digest == request["request_fingerprint"]
    assert plan.payload_ref == f"normalization:{plan.payload_digest}"
    assert (plan.kind, plan.job_id, plan.effect_key) == (
        "normalize", "job-A", "program-1:native-batch-v2-1"
    )  # fmt: skip
    assert (plan.budget_ledger_id, plan.cancellation_scope_id) == ("fixture-root", "cancel-A")


def test_a_stated_fingerprint_is_not_taken_for_the_payload() -> None:
    request = request_document() | {"request_fingerprint": "0" * 64}
    assert payload_of(request)[1] == request_document()["request_fingerprint"]


CLAIMED: dict[str, Callable[[Doc], Any]] = {  # what only a claim can state
    "fence": lambda r: r.update(fence=2),
    "generation": lambda r: (
        r.update(cancellation_generation=4),
        r["execution_request"].update(current_control_generation=4),
    ),
    "inference": lambda r: r["execution_request"].update(inference_at="2026-11-12T13:16:00Z"),
    "use": lambda r: r["execution_request"]["current_policy_binding"].update(
        evaluation_evidence_locator="scenario://renewed"
    ),
}
BOUND: dict[str, Callable[[Doc], Any]] = {  # what the admitted run does
    "run": lambda r: r.update(run_id="other"),
    "limits": lambda r: r["limits"].update(max_output_assertions=1),
    "who set the limits": lambda r: r["limits"]["binding_ref"].update(id="other-limits"),
    "inputs": lambda r: r["execution_request"]["observation_ids"].reverse(),
    "base": lambda r: r["base_snapshot"][1].update(sequence=2),
    "root": lambda r: r.update(root_budget_id="other"),
}


@pytest.mark.parametrize("case", CLAIMED)
def test_a_job_is_admitted_before_it_is_claimed(case: str) -> None:
    request = request_document()
    CLAIMED[case](request)
    assert payload_of(request) == payload_of(request_document())


@pytest.mark.parametrize("case", BOUND)
def test_another_request_is_another_payload(case: str) -> None:
    request = request_document()
    BOUND[case](request)
    assert payload_of(request) != payload_of(request_document())


@pytest.mark.parametrize("member", ["run_id", "base_snapshot", "execution_request"])
def test_a_request_without_a_bound_member_has_no_payload(member: str) -> None:
    request = request_document()
    del request[member]
    with pytest.raises(NormalizationRefusal) as caught:
        payload_of(request)
    assert (caught.value.kind, caught.value.code) == ("invalid", "request_malformed")


def test_a_job_admitted_for_another_request_authorizes_none(world: NormalizationWorld) -> None:
    """Effect key, root, cancellation scope, generation and fence are all this request's."""
    admitted = copy.deepcopy(world.request)
    world.request["limits"]["max_output_assertions"] = 1
    world.jobs.payload_digest = payload_of(admitted)[1]
    assert refused(world) == ("stale", "job_of_another_payload")
    world.request = refingerprinted(admitted)
    assert not world.run().replayed


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"kind": "extract"}, "job_of_another_kind"),
        ({"prefix": "extraction:"}, "job_of_another_payload"),
    ],
)
def test_a_job_of_another_kind_authorizes_none(
    world: NormalizationWorld, changes: Doc, code: str
) -> None:
    """Another kernel may state the same digest for a payload of its own."""
    for name, value in changes.items():
        setattr(world.jobs, name, value)
    assert refused(world) == ("stale", code)


@pytest.mark.parametrize("answer", ["", None, 7])
def test_a_job_whose_payload_nobody_states_authorizes_nothing(
    world: NormalizationWorld, answer: Any
) -> None:
    world.jobs.admitted = answer
    world.jobs.payload_digest = answer if answer is not None else ()
    assert refused(world) == ("unavailable", "job_unknown")
