"""Interpreted program runs through the compiler seam: unavailable until the C202 compiler and IR
registry lands (SEM02B, D-RES01A-1); over a fixture seam, the exact program evaluated per
observation in UTF-8 order with effect identities, edge conditions, deterministic reruns and
incremental equal to full recomputation."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import pytest

from engine.interpreter import (
    NO_COMPILED_PROGRAMS,
    RuntimeRefusal,
    StepBudget,
    admitted_record,
    execution_frame,
    run_program,
    value_result,
)
from tests.support.interpreter import (
    MODEL_REFS,
    InterpreterWorld,
    cell,
    literal,
    logical_ref,
    read,
)
from tests.support.semantic_rules import REALM, TENANT, journey_instance

PROGRAM_INDEX = 53  # the review journey's ``program-1`` SemanticProgram


@dataclass
class FixturePrograms:
    """The fixture compiler seam: answers exactly the programs it holds."""

    programs: dict[str, Mapping[str, Any]] = field(default_factory=dict)

    def program(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any]:
        found = self.programs.get(str(ref["id"]))
        if found is None or found["artifact"]["digest"] != ref["digest"]:
            raise RuntimeRefusal("absent", "program_not_compiled")
        return found


def _program(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    program = journey_instance(PROGRAM_INDEX)
    program["operator_registry_ref"] = world.registry_ref
    return program | changes


def _frames(*observations: str, status: str = "P") -> dict[str, Any]:
    return {
        o: execution_frame(
            {
                "permit": admitted_record(
                    logical_ref(o), {"/fields/status": cell("present", status)}
                )
            },
            default_alias="permit",
        )
        for o in observations
    }


def _run(
    world: InterpreterWorld, program: dict[str, Any], frames: dict[str, Any], **kw: Any
) -> Any:
    budget = kw.pop("budget", StepBudget(64, 8))
    return run_program(
        FixturePrograms({program["artifact"]["id"]: program}),
        world.source(),
        world.pinned,
        budget,
        realm=REALM,
        tenant_id=TENANT,
        program_ref=kw.pop("program_ref", program["artifact"]),
        run_effect="run-effect-1",
        observations=frames,
    )


def test_without_the_compiler_every_run_is_unavailable(interpreter_world: InterpreterWorld) -> None:
    program = _program(interpreter_world)
    with pytest.raises(RuntimeRefusal) as refused:
        run_program(
            NO_COMPILED_PROGRAMS,
            interpreter_world.source(),
            interpreter_world.pinned,
            StepBudget(64, 8),
            realm=REALM,
            tenant_id=TENANT,
            program_ref=program["artifact"],
            run_effect="run-effect-1",
            observations=_frames("O1"),
        )
    assert (refused.value.kind, refused.value.code) == (
        "unavailable",
        "compiler_registry_unavailable",
    )


def test_observations_run_in_utf8_order_with_effect_identities(
    interpreter_world: InterpreterWorld,
) -> None:
    program = _program(interpreter_world)
    order = ["O\ue000", "O\U0001f600", "Oz"]
    run = _run(interpreter_world, program, _frames(*reversed(order)))
    edge = program["mapping_edges"][0]["edge_id"]
    assert [v.effect for v in run.values] == [
        ("run-effect-1", o, edge, 0) for o in sorted(order, key=lambda t: t.encode())
    ]
    assert [v.effect[1] for v in run.values] == ["Oz", "O\ue000", "O\U0001f600"]
    assert value_result(run.values[0].result)["selectors"] == ["permit:/fields/status"]


def test_rerun_and_incremental_equal_full(interpreter_world: InterpreterWorld) -> None:
    program = _program(interpreter_world)
    frames = _frames("O1", "O2", "O3")
    full = _run(interpreter_world, program, frames)
    again = _run(interpreter_world, program, frames)
    assert [(v.effect, value_result(v.result)) for v in full.values] == [
        (v.effect, value_result(v.result)) for v in again.values
    ]
    pieces = [_run(interpreter_world, program, {o: frames[o]}) for o in ("O3", "O1", "O2")]
    incremental = sorted((v for p in pieces for v in p.values), key=lambda v: v.effect[1].encode())
    assert [(v.effect, value_result(v.result)) for v in incremental] == [
        (v.effect, value_result(v.result)) for v in full.values
    ]


def test_program_identity_and_determinism_are_checked(interpreter_world: InterpreterWorld) -> None:
    program = _program(interpreter_world)
    renamed = program["artifact"] | {"version": "2"}
    with pytest.raises(RuntimeRefusal) as refused:
        _run(
            interpreter_world,
            program | {"artifact": renamed},
            _frames("O1"),
            program_ref=renamed | {"version": "1"},
        )
    assert refused.value.code in ("program_identity_mismatch", "program_not_compiled")
    model = {
        "op": "model_classify",
        "inputs": [read("permit:/fields/status")],
        "failure_behavior": "abstain",
    }
    edges = copy.deepcopy(program["mapping_edges"])
    edges[0]["source_expression"] = model | copy.deepcopy(MODEL_REFS)
    with pytest.raises(RuntimeRefusal) as refused:
        _run(interpreter_world, program | {"mapping_edges": edges}, _frames("O1"))
    assert refused.value.code == "deterministic_program_has_model_node"
    with pytest.raises(RuntimeRefusal) as refused:
        _run(interpreter_world, program | {"execution_mode": "generated_code"}, _frames("O1"))
    assert refused.value.code == "expression_schema_invalid"


def test_run_bounds_refuse_before_any_value(interpreter_world: InterpreterWorld) -> None:
    program = _program(interpreter_world)
    with pytest.raises(RuntimeRefusal) as refused:
        _run(interpreter_world, program, _frames("O1", "O2", "O3"), budget=StepBudget(64, 2))
    assert refused.value.kind == "exhausted"
    mismatched = {"O9": _frames("O1")["O1"]}
    with pytest.raises(RuntimeRefusal) as refused:
        _run(interpreter_world, program, mismatched)
    assert refused.value.code == "frame_observation_mismatch"
    calls: list[int] = []
    budget = StepBudget(64, 8, lambda: bool(calls.append(1)) or len(calls) > 2)
    with pytest.raises(RuntimeRefusal) as refused:
        _run(interpreter_world, program, _frames("O1", "O2", "O3"), budget=budget)
    assert refused.value.kind == "cancelled"


def test_edges_apply_under_their_condition_rules(interpreter_world: InterpreterWorld) -> None:
    program = _program(interpreter_world)
    rule = interpreter_world.condition(
        {"op": "eq", "left": read("permit:/fields/status"), "right": literal("P")}
    )
    edges = copy.deepcopy(program["mapping_edges"])
    edges[0]["condition_rule_refs"] = [rule]
    gated = program | {"mapping_edges": edges}
    applies = _run(interpreter_world, gated, _frames("O1", status="P"))
    assert len(applies.values) == 1 and applies.skipped == ()
    skipped = _run(interpreter_world, gated, _frames("O1", status="Q"))
    assert skipped.values == () and skipped.skipped == (("O1", edges[0]["edge_id"]),)
    unknown_frames = {
        "O1": execution_frame(
            {"permit": admitted_record(logical_ref("O1"), {"/fields/status": cell("xml_nil")})},
            default_alias="permit",
        )
    }
    unknown = _run(interpreter_world, gated, unknown_frames)
    document = value_result(unknown.values[0].result)
    assert (document["state"], document["reason"]) == ("abstained", "edge_condition_unknown")
