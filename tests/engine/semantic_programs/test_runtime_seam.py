"""The ``CompiledPrograms`` seam of the interpreted runtime (D-RES01A-1, AC1, AC2).

``run_program`` over ``SemanticPrograms`` returns the same values as over the fixture seam for the
journey's ``program-1`` (bound to the recorded refs), keeps three-valued conditions and broad
preservation, and binds only the exact program: a changed dependency after compile makes the
compiled program ``stale`` before any value is produced.
"""

from __future__ import annotations

import copy
import dataclasses
from typing import Any

import pytest

from engine.interpreter import (
    NO_COMPILED_PROGRAMS,
    CompiledPrograms,
    RecordedRules,
    RuntimeRefusal,
    StepBudget,
    execution_frame,
    run_program,
    value_result,
)
from engine.semantic_programs import SemanticPrograms
from tests.support.interpreter import (
    FixturePrograms,
    admitted_record,
    cell,
    logical_ref,
    pinned_inputs,
    program_frames,
)
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_programs import ProgramsWorld, journey_program
from tests.support.semantic_proposals import _rewrite
from tests.support.semantic_rules import condition, read


def _run(world: ProgramsWorld, programs: CompiledPrograms, ref: Any, frames: Any) -> Any:
    return run_program(
        programs,
        RecordedRules(world.base.resolver.rules, REALM, world.tenant),
        pinned_inputs(),
        StepBudget(64, 8),
        realm=REALM,
        tenant_id=world.tenant,
        program_ref=ref,
        run_effect="run-effect-1",
        observations=frames,
    )


def test_the_seam_is_the_runtimes_protocol(programs: ProgramsWorld) -> None:
    seam: CompiledPrograms = programs.programs
    assert isinstance(seam, SemanticPrograms)
    with pytest.raises(RuntimeRefusal) as refused:
        NO_COMPILED_PROGRAMS.program(REALM, programs.tenant, {})
    assert refused.value.kind == "unavailable"


def test_a_compiled_program_runs_as_the_journey_program_does(programs: ProgramsWorld) -> None:
    compiled = programs.compiled()
    journey = _rewrite(journey_program(), programs.base.table)
    held = compiled.program.document()
    # the journey program bound to this world's recorded proposal, registry and manifest, the
    # emission rules this world's edges cite and its budget profile under the production
    # identity (ADR-204 §§2-3)
    bound = ("mapping_proposal_ref", "mapping_edges", "dependency_manifest_ref",
             "operator_registry_ref", "budget_profile_ref")  # fmt: skip
    journey |= {k: held[k] for k in bound}
    cited = [edge["emission_rule_ref"] for edge in held["mapping_edges"]]
    assert held["emission_rule_refs"] == [r for r in journey["emission_rule_refs"] if r in cited]
    journey["emission_rule_refs"] = held["emission_rule_refs"]
    assert held["budget_profile_ref"] == programs.budget_ref
    journey["approved_join_refs"] = []
    journey["artifact"] = held["artifact"]
    assert journey == held
    frames = program_frames("O2", "O1", status="P")
    over_seam = _run(programs, programs.programs, compiled.program.ref, frames)
    over_fixture = _run(
        programs, FixturePrograms({journey["artifact"]["id"]: journey}), journey["artifact"], frames
    )
    assert over_seam.values == over_fixture.values and over_seam.values
    assert over_seam.skipped == over_fixture.skipped
    assert [v.effect[1] for v in over_seam.values] == ["O1", "O2"]


def test_a_broad_edge_keeps_only_the_native_value(programs: ProgramsWorld) -> None:
    compiled = programs.compiled()
    edge = compiled.program.document()["mapping_edges"][0]
    assert edge["relation"] == "source_broader_than_target"
    run = _run(programs, programs.programs, compiled.program.ref, program_frames("O1"))
    (value,) = run.values
    assert value.result.state == "present" and value.emits_target is False
    assert value_result(value.result)["state"] == "present"


def test_conditions_stay_three_valued(full_programs: ProgramsWorld) -> None:
    world = full_programs
    rule = world.base.resolver.rules.create(
        REALM, "SemanticRule",
        condition({"op": "eq", "left": read("permit:/fields/status"),
                   "right": {"op": "literal", "value": "P"}}),
        tenant_id=world.tenant, actor="rule-author", command_id=world.command(),
        operation_id="fixture", now=world.now(),
    )  # fmt: skip
    body = world.base.mapping_body()
    body["edges"][0]["condition_rule_refs"] = [dict(rule.ref)]
    compiled = world.compiled(world.proposed_mapping(body))
    # the full registry lists model operators, yet describes them only: the program uses none
    assert compiled.program.document()["deterministic"] is True
    ref = compiled.program.ref
    holds = _run(world, world.programs, ref, program_frames("O1", status="P"))
    assert len(holds.values) == 1 and holds.skipped == ()
    fails = _run(world, world.programs, ref, program_frames("O1", status="Q"))
    assert fails.values == () and fails.skipped == (("O1", body["edges"][0]["edge_id"]),)
    unknown = {"O1": execution_frame(
        {"permit": admitted_record(logical_ref("O1"), {"/fields/status": cell("xml_nil")})},
        default_alias="permit",
    )}  # fmt: skip
    (value,) = _run(world, world.programs, ref, unknown).values
    document = value_result(value.result)
    assert (document["state"], document["reason"]) == ("abstained", "edge_condition_unknown")


def test_only_the_exact_compiled_program_is_answered(programs: ProgramsWorld) -> None:
    compiled = programs.compiled()
    ref = dict(compiled.program.ref)
    for change in ({"digest": "1" * 64}, {"version": "2"}, {"schema_version": "2"},
                   {"id": "program-none"}, {"kind": "CompileRecord"}):  # fmt: skip
        with pytest.raises(RuntimeRefusal) as refused:
            programs.programs.program(REALM, programs.tenant, ref | change)
        assert (refused.value.kind, refused.value.code) == ("absent", "program_not_compiled")
    with pytest.raises(RuntimeRefusal) as refused:
        programs.programs.program(REALM, "another-tenant", ref)
    assert refused.value.kind == "absent"
    served = programs.programs.program(REALM, programs.tenant, ref)
    assert served == compiled.program.document()


def test_a_dependency_changed_after_compile_makes_the_program_stale(
    programs: ProgramsWorld,
) -> None:
    compiled = programs.compiled()
    ref = compiled.program.ref
    population = compiled.program.document()["mapping_edges"][0]["scope"]["population_ref"]
    programs.base.artifacts.unpin(programs.tenant, population)
    with pytest.raises(RuntimeRefusal) as refused:
        _run(programs, programs.programs, ref, program_frames("O1"))
    assert refused.value.kind == "stale"
    state = programs.programs.state(REALM, compiled, programs.now())
    assert state.stale is not None and state.unknown is False
    programs.base.artifacts.pin(programs.tenant, population)
    assert programs.programs.state(REALM, compiled, programs.now()).stale is None
    programs.base.artifacts.unknown = True
    with pytest.raises(RuntimeRefusal) as refused:
        programs.programs.program(REALM, programs.tenant, ref)
    assert refused.value.kind == "unavailable"
    assert programs.programs.state(REALM, compiled, programs.now()).unknown is True


def test_a_superseded_proposal_makes_its_program_stale(programs: ProgramsWorld) -> None:
    mapping = programs.proposed_mapping()
    compiled = programs.compiled(mapping)
    programs.mappings.revise(
        REALM, mapping.record_id, programs.base.mapping_body(), tenant_id=programs.tenant,
        actor="principal-author", command_id=programs.command(), now=programs.now(),
    )  # fmt: skip
    with pytest.raises(RuntimeRefusal) as refused:
        programs.programs.program(REALM, programs.tenant, compiled.program.ref)
    assert (refused.value.kind, refused.value.code) == ("stale", "proposal_superseded")


def test_a_changed_join_contract_dependency_makes_the_program_stale(
    programs: ProgramsWorld,
) -> None:
    _, contract, compiled = programs.joined()
    held = contract.head.document()
    rule = held["valid_extent_rule_ref"]
    found = programs.base.resolver.rules.resolve(REALM, rule, tenant_id=programs.tenant)
    assert found is not None
    cited = copy.deepcopy(programs.registry.document()["operators"][0]["contract_ref"])
    programs.base.artifacts.unpin(programs.tenant, cited)
    with pytest.raises(RuntimeRefusal) as refused:
        programs.programs.program(REALM, programs.tenant, compiled.program.ref)
    assert refused.value.kind == "stale"


def test_a_compile_that_would_now_project_another_program_is_stale(
    programs: ProgramsWorld,
) -> None:
    """Every dependency still current and pinned, but the compiler's pinned target for the same
    compiler identity now names two of the manifest's entries the other way round: the recorded
    program is no longer what that compile produces (the closure walk alone cannot see it)."""
    compiled = programs.compiled()
    ref = compiled.program.ref
    assert programs.programs.program(REALM, programs.tenant, ref) is not None
    named = compiled.compile_record.document()["compiler_ref"]
    held = programs.targets.target(REALM, programs.tenant, named)
    assert held is not None
    changed = dataclasses.replace(
        held, runtime_ref=held.transform_library_ref, transform_library_ref=held.runtime_ref
    )
    programs.targets.add(named, changed, tenant=programs.tenant)
    with pytest.raises(RuntimeRefusal) as refused:
        programs.programs.program(REALM, programs.tenant, ref)
    assert (refused.value.kind, refused.value.code) == ("stale", "program_not_current")
    programs.targets.add(named, held, tenant=programs.tenant)
    assert programs.programs.program(REALM, programs.tenant, ref) is not None
