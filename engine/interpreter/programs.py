"""Interpreted program runs: the exact compiled C202 ``SemanticProgram`` evaluated per admitted
observation.

The program is read exactly from the C202 compiler and IR registry (``CompiledPrograms``; none is
connected until its owner lands, so every run is ``unavailable``), checked by the one schema
validator, and must be the very artifact the run names (``same`` identity: kind, ID, version,
digest, schema version). The program is the executable: there is no generated code, and the run
binds exactly its operator registry version. Every mapping edge's source expression is bound
before any value is produced; a deterministic program holding a model node is refused.

An edge applies under its condition rules (each a current condition rule, all three-valued):
when every one holds the edge's value carries their operands as control lineage; when one is false
the edge does not apply to that observation (``skipped``, never a value); when the conjunction is
unknown or an error the edge's value abstains without evaluating its expression.

Observations are visited in bytewise UTF-8 order of their canonical IDs and edges in declared
order, never arrival or locale order. Each value's effect identity is ``(run effect, observation,
edge, ordinal)``: rerunning the same effect reproduces the same identities and values, and a
different observation keeps its own trace even when its meaning is unchanged. Observations do not
share state, so evaluating a subset gives exactly the subset of the full run (incremental equals
full recomputation over the same frozen inputs). A refusal at any point returns nothing: no
partial run is ever produced.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from engine.semantic_rules import freeze, plain, same

from .evaluation import BoundExpression, Interpreter, validate_c202
from .frame import ExecutionFrame
from .logic import kleene_and
from .records import CompiledPrograms, PinnedInputs, RuleSource, RuntimeRefusal, StepBudget
from .values import Failure, Lineage, Result, stamped, with_lineage
from .vocabulary import ABSTAINED, ERROR, FALSE, MODEL_OPERATORS, TRUE


@dataclass(frozen=True, slots=True)
class ProgramValue:
    """One edge's value for one observation, with its effect identity."""

    effect: tuple[str, str, str, int]
    result: Result


@dataclass(frozen=True, slots=True)
class ProgramRun:
    program_ref: Mapping[str, Any] = field(repr=False)
    registry_ref: Mapping[str, Any] = field(repr=False)
    values: tuple[ProgramValue, ...] = ()
    skipped: tuple[tuple[str, str], ...] = ()


def ordered_ids(ids: Sequence[str]) -> list[str]:
    """Canonical IDs in bytewise UTF-8 order; an ID that is not valid Unicode is refused."""
    try:
        return sorted(ids, key=lambda text: text.encode("utf-8"))
    except UnicodeEncodeError:
        raise RuntimeRefusal("invalid", "observation_id_not_unicode") from None


def _has_model_node(value: Any) -> bool:
    if isinstance(value, Mapping):
        return value.get("op") in MODEL_OPERATORS or any(_has_model_node(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_model_node(v) for v in value)
    return False


def run_program(
    programs: CompiledPrograms,
    rules: RuleSource,
    pinned: PinnedInputs,
    budget: StepBudget,
    *,
    realm: str,
    tenant_id: str,
    program_ref: Mapping[str, Any],
    run_effect: str,
    observations: Mapping[str, ExecutionFrame],
) -> ProgramRun:
    """Every mapping edge of the exact program evaluated per observation (module docstring)."""
    program = plain(programs.program(realm, tenant_id, program_ref))
    validate_c202(program, "SemanticProgram", "")
    if not same(program["artifact"], program_ref):
        raise RuntimeRefusal("invalid", "program_identity_mismatch", "/artifact")
    if program["deterministic"] is True and _has_model_node(program["mapping_edges"]):
        raise RuntimeRefusal("invalid", "deterministic_program_has_model_node", "/mapping_edges")
    interpreter = Interpreter(rules, program["operator_registry_ref"], pinned, budget)
    bound: list[tuple[str, BoundExpression, list[BoundExpression]]] = [
        (
            str(edge["edge_id"]),
            interpreter.bind(edge["source_expression"], f"/mapping_edges/{i}/source_expression"),
            [
                interpreter.bind_condition(ref, f"/mapping_edges/{i}/condition_rule_refs/{j}")
                for j, ref in enumerate(edge["condition_rule_refs"])
            ],
        )
        for i, edge in enumerate(program["mapping_edges"])
    ]
    if len(observations) > budget.max_input_records:
        raise RuntimeRefusal("exhausted", "input_record_budget_exhausted")
    values: list[ProgramValue] = []
    skipped: list[tuple[str, str]] = []
    for observation in ordered_ids(list(observations)):
        frame = observations[observation]
        if observation not in {str(r.input_ref["id"]) for r in frame.records.values()}:
            raise RuntimeRefusal(
                "invalid", "frame_observation_mismatch", f"/observations/{observation}"
            )
        if budget.cancelled():
            raise RuntimeRefusal("cancelled", "run_cancelled")
        for edge_id, expression, conditions in bound:
            effect = (run_effect, observation, edge_id, 0)
            held = [interpreter.holds(c, frame) for c in conditions]
            applies = kleene_and(h[0] for h in held)
            control = Lineage().merge(*(h[1] for h in held))
            if applies == FALSE:
                skipped.append((observation, edge_id))
                continue
            if applies != TRUE:
                reason = "edge_condition_error" if applies == ERROR else "edge_condition_unknown"
                result = stamped(
                    Failure(ABSTAINED, reason, lineage=control), interpreter.registry_ref
                )
                values.append(ProgramValue(effect, result))
                continue
            evaluated = interpreter.evaluate(expression, frame)
            values.append(ProgramValue(effect, with_lineage(evaluated.result, control)))
    return ProgramRun(
        freeze(plain(program_ref)), interpreter.registry_ref, tuple(values), tuple(skipped)
    )
