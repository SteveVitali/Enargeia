"""A relation is stated only once its assertion is made: until then another contract or another
pair of the same witness grain may state it, and every pair that is refused names both records."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from tests.support.normalization import LICENCE, LICENCE_RECORD, PERMIT, NormalizationWorld
from tests.support.semantic_eligibility import JOIN

from .support import (
    SITE,
    STATUS,
    absent,
    another,
    batch,
    cell,
    exclude_missing_keys,
    noted,
    of,
    ran,
    reasons,
    recorded_like,
    refused,
    room,
    second_contract,
    second_licence,
    second_permit,
)

KEY = "/fields/record_id"


def also_cites(world: NormalizationWorld, selector: str) -> None:
    """The first contract's evidence also names this cell of the licence."""
    like = world.chain.records[JOIN]["evidence_selector_refs"][0]["id"]
    body = copy.deepcopy(world.chain.records[like]["body"])
    body.update(observation_alias="licence", cell_or_region_selectors=[selector])
    ref = recorded_like(world, "extra-evidence", like, body=body)
    world.program(lambda b: b["evidence_selector_refs"].append(ref), JOIN)


def one_per_permit(world: NormalizationWorld) -> None:
    world.program(
        lambda b: b["body"].update(deduplicate_witnesses_by=["permit.occurrence"]),
        "relation-witness-grain",
    )


def test_a_contract_that_cannot_state_the_pair_leaves_it_to_the_next(
    world: NormalizationWorld,
) -> None:
    """The first contract supports the pair and lacks its evidence; the second has all of its own.
    Nothing was stated before it, so nothing says so."""
    second_contract(world)
    also_cites(world, "licence:/fields/nowhere")
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert site["approved_join_ref"]["id"] == "approved-join-2"
    assert noted(result, "relation_already_stated") == []
    assert (PERMIT, KEY, "evidence_unavailable") in reasons(result["emission_batch"])
    assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}]


def test_a_pair_no_contract_can_state_is_never_called_stated(world: NormalizationWorld) -> None:
    also_cites(world, "licence:/fields/nowhere")
    second_contract(world)  # like the first one, its evidence included
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert noted(result, "relation_already_stated") == []
    assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}] * 2


def test_a_pair_the_grain_would_collapse_takes_over_when_the_first_cannot_be_stated(
    world: NormalizationWorld,
) -> None:
    one_per_permit(world)
    second_licence(world)
    also_cites(world, "licence:/fields/licence_id")
    room(world)
    (kept,) = of(batch(world), SITE)
    first = kept["value"]["value"]["target"]["id"]
    lacking, other = ("licence-b", LICENCE) if first != LICENCE_RECORD else (LICENCE, "licence-b")
    world.runs.rows.clear()
    cell(world, lacking, "licence_id", **absent())
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert {e["observation_ref"]["id"] for e in site["support"]} == {PERMIT, other}
    assert noted(result, "join_pair_unsupported") == [{PERMIT, lacking}]
    assert noted(result, "join_pair_collapsed") == []


def test_nothing_is_collapsed_into_a_relation_that_was_never_stated(
    world: NormalizationWorld,
) -> None:
    one_per_permit(world)
    second_licence(world)
    also_cites(world, "licence:/fields/nowhere")
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == [] and noted(result, "join_pair_collapsed") == []
    told = noted(result, "join_pair_unsupported")
    assert len(told) == 2 and {PERMIT, LICENCE} in told and {PERMIT, "licence-b"} in told


def test_a_pair_another_contract_stated_settles_its_group(world: NormalizationWorld) -> None:
    """Both contracts count one relation per permit. The first states one licence; the second finds
    it stated, so the other licence is the same relation there too and is not a second one."""
    one_per_permit(world)
    second_contract(world)
    second_licence(world)
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    said = {e["observation_ref"]["id"] for e in site["support"]}
    (other,) = {LICENCE, "licence-b"} - said
    assert noted(result, "relation_already_stated") == [said]
    assert noted(result, "join_pair_collapsed") == [{PERMIT, other}] * 2


def test_a_group_is_settled_by_any_of_its_pairs(world: NormalizationWorld) -> None:
    """The first contract cannot state the first pair of the group and states the second. The
    second contract could state either, and meets the first pair first: it is the same relation."""
    one_per_permit(world)
    second_contract(world)
    second_licence(world)
    also_cites(world, "licence:/fields/licence_id")
    room(world)
    ends = sorted([(LICENCE_RECORD, LICENCE), ("record-licence-b", "licence-b")],
                  key=lambda e: e[0].encode())  # fmt: skip
    (_, first), (_, second) = ends
    cell(world, first, "licence_id", **absent())
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert {e["observation_ref"]["id"] for e in site["support"]} == {PERMIT, second}
    assert noted(result, "join_pair_unsupported") == [{PERMIT, first}]
    assert noted(result, "join_pair_collapsed") == [{PERMIT, first}]
    assert noted(result, "relation_already_stated") == [{PERMIT, second}]


def test_two_contracts_that_support_two_pairs_state_each_once(world: NormalizationWorld) -> None:
    second_contract(world)
    second_licence(world)
    room(world)
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == 2
    told = noted(result, "relation_already_stated")
    assert len(told) == 2 and {PERMIT, LICENCE} in told and {PERMIT, "licence-b"} in told


def test_each_pair_refused_after_the_join_names_both_its_records(
    world: NormalizationWorld,
) -> None:
    second_licence(world)
    also_cites(world, "licence:/fields/licence_id")
    for name in (LICENCE, "licence-b"):
        cell(world, name, "licence_id", **absent())
    room(world)
    told = noted(ran(world), "join_pair_unsupported")
    assert len(told) == 2 and {PERMIT, LICENCE} in told and {PERMIT, "licence-b"} in told


@pytest.mark.parametrize("reason", ["relation_endpoint_not_native", "valid_extent_not_readable"])
def test_whatever_refuses_a_pair_names_both(world: NormalizationWorld, reason: str) -> None:
    if reason == "relation_endpoint_not_native":
        world.program(lambda b: b["action"]["target_expression"].update(
            selector="permit:$source_record"), "emit-scoped-relation")  # fmt: skip
    else:
        world.program(lambda b: b["body"].update(
            mode="point_from_field", start_selector="permit:/fields/status"),
            "unknown-validity")  # fmt: skip
    result = ran(world)
    assert (PERMIT, KEY, reason) in reasons(result["emission_batch"])
    assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}]


# --- corrected captures ------------------------------------------------------------------------


@pytest.mark.parametrize(("like", "status"), [(PERMIT, 1), (LICENCE, 2)])
def test_a_corrected_capture_witnesses_nothing_and_stops_no_other(
    world: NormalizationWorld, like: str, status: int
) -> None:
    """Two captures of one record, one corrected since: the other supports the pair by itself."""
    another(world, "again", PERMIT if like == PERMIT else LICENCE, None)
    if like == LICENCE:
        another(world, "permit-again", PERMIT, None)
    world.native.corrected.append(("fix", like))
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    witnesses = {e["observation_ref"]["id"] for e in site["support"]}
    assert like not in witnesses and "again" in witnesses
    assert like not in {c["observation_ref"]["id"] for c in site["observation_clocks"]}
    assert noted(result, "join_witness_superseded") == [{like}]
    assert noted(result, "join_pair_unsupported") == []
    assert len(of(result["emission_batch"], STATUS)) == status


def test_a_pair_whose_every_capture_was_corrected_is_refused_by_name(
    world: NormalizationWorld,
) -> None:
    another(world, "again", PERMIT, None)
    world.native.corrected += [("fix", PERMIT), ("fix-2", "again")]
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert noted(result, "join_pair_unsupported") == [{PERMIT, "again", LICENCE}]
    said = {(o, r) for o, s, r in reasons(result["emission_batch"]) if s == KEY}
    assert {r for o, r in said if o == PERMIT} | {r for o, r in said if o == "again"} == {
        "observation_superseded", "pair_witness_superseded",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("end", "field", "other"),
    [(PERMIT, "record_id", LICENCE), (LICENCE, "related_permit_id", PERMIT)],
)
def test_only_the_corrected_record_is_said_to_be_not_current(
    world: NormalizationWorld, end: str, field: str, other: str
) -> None:
    """Its key cell abstains at either end; the pair has a reason of its own, on the pair."""
    world.native.corrected.append(("fix", end))
    result = ran(world)
    found = result["emission_batch"]
    assert of(found, SITE) == []
    assert (end, f"/fields/{field}", "observation_superseded") in reasons(found)
    assert not [o for o, _, r in reasons(found) if o == other and r == "observation_superseded"]
    assert (PERMIT, KEY, "pair_witness_superseded") in reasons(found)
    (told,) = [d for d in result["diagnostics"] if d["code"] == "join_pair_unsupported"]
    assert told["reason"] == "pair_witness_superseded"
    assert "fix" not in {i["id"] for d in result["diagnostics"] for i in d["input_refs"]}


# --- where a corrected capture still reaches a rule over the whole frame -------------------------


@pytest.mark.parametrize("excluded", [False, True])
@pytest.mark.parametrize(("like", "field"), [(PERMIT, "record_id"), (LICENCE, "related_permit_id")])
def test_a_corrected_capture_without_a_key_stops_no_pair(
    world: NormalizationWorld, like: str, field: str, excluded: bool
) -> None:
    """Under either null rule: another capture of the record is current and states a key."""
    another(world, "good", like, None)
    cell(world, like, field, **absent())
    world.native.corrected.append(("fix", like))
    if excluded:
        exclude_missing_keys(world)
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    witnesses = {e["observation_ref"]["id"] for e in site["support"]}
    assert "good" in witnesses and like not in witnesses
    assert noted(result, "join_witness_superseded") == [{like}]
    assert noted(result, "join_missing_key") == []
    assert (like, f"/fields/{field}", "observation_superseded") in reasons(result["emission_batch"])


def test_a_corrected_capture_that_lacks_part_of_its_key_stops_no_pair(
    world: NormalizationWorld,
) -> None:
    """A key of two parts: one missing part is a missing key."""

    def two(body: Any) -> None:
        second = copy.deepcopy(body["key_pairs"][0])
        second.update(left_selector="permit:/fields/status",
                      right_selector="licence:/fields/licence_id")  # fmt: skip
        body["key_pairs"].append(second)

    world.program(two, JOIN)
    cell(world, LICENCE, "licence_id", native_value="OPEN")
    cell(world, PERMIT, "status", native_value="OPEN")
    another(world, "good", PERMIT, None)
    room(world)
    assert len(of(batch(world), SITE)) == 1
    world.runs.rows.clear()
    cell(world, PERMIT, "status", **absent())
    world.native.corrected.append(("fix", PERMIT))
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert {e["observation_ref"]["id"] for e in site["support"]} == {"good", LICENCE}
    assert noted(result, "join_witness_superseded") == [{PERMIT}]
    for name in ("record_id", "status"):  # every key cell of the corrected one abstains
        said = (PERMIT, f"/fields/{name}", "observation_superseded")
        assert said in reasons(result["emission_batch"])


def test_a_record_with_only_a_corrected_capture_without_a_key_stops_the_join(
    world: NormalizationWorld,
) -> None:
    """Nobody says which key it has, so the contract's null rule holds for it."""
    second_permit(world)
    cell(world, "permit-b", "record_id", **absent())
    world.native.corrected.append(("fix", "permit-b"))
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert noted(result, "join_missing_key") == [{"permit-b"}]


def test_a_current_capture_without_a_key_stops_the_join(world: NormalizationWorld) -> None:
    """Only a corrected one is left out."""
    another(world, "again", PERMIT, None)
    cell(world, "again", "record_id", **absent())
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert noted(result, "join_missing_key") == [{"again"}]


def test_a_corrected_key_that_matches_still_counts_beside_a_current_one(
    world: NormalizationWorld,
) -> None:
    """Another permit stated 0007 in a capture that was corrected and 9999 in a current one. The
    correction may have changed another cell, so a second match is not ruled out."""
    second_permit(world)
    another(world, "permit-b-now", "permit-b", None, record_id="9999")
    world.native.corrected.append(("fix", "permit-b"))
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert {"permit-b", "permit-b-now"} in noted(result, "join_key_stated_differently")


def test_a_corrected_record_that_matches_nothing_stops_no_pair(world: NormalizationWorld) -> None:
    """The declared frame shows no second match; what it does not show is never told of."""
    second_permit(world, "9999")
    world.native.corrected.append(("fix", "permit-b"))
    room(world)
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == 1
    assert {"permit-b"} in noted(result, "join_unmatched")


def test_a_corrected_capture_counts_towards_its_groups_limit(world: NormalizationWorld) -> None:
    another(world, "again", PERMIT, None)
    world.native.corrected.append(("fix", PERMIT))
    room(world)
    world.request["limits"]["max_group_members"] = 2
    assert refused(world) == ("exhausted", "group_members_exhausted")


@pytest.mark.parametrize("bound", [None, "yesterday"])
def test_a_current_capture_of_unknown_time_stops_its_pair(
    world: NormalizationWorld, bound: str | None
) -> None:
    """Unlike a corrected one it is a statement the source stands by, so the pair's time is not
    known (C202 constraint 2), whether the bound is missing or cannot be read."""
    another(world, "again", PERMIT, None)
    world.native.observation("again")["observation_clock"].update(lower=bound)
    room(world)
    found = batch(world)
    assert of(found, SITE) == []
    assert "pair_refused:time_unknown" in {r for _, _, r in reasons(found)}


def test_two_keys_agree_when_the_captures_under_one_were_corrected(
    world: NormalizationWorld,
) -> None:
    """Both records are captured under 0007 and 0008; the licence's 0008 was corrected. One key is
    left that current captures of both state."""
    another(world, "permit-again", PERMIT, None, record_id="0008")
    another(world, "licence-again", LICENCE, None, related_permit_id="0008")
    world.native.corrected.append(("fix", "licence-again"))
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert {e["observation_ref"]["id"] for e in site["support"]} == {PERMIT, LICENCE}
    assert noted(result, "join_witness_superseded") == [{"licence-again"}]


def test_a_corrected_record_still_breaks_a_cardinality(world: NormalizationWorld) -> None:
    """What it was corrected to is not in the frame: a second match is not ruled out."""
    second_permit(world)
    world.native.corrected.append(("fix", "permit-b"))
    room(world)
    assert of(batch(world), SITE) == []


def test_a_key_whose_parse_failed_is_no_key(world: NormalizationWorld) -> None:
    exclude_missing_keys(world)
    cell(world, LICENCE, "related_permit_id", parse_state="invalid")
    found: dict[str, Any] = batch(world)
    assert of(found, SITE) == [] and (LICENCE, KEY, "join_missing_key") in reasons(found)
