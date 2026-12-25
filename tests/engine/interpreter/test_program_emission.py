"""Program runs honour each mapping edge's relation, see model nodes anywhere in the bound closure
and spend one step budget per run (ADR-196 §3, §9)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine import semantic_proposals
from engine.interpreter import (
    RuntimeRefusal,
    StepBudget,
    SubjectHandle,
    admitted_record,
    execution_frame,
    value_result,
)
from engine.interpreter.vocabulary import BROAD_RELATIONS, EMITTING_RELATIONS, UNMAPPED_RELATIONS
from engine.semantic_proposals.vocabulary import RELATIONS
from tests.support.interpreter import (
    MODEL_REFS,
    InterpreterWorld,
    cell,
    journey_program,
    literal,
    logical_ref,
    program_frames,
    read,
    run_journey_program,
)


def test_the_relation_reading_is_the_mapping_owners() -> None:
    assert UNMAPPED_RELATIONS == semantic_proposals.vocabulary.UNMAPPED_RELATIONS
    assert BROAD_RELATIONS == semantic_proposals.vocabulary.BROAD_RELATIONS
    assert set(RELATIONS) == EMITTING_RELATIONS | BROAD_RELATIONS | UNMAPPED_RELATIONS


def _with_edge(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    program = journey_program(world)
    edges = copy.deepcopy(program["mapping_edges"])
    edges[0] |= changes
    return program | {"mapping_edges": edges}


@pytest.mark.parametrize("relation", sorted(UNMAPPED_RELATIONS))
def test_an_unmapped_edge_abstains_without_evaluating(
    interpreter_world: InterpreterWorld, relation: str
) -> None:
    program = _with_edge(interpreter_world, relation=relation, target_predicate_ref=None)
    value = run_journey_program(interpreter_world, program, program_frames("O1")).values[0]
    document = value_result(value.result)
    assert (document["state"], document["reason"]) == ("abstained", "edge_relation_not_emitting")
    assert (value.relation, value.target_predicate_ref, value.emits_target) == (
        relation,
        None,
        False,
    )


@pytest.mark.parametrize("relation", sorted(BROAD_RELATIONS))
def test_a_broad_edge_keeps_only_the_native_value(
    interpreter_world: InterpreterWorld, relation: str
) -> None:
    native = _with_edge(interpreter_world, relation=relation)
    value = run_journey_program(interpreter_world, native, program_frames("O1")).values[0]
    assert value_result(value.result)["state"] == "present"
    assert value.emits_target is False and value.target_predicate_ref is not None
    derived = _with_edge(interpreter_world, relation=relation, source_expression=literal("P"))
    value = run_journey_program(interpreter_world, derived, program_frames("O1")).values[0]
    document = value_result(value.result)
    assert (document["state"], document["reason"]) == ("abstained", "broad_edge_value_not_native")
    assert value.emits_target is False


@pytest.mark.parametrize("relation", sorted(EMITTING_RELATIONS))
def test_an_equivalent_or_narrower_edge_may_state_its_target(
    interpreter_world: InterpreterWorld, relation: str
) -> None:
    for source in (read("permit:/fields/status"), literal("P")):
        program = _with_edge(interpreter_world, relation=relation, source_expression=source)
        value = run_journey_program(interpreter_world, program, program_frames("O1")).values[0]
        assert value_result(value.result)["state"] == "present" and value.emits_target is True


def test_a_model_node_in_a_cited_condition_rule_is_refused(
    interpreter_world: InterpreterWorld,
) -> None:
    model = {
        "op": "model_classify",
        "inputs": [read("permit:/fields/status")],
        "failure_behavior": "abstain",
    } | copy.deepcopy(MODEL_REFS)
    rule = interpreter_world.condition({"op": "eq", "left": model, "right": literal("P")})
    program = _with_edge(interpreter_world, condition_rule_refs=[rule])
    assert program["deterministic"] is True
    with pytest.raises(RuntimeRefusal) as refused:
        run_journey_program(interpreter_world, program, program_frames("O1"))
    assert refused.value.code == "deterministic_program_has_model_node"
    inner = interpreter_world.condition(
        {
            "op": "eq",
            "left": {
                "op": "case",
                "condition_rule_ref": rule,
                "then": literal("x"),
                "else": literal("y"),
            },
            "right": literal("x"),
        }
    )
    nested = _with_edge(interpreter_world, condition_rule_refs=[inner])
    with pytest.raises(RuntimeRefusal) as refused:
        run_journey_program(interpreter_world, nested, program_frames("O1"))
    assert refused.value.code == "deterministic_program_has_model_node"


def test_one_step_budget_spans_the_whole_run(interpreter_world: InterpreterWorld) -> None:
    rule = interpreter_world.condition(
        {"op": "eq", "left": read("permit:/fields/status"), "right": literal("P")}
    )
    program = journey_program(interpreter_world)
    edge = copy.deepcopy(program["mapping_edges"][0])
    edges = [edge | {"edge_id": f"edge-{i}", "condition_rule_refs": [rule]} for i in range(5)]
    gated = program | {"mapping_edges": edges}
    frames = program_frames(*(f"O{i}" for i in range(8)))
    # binding: 5 edges x (1 + 3) nodes; each observation: 5 x (1 + 3) steps, plus one step per
    # condition rule each ``holds`` re-judges (ADR-198 §1; the registry act is uncharged)
    exact = 5 * 4 + 8 * 5 * (4 + 1)
    run = run_journey_program(interpreter_world, gated, frames, budget=StepBudget(exact, 8))
    assert len(run.values) == 40
    with pytest.raises(RuntimeRefusal) as refused:
        run_journey_program(interpreter_world, gated, frames, budget=StepBudget(exact - 1, 8))
    assert (refused.value.kind, refused.value.code) == ("exhausted", "step_budget_exhausted")


def test_a_subject_handle_never_states_its_target(interpreter_world: InterpreterWorld) -> None:
    # re-review NIT-5: a native-subject handle is present but is no renderable value
    binding = {
        "observation_id": "O1",
        "source_subject": {"kind": "source_record", "id": "S1"},
        "resource_epoch": "epoch-1",
        "namespace": "permit",
        "ordered_key_values": ["0012"],
        "native_grain": "permit",
        "registered_type": "Permit",
        "basis": "source_described_only",
    }
    record = admitted_record(logical_ref("O1"), {"/fields/status": cell("present", "P")})
    frames = {"O1": execution_frame({"permit": record}, default_alias="permit", subject=binding)}
    program = _with_edge(
        interpreter_world,
        relation="equivalent_in_scope",
        source_expression=read("permit:$source_record"),
    )
    value = run_journey_program(interpreter_world, program, frames).values[0]
    assert isinstance(value.result, SubjectHandle) and value.result.state == "present"
    assert value.emits_target is False
