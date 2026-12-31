"""One effect key runs once: the recorded result is served unchanged, only after everything it
rests on is judged again now; a changed request is a conflict and an unknown outcome no attempt."""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable
from typing import Any

import pytest

from engine.normalization import NormalizationRefusal
from engine.normalization.documents import check_result, decode_request
from engine.semantic_rules import plain
from tests.support.normalization import (
    LICENCE,
    PERMIT,
    NormalizationWorld,
    expected_result,
    later,
    refingerprinted,
    request_document,
)
from tests.support.semantic_eligibility import EPOCH, TENANT

from .support import recorded_result, refused, rerecord


def renewed(world: NormalizationWorld) -> None:
    """An hour later: the same effect under a new claim, use evaluation and inference clock."""
    world.at = later(3600)
    world.jobs.fence = world.request["fence"] = 2
    world.jobs.claimed_at = later(3590)
    world.execution["inference_at"] = "2026-11-12T13:16:00Z"
    evaluation = world.execution["current_policy_binding"]["f1_evaluation"]
    evaluation.update(id="renewed-use", evaluated_at="2026-11-12T13:15:00Z")


def test_the_same_effect_is_served_unchanged(world: NormalizationWorld) -> None:
    first = world.run()
    asked = len(world.facts.lineages)
    again = world.run()
    assert (first.replayed, again.replayed) == (False, True)
    assert plain(again.result) == plain(first.result)
    assert len(world.facts.lineages) == asked and world.runs.asked.count("record") == 1


def test_renewed_authority_rewrites_no_earlier_inference(world: NormalizationWorld) -> None:
    first = plain(world.run().result)
    renewed(world)
    served = world.run()
    assert served.replayed and plain(served.result) == first
    for proposal in first["emission_batch"]["proposals"]:
        assert proposal["produced_at"] == "2026-11-12T12:16:00Z"
        assert proposal["current_policy_binding"]["f1_evaluation"]["id"] == "semantic-execution-use"
    assert ("renewed-use", "A") in world.use.judged  # type: ignore[union-attr]


CHANGED: dict[str, Callable[[NormalizationWorld], Any]] = {
    "another run": lambda w: w.request.update(run_id="other"),
    "other limits": lambda w: w.request["limits"].update(max_bytes=999_999),
    "another request": lambda w: w.execution.update(request_id="other"),
    "a changed program": lambda w: w.program(lambda b: b["mapping_edges"][0].update(
        unresolveds=["changed"])),
    "one observation less": lambda w: (w.execution["observation_ids"].pop(),
                                       w.execution["native_subject_bindings"].pop()),
}  # fmt: skip


@pytest.mark.parametrize("case", CHANGED)
def test_a_changed_request_under_the_same_key_conflicts(
    world: NormalizationWorld, case: str
) -> None:
    world.run()
    recorded = dict(world.runs.rows)
    CHANGED[case](world)
    assert refused(world) == ("conflict", "effect_conflict")
    assert world.runs.rows == recorded


def test_an_unknown_outcome_is_no_fresh_attempt(world: NormalizationWorld) -> None:
    world.run()
    key = (TENANT, world.execution["effect_key"])
    world.runs.rows[key] = dataclasses.replace(world.runs.rows[key], completed=False)
    assert refused(world) == ("unavailable", "run_outcome_unknown")
    assert not world.runs.rows[key].completed


def test_a_record_that_answers_a_truth_for_completion_is_unknown(world: NormalizationWorld) -> None:
    world.run()
    key = (TENANT, world.execution["effect_key"])
    world.runs.rows[key] = dataclasses.replace(world.runs.rows[key], completed=1)  # type: ignore[arg-type]
    assert refused(world) == ("unavailable", "run_outcome_unknown")


def test_a_record_of_another_effect_is_a_conflict(world: NormalizationWorld) -> None:
    world.run()
    key = (TENANT, world.execution["effect_key"])
    world.runs.rows[key] = dataclasses.replace(world.runs.rows[key], effect_key="other")
    kind, _ = refused(world)
    assert kind == "conflict" or kind == "unavailable"


def test_an_effect_is_one_tenants(world: NormalizationWorld) -> None:
    world.run()
    (row,) = world.runs.rows.values()
    world.runs.rows = {("another-tenant", row.effect_key): row}
    assert world.run().replayed is False


def test_a_recorded_result_is_not_served_where_its_input_is_no_longer_permitted(
    world: NormalizationWorld,
) -> None:
    world.run()
    world.facts.outside.add(LICENCE)
    assert refused(world) == ("forbidden", "recorded_use_withdrawn")


def test_withholding_another_observation_than_then_is_a_withdrawal(
    world: NormalizationWorld,
) -> None:
    world.facts.outside.add(LICENCE)
    first = world.run()
    assert world.run().result == first.result
    world.facts.outside = {PERMIT}
    assert refused(world) == ("forbidden", "recorded_use_withdrawn")


def test_a_recorded_result_whose_records_changed_is_not_served(world: NormalizationWorld) -> None:
    world.run()
    world.native.answers["handle"] = None
    assert refused(world) == ("absent", "native_handle_absent")


def batch(**changes: Any) -> Callable[[Any], Any]:
    return lambda r: r["emission_batch"].update(changes)


TAMPERED: dict[str, tuple[Callable[[Any], Any], str]] = {
    "no result": (lambda r: r.clear(), "result_malformed"),
    "another request's": (lambda r: r.update(request_fingerprint="0" * 64), "result_fingerprint"),
    "another run's": (lambda r: r.update(run_id="other"), "result_run"),
    "another request id": (batch(request_id="other"), "result_request"),
    "another program's": (lambda r: r["emission_batch"]["program_ref"].update(version="2"),
                          "result_program"),
    "another activation's": (lambda r: r["emission_batch"]["activation_ref"].update(version="2"),
                             "result_activation"),
    "another count": (lambda r: r.update(input_count=3), "result_input_count"),
    "counters that do not add up": (batch(processed_observations=1), "result_counters"),
    "a whole frame with something withheld": (
        batch(processed_observations=1, withheld_observations=1), "result_frame"),
    "one effect twice": (
        lambda r: r["emission_batch"]["proposals"][1].update(
            effect_id=r["emission_batch"]["proposals"][0]["effect_id"]), "result_effects"),
    "a first proposal of another program": (
        lambda r: r["emission_batch"]["proposals"][0]["program_ref"].update(version="2"),
        "result_lineage"),
    "a last proposal of another activation": (
        lambda r: r["emission_batch"]["proposals"][1]["activation_ref"].update(version="2"),
        "result_lineage"),
}  # fmt: skip


@pytest.mark.parametrize("case", TAMPERED)
def test_a_result_is_exactly_its_requests(case: str) -> None:
    request, result = decode_request(request_document()), expected_result()
    check_result(request, copy.deepcopy(result))
    edit, code = TAMPERED[case]
    edit(result)
    with pytest.raises(NormalizationRefusal) as caught:
        check_result(request, result)
    assert (caught.value.kind, caught.value.code) == ("invalid", code)


def test_a_result_holds_no_value_the_algebra_forbids(world: NormalizationWorld) -> None:
    """Schema-valid, and still no result: a diagnostic naming an input the value does not cite."""
    cell = world.native.observation(PERMIT)["fields"]["status"]
    cell.update(state="source_omitted", native_type="absent", native_value=None,
                parse_state="not_applicable")  # fmt: skip
    result = plain(world.run().result)
    request = decode_request(refingerprinted(world.request))
    check_result(request, copy.deepcopy(result))
    (value,) = result["values"]
    value["diagnostics"].append(
        {
            "code": "x", "reason": "x", "owner": "x", "selectors": [], "severity": "warning",
            "next_action": None, "input_refs": [value["input_refs"][0] | {"id": "restricted"}],
        }
    )  # fmt: skip
    with pytest.raises(NormalizationRefusal) as caught:
        check_result(request, result)
    assert (caught.value.kind, caught.value.code) == ("invalid", "result_values")


def test_a_recorded_result_of_another_request_is_refused(world: NormalizationWorld) -> None:
    world.run()
    key = (TENANT, world.execution["effect_key"])
    stored = plain(world.runs.rows[key].result)
    stored["run_id"] = "other"
    world.runs.rows[key] = dataclasses.replace(world.runs.rows[key], result=stored)
    assert refused(world) == ("invalid", "result_run")


def test_a_recorded_result_that_is_none_is_refused(world: NormalizationWorld) -> None:
    """Its shape is judged before any member of it is read."""
    world.run()
    key = (TENANT, world.execution["effect_key"])
    world.runs.rows[key] = dataclasses.replace(world.runs.rows[key], result={})
    assert refused(world) == ("invalid", "result_malformed")


# --- the recorded result is exactly the one the run gave -----------------------------------------

Forge = Callable[[Any], Any]
FORGED: dict[str, Forge] = {
    "a value": lambda b: b["proposals"][0]["value"]["value"]["cell"].update(native_value="FORGED"),
    "a subject": lambda b: b["proposals"][0]["subject"].update(id="somebody-elses-record"),
    "an observation": lambda b: b["proposals"][0]["support"][0]["observation_ref"].update(id="no"),
    "a rule": lambda b: b["proposals"][0]["emission_rule_ref"].update(digest="f" * 64),
    "a policy": lambda b: b["current_policy_binding"]["f1_evaluation"].update(result="deny"),
    "a status": lambda b: b.update(status="success"),
    "a dropped proposal": lambda b: b["proposals"].pop(),
    "a dropped abstention": lambda b: b["abstentions"].clear(),
    "a clock": lambda b: b["proposals"][0].update(produced_at="2030-01-01T00:00:00Z"),
}  # fmt: skip


@pytest.mark.parametrize("case", FORGED)
def test_a_recorded_result_with_other_content_is_never_served(
    world: NormalizationWorld, case: str
) -> None:
    world.run()
    result = recorded_result(world)
    FORGED[case](result["emission_batch"])
    rerecord(world, result=result)
    assert refused(world) == ("invalid", "recorded_result_differs")


def test_a_recorded_result_under_another_digest_is_never_served(world: NormalizationWorld) -> None:
    world.run()
    rerecord(world, result_digest="0" * 64)
    assert refused(world) == ("invalid", "recorded_result_differs")


def test_the_digest_is_of_the_content_not_of_its_order(world: NormalizationWorld) -> None:
    """A store that keeps JSON without its member order still serves the exact result."""
    first = plain(world.run().result)
    rerecord(world, result=dict(reversed(recorded_result(world).items())))
    assert plain(world.run().result) == first


# --- judged again now ----------------------------------------------------------------------------


@pytest.mark.parametrize("scope", ["A", "B"])
def test_a_recorded_result_is_not_served_under_a_moved_epoch(
    world: NormalizationWorld, scope: str
) -> None:
    """Of the job's own scope or of one the base only reads."""
    world.run()
    world.conn.rows[scope] = (EPOCH + 1, True, False)
    assert refused(world) == ("stale", "policy_epoch_changed")


def test_after_the_epoch_moved_no_renewed_use_serves_the_effect_again(
    world: NormalizationWorld,
) -> None:
    """The activation states its epoch too, and the effect names that activation exactly: renewed
    alone, the use does not help, and under a renewed activation it is another request."""
    world.run()
    epoch = EPOCH + 1
    world.conn.rows = {s: (epoch, True, False) for s in "AB"}
    binding = world.execution["current_policy_binding"]
    binding["current_policy_epoch_at_gate"] = binding["f1_evaluation"]["policy_epoch"] = epoch
    assert refused(world) == ("stale", "policy_epoch_changed")
    world.program(lambda b: b.update(policy_epoch=epoch), "activation-1")
    assert refused(world)[0] == "conflict"


def test_a_result_that_withheld_more_then_is_still_served(world: NormalizationWorld) -> None:
    """An observation permitted since changes nothing of what was recorded."""
    world.facts.outside.add(LICENCE)
    first = world.run()
    world.facts.outside.clear()
    again = world.run()
    assert again.replayed and again.result == first.result


def test_a_later_correction_does_not_rewrite_a_recorded_result(world: NormalizationWorld) -> None:
    """The recorded effect is what the run knew; re-evaluating it is another mode (RES04C)."""
    first = world.run()
    world.native.corrected.append(("permit-again", PERMIT))
    again = world.run()
    assert again.replayed and again.result == first.result
