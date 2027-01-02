"""Every trace of a join names cells of its own records: the missing ones for a missing key, else
the whole key of each side it speaks of. A record is never told of a cell of the other source."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from tests.support.normalization import LICENCE, PERMIT, PERMIT_BATCH, NormalizationWorld
from tests.support.semantic_eligibility import JOIN

from .support import (
    SITE,
    absent,
    another,
    cell,
    exclude_missing_keys,
    of,
    ran,
    reasons,
    room,
    second_contract,
    second_licence,
    second_permit,
    two_part_key,
)

LEFT, RIGHT = "/fields/record_id", "/fields/related_permit_id"
LEFT_KEY = [LEFT, "/fields/status"]
RIGHT_KEY = [RIGHT, "/fields/licence_id"]
WHOLE = {PERMIT: LEFT_KEY, LICENCE: RIGHT_KEY}
ENDS = pytest.mark.parametrize("end", [PERMIT, LICENCE])


def told(result: dict[str, Any], code: str) -> list[tuple[set[str], list[str]]]:
    """The records and the cells each diagnostic ``code`` names."""
    return [({i["id"] for i in d["input_refs"]}, d["selectors"])
            for d in result["diagnostics"] if d["code"] == code]  # fmt: skip


def abstained(result: dict[str, Any], name: str, reason: str) -> set[str]:
    """The cells of ``name`` abstained for ``reason``."""
    return {s for o, s, r in reasons(result["emission_batch"]) if (o, r) == (name, reason)}


def lacking(world: NormalizationWorld, name: str, end: str, part: int) -> None:
    cell(world, name, WHOLE[end][part].removeprefix("/fields/"), **absent())


# --- a missing key ------------------------------------------------------------------------------


def test_a_licence_without_its_key_lacks_its_own_cell(world: NormalizationWorld) -> None:
    exclude_missing_keys(world)
    lacking(world, LICENCE, LICENCE, 0)
    result = ran(world)
    assert abstained(result, LICENCE, "join_missing_key") == {RIGHT}
    assert told(result, "join_unmatched") == [({PERMIT}, [LEFT])]


def test_a_licence_without_its_key_abstains_the_join_by_its_own_cell(
    world: NormalizationWorld,
) -> None:
    second_licence(world)
    lacking(world, LICENCE, LICENCE, 0)
    room(world)
    result = ran(world)
    assert told(result, "join_missing_key") == [({LICENCE}, [RIGHT])]
    assert told(result, "join_abstained") == [({"licence-b"}, [RIGHT])]
    assert abstained(result, PERMIT, "join_abstained_missing_key") == {LEFT}


@ENDS
@pytest.mark.parametrize("parts", [(0,), (1,), (0, 1)])
def test_a_record_is_told_of_exactly_the_parts_it_lacks(
    world: NormalizationWorld, end: str, parts: tuple[int, ...]
) -> None:
    two_part_key(world)
    exclude_missing_keys(world)
    for part in parts:
        lacking(world, end, end, part)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert abstained(result, end, "join_missing_key") == {WHOLE[end][p] for p in parts}
    (other,) = {PERMIT, LICENCE} - {end}
    assert abstained(result, other, "join_missing_key") == set()
    assert told(result, "join_unmatched") == [({other}, WHOLE[other])]


@ENDS
def test_a_missing_part_abstains_the_join_by_that_part(world: NormalizationWorld, end: str) -> None:
    """The permit that states its whole key abstains on all of it; one that lacks a part, on that
    part. The licences are named beside them, by their own cells."""
    two_part_key(world)
    another(world, "whole", PERMIT, "record-whole")
    lacking(world, end, end, 1)
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert told(result, "join_missing_key") == [({end}, WHOLE[end][1:])]
    cells = {WHOLE[PERMIT][1]} if end == PERMIT else set(LEFT_KEY)
    assert abstained(result, PERMIT, "join_abstained_missing_key") == cells
    assert abstained(result, "whole", "join_abstained_missing_key") == set(LEFT_KEY)
    assert told(result, "join_abstained") == ([({LICENCE}, RIGHT_KEY)] if end == PERMIT else [])


def test_missing_parts_of_both_sides_are_named_together(world: NormalizationWorld) -> None:
    two_part_key(world)
    lacking(world, PERMIT, PERMIT, 1)
    lacking(world, LICENCE, LICENCE, 0)
    said = told(ran(world), "join_missing_key")
    assert said == [({PERMIT, LICENCE}, [LEFT_KEY[1], RIGHT_KEY[0]])]


# --- every other trace --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("alone", "cells"),
    [((PERMIT,), [LEFT]), ((LICENCE,), [RIGHT]), ((PERMIT, LICENCE), [LEFT, RIGHT])],
)
def test_a_record_without_a_counterpart_is_named_by_its_own_side(
    world: NormalizationWorld, alone: tuple[str, ...], cells: list[str]
) -> None:
    if PERMIT in alone:
        second_permit(world, "0042")
    if LICENCE in alone:
        second_licence(world, "9999")
    room(world)
    names = {PERMIT: "permit-b", LICENCE: "licence-b"}
    assert told(ran(world), "join_unmatched") == [({names[a] for a in alone}, cells)]


def test_a_frame_that_is_not_whole_abstains_on_each_whole_key(world: NormalizationWorld) -> None:
    two_part_key(world)
    world.native.batches[PERMIT_BATCH]["completeness"] = "partial"
    result = ran(world)
    said = f"join_batch_partial:{PERMIT_BATCH}"
    assert abstained(result, PERMIT, said) == set(LEFT_KEY)
    assert told(result, "join_abstained") == [({LICENCE}, RIGHT_KEY)]


@pytest.mark.parametrize("before", [True, False])
def test_a_refused_pair_names_both_whole_keys(world: NormalizationWorld, before: bool) -> None:
    """Refused by the join, or when its relation was to be stated."""
    two_part_key(world)
    if before:
        world.native.observation(LICENCE)["key_status"] = "conflicting"
    else:
        world.program(lambda b: b["action"]["target_expression"].update(
            selector="permit:$source_record"), "emit-scoped-relation")  # fmt: skip
    result = ran(world)
    reason = "native_key_conflicting" if before else "relation_endpoint_not_native"
    assert abstained(result, PERMIT, reason) == set(LEFT_KEY)
    assert told(result, "join_pair_unsupported") == [({PERMIT, LICENCE}, LEFT_KEY + RIGHT_KEY)]


def test_a_pair_that_is_stated_already_names_both_sides(world: NormalizationWorld) -> None:
    second_contract(world)
    room(world)
    said = told(ran(world), "relation_already_stated")
    assert said == [({PERMIT, LICENCE}, [LEFT, RIGHT])]


def test_a_collapsed_pair_names_both_sides(world: NormalizationWorld) -> None:
    world.program(
        lambda b: b["body"].update(deduplicate_witnesses_by=["permit.occurrence"]),
        "relation-witness-grain",
    )
    second_licence(world)
    room(world)
    ((_, cells),) = told(ran(world), "join_pair_collapsed")
    assert cells == [LEFT, RIGHT]


@ENDS
def test_captures_that_differ_are_named_by_their_own_side(
    world: NormalizationWorld, end: str
) -> None:
    another(world, "again", end, None)
    cell(world, "again", WHOLE[end][0].removeprefix("/fields/"), native_value="0008")
    room(world)
    said = told(ran(world), "join_key_stated_differently")
    assert said == [({end, "again"}, WHOLE[end][:1])]


@ENDS
@pytest.mark.parametrize("keyless", [True, False])
def test_a_corrected_capture_is_named_by_its_own_side(
    world: NormalizationWorld, end: str, keyless: bool
) -> None:
    another(world, "again", end, None)
    world.native.corrected.append(("fix", end))
    if keyless:
        lacking(world, end, end, 0)
    room(world)
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == 1
    assert told(result, "join_witness_superseded") == [({end}, WHOLE[end][:1])]


def test_corrected_captures_of_both_sides_are_named_by_both(world: NormalizationWorld) -> None:
    another(world, "permit-again", PERMIT, None)
    another(world, "licence-again", LICENCE, None)
    world.native.corrected += [("fix", PERMIT), ("fix-2", LICENCE)]
    room(world)
    said = told(ran(world), "join_witness_superseded")
    assert said == [({PERMIT, LICENCE}, [LEFT, RIGHT])]


def test_a_cell_both_sides_name_alike_is_named_once(world: NormalizationWorld) -> None:
    fields = world.native.observation(LICENCE)["fields"]
    fields["record_id"] = copy.deepcopy(fields["related_permit_id"])
    world.program(lambda b: b["key_pairs"][0].update(right_selector="licence:/fields/record_id"),
                  JOIN)  # fmt: skip
    second_contract(world)
    room(world)
    said = told(ran(world), "relation_already_stated")
    assert said == [({PERMIT, LICENCE}, [LEFT])]


@ENDS
def test_a_corrected_record_is_told_of_its_whole_key(world: NormalizationWorld, end: str) -> None:
    """No edge reads a cell of the licence, so there the join alone names them."""
    two_part_key(world)
    world.native.corrected.append(("fix", end))
    result = ran(world)
    assert abstained(result, end, "observation_superseded") == set(WHOLE[end])
