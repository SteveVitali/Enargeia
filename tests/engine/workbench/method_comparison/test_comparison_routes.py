"""``c201_ui18_2`` and ``e201_comparison_inspect`` over the mounted HTTP transport (ADR-260)."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from engine.evaluation_design import DesignRefusal, digest_of
from engine.evaluation_runs import RunRefusal, obligation_name
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal, CommandRegistry
from engine.workbench.method_comparison import METHOD_COMPARISON_PURPOSE
from engine.workbench.runtime import Runtime
from tests.engine.workbench.evaluation_runs.support import (
    context_body,
    response_body,
    shown_action,
)
from tests.engine.workbench.method_comparison.support import (
    COMPARISONS,
    PROPOSE,
    ROUTES,
    ComparisonRouteWorld,
    wire_valid,
)
from tests.engine.workbench.support import T0
from tests.support.evaluation_design import binomial_protocol, ext_ref, http_protocol
from tests.support.method_comparison import IMPACT, SUPPORTED, cost_pair, next_study
from tests.support.source_catalog import BUDGET_ROOT, REALM


def test_a_comparison_is_listed_and_inspected_as_one_document(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    listed = w.runs.json(COMPARISONS)
    assert wire_valid(listed, "Wire_c201_ui18_2") == []
    assert listed["completeness"] == "partial"
    assert listed["omission_codes"] == [f"inconclusive:{identifier}"]
    response = w.runs.get(f"{COMPARISONS}/{identifier}")
    assert response["Cache-Control"] == "no-store, private"
    found = response_body(response)
    assert wire_valid(found, "Wire_e201_comparison_inspect") == []
    assert found["document"] == listed["items"][0]
    state = found["state"]
    assert state["ref"]["id"] == identifier and state["lifecycle"] == "inconclusive"
    assert {"investigation_unrecorded", "result_undecided:arm-agent"} <= set(state["omissions"])
    assert shown_action(state, PROPOSE) == ("available", None)
    assert [link["resource_id"] for link in state["links"]] == [
        w.runs.evaluation_id(run, n) for n in range(3)
    ]
    # Everything a proposal must cite is in the state's own prerequisites.
    kinds = [r["kind"] for r in state["actions"][0]["prerequisite_refs"]]
    assert kinds == ["EvaluationBinding", "StudyReadout"] * 3


@pytest.mark.parametrize(("study", "ratio"), [("A", 1 / 11), ("B", 10 / 11)])
def test_the_two_studies_are_served_apart(
    workbench_mount: Any, workbench_client: Any, study: str, ratio: float
) -> None:
    """Study B's exact protocol numbers are not all JSON floats; its ratios still are served."""
    w = ComparisonRouteWorld(workbench_mount, workbench_client, study, None)
    run = w.reviewable_run()
    found = w.runs.json(f"{COMPARISONS}/{w.comparison_id(run)}")
    metrics = {m["metric_id"]: m for m in found["document"]["arms"][0]["metrics"]}
    assert metrics["accuracy"]["estimate"] == ratio
    assert metrics["accuracy"]["lower"] is None and metrics["accuracy"]["upper"] is None
    assert metrics["identification:accuracy"]["lower"] == ratio


def test_a_negative_proposal_and_its_investigation_stay_inspectable(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    response, _, _ = w.propose(run, index=2)
    assert response.status_code == 202, response.content
    investigation = w.compared.investigate(w.compared.draft(run))
    state = w.runs.json(f"{COMPARISONS}/{identifier}")["state"]
    proposal = response_body(response)["target_ref"]["id"]
    assert f"proposal:reject:current:arm-agent:{proposal}" in state["omissions"]
    assert f"investigation:reject:{investigation.investigation_id}" in state["omissions"]
    assert "investigation_unrecorded" not in state["omissions"]


def test_held_evidence_that_is_no_longer_current_is_named_and_kept(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    finding = w.runs.world.evidence.hold("basis", ext_ref("Finding", "contrary-1"))
    held = w.compared.investigate(w.compared.draft(run, contrary_refs=(finding,)))
    path = f"{COMPARISONS}/{w.comparison_id(run)}"
    before = w.runs.json(path)["state"]
    assert not any(o.startswith("investigation_not_current:") for o in before["omissions"])
    w.runs.world.evidence.supersede("basis", finding)
    found = w.runs.json(path)
    assert wire_valid(found, "Wire_e201_comparison_inspect") == []
    named = (
        f"investigation_not_current:{held.investigation_id}:contrary_refs:superseded:"
        f"Finding:contrary-1@{finding['version']}"
    )
    assert named in found["state"]["omissions"]
    assert found["state"]["etag"] != before["etag"]


def test_a_fallen_proposal_is_served_as_fallen_after_its_owner_recants(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    evidence = w.runs.world.evidence
    response, _, _ = w.propose(run, index=2)
    proposal = response_body(response)["target_ref"]["id"]
    path = f"{COMPARISONS}/{w.comparison_id(run)}"
    evidence.drop("impact", IMPACT)
    fallen = f"proposal:reject:impact_unresolved:arm-agent:{proposal}"
    assert fallen in w.runs.json(path)["state"]["omissions"]
    evidence.hold("impact", IMPACT)
    assert fallen in w.runs.json(path)["state"]["omissions"]
    # It is a stored fact, so the list names it even when nobody can judge the comparison.
    w.compared.methods.fails = True
    assert fallen in w.runs.json(COMPARISONS)["omission_codes"]


def test_an_invalidation_is_seen_at_the_next_read(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    before = w.runs.json(f"{COMPARISONS}/{identifier}")["state"]
    w.runs.world.label_truth("u1", "contradicted", actor="principal-second-labeler")
    after = w.runs.json(f"{COMPARISONS}/{identifier}")
    assert after["state"]["lifecycle"] == after["document"]["claim_eligibility"] == "invalidated"
    assert after["state"]["etag"] != before["etag"]
    assert w.runs.json(COMPARISONS)["omission_codes"] == [f"invalidated:{identifier}"]


def test_a_row_nobody_can_judge_is_named_and_the_others_served(
    comparison_routes: ComparisonRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = comparison_routes
    known = w.comparison_id(w.reviewable_run())
    world = w.runs.world
    protocol, world.protocol = world.protocol, None
    second = world.produce(world.admit(w.runs.charter(), root="catalog-root"))
    world.protocol = protocol
    other = w.comparison_id(second)
    judged = type(w.compared.comparisons).compared

    def compared(self: Any, realm: str, run: Any, **asked: Any) -> Any:
        if run.run_id == second.run_id:
            raise RunRefusal("unavailable", "arm_method_unknown:arm-agent")
        return judged(self, realm, run, **asked)

    assert len(w.runs.json(COMPARISONS)["items"]) == 2
    monkeypatch.setattr(type(w.compared.comparisons), "compared", compared)
    listed = w.runs.json(COMPARISONS)
    assert len(listed["items"]) == 1 and listed["completeness"] == "partial"
    assert set(listed["omission_codes"]) == {
        f"comparison_unknown:{other}", f"inconclusive:{known}"
    }  # fmt: skip
    alone = w.runs.get(f"{COMPARISONS}/{other}")
    assert alone.status_code == 503 and response_body(alone)["code"] == "current_authority_unknown"


def test_lists_page_by_cursor_and_keep_one_filtered_row(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    first = w.comparison_id(w.reviewable_run())
    world = w.runs.world
    protocol, world.protocol = world.protocol, None
    second = w.comparison_id(world.produce(world.admit(w.runs.charter(), root="catalog-root")))
    world.protocol = protocol
    page = w.runs.json(f"{COMPARISONS}?limit=1")
    assert page["next_cursor"] == first and len(page["items"]) == 1
    rest = w.runs.json(f"{COMPARISONS}?limit=1&cursor={first}")
    assert rest["next_cursor"] is None and rest["omission_codes"] == [f"inconclusive:{second}"]
    only = w.runs.json(f"{COMPARISONS}?filter_ref={second}")
    assert only["omission_codes"] == [f"inconclusive:{second}"]
    assert w.runs.get(f"{COMPARISONS}?cursor=gone").status_code == 410
    for query in ("limit=0", "limit=201", "order=cost"):
        assert w.runs.get(f"{COMPARISONS}?{query}").status_code == 400
    assert w.runs.get(f"{COMPARISONS}/{first}?limit=1").status_code == 400


def test_a_pending_run_is_named_and_never_compared(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    """Each read settles first: the run is compared once the kernel committed its attempt."""
    w = comparison_routes
    world = w.runs.world
    run = world.admit(w.runs.charter(), root="catalog-root")
    world.label_truth("u1", "supported")
    staged = world.stage(run)
    pending = w.runs.json(COMPARISONS)
    assert pending["items"] == []
    assert pending["omission_codes"] == [f"comparison_pending:{run.run_id}"]
    world.jobs.commit(staged)
    assert len(w.runs.json(COMPARISONS)["items"]) == 1


def test_another_tenant_sees_nothing(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    identifier = w.comparison_id(w.reviewable_run())
    assert w.runs.json(COMPARISONS, "other")["items"] == []
    assert w.runs.get(f"{COMPARISONS}/{identifier}", "other").status_code == 404
    assert w.runs.get(f"{COMPARISONS}/comparison-none").status_code == 404


def test_a_tenantless_grant_is_403(comparison_routes: ComparisonRouteWorld) -> None:
    """No tenant is assumed for a read or a proposal (D-OPS03-10)."""
    w = comparison_routes
    grant = SimpleNamespace(realm=REALM, tenant_id=None)
    acts: tuple[Callable[[], Any], ...] = (
        lambda: w.owner.read("c201_ui18_2", grant, "", {}, T0),  # type: ignore[arg-type]
        lambda: w.owner._propose(SimpleNamespace(tenant_id=None)),  # type: ignore[arg-type]
    )
    for act in acts:
        with pytest.raises(CommandRefusal) as caught:
            act()
        assert (caught.value.status, caught.value.guard) == (403, "platform_scope_required")


def test_a_missing_permission_is_403(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    assert METHOD_COMPARISON_PURPOSE == "method comparison"  # the scope a grant must name
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    w.provider.removed = {"engine.evaluation.review"}
    state = w.runs.json(f"{COMPARISONS}/{identifier}")["state"]
    assert shown_action(state, PROPOSE) == ("disabled", "permission_denied")
    w.provider.removed = {"engine.evaluation.read"}
    assert w.runs.get(COMPARISONS).status_code == 403
    assert w.runs.get(f"{COMPARISONS}/{identifier}").status_code == 403


def test_a_reader_who_cannot_review_is_told_why(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    w.runs.world.design.authorities.appointed.clear()
    # The labelers' lapsed appointments change the truth's standing; the reader's own reason is
    # the missing appointment.
    state = w.runs.json(f"{COMPARISONS}/{w.comparison_id(run)}")["state"]
    assert shown_action(state, PROPOSE) == ("blocked", "reviewer_not_appointed")


def test_an_eligible_study_is_still_inconclusive_without_an_adopted_threshold(
    workbench_mount: Any, workbench_client: Any
) -> None:
    w = ComparisonRouteWorld(
        workbench_mount, workbench_client,
        protocol=lambda refs: binomial_protocol(http_protocol(refs)),
    )  # fmt: skip
    world = w.runs.world
    for opportunity, verdict in SUPPORTED.items():
        world.label_truth(opportunity, verdict)
    run = world.produce(world.admit(w.runs.charter(), root="catalog-root"))
    document = w.runs.json(f"{COMPARISONS}/{w.comparison_id(run)}")["document"]
    assert document["claim_eligibility"] == "inconclusive"


def test_every_route_is_a_typed_503_without_an_owner(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    """The shipped runtime connects no owner and installs no handler."""
    w = comparison_routes
    assert Runtime.__dataclass_fields__["method_comparison"].default is None
    w.mount.method_comparison = None
    w.mount.command_registry = CommandRegistry(catalog())
    methods = []
    for path, method, operation_id in ROUTES:
        concrete = path.replace("{id}", "comparison-x")
        if method == "GET":
            got = w.runs.get(concrete)
        else:
            body = {"context": context_body(w.runs.tenant), "input": {}}
            got = w.runs.sessions["author"][0].post(
                concrete, body, HTTP_IDEMPOTENCY_KEY="k-1", HTTP_IF_MATCH="m"
            )
        methods.append(method)
        assert got.status_code == 503, (operation_id, got.content)
    assert sorted(methods) == ["GET", "GET", "POST"]


def _state(w: ComparisonRouteWorld, identifier: str) -> dict[str, Any]:
    found: dict[str, Any] = w.runs.json(f"{COMPARISONS}/{identifier}")["state"]
    return found


def test_a_negative_proposals_reason_and_impact_can_be_inspected(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    w.compared.costs.answers["arm-agent"] = []
    response, _, _ = w.propose(run, index=2, reason="the agent invents a site " + "x" * 300)
    assert response.status_code == 202, response.content
    w.compared.costs.answers["arm-agent"] = [cost_pair("arm-agent", root=BUDGET_ROOT)]
    proposal = response_body(response)["target_ref"]["id"]
    named = _state(w, identifier)["omissions"]
    assert all(len(text) <= 256 for text in named)
    (reason,) = [t for t in named if t.startswith(f"proposal_reason:{proposal}:")]
    assert "the agent invents a site" in reason
    assert f"proposal_impact:{proposal}:ImpactAssessment:impact-1@1" in named
    assert f"proposal_omission:{proposal}:cost_unavailable:arm-agent" in named


def test_a_recorded_proposal_changes_the_validator(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    before = _state(w, identifier)
    assert _state(w, identifier)["etag"] == before["etag"], "an unchanged state keeps it"
    assert w.propose(run, index=2, decision="abstain")[0].status_code == 202
    after = _state(w, identifier)
    assert before["etag"] != after["etag"] and before["ref"] != after["ref"]
    # Only how the proposal stands changed: the comparison's own version is the same.
    w.runs.world.evidence.drop("impact", IMPACT)
    lapsed = _state(w, identifier)
    assert lapsed["ref"] == after["ref"] and lapsed["etag"] != after["etag"]


def test_an_owed_duty_is_named_once(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    owed = ext_ref("Obligation", "retest-u2")
    w.runs.world.evidence.hold("obligation", owed)
    w.runs.world.lock(
        run, actor=w.runs.principal, root=BUDGET_ROOT, remaining_obligation_refs=[owed]
    )
    assert w.propose(run, index=2)[0].status_code == 202
    named = _state(w, w.comparison_id(run))["omissions"]
    assert [t for t in named if "retest-u2" in t] == [obligation_name(owed)]


def test_a_duty_only_a_proposal_names_is_served(comparison_routes: ComparisonRouteWorld) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    owed = ext_ref("Obligation", "retest-u1")
    w.runs.world.evidence.hold("obligation", owed)
    response, _, _ = w.propose(run, index=2, remaining_obligation_refs=[owed])
    assert response.status_code == 202
    named = _state(w, w.comparison_id(run))["omissions"]
    assert [t for t in named if "retest-u1" in t] == [obligation_name(owed)]


def test_an_outage_never_hides_a_recorded_negative_result(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    response, _, _ = w.propose(run, index=2, decision="abstain")
    proposal = response_body(response)["target_ref"]["id"]
    found = w.compared.investigate(w.compared.draft(run))
    w.compared.methods.fails = True
    listed = w.runs.json(COMPARISONS)
    assert listed["omission_codes"] == [
        f"comparison_unknown:{identifier}",
        f"proposal:abstain:unjudged:arm-agent:{proposal}",
        f"investigation:reject:{found.investigation_id}",
    ]
    alone = response_body(w.runs.get(f"{COMPARISONS}/{identifier}"))
    assert alone["status"] == 503 and alone["next_operation_ids"] == ["c201_ui18_2"]
    assert "still names every proposal" in alone["detail"]


@pytest.mark.parametrize(
    ("owner", "name"),
    [("designs", "study_protocol"), ("designs", "record"), ("runs", "judged"),
     ("runs", "evaluated_state")],
)  # fmt: skip
def test_an_untyped_owner_failure_is_a_typed_503(
    comparison_routes: ComparisonRouteWorld, monkeypatch: pytest.MonkeyPatch, owner: str, name: str
) -> None:
    w = comparison_routes
    identifier = w.comparison_id(w.reviewable_run())
    target = w.runs.world.design.designs if owner == "designs" else w.runs.world.runs

    def down(*args: Any, **asked: Any) -> Any:
        raise ConnectionError("synthetic: the store is down")

    monkeypatch.setattr(target, name, down)
    alone = w.runs.get(f"{COMPARISONS}/{identifier}")
    assert alone.status_code == 503
    assert response_body(alone)["code"] == "current_authority_unknown"
    # The failure is that row's state, never the list's.
    assert w.runs.json(COMPARISONS)["omission_codes"] == [f"comparison_unknown:{identifier}"]


@pytest.mark.parametrize("identifier", [5, "", "x" * 5000])
def test_a_malformed_cost_reference_is_never_a_schema_invalid_200(
    comparison_routes: ComparisonRouteWorld, identifier: Any
) -> None:
    w = comparison_routes
    known = w.comparison_id(w.reviewable_run())
    ref, document = cost_pair("arm-agent", root=BUDGET_ROOT)
    digest = digest_of("CostReadout", str(identifier), "1", document)
    w.compared.costs.answers["arm-agent"] = [(ref | {"id": identifier, "digest": digest}, document)]
    assert w.runs.get(f"{COMPARISONS}/{known}").status_code == 503


def test_no_action_is_offered_without_an_evidence_owner(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    w.runs.world.runs.evidence = None
    state = _state(w, w.comparison_id(run))
    assert shown_action(state, PROPOSE) == ("blocked", "impact_authority_unknown")


def test_an_identifier_holding_a_nul_names_nothing(
    comparison_routes: ComparisonRouteWorld,
) -> None:
    grant = SimpleNamespace(realm=REALM, tenant_id=comparison_routes.runs.tenant)
    for identifier in ("a\x00b", "", "x" * 257):
        with pytest.raises(CommandRefusal) as caught:
            comparison_routes.owner.read(
                "e201_comparison_inspect", grant, identifier, {}, T0  # type: ignore[arg-type]
            )  # fmt: skip
        assert caught.value.status == 400


def test_the_next_study_and_why_it_no_longer_runs_are_named(
    comparison_routes: ComparisonRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = comparison_routes
    run = w.reviewable_run()
    identifier = w.comparison_id(run)
    study = next_study(w.compared)
    draft = w.compared.draft(run, action="continue", candidate_ref=None, next_study_ref=study)
    held = w.compared.investigate(draft).investigation_id
    named = _state(w, identifier)["omissions"]
    assert f"next_study:{study['id']}:{study['version']}" in named
    assert not any(t.startswith("next_study_not_runnable") for t in named)

    def expired(*args: Any, **asked: Any) -> Any:
        raise DesignRefusal("conflict", "protocol_expired", "/expires_at")

    monkeypatch.setattr(w.runs.world.design.designs, "runnable_protocol", expired)
    named = _state(w, identifier)["omissions"]
    assert f"next_study_not_runnable:protocol_expired:{held}" in named
