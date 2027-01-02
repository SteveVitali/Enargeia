"""An edge that targets a relation states it for a record only when its value stands, by the rule
that decides what the edge itself may emit: an unknown, failed or false condition, an abstention and
an absent cell are each no yes, at either end of the pair."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from tests.support.normalization import LICENCE, PERMIT, NormalizationWorld
from tests.support.semantic_eligibility import PROGRAM
from tests.support.semantic_programs import programs_world

from .support import (
    SITE,
    STATUS,
    absent,
    abstaining,
    batch,
    behind,
    cell,
    condition,
    edges,
    of,
    ran,
    reading_two,
    reasons,
    widened,
)

KEY = "/fields/record_id"
ENDS = {PERMIT: ("permit", "record_id", "status"),
        LICENCE: ("licence", "related_permit_id", "licence_id")}  # fmt: skip


def judged(world: NormalizationWorld, end: str, word: str) -> Any:
    """A condition over ``end``'s own cells whose truth is ``word``."""
    alias, key, other = ENDS[end]
    left, right = f"{alias}:/fields/{key}", f"{alias}:/fields/{key}"
    if word == "unknown":
        left = right = f"{alias}:/fields/nowhere"
    elif word == "false":
        right = f"{alias}:/fields/{other}"
    elif word == "error":  # a text is not comparable with a truth value
        cell(world, end, other, native_type="boolean", native_value=True)
        right = f"{alias}:/fields/{other}"
    return condition(world, f"is-{word}", left, right)


def refused_pair(world: NormalizationWorld, reason: str) -> None:
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert (PERMIT, KEY, reason) in reasons(result["emission_batch"])
    # the edge itself may abstain on the same cell in the same words, so the pair's own is read
    (told,) = [d for d in result["diagnostics"] if d["code"] == "join_pair_unsupported"]
    assert told["reason"] == reason
    assert {i["id"] for i in told["input_refs"]} == {PERMIT, LICENCE}


@pytest.mark.parametrize("end", [PERMIT, LICENCE])
@pytest.mark.parametrize(
    ("word", "reason"),
    [("true", None), ("false", "relation_edge_does_not_apply"),
     ("unknown", "abstained:edge_condition_unknown"), ("error", "abstained:edge_condition_error")],
)  # fmt: skip
def test_only_a_condition_that_holds_lets_the_edge_state_the_relation(
    world: NormalizationWorld, end: str, word: str, reason: str | None
) -> None:
    behind(world, end, condition_rule_refs=[judged(world, end, word)])
    if reason is None:
        assert len(of(batch(world), SITE)) == 1
    else:
        refused_pair(world, reason)


@pytest.mark.parametrize("end", [PERMIT, LICENCE])
def test_a_condition_over_both_records_is_unknown_to_an_edge(
    world: NormalizationWorld, end: str
) -> None:
    """D-RES01B-12: an edge is judged on one record's frame, so it cannot see the other record. The
    condition is true of this pair, and what the edge cannot know is still never a yes."""
    behind(world, end, condition_rule_refs=[world.chain.ref("crossref-equality")])
    refused_pair(world, "abstained:edge_condition_unknown")


@pytest.mark.parametrize("end", [PERMIT, LICENCE])
def test_an_edge_whose_own_cell_is_absent_states_no_relation(
    world: NormalizationWorld, end: str
) -> None:
    alias, _, other = ENDS[end]
    behind(world, end, source_expression={"op": "read", "selector": f"{alias}:/fields/{other}"})
    assert len(of(batch(world), SITE)) == 1
    world.runs.rows.clear()
    cell(world, end, other, **absent() | {"reason": "not sent"})
    refused_pair(world, "source_omitted:not sent")


@pytest.mark.parametrize("end", [PERMIT, LICENCE])
def test_an_unmapped_edge_states_no_relation_it_names(world: NormalizationWorld, end: str) -> None:
    """The proposal owner admits no such edge."""
    behind(world, end, relation="no_supported_mapping")
    refused_pair(world, "abstained:edge_relation_not_emitting")


@pytest.mark.parametrize("order", [1, -1])
@pytest.mark.parametrize("word", ["false", "unknown", "error"])
def test_one_edge_that_stands_is_enough(world: NormalizationWorld, word: str, order: int) -> None:
    """Two edges target the relation and one stands: "true OR unknown=true", in either order."""
    ref = judged(world, PERMIT, word)
    behind(world, PERMIT)
    behind(world, PERMIT, edge_id="other", condition_rule_refs=[ref])
    world.program(lambda b: b.update(mapping_edges=b["mapping_edges"][::order]), PROGRAM)
    assert len(of(batch(world), SITE)) == 1


def test_the_first_of_several_edges_that_do_not_stand_says_why(world: NormalizationWorld) -> None:
    """One that does not apply is no reason while another applied and did not stand."""
    behind(world, PERMIT, condition_rule_refs=[judged(world, PERMIT, "false")])
    behind(world, PERMIT, edge_id="b", condition_rule_refs=[judged(world, PERMIT, "unknown")])
    behind(world, PERMIT, edge_id="c", relation="approximate")
    refused_pair(world, "abstained:edge_condition_unknown")


@pytest.mark.parametrize("word", ["true", "unknown"])
def test_an_edge_that_abstains_overrules_one_that_stands(
    world: NormalizationWorld, word: str
) -> None:
    """Its reviewers say the cell has no supported meaning; that they may be asked about another
    record is no reason to go on."""
    rule = abstaining(world)
    behind(world, PERMIT)
    behind(world, PERMIT, edge_id="none", emission_rule_ref=rule, target_predicate_ref=None,
           relation="no_supported_mapping",
           condition_rule_refs=[judged(world, PERMIT, word)])  # fmt: skip
    refused_pair(world, "relation_edge_abstains:none")


# --- every cell an edge reads --------------------------------------------------------------------


@pytest.mark.parametrize("order", [("status", "record_id"), ("record_id", "status")])
def test_an_abstaining_edge_blocks_by_every_cell_it_reads(
    world: NormalizationWorld, order: tuple[str, str]
) -> None:
    rule, expression = abstaining(world), reading_two(world, *order)
    behind(world, PERMIT, target_predicate_ref=None, relation="no_supported_mapping",
           emission_rule_ref=rule, source_expression=expression)  # fmt: skip
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    said = reasons(result["emission_batch"])
    assert (PERMIT, KEY, "relation_edge_abstains:behind") in said
    for name in order:
        assert (PERMIT, f"/fields/{name}", "no mapping reviewed for this jurisdiction") in said


@pytest.mark.parametrize("order", [("status", "record_id"), ("record_id", "status")])
def test_every_cell_of_an_edge_for_elsewhere_is_abstained(
    world: NormalizationWorld, order: tuple[str, str]
) -> None:
    """The one edge that reads both is for another scope; a cell another edge covers here is not
    abstained for it."""
    widened(world)
    expression, ref = reading_two(world, *order), world.chain.ref(STATUS)
    here, far = "synthetic-jurisdiction", "elsewhere"
    edges(world, {"at": far, "source_expression": expression})
    out = "mapping_edge_out_of_scope"
    result = ran(world)
    assert {s for _, s, r in reasons(result["emission_batch"]) if r == out} == {
        "/fields/status", KEY,
    }  # fmt: skip
    (told,) = [d for d in result["diagnostics"] if d["code"] == out]
    assert told["selectors"] == [f"/fields/{name}" for name in order]
    world.runs.rows.clear()
    edges(world, {"at": far, "source_expression": expression},
          {"at": here, "target_predicate_ref": ref, "relation": "equivalent_in_scope",
           "source_expression": {"op": "read", "selector": "permit:/fields/status"}})  # fmt: skip
    found = batch(world)
    assert {s for _, s, r in reasons(found) if r == out} == {KEY}


@pytest.mark.parametrize("order", [("status", "record_id"), ("record_id", "status")])
def test_every_cell_of_a_corrected_observation_is_abstained(
    world: NormalizationWorld, order: tuple[str, str]
) -> None:
    expression = reading_two(world, *order)
    edges(world, {"at": "synthetic-jurisdiction", "source_expression": expression})
    world.native.corrected.append(("permit-again", PERMIT))
    said = {s for _, s, r in reasons(batch(world)) if r == "observation_superseded"}
    assert said == {"/fields/status", KEY}


# --- what the landed owners admit --------------------------------------------------------------


def test_the_landed_owners_compile_a_conditional_edge_behind_a_join() -> None:
    """The case is a legal one: an equivalent edge with a condition that targets the relation of an
    approved join."""
    programs = programs_world()
    base = programs.base
    body = base.mapping_body()
    made = copy.deepcopy(body["edges"][0])
    relation = dict(base.join_body()["output_relation_ref"])
    asked = next(v for k, v in base.table.items() if "crossref-equality" in str(k))
    made.update(edge_id="behind", relation="equivalent_in_scope", target_predicate_ref=relation,
                source_expression={"op": "read", "selector": "permit:/fields/record_id"},
                condition_rule_refs=[dict(asked)])  # fmt: skip
    body["edges"].append(made)
    compiled = programs.compiled(programs.proposed_mapping(body)).program.document()
    edge = compiled["mapping_edges"][-1]
    assert (edge["edge_id"], edge["target_predicate_ref"]) == ("behind", relation)
    assert len(edge["condition_rule_refs"]) == 1
