"""The root-budget, capacity, cost and work routes over the mounted kernel.

The original root ledger is read, never reset: its approved limits, spent, reserved and
unresolved reservations, its immutable journal and its current snapshot, through the ARCH-C12
and C201-UI16 routes alike. Budget decisions are validated and then refused before any effect:
no G4 transition revises approved limits, no budget owner is appointed by a fixture, and no
source-gate owner exists (D-FUND06-5). Capacity, cost and work frames whose producers do not
exist answer an unknown frame, never an empty or fabricated one.
"""

from __future__ import annotations

import json

import pytest

from tests.engine.workbench.jobs.support import problem, refusal_of

pytestmark = pytest.mark.pg


def _decision(http, ledger_id: str, **changes):
    state = http.json("arch_c12_2", ledger_id)
    document = state["document"]
    approved = document["approved_limits"]
    body = {
        "root_ref": state["state"]["ref"],
        "expected_revision": "none",
        "limits": [
            {
                "dimension": "attempts",
                "new_limit": approved["attempts"],
                "unit": "attempt",
                "currency": None,
            },
        ],
        "expires_at": approved["expires_at"],
        "review_refs": [],
        "preserve_spent_and_reserved": True,
    }
    return {**body, **changes}


def test_both_budget_route_families_read_the_one_original_ledger(jobs_http):
    """ARCH-C12 and C201-UI16 read the same root ledger: the list, the inspection (the caller's
    blocked decision actions), the journal and the current snapshot are equal across them."""
    world = jobs_http.world
    world.admit("job-l")
    world.admit("job-m", parent="job-l")
    world.adopt("ledger-job-l")
    world.worker.run_once()
    for ops in (("arch_c12_1", "c201_ui16_1"), ("arch_c12_2", "c201_ui16_2")):
        first, second = (jobs_http.json(op, "" if op.endswith("_1") else "ledger-job-l")
                         for op in ops)  # fmt: skip
        if "items" in first:
            assert [i["ledger_id"] for i in first["items"]] == ["ledger-job-l"]
            assert first["items"] == second["items"]
        else:
            assert first["document"] == second["document"]
            assert first["state"]["ref"] == second["state"]["ref"]
    ledger = jobs_http.json("arch_c12_2", "ledger-job-l")
    document = ledger["document"]
    assert document["spent"]["attempts"] == 2 and document["spent"]["child_jobs"] == 1
    assert document["authority_to_increase"] is False
    actions = {a["operation_id"]: a for a in ledger["state"]["actions"]}
    assert actions["arch_c12_5"]["reason_code"] == "budget_owner_unappointed"
    history = jobs_http.json("arch_c12_3", "ledger-job-l")
    assert history["items"] == jobs_http.json("c201_ui16_3", "ledger-job-l")["items"]
    assert history["completeness"] == "partial"
    assert history["omission_codes"] == ["reconciliation_lookups_not_journaled"]
    actions_seen = [h["action"] for h in history["items"]]
    # The root's admission writes its JobSpec and approved Limits at one database instant.
    assert set(actions_seen[:2]) == {
        "job job-l admitted (ready)",
        "root ledger opened with approved limits",
    }
    assert any("budget decision" in a or "BudgetDecision" in a for a in actions_seen)
    snapshot = jobs_http.json("arch_c12_4", "ledger-job-l")
    assert snapshot["items"] == [document]
    assert snapshot["omission_codes"] == ["ledger_snapshots_not_retained"]


def test_a_budget_decision_never_changes_the_approved_limits(jobs_http):
    """A decision that would raise or lower a limit, extend the expiry or name an unknown
    dimension is refused (422) before any effect: no G4 transition revises approved limits."""
    world = jobs_http.world
    world.admit("job-n")
    root = "ledger-job-n"
    raised = _decision(jobs_http, root)
    raised["limits"][0]["new_limit"] += 1
    assert refusal_of(jobs_http, "arch_c12_5", raised, budget_root=root) == (
        422,
        "limit_change_unsupported",
    )
    unknown = _decision(jobs_http, root)
    unknown["limits"][0]["dimension"] = "gpu_hours"
    assert refusal_of(jobs_http, "c201_ui16_6", unknown, budget_root=root) == (
        422,
        "unknown_dimension",
    )
    later = _decision(jobs_http, root, expires_at="2999-01-01T00:00:00Z")
    assert refusal_of(jobs_http, "arch_c12_5", later, budget_root=root) == (
        422,
        "limit_change_unsupported",
    )


def test_a_budget_decision_needs_its_exact_ledger_head_and_revision(jobs_http):
    """An unknown root is 404, a changed ledger head 409 and a stale decision revision 412."""
    world = jobs_http.world
    world.admit("job-o")
    root = "ledger-job-o"
    missing = _decision(jobs_http, root)
    missing["root_ref"] = {**missing["root_ref"], "id": "ledger-none"}
    assert refusal_of(jobs_http, "arch_c12_5", missing, budget_root=root) == (
        404,
        "budget_root_absent",
    )
    stale_head = _decision(jobs_http, root)
    stale_head["root_ref"] = {**stale_head["root_ref"], "digest": "0" * 64}
    assert refusal_of(jobs_http, "arch_c12_5", stale_head, budget_root=root) == (
        409,
        "budget_head_differs",
    )
    stale = _decision(jobs_http, root, expected_revision="0")
    assert refusal_of(jobs_http, "arch_c12_5", stale, budget_root=root) == (
        412,
        "budget_revision_differs",
    )


def test_no_budget_decision_is_recorded_without_an_owner_and_a_source_gate(jobs_http):
    """An unappointed caller is refused 403; even an appointed budget owner is refused 503
    because no source-gate owner is connected: nothing is written (the human leg stays
    D-FUND06-5's)."""
    world = jobs_http.world
    world.admit("job-x")
    root = "ledger-job-x"
    body = _decision(jobs_http, root)
    assert refusal_of(jobs_http, "arch_c12_5", body, budget_root=root) == (
        403,
        "budget_owner_unappointed",
    )
    world.owner.budget_owners = frozenset({jobs_http.context.principal_id})
    assert refusal_of(jobs_http, "c201_ui16_6", body, budget_root=root) == (
        503,
        "source_gate_unavailable",
    )
    count = world.value(
        "SELECT count(*) FROM j1_contract.budget_decision WHERE root_ledger_id=%s", root
    )
    assert count == 0


def test_a_malformed_budget_decision_is_refused_with_its_field_errors(jobs_http):
    """The closed decoder reports every field error (400) before any lookup."""
    world = jobs_http.world
    world.admit("job-y")
    body = {"root_ref": {}, "limits": [{"dimension": 3}], "preserve_spent_and_reserved": False}
    response, _, _ = jobs_http.command("arch_c12_5", body, budget_root="ledger-job-y")
    assert problem(response) == (400, "invalid_request")
    pointers = {e["pointer"] for e in json.loads(response.content)["field_errors"]}
    assert {"/input/expected_revision", "/input/preserve_spent_and_reserved"} <= pointers


@pytest.mark.parametrize(
    ("operation_id", "omission"),
    [
        pytest.param("c201_ui10_2", "origin_rate_state_unavailable", id="stage-capacity"),
        pytest.param("c201_ui16_4", "allocation_policy_unavailable", id="cost-readouts"),
        pytest.param("c201_ui16_5", "work_projection_owner_unavailable", id="work-items"),
    ],
)
def test_frames_without_their_producer_are_unknown_not_empty(jobs_http, operation_id, omission):
    """Capacity, cost and work reads answer no fabricated rows: an unknown frame naming the
    missing producer (zero shown rows never establishes zero real records)."""
    page = jobs_http.json(operation_id)
    assert page["items"] == [] and page["completeness"] == "unknown"
    assert page["omission_codes"] == [omission]


def test_origin_rate_state_and_uninstalled_commands_are_unavailable(jobs_http):
    """An origin's rate state is 503 (no origin registry), and the rate-policy, circuit and
    work-assignment commands are never installed: the shared protocol answers 503."""
    world = jobs_http.world
    world.admit("job-z")
    assert problem(jobs_http.get("c201_ui10_1", "origin-1")) == (503, "dependency_unavailable")
    for operation_id in ("c201_ui10_3", "c201_ui10_4", "c201_ui16_7"):
        response = jobs_http.precondition(operation_id)
        assert response.status_code == 503, (operation_id, response.content)
