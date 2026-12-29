"""Repair round 1 (ADR-222 §6): one visibility rule for reads, history, list and the
compare-and-set; every failing source is a typed 503; a NUL anywhere in a Ref is refused.
Regressions of the OPS04 review (MAJOR-5, MINOR-7) and audit (L1, L2)."""

from __future__ import annotations

from datetime import datetime

import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.qualification import decode_evaluation
from engine.workbench.qualification.owner import MetricEvent, MetricRecord
from tests.engine.workbench.qualification.support import code, evaluation, ref
from tests.support.qualification import metric_observation

LIST = "/v1/engine/compatibility"


def test_a_member_never_writes_over_or_hides_the_authors_record(qualification):
    """Review MAJOR-5: the member's history shows no head ref of the author's record, its own
    write under the same name is its own record, and the author still reads its own."""
    world = qualification
    authored = world.accepted("arch_c17_4", evaluation())["target_ref"]
    history = world.get(f"{LIST}/{authored['id']}/history", who="member")
    assert code(history) == (404, "absent")
    stale = world.command("arch_c17_4", evaluation(expected_previous=authored), who="member")
    assert code(stale) == (409, "conflict")  # guard head_changed: not its head
    own = world.accepted("arch_c17_4", evaluation(), who="member")["target_ref"]
    assert own["id"] != authored["id"]
    mine = world.json(f"{LIST}/{own['id']}", who="member")
    assert mine["state"]["ref"] == own
    theirs = world.json(f"{LIST}/{authored['id']}")
    assert theirs["state"]["ref"] == authored
    assert [i["plan"]["name"] for i in world.json(LIST)["items"]] == [evaluation()["name"]]
    entries = world.json(f"{LIST}/{authored['id']}/history")["items"]
    assert [e["after_ref"] for e in entries] == [authored]


def test_the_author_revises_its_own_record(qualification):
    world = qualification
    authored = world.accepted("arch_c17_4", evaluation())["target_ref"]
    revised = world.accepted("arch_c17_4", evaluation(version="2", expected_previous=authored))
    assert revised["target_ref"]["id"] == authored["id"]


@pytest.mark.parametrize("path", ["/v1/engine/metrics", "/v1/engine/costs", "/v1/engine/audit"])
def test_a_source_raising_anything_is_a_typed_503(qualification, path):
    """Review MINOR-7, audit L1."""

    def fails(*args):
        raise RuntimeError("source bug")

    setattr(qualification.sources, path.rsplit("/", 1)[1], fails)
    assert code(qualification.get(path)) == (503, "current_authority_unknown")


@pytest.mark.parametrize("observed_at", ["yesterday", datetime(2026, 12, 28, 12, 0), None])
def test_a_metric_record_with_a_bad_time_is_a_typed_503(qualification, observed_at):
    """Audit L1."""
    qualification.sources.metric_records.append(
        MetricRecord("m-1", metric_observation(), observed_at=observed_at)  # type: ignore[arg-type]
    )
    for path in ("/v1/engine/metrics/m-1", "/v1/engine/metrics"):
        assert code(qualification.get(path)) == (503, "current_authority_unknown")


def test_a_metric_event_with_a_bad_time_is_a_typed_503(qualification):
    from tests.engine.release.support import T0

    qualification.sources.metric_records.append(MetricRecord("m-1", metric_observation(), T0))

    event = MetricEvent("later", "actor", "observed", ())  # type: ignore[arg-type]
    qualification.sources.events["m-1"] = (event,)
    response = qualification.get("/v1/engine/metrics/m-1/history")
    assert code(response) == (503, "current_authority_unknown")


@pytest.mark.parametrize("member", ["id", "kind", "schema_uri", "version"])
def test_a_nul_anywhere_in_a_ref_is_refused(member):
    """Audit L2."""
    value = ref("Component", "python", "3.13.18")
    value[member] = value[member][:2] + "\x00" + value[member][2:]
    with pytest.raises(CommandRefusal) as refused:
        decode_evaluation(evaluation(component_versions=[value]))
    assert refused.value.status == 400
    assert "nul_character" in repr(refused.value.field_errors)


def test_a_nul_in_a_ref_is_a_400_over_http(qualification):
    body = evaluation(writer_version_ref=ref("Writer", "w\x00", "1"))
    response = qualification.command("arch_c17_4", body)
    assert response.status_code == 400 and b"nul_character" in response.content


# --- repair round 2 (ADR-223 §9, §11) --------------------------------------------------------


def test_capacity_counts_only_the_callers_own_records(qualification, monkeypatch):
    """Re-review MINOR-6: one member filling its own namespace never fills the tenant's, and
    the 429 is about the caller's records only."""
    monkeypatch.setattr("engine.workbench.qualification.owner.RECORDS_PER_AUTHOR", 2)
    world = qualification
    world.accepted("arch_c17_4", evaluation(name="a"))
    world.accepted("arch_c17_4", evaluation(name="b"))
    full = world.command("arch_c17_4", evaluation(name="c"))
    assert code(full) == (429, "capacity")
    world.accepted("arch_c17_4", evaluation(name="a"), who="member")
    world.accepted("arch_c17_4", evaluation(name="b"), who="member")


@pytest.mark.parametrize("member", ["id", "kind", "schema_uri", "version"])
def test_a_nul_in_the_expected_previous_ref_is_refused(member):
    """Re-review RR8."""
    value = ref("CompatibilityEvaluationDraft", "evaluation-1", "1")
    value[member] = value[member][:1] + "\x00" + value[member][1:]
    with pytest.raises(CommandRefusal) as refused:
        decode_evaluation(evaluation(expected_previous=value))
    assert refused.value.status == 400
    assert "nul_character" in repr(refused.value.field_errors)
