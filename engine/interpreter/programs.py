"""Interpreted program runs: the exact compiled C202 ``SemanticProgram`` evaluated per admitted
observation.

The program is read exactly from the C202 compiler and IR registry (``CompiledPrograms``; none is
connected until its owner lands, so every run is ``unavailable``), checked by the one schema
validator, and must be the very artifact the run names (``same`` identity: kind, ID, version,
digest, schema version). The program is the executable: there is no generated code, and the run
binds exactly its operator registry version. Every mapping edge's source expression is bound
before any value is produced; a deterministic program holding a model node is refused, whether the
node is in an edge or in any condition rule an edge or ``case`` cites (the bound closure).

One run is one ``Interpreter``: its ``StepBudget`` spans the binding and every evaluation of every
observation (``max_nodes`` steps in all, ``max_input_records`` observations).

An edge emits only as its relation allows (the mapping proposal owner's reading, C202 §3, §24):
an unmapped relation (``no_supported_mapping``, ``not_representable``) never evaluates its
expression and abstains ``edge_relation_not_emitting``; a broad or approximate edge never emits its
narrower target, so its value is kept only when it is the source's own native value (a native cell
or preserved native state, source-qualified: ``emits_target`` false), and a derived value abstains
``broad_edge_value_not_native``; an equivalent or narrower edge's present value may state its
target (``emits_target`` true), except a native-subject handle, which is no renderable value. Every
``ProgramValue`` carries its edge's relation and target. A compiled program that is cyclic or nests
deeper than the validator's bound is ``invalid program_not_json`` before anything copies it.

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

from .evaluation import BoundExpression, Interpreter, validate_c202, version_ref
from .frame import ExecutionFrame, require_tree
from .logic import kleene_and
from .records import CompiledPrograms, PinnedInputs, RuleSource, RuntimeRefusal, StepBudget
from .values import Failure, Lineage, Result, SubjectHandle, native_cell, stamped, with_lineage
from .vocabulary import (
    ABSTAINED,
    BROAD_RELATIONS,
    EMITTING_RELATIONS,
    ERROR,
    FALSE,
    MODEL_OPERATORS,
    TRUE,
    UNMAPPED_RELATIONS,
)


@dataclass(frozen=True, slots=True)
class ProgramValue:
    """One edge's value for one observation, with its effect identity, its edge's relation and
    target predicate, and whether the value may state that target (module docstring)."""

    effect: tuple[str, str, str, int]
    result: Result
    relation: str = ""
    target_predicate_ref: Mapping[str, Any] | None = field(default=None, repr=False)
    emits_target: bool = False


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
    """Whether a program body names a model node (checked before binding; the bound closure,
    cited rules included, is checked again after)."""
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
    require_tree(program_ref, "program_not_json", "/program_ref")
    compiled = programs.program(realm, tenant_id, program_ref)
    require_tree(compiled, "program_not_json", "")
    program = plain(compiled)
    validate_c202(program, "SemanticProgram", "")
    if not same(program["artifact"], program_ref):
        raise RuntimeRefusal("invalid", "program_identity_mismatch", "/artifact")
    if program["deterministic"] is True and _has_model_node(program["mapping_edges"]):
        raise RuntimeRefusal("invalid", "deterministic_program_has_model_node", "/mapping_edges")
    interpreter = Interpreter(rules, program["operator_registry_ref"], pinned, budget)
    bound: list[tuple[Mapping[str, Any], BoundExpression, list[BoundExpression]]] = [
        (
            edge,
            interpreter.bind(edge["source_expression"], f"/mapping_edges/{i}/source_expression"),
            [
                interpreter.bind_condition(ref, f"/mapping_edges/{i}/condition_rule_refs/{j}")
                for j, ref in enumerate(edge["condition_rule_refs"])
            ],
        )
        for i, edge in enumerate(program["mapping_edges"])
    ]
    if program["deterministic"] is True and any(
        b.operators & set(MODEL_OPERATORS) for _, e, c in bound for b in (e, *c)
    ):
        raise RuntimeRefusal("invalid", "deterministic_program_has_model_node", "/mapping_edges")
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
        for edge, expression, conditions in bound:
            edge_id, relation = str(edge["edge_id"]), str(edge["relation"])
            effect = (run_effect, observation, edge_id, 0)
            held = [interpreter.holds(c, frame) for c in conditions]
            applies = kleene_and(h[0] for h in held)
            control = Lineage().merge(*(h[1] for h in held))
            if applies == FALSE:
                skipped.append((observation, edge_id))
                continue
            if applies != TRUE:
                reason = "edge_condition_error" if applies == ERROR else "edge_condition_unknown"
                result: Result = Failure(ABSTAINED, reason, lineage=control)
            elif relation in UNMAPPED_RELATIONS:
                result = Failure(ABSTAINED, "edge_relation_not_emitting", lineage=control)
            else:
                result = with_lineage(interpreter.evaluate(expression, frame).result, control)
                if relation in BROAD_RELATIONS and _derived(result):
                    result = Failure(
                        ABSTAINED, "broad_edge_value_not_native", lineage=result.lineage
                    )
            if result.operator_ref is None:
                result = stamped(result, version_ref(interpreter.registry_ref))
            target = edge["target_predicate_ref"]
            values.append(
                ProgramValue(
                    effect,
                    result,
                    relation,
                    None if target is None else freeze(plain(target)),
                    relation in EMITTING_RELATIONS
                    and result.state == "present"
                    and not isinstance(result, SubjectHandle),
                )
            )
    return ProgramRun(
        freeze(plain(program_ref)), interpreter.registry_ref, tuple(values), tuple(skipped)
    )


def _derived(result: Result) -> bool:
    """Whether ``result`` is a present value that is not the source's own native value (a present
    native cell; a preserved nonpresent state or a failure states no target either way)."""
    return result.state == "present" and native_cell(result) is None
