"""Whether a named batch is a whole frame is what its owner recorded, never what the request named;
and an observation the source corrected is never mapped as if it were current."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.normalization import NormalizationRefusal
from tests.support.normalization import (
    LICENCE,
    LICENCE_BATCH,
    PERMIT,
    PERMIT_BATCH,
    NormalizationWorld,
)

from .support import SITE, STATUS, another, batch, noted, of, ran, reasons, refused, room


@pytest.mark.parametrize("name", [PERMIT_BATCH, LICENCE_BATCH])
def test_a_partial_batch_is_no_whole_frame(world: NormalizationWorld, name: str) -> None:
    """Its values are the source's; that no second match exists is something nobody knows."""
    world.native.batches[name]["completeness"] = "partial"
    result = ran(world)
    found = result["emission_batch"]
    assert len(of(found, STATUS)) == 1 and of(found, SITE) == []
    assert found["complete_in_declared_frame"] is False and found["status"] == "partial"
    assert (PERMIT, "/fields/record_id", f"join_batch_partial:{name}") in reasons(found)
    assert noted(result, "join_abstained") == [{LICENCE}]


@pytest.mark.parametrize("said", [None, "", "complete", "true", True, "COMPLETE_IN_FRAME"])
def test_a_batch_whose_completeness_nobody_states_refuses(
    world: NormalizationWorld, said: Any
) -> None:
    held = world.native.batches[PERMIT_BATCH]
    if said is None:
        del held["completeness"]
    else:
        held["completeness"] = said
    assert refused(world) == ("unavailable", "batch_completeness_unknown")


def test_a_request_of_one_side_has_no_counterpart_in_its_declared_frame(
    world: NormalizationWorld,
) -> None:
    """The declared frame is the batches the request names: a run over the permits alone is whole
    in that frame, asserts no relation and names the permit that found no counterpart."""
    execution = world.execution
    execution["native_batch_refs"] = [
        b for b in execution["native_batch_refs"] if b["id"] == PERMIT_BATCH
    ]
    execution["observation_ids"] = [PERMIT]
    execution["native_subject_bindings"] = [
        b for b in execution["native_subject_bindings"] if b["observation_id"] == PERMIT
    ]
    result = ran(world)
    found = result["emission_batch"]
    assert found["complete_in_declared_frame"] is True and of(found, SITE) == []
    assert noted(result, "join_unmatched") == [{PERMIT}]


def test_the_batch_lists_exactly_the_members_its_reader_returned(world: NormalizationWorld) -> None:
    world.native.batches[PERMIT_BATCH]["batch"]["observation_refs"].append("never-returned")
    assert refused(world) == ("invalid", "native_batch_differs")


def test_an_observation_is_of_the_stream_its_batch_was_accepted_for(
    world: NormalizationWorld,
) -> None:
    world.native.batches[PERMIT_BATCH]["batch"]["contract_ref"]["version"] = "2"
    assert refused(world) == ("invalid", "native_stream_differs")


# --- corrections -------------------------------------------------------------------------------


def corrected(world: NormalizationWorld, name: str, of_: str, **changes: Any) -> None:
    body = world.native.add(name, PERMIT)
    body["supersedes_native_observation_id"] = of_
    for field, value in changes.items():
        body["fields"][field].update(native_value=value)


def elsewhere(world: NormalizationWorld, *pairs: tuple[str, str]) -> None:
    """Corrections accepted in batches the request does not name (a re-extraction's own batch)."""
    world.native.corrected += pairs


def assert_not_current(world: NormalizationWorld, *corrections: str) -> None:
    """Nothing of the corrected observation is mapped and it is said to be not current; no
    correction is named or counted, because nobody judged one for this run."""
    result = ran(world)
    found = result["emission_batch"]
    assert found["proposals"] == [] and found["status"] == "partial"
    assert (PERMIT, "/fields/status", "observation_superseded") in reasons(found)
    (told,) = [d for d in result["diagnostics"] if d["code"] == "observation_superseded"]
    assert told["reason"] == "not current"
    assert [i["id"] for i in told["input_refs"]] == [PERMIT]
    assert not [name for name in corrections if name in str(result)]


def test_a_correction_in_another_batch_leaves_nothing_of_the_corrected_one(
    world: NormalizationWorld,
) -> None:
    elsewhere(world, ("permit-again", PERMIT))
    assert_not_current(world, "permit-again")
    result = ran(world)
    assert result["emission_batch"]["complete_in_declared_frame"] is True
    # it still counts in the frame: the pair is refused by name, never dropped
    assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}]


def test_a_correction_in_the_same_batch_that_nobody_requested(world: NormalizationWorld) -> None:
    corrected(world, "permit-again", PERMIT, status="CLOSED")
    assert_not_current(world, "permit-again")


def test_a_chain_of_corrections_ends(world: NormalizationWorld) -> None:
    elsewhere(world, ("third", "second"), ("second", PERMIT))
    assert_not_current(world, "second", "third")


@pytest.mark.parametrize("in_a_batch", [False, True])
def test_how_many_corrections_there_are_changes_nothing(
    world: NormalizationWorld, in_a_batch: bool
) -> None:
    """Restricted results must not leak existence or count (canonical section 8): worlds that differ
    only in the number of such corrections give the same result, a chain or several of one."""
    if in_a_batch:
        corrected(world, "in-the-batch", PERMIT)
    else:
        elsewhere(world, ("stored", PERMIT))
    one = ran(world)
    for more in (("second", PERMIT), ("third", "second"), ("fourth", PERMIT)):
        elsewhere(world, more)
        world.runs.rows.clear()
        assert ran(world) == one
    assert_not_current(world, "in-the-batch", "stored", "second", "third", "fourth")


def test_both_ends_of_a_correction_the_batch_and_the_store_link_are_refused(
    world: NormalizationWorld,
) -> None:
    """The batch holds one correction of the permit; the store knows the licence as another."""
    corrected(world, "in-the-batch", PERMIT)
    elsewhere(world, (LICENCE, PERMIT))
    assert refused(world) == ("invalid", "observation_superseded")


def test_an_id_outside_the_named_batches_is_refused_alike_correction_or_not(
    world: NormalizationWorld,
) -> None:
    """A caller that guesses an ID learns only that no named batch holds it, and the owner of
    corrections is not even asked."""
    guess = copy.deepcopy(world.execution["native_subject_bindings"][0])
    guess["observation_id"] = "guess"
    world.execution["observation_ids"].append("guess")
    world.execution["native_subject_bindings"].append(guess)
    world.request["limits"]["max_input_records"] += 1
    said = []
    for linked in (False, True):
        if linked:
            elsewhere(world, ("guess", PERMIT))
        with pytest.raises(NormalizationRefusal) as caught:
            world.run()
        said.append((caught.value.kind, caught.value.code, caught.value.pointer))
    assert said[0] == said[1]
    assert said[0][:2] == ("absent", "observation_not_in_batch")
    world.native.fails.add("corrections")
    assert refused(world) == ("absent", "observation_not_in_batch")


def test_a_correction_the_use_does_not_cover_is_not_named(world: NormalizationWorld) -> None:
    corrected(world, "restricted", PERMIT)
    held = world.native.observation("restricted")["fields"]["status"]
    held["policy_ref"] = held["policy_ref"] | {"id": "restricted-policy"}
    assert_not_current(world, "restricted")


@pytest.mark.parametrize("withheld", [False, True])
@pytest.mark.parametrize("direct", [False, True])
def test_a_run_never_takes_both_ends_of_a_chain(
    world: NormalizationWorld, withheld: bool, direct: bool
) -> None:
    """Also when the link between them was not requested, and when the correction is withheld."""
    before = PERMIT
    if not direct:
        corrected(world, "between", PERMIT)
        before = "between"
    corrected(world, "permit-again", before, status="CLOSED")
    if withheld:
        cell = world.native.observation("permit-again")["fields"]["status"]
        cell["policy_ref"] = cell["policy_ref"] | {"id": "other"}
    world.include("permit-again")
    room(world)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.code) == ("invalid", "observation_superseded")
    assert caught.value.pointer.endswith("/permit-again")


def test_the_correction_alone_is_mapped(world: NormalizationWorld) -> None:
    """What it corrects is not the run's subject; the correction itself is current."""
    another(world, "permit-again", PERMIT, None, status="CLOSED")
    world.native.observation("permit-again")["supersedes_native_observation_id"] = PERMIT
    world.execution["observation_ids"].remove(PERMIT)
    world.execution["native_subject_bindings"] = [
        b for b in world.execution["native_subject_bindings"] if b["observation_id"] != PERMIT
    ]
    (status,) = of(batch(world), STATUS)
    assert status["value"]["value"]["cell"]["native_value"] == "CLOSED"


def test_a_cycle_of_corrections_ends(world: NormalizationWorld) -> None:
    elsewhere(world, ("second", PERMIT), (PERMIT, "second"))
    assert_not_current(world, "second")


@pytest.mark.parametrize(
    "said", [None, "x", {"a": "b"}, [("only-one",)], [("a", 1)], [None], [("", PERMIT)], 7]
)
def test_corrections_nobody_can_say_refuse(world: NormalizationWorld, said: Any) -> None:
    world.native.answers["corrections"] = said
    assert refused(world) == ("unavailable", "corrections_unknown")


def test_an_owner_of_corrections_that_is_down_refuses(world: NormalizationWorld) -> None:
    world.native.fails.add("corrections")
    assert refused(world) == ("unavailable", "corrections_unknown")
