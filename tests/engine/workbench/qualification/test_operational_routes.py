"""ARCH-C18 over the shared HTTP handler: metrics, costs and audit from their owners' sources, and
diagnostic-bundle requests that never carry secrets or payloads (OPS04 AC-UI, AC4)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.workbench.commands import Ref
from engine.workbench.qualification import DIAGNOSTIC_RETENTION_MAX, MetricEvent, MetricRecord
from tests.engine.workbench.operator_surfaces.support import shape_problems
from tests.engine.workbench.qualification.support import bundle, code
from tests.engine.workbench.support import T0
from tests.support.qualification import audit_entry, cost_readout, metric_observation


def seed_metrics(world, *observations):
    world.sources.metric_records = [
        MetricRecord(f"metric-{i}", body, T0) for i, body in enumerate(observations)
    ]


def test_metrics_are_served_exactly_as_the_source_reports_them(qualification):
    world = qualification
    seed_metrics(world, metric_observation(), metric_observation(status="measured"))
    listed = world.json("/v1/engine/metrics")
    assert shape_problems(listed, "Wire_arch_c18_1") == []
    assert [i["status"] for i in listed["items"]] == ["synthetic", "measured"]
    one = world.json("/v1/engine/metrics/metric-0")
    assert shape_problems(one, "Wire_arch_c18_2") == []
    assert one["state"]["lifecycle"] == "synthetic"  # never presented as measured
    assert code(world.get("/v1/engine/metrics/metric-9")) == (404, "absent")


@pytest.mark.parametrize(
    "bad",
    [
        metric_observation(p95=float("nan")),
        metric_observation(status="healthy"),
        metric_observation(eligible=-1),
        {"metric": "x"},
    ],
)
def test_a_metric_out_of_shape_is_unknown_never_a_placeholder(qualification, bad):
    world = qualification
    seed_metrics(world, bad)
    assert world.get("/v1/engine/metrics").status_code == 503


def test_metric_history_names_actors_by_pseudonym(qualification):
    world = qualification
    seed_metrics(world, metric_observation())
    evidence = Ref("urn:enargeia:test:1", "Readout", "r1")
    world.sources.events["metric-0"] = (
        MetricEvent(T0, "some-collector", "observed", (evidence,)),
        MetricEvent(T0, world.principal("owner"), "annotated", ()),
    )
    history = world.json("/v1/engine/metrics/metric-0/history")
    assert shape_problems(history, "Wire_arch_c18_3") == []
    first, second = history["items"]
    assert first["actor_display"].startswith("principal ") and second["actor_display"] == "you"
    assert "some-collector" not in str(history)
    assert code(world.get("/v1/engine/metrics/metric-9/history")) == (404, "absent")


@pytest.mark.parametrize("path", ["/v1/engine/metrics", "/v1/engine/costs", "/v1/engine/audit"])
@pytest.mark.parametrize("failure", ["lose", "raising"])
def test_a_source_that_loses_its_answer_is_unknown(qualification, path, failure):
    world = qualification
    getattr(world.sources, failure).add(path.rsplit("/", 1)[1])
    assert world.get(path).status_code == 503


def test_without_sources_every_operational_read_is_a_typed_503(qualification):
    world = qualification
    world.owner.sources = None
    for path in ("/v1/engine/metrics", "/v1/engine/costs", "/v1/engine/audit"):
        assert code(world.get(path)) == (503, "dependency_unavailable")


def test_cost_readouts_are_the_sources_and_closed(qualification):
    world = qualification
    world.sources.cost_items = [cost_readout()]
    listed = world.json("/v1/engine/costs")
    assert shape_problems(listed, "Wire_arch_c18_4") == []
    assert listed["items"] == [cost_readout()]
    world.sources.cost_items = [cost_readout() | {"total": 0}]
    assert world.get("/v1/engine/costs").status_code == 503


def test_audit_entries_pseudonymize_the_actor_and_say_so(qualification):
    world = qualification
    world.sources.audit_items = [audit_entry("operator-7"), audit_entry(world.principal("owner"))]
    listed = world.json("/v1/engine/audit")
    assert shape_problems(listed, "Wire_arch_c18_5") == []
    first, second = listed["items"]
    assert first["actor_id"].startswith("principal ") and second["actor_id"] == "you"
    assert first["redaction_codes"] == ["actor_pseudonymized"]
    assert "operator-7" not in str(listed)


def test_operational_lists_page_by_position(qualification):
    world = qualification
    world.sources.audit_items = [audit_entry("a", id=f"audit-{i}") for i in range(3)]
    page_one = world.json("/v1/engine/audit?limit=2")
    assert len(page_one["items"]) == 2 and page_one["next_cursor"] == "2"
    page_two = world.json("/v1/engine/audit?limit=2&cursor=2")
    assert len(page_two["items"]) == 1 and page_two["next_cursor"] is None
    assert world.get("/v1/engine/audit?cursor=9").status_code == 400


def test_a_diagnostic_bundle_request_is_recorded_not_assembled(qualification):
    world = qualification
    operation = world.accepted("arch_c18_6", bundle())
    target = operation["target_ref"]
    assert target["kind"] == "DiagnosticBundleDraft"
    assert operation["state"] == "succeeded"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"include_secret_values": True}, (400, "invalid_request")),
        ({"include_source_payloads": True}, (400, "invalid_request")),
        ({"include": ["raw_payloads"]}, (400, "invalid_request")),
        ({"from": "2026-12-28T11:00:00"}, (400, "invalid_request")),
        ({"retention_seconds": 0}, (400, "invalid_request")),
        ({"until": "2026-12-28T10:00:00Z"}, (422, "invalid_semantics")),
        ({"retention_seconds": DIAGNOSTIC_RETENTION_MAX + 1}, (422, "invalid_semantics")),
    ],
)
def test_a_bundle_request_never_carries_secrets_payloads_or_an_unbounded_retention(
    qualification, changes, expected
):
    assert code(qualification.command("arch_c18_6", bundle(**changes))) == expected


def test_the_maximum_retention_is_accepted(qualification):
    world = qualification
    world.accepted("arch_c18_6", bundle(retention_seconds=DIAGNOSTIC_RETENTION_MAX))
    assert timedelta(seconds=DIAGNOSTIC_RETENTION_MAX) == timedelta(days=30)


def test_a_platform_scope_command_is_refused(qualification):
    """A command without a tenant (the platform scope) is the library owner's alone."""
    from engine.workbench.commands import CommandRefusal

    owner = qualification.owner

    class Platform:
        tenant_id = None
        input = bundle()

    with pytest.raises(CommandRefusal, match="platform_scope_required"):
        owner._record(Platform(), "DiagnosticBundleDraft", {"expected_previous": None})
