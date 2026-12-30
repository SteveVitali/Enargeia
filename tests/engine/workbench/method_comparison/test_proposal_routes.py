"""``c201_ui18_4`` over the mounted HTTP transport: the shared command protocol, then the library's
own rules; each refusal is typed and records nothing (ADR-260)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.method_comparison import MethodComparisons
from tests.engine.workbench.evaluation_runs.support import error_codes, response_body
from tests.engine.workbench.method_comparison.support import COMPARISONS, ComparisonRouteWorld
from tests.support.evaluation_design import ext_ref
from tests.support.evaluation_runs import EVALUATOR
from tests.support.source_catalog import REALM


def test_a_proposal_is_an_operation_with_its_exact_records(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    response, _, _ = w.propose(run, index=1, decision="request_changes")
    assert response.status_code == 202, response.content
    sent = response_body(response)
    (held,) = w.recorded(run)
    assert sent["target_ref"] == dict(held.review.ref)
    assert sent["result_refs"] == [dict(held.review.ref), dict(held.comparison_ref)]
    assert held.review.author_id == w.runs.principal
    assert held.reason == "Isolated synthetic evaluation fixture; no live authority, no model"
    # Nothing was promoted: the arm's binding, result and scope are what the run produced.
    stored = w.runs.world.runs.run(REALM, run.run_id, tenant_id=w.runs.tenant)
    assert stored == run


@pytest.mark.parametrize("study", ["A", "B"])
def test_promoting_an_inconclusive_study_is_422(
    workbench_mount: Any, workbench_client: Any, study: str
) -> None:
    """``promotion-inconclusive`` through the real handler, current control and budget root."""
    w = ComparisonRouteWorld(workbench_mount, workbench_client, study, None)
    run = w.reviewable_run()
    response, _, _ = w.propose(run, decision="approve")
    assert response.status_code == 422, response.content
    assert response_body(response)["code"] == "invalid_semantics"
    assert error_codes(response) == {
        ("/input/decision",
         "claim_blocked:required_metric_unmeasured:precision:arm-baseline")
    }  # fmt: skip
    assert w.recorded(run) == ()


def test_a_no_protocol_run_never_supports_a_transfer_claim(
    workbench_mount: Any, workbench_client: Any
) -> None:
    """``legacy-run-new-claim``."""
    w = ComparisonRouteWorld(workbench_mount, workbench_client, None)
    run = w.reviewable_run()
    response, _, _ = w.propose(run, decision="approve")
    assert response.status_code == 422, response.content
    assert error_codes(response) == {("/input/decision", "claim_blocked:study_protocol_absent")}
    assert w.recorded(run) == ()


def test_a_replay_is_one_proposal_and_a_changed_body_is_refused(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    first, if_match, key = w.propose(run)
    assert first.status_code == 202, first.content
    replay, _, _ = w.propose(run, key=key, if_match=if_match)
    assert replay.status_code == 202
    assert response_body(replay)["target_ref"] == response_body(first)["target_ref"]
    changed, _, _ = w.propose(run, key=key, if_match=if_match, decision="abstain")
    assert changed.status_code == 409, changed.content
    assert len(w.recorded(run)) == 1


def test_the_admission_is_required_and_exact(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    response, _, _ = w.propose(run, if_match='"not-an-admission"')
    assert response.status_code == 412, response.content
    assert w.recorded(run) == ()


@pytest.mark.parametrize(
    ("state", "status"), [("exhausted", 429), ("absent", 422), (None, 503)]
)
def test_the_original_budget_root_is_current(
    comparison_routes: ComparisonRouteWorld, state: str | None, status: int
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    w.provider.root = state
    response, _, _ = w.propose(run)
    assert response.status_code == status, response.content
    w.provider.root = "admitted"
    assert w.recorded(run) == ()


def test_the_runs_own_author_is_refused(comparison_routes: ComparisonRouteWorld) -> None:
    """The signed caller ran the evaluation: even appointed, it never reviews it."""
    w = comparison_routes
    run = w.runs.completed_run()
    assert run.request.author_id == w.runs.principal != EVALUATOR
    w.runs.world.design.appoint(w.runs.principal, "independent_evaluator")
    w.runs.world.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
    response, _, _ = w.propose(run)
    assert response.status_code == 403, response.content
    assert response_body(response)["code"] == "forbidden"
    assert w.recorded(run) == ()


def test_another_tenants_candidate_is_404(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    response, _, _ = w.propose(run, who="other")
    assert response.status_code == 404, response.content
    assert error_codes(response) == {("/input/candidate_ref", "candidate_unresolved")}


def test_a_stale_readout_is_409(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    cited = w.compared.proposal_body(run)["readout_refs"]
    w.runs.world.lock(run, actor=w.runs.principal, root="catalog-root")
    response, _, _ = w.propose(run, readout_refs=cited)
    assert response.status_code == 409, response.content
    assert error_codes(response) == {("/input/readout_refs/0", "readout_superseded")}


def test_a_malformed_review_is_400_and_no_locator_is_accepted(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    """A reference is an identity: a URL member is refused, so nothing is ever fetched."""
    w = comparison_routes
    run = w.reviewable_run()
    exact = w.compared.proposal_body(run)
    impact = exact["impact_ref"] | {"url": "https://attacker.invalid/"}
    for raw, code in (
        (exact | {"threshold": "0.1"}, ("/input/threshold", "unexpected")),
        (exact | {"decision": "promote"}, ("/input/decision", "enum")),
        ({k: v for k, v in exact.items() if k != "rubric_ref"}, ("/input/rubric_ref", "required")),
        (exact | {"impact_ref": impact}, ("/input/impact_ref/url", "unexpected")),
    ):
        response, _, _ = w.propose(run, raw=raw)
        assert response.status_code == 400, response.content
        assert code in error_codes(response)
    assert w.recorded(run) == ()


def test_a_nul_reason_is_400(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    response, _, _ = w.propose(run, reason="a\x00b")
    assert response.status_code == 400, response.content
    assert w.recorded(run) == ()


def test_an_unreachable_owner_is_a_typed_503_that_releases_the_key(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    w.compared.methods.fails = True
    response, _, key = w.propose(run)
    assert response.status_code == 503, response.content
    assert response_body(response)["code"] == "current_authority_unknown"
    w.compared.methods.fails = False
    assert w.recorded(run) == ()
    again, _, _ = w.propose(run, key=key)
    assert again.status_code == 202, again.content


@pytest.mark.parametrize("after", [False, True])
def test_an_untyped_failure_is_known_only_when_nothing_was_recorded(
    comparison_routes: ComparisonRouteWorld, monkeypatch: pytest.MonkeyPatch, after: bool
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    propose = MethodComparisons.propose

    def failing(self: Any, *args: Any, **asked: Any) -> Any:
        if after:
            propose(self, *args, **asked)
        raise RuntimeError("synthetic: the process failed")

    monkeypatch.setattr(MethodComparisons, "propose", failing)
    response, _, _ = w.propose(run)
    code = response_body(response)["code"]
    if after:
        assert code != "current_authority_unknown", response.content
        assert len(w.recorded(run)) == 1
    else:
        assert (response.status_code, code) == (503, "current_authority_unknown")
        assert w.recorded(run) == ()


def test_the_comparison_names_a_superseded_proposal(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    response, _, _ = w.propose(run)
    assert response.status_code == 202, response.content
    w.runs.world.lock(run, actor=w.runs.principal, root="catalog-root")
    state = w.runs.json(f"{COMPARISONS}/{w.comparison_id(run)}")["state"]
    assert any(o.startswith("proposal:reject:superseded:arm-baseline:") for o in state["omissions"])
