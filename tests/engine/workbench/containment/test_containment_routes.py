"""The four C201-UI17 operations through the shared HTTP handler: one path for browser and API."""

from __future__ import annotations

import json

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.workbench.routes import CONTAINMENT_ROUTES
from tests.engine.workbench.containment.support import (
    ContainmentWorld,
    context_body,
    control,
    graph,
    ref,
)
from tests.support.containment import plan_body
from tests.support.provenance import CompleteSemantic, ScriptedAdapter, all_adapters


def _body(response) -> dict:
    return json.loads(response.content)


def test_the_shipped_runtime_refuses_every_ui17_route(workbench_mount, workbench_client) -> None:
    """No containment owner or provider connected: every UI17 route is a typed 503."""
    world = ContainmentWorld(workbench_mount, workbench_client)
    workbench_mount.command_provider = None
    workbench_mount.containment = None
    seen = {}
    for path, method, operation_id in CONTAINMENT_ROUTES:
        if method == "GET":
            response = world.session.get(path)
        else:
            response = world.session.post(
                path,
                {"context": context_body(world.context.tenant_id), "input": {}},
                HTTP_IDEMPOTENCY_KEY="k",
                HTTP_IF_MATCH="m",
            )
        seen[operation_id] = (response.status_code, _body(response)["code"])
    assert {status for status, _ in seen.values()} == {503}, seen
    assert set(seen) == {f"c201_ui17_{i}" for i in range(1, 5)}


def test_the_recovery_runs_read_starts_empty(containment_world: ContainmentWorld) -> None:
    """Empty first use: zero plans in the declared frame, not a missing answer."""
    found = containment_world.runs()
    assert found["items"] == [] and found["completeness"] == "complete_in_frame"
    assert found["next_cursor"] is None and found["policy_epoch"] == "5"


def test_a_recovery_plan_is_authored_from_empty_and_listed_with_its_receipt(
    containment_world: ContainmentWorld,
) -> None:
    response, _, _ = containment_world.command("c201_ui17_4", plan_body())
    assert response.status_code == 202, response.content
    operation = _body(response)
    assert operation["state"] == "succeeded"
    (created,) = operation["result_refs"]
    assert created["kind"] == "RecoveryPlanDraft" and created["version"] == "1"
    (item,) = containment_world.runs()["items"]
    assert item["plan"] == plan_body()
    assert item["operation"] == operation
    assert item["manifest"] is None and item["readiness"] is None
    assert item["negative_canary_readouts"] == [] and item["positive_canary_readouts"] == []
    assert item["missing_prerequisites"] == [
        "restore_manifest_unavailable",
        "restore_readiness_unavailable",
        "backup_copy_adapter_missing",
        "negative_canaries_not_run",
        "positive_canaries_undeclared",
        "effective_barriers_to_reconcile",
    ]


def test_a_plan_revision_names_the_exact_head(containment_world: ContainmentWorld) -> None:
    first, _, _ = containment_world.command("c201_ui17_4", plan_body())
    head = _body(first)["result_refs"][0]
    stale, _, _ = containment_world.command("c201_ui17_4", plan_body(version="2"))
    assert stale.status_code == 409
    revised, _, _ = containment_world.command(
        "c201_ui17_4", plan_body(version="2", expected_previous=head)
    )
    assert revised.status_code == 202
    reused, _, _ = containment_world.command(
        "c201_ui17_4", plan_body(version="2", expected_previous=_body(revised)["result_refs"][0])
    )
    assert reused.status_code == 409
    (item,) = containment_world.runs()["items"]
    assert item["plan"]["version"] == "2"


def test_a_malformed_plan_is_refused_with_every_field_error(
    containment_world: ContainmentWorld,
) -> None:
    response, _, _ = containment_world.command(
        "c201_ui17_4", plan_body(network_isolation=False, backup_digest="nope")
    )
    assert response.status_code == 400
    pointers = {e["pointer"] for e in _body(response)["field_errors"]}
    assert {"/input/network_isolation", "/input/backup_digest"} <= pointers
    assert containment_world.runs()["items"] == []


def test_containment_installs_the_proposed_barrier_once(
    containment_world: ContainmentWorld,
) -> None:
    body = control("ServingBarrier", "B-1", "1", ref("ContainmentProbe", "probe-serve"))
    response, if_match, key = containment_world.command("c201_ui17_3", body)
    assert response.status_code == 202, response.content
    operation = _body(response)
    # A cited ref is control basis, never per-gate containment evidence: effective, unverified.
    assert operation["state"] == "partial"
    assert operation["target_ref"]["kind"] == "ServingBarrier"
    assert operation["target_ref"]["version"] == "2"
    barrier = containment_world.authority.barriers.current("B-1")
    assert barrier is not None and barrier.state == "containment_unverified" and barrier.effective
    assert barrier.record["containment_evidence"] == ()
    cited = [b["path_or_url"] for b in barrier.record["control_basis_refs"]]
    assert any(c.endswith("#ContainmentProbe/probe-serve") for c in cited)
    replayed = containment_world.session.post(
        "/v1/engine/containment-commands",
        {"context": context_body(containment_world.context.tenant_id), "input": body},
        HTTP_IDEMPOTENCY_KEY=key,
        HTTP_IF_MATCH=if_match,
    )
    assert replayed.status_code == 202, replayed.content
    assert _body(replayed)["operation_id"] == operation["operation_id"]
    again, _, _ = containment_world.command("c201_ui17_3", body)
    assert again.status_code == 409  # the proposal head moved: a stale checkpoint
    assert len(containment_world.authority.barriers.history("B-1")) == 2


def test_without_cited_basis_the_barrier_is_containment_unverified(
    containment_world: ContainmentWorld,
) -> None:
    response, _, _ = containment_world.command("c201_ui17_3", control("ServingBarrier", "B-1", "1"))
    assert response.status_code == 202 and _body(response)["state"] == "partial"
    barrier = containment_world.authority.barriers.current("B-1")
    assert barrier is not None and barrier.state == "containment_unverified" and barrier.effective


def test_containment_without_current_control_installs_nothing(
    containment_world: ContainmentWorld,
) -> None:
    containment_world.authority.control = CONTROL_UNAVAILABLE
    response, _, _ = containment_world.command("c201_ui17_3", control("ServingBarrier", "B-1", "1"))
    assert response.status_code == 503
    assert _body(response)["code"] == "current_authority_unknown"
    barrier = containment_world.authority.barriers.current("B-1")
    assert barrier is not None and barrier.state == "proposed"


@pytest.mark.parametrize(
    ("body", "status"),
    [
        pytest.param(control("ServingBarrier", "B-1", None), 428, id="no-checkpoint"),
        pytest.param(control("ServingBarrier", "B-absent", "1"), 404, id="absent-barrier"),
        pytest.param(control("LineageManifest", "LM-A", "1"), 422, id="other-target-kind"),
        pytest.param(control("PropagationRun", "RUN-1", "9"), 409, id="stale-run-revision"),
    ],
)
def test_containment_refusals_are_typed_and_change_nothing(
    containment_world: ContainmentWorld, body: dict, status: int
) -> None:
    response, _, _ = containment_world.command("c201_ui17_3", body)
    assert response.status_code == status, response.content
    assert containment_world.authority.barriers.current("B-1").state == "proposed"
    assert containment_world.authority.runs.current("RUN-1").revision == 1


def test_advancing_a_run_without_layer_consumers_is_partial_and_names_them(
    containment_world: ContainmentWorld,
) -> None:
    """No consumer adapter: every layer unavailable, the run stays open (AC4 through HTTP)."""
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("PropagationRun", "RUN-1", "1")
    )
    assert response.status_code == 202, response.content
    operation = _body(response)
    assert operation["state"] == "running"
    assert operation["progress"] == {
        "completed": 0,
        "total": 12,
        "unit": "layers",
        "basis_ref": None,
    }
    run = containment_world.authority.runs.current("RUN-1")
    assert run is not None and run.state == "in_progress"
    assert all(o["state"] == "unavailable" for o in run.record["layer_outcomes"])


def test_advancing_a_run_with_every_consumer_completes_it_with_limits(
    containment_world: ContainmentWorld,
) -> None:
    containment_world.authority.adapters = all_adapters()
    containment_world.authority.semantic_impact = CompleteSemantic()
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("PropagationRun", "RUN-1", "1")
    )
    operation = _body(response)
    assert operation["state"] == "succeeded"
    assert operation["progress"]["completed"] == 12
    kinds = [r["kind"] for r in operation["result_refs"]]
    assert kinds == ["PropagationRun", "ServingBarrier"]


def test_a_failed_layer_shows_as_a_failed_operation(containment_world: ContainmentWorld) -> None:
    containment_world.authority.adapters = all_adapters(
        P12_backup_restore=ScriptedAdapter(inventoried=())
    )
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("PropagationRun", "RUN-1", "1")
    )
    assert _body(response)["state"] == "failed"


def test_impact_reports_manifests_barriers_and_runs(containment_world: ContainmentWorld) -> None:
    """Without a semantic impact owner the impact is partial (no total), never complete."""
    response, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "LM-A", "1"))
    )
    assert response.status_code == 202, response.content
    operation = _body(response)
    assert operation["state"] == "partial" and operation["progress"]["total"] is None
    found = {(r["kind"], r["id"]) for r in operation["result_refs"]}
    assert {("LineageManifest", "LM-A"), ("LineageManifest", "LM-O")} <= found
    assert ("ServingBarrier", "B-run") in found and ("PropagationRun", "RUN-1") in found


def test_impact_on_an_unknown_root_is_empty_and_partial(
    containment_world: ContainmentWorld,
) -> None:
    response, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("F2.NativeObservation", "x"))
    )
    operation = _body(response)
    assert operation["state"] == "partial" and operation["result_refs"] == []


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"max_depth": 4}, id="depth-over-3"),
        pytest.param({"max_nodes": 0}, id="no-nodes"),
        pytest.param({"direction": "sideways"}, id="direction"),
        pytest.param({"root_refs": []}, id="no-root"),
    ],
)
def test_a_graph_input_outside_its_bounds_is_refused(
    containment_world: ContainmentWorld, change: dict
) -> None:
    response, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "LM-A", "1"), **change)
    )
    assert response.status_code == 400


def test_an_unknown_edge_kind_is_invalid_semantics(containment_world: ContainmentWorld) -> None:
    response, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "LM-A", "1"), edge_kinds=["citation"])
    )
    assert response.status_code == 422


def test_a_permission_removed_refuses_before_any_effect(
    containment_world: ContainmentWorld,
) -> None:
    """Without the exact scoped permission neither the precondition nor the command passes."""
    _, if_match, _ = containment_world.command(
        "c201_ui17_3", control("ServingBarrier", "B-1", "1"), prepare_only=True
    )
    containment_world.provider.removed = frozenset({"engine.operations.control"})
    sent = containment_world.session.post(
        "/v1/engine/containment-commands",
        {
            "context": context_body(containment_world.context.tenant_id),
            "input": control("ServingBarrier", "B-1", "1"),
        },
        HTTP_IDEMPOTENCY_KEY="late-key",
        HTTP_IF_MATCH=if_match,
    )
    assert sent.status_code == 403
    assert containment_world.authority.barriers.current("B-1").state == "proposed"


def test_a_stale_policy_epoch_is_412(containment_world: ContainmentWorld) -> None:
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("ServingBarrier", "B-1", "1"), expected_policy_epoch="4"
    )
    assert response.status_code == 412
    assert containment_world.authority.barriers.current("B-1").state == "proposed"


def test_the_read_refuses_another_purposes_grant(containment_world: ContainmentWorld) -> None:
    containment_world.provider.narrowed[containment_world.context.principal_id] = frozenset()
    response = containment_world.session.get("/v1/engine/recovery-runs")
    assert response.status_code == 403


def test_another_tenants_barrier_or_run_is_absent(containment_world: ContainmentWorld) -> None:
    """A tenant-scoped barrier or run of another tenant is absent (404), unchanged, unnamed."""
    from tests.support.provenance import barrier, rv

    found = containment_world.authority
    found.barriers.propose(barrier("B-other", precision="tenant_use", tenant_id="tenant-other"))
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("ServingBarrier", "B-other", "1")
    )
    assert response.status_code == 404
    assert found.barriers.current("B-other").state == "proposed"
    assert rv("B-other").id not in response.content.decode()


def test_impact_without_current_control_is_refused(containment_world: ContainmentWorld) -> None:
    containment_world.authority.control = CONTROL_UNAVAILABLE
    response, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "LM-A", "1"))
    )
    assert response.status_code == 503


# --- the caller's own containment only (ADR-133 §§4-5) ---------------------------------------


def _learned() -> object:
    from datetime import timedelta

    from tests.engine.workbench.support import T0

    return T0 - timedelta(hours=1)


def test_a_platform_wide_barrier_is_never_installed_through_a_tenant_grant(
    containment_world: ContainmentWorld,
) -> None:
    from tests.support.provenance import barrier

    found = containment_world.authority
    found.barriers.propose(
        barrier("B-prod", precision="product", resources=(), product="P", learned_at=_learned())
    )
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("ServingBarrier", "B-prod", "1")
    )
    assert response.status_code == 403 and _body(response)["code"] == "forbidden"
    assert found.barriers.current("B-prod").state == "proposed"


def test_a_platform_wide_run_is_never_advanced_through_a_tenant_grant(
    containment_world: ContainmentWorld,
) -> None:
    from tests.support.provenance import barrier, budget, directive, manifest, rv
    from tests.support.use_policy import evidence

    found = containment_world.authority
    found.lineage.record(manifest("LM-S"))
    found.barriers.propose(barrier("B-shared", learned_at=_learned()))
    found.install_barrier("B-shared", rv("B-shared"), [evidence()], _learned())
    found.start_run("RUN-S", directive(affected=("LM-S",)), "B-shared", budget(), _learned())
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("PropagationRun", "RUN-S", "1")
    )
    assert response.status_code == 403
    assert found.runs.current("RUN-S").revision == 1


def test_a_run_over_another_tenants_private_output_is_absent(
    containment_world: ContainmentWorld,
) -> None:
    """A shared barrier fronting another tenant's private manifest: its run is not the
    caller's (404), whatever the barrier's own scope."""
    from tests.support.provenance import barrier, budget, directive, manifest, rv
    from tests.support.use_policy import evidence

    found = containment_world.authority
    found.lineage.record(manifest("P-other", origin="tenant_private", tenant_id="tenant-other"))
    found.barriers.propose(barrier("B-shared", learned_at=_learned()))
    found.install_barrier("B-shared", rv("B-shared"), [evidence()], _learned())
    found.start_run("RUN-X", directive(affected=("P-other",)), "B-shared", budget(), _learned())
    response, _, _ = containment_world.command(
        "c201_ui17_3", control("PropagationRun", "RUN-X", "1")
    )
    assert response.status_code == 404
    assert found.runs.current("RUN-X").revision == 1


def test_impact_never_traverses_another_tenants_private_lineage(
    containment_world: ContainmentWorld,
) -> None:
    """A guessed private root of another tenant answers exactly as an unknown root does, and
    whether another tenant derived from a shared manifest changes nothing in the answer."""
    from tests.support.provenance import CompleteSemantic, derived, manifest

    found = containment_world.authority
    found.semantic_impact = CompleteSemantic()
    found.lineage.record(manifest("LM-S2", resources=("R2",)))
    found.lineage.record(derived("P-other", "LM-S2") | {"tenant_id": "tenant-other"})
    hidden, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "P-other", "1"), direction="inbound")
    )
    unknown, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "nope", "1"), direction="inbound")
    )
    assert _body(hidden)["result_refs"] == [] == _body(unknown)["result_refs"]
    assert _body(hidden)["state"] == _body(unknown)["state"]
    shared, _, _ = containment_world.command(
        "c201_ui17_1", graph(ref("LineageManifest", "LM-S2", "1"), direction="outbound")
    )
    assert _body(shared)["state"] == "succeeded"
    assert {r["id"] for r in _body(shared)["result_refs"]} == {"LM-S2"}


def test_the_recovery_read_counts_only_the_callers_barriers_and_dispositions(
    containment_world: ContainmentWorld,
) -> None:
    from tests.support.provenance import barrier, disposition, manifest, rv
    from tests.support.use_policy import evidence

    found = containment_world.authority
    found.barriers.retire(
        "B-run", expected=rv("B-run", "2"), superseding_basis=[evidence()],
        rechecks_passed=True, control=found.control, now=_learned(),
    )  # fmt: skip
    found.record_disposition(disposition("RD-other"))
    found.lineage.record(
        manifest("P-other", origin="tenant_private", tenant_id="tenant-other", retention="RD-other")
    )
    other_plan = plan_body(retention_disposition_ref=ref("RetentionDisposition", "RD-other", "1"))
    response, _, _ = containment_world.command("c201_ui17_4", other_plan)
    assert response.status_code == 202
    before = containment_world.runs()["items"][0]["missing_prerequisites"]
    found.barriers.propose(
        barrier("B-o", precision="tenant_use", tenant_id="tenant-other", learned_at=_learned())
    )
    found.install_barrier("B-o", rv("B-o"), [evidence()], _learned())
    after = containment_world.runs()["items"][0]["missing_prerequisites"]
    assert before == after
    assert "effective_barriers_to_reconcile" not in after
    # Another tenant's retaining disposition reads as unresolved, as an unknown one does.
    assert "retention_disposition_unresolved" in after


def test_the_recovery_read_judges_the_dispositions_current_head(
    containment_world: ContainmentWorld,
) -> None:
    """A plan naming RD-keep@1 reads as resolved only while the ID's current head retains: once
    RD-keep@2 decides delete it is unresolved, as restore would find it (ADR-134 §5)."""
    from tests.support.provenance import disposition

    response, _, _ = containment_world.command("c201_ui17_4", plan_body())
    assert response.status_code == 202
    before = containment_world.runs()["items"][0]["missing_prerequisites"]
    assert "retention_disposition_unresolved" not in before
    deleted = disposition("RD-keep", decision="delete") | {"ref": {"id": "RD-keep", "version": "2"}}
    containment_world.authority.record_disposition(deleted)
    after = containment_world.runs()["items"][0]["missing_prerequisites"]
    assert "retention_disposition_unresolved" in after
