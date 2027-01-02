"""No claim reaches beyond the frozen promotion predicate's ``max_scope`` (ADR-261 §3)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.method_comparison.scopes import scope_beyond
from tests.support.evaluation_design import binomial_protocol, http_protocol
from tests.support.method_comparison import (
    ARM_SCOPE,
    SUPPORTED,
    adopt_threshold,
    claimable_world,
    comparison_world,
    refused,
    verify_whole_costs,
)

SINGLE = ["task_kind", "relation_class", "consequence_class", "population_ref"]
LISTS = ["family_ids", "source_refs", "jurisdictions", "representation_versions"]
FULL = dict(ARM_SCOPE) | {"source_refs": ["s-1"], "representation_versions": ["r-1"]}


def test_a_study_of_another_scope_than_the_predicates_is_never_approved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The fixture predicate allows one relation at horizon H1; the arms map semantics at H3."""
    adopt_threshold(monkeypatch)
    verify_whole_costs(monkeypatch)
    world = comparison_world(
        protocol=lambda refs: binomial_protocol(http_protocol(refs)), promotion_expires=86_400
    )
    run = world.lock_all(world.reviewed(SUPPORTED))
    comparison = world.compared(run)
    assert comparison.eligibility == "inconclusive"
    named = [b for b in comparison.blockers if b.startswith("scope_beyond_maximum:")]
    assert [b.split(":")[1] for b in named] == ["arm-baseline", "arm-fixed", "arm-agent"]
    assert {"task_kind", "family_ids", "population_ref"} <= set(named[0].split(":")[2].split(","))
    with refused("invalid", f"claim_blocked:{comparison.blockers[0]}"):
        world.propose(run, decision="approve")


@pytest.mark.parametrize(
    ("member", "value"),
    [("task_kind", "relation"), ("family_ids", ["H1"]), ("jurisdictions", ["elsewhere"])],
)
def test_one_member_outside_is_enough(
    monkeypatch: pytest.MonkeyPatch, member: str, value: Any
) -> None:
    world = claimable_world(monkeypatch, promotion={"max_scope": dict(ARM_SCOPE) | {member: value}})
    comparison = world.compared(world.lock_all(world.reviewed(SUPPORTED)))
    assert comparison.blockers == tuple(
        f"scope_beyond_maximum:{arm}:{member}" for arm in ("arm-baseline", "arm-fixed", "arm-agent")
    )


def test_the_same_scope_is_within() -> None:
    assert scope_beyond(FULL, FULL) == ()
    assert scope_beyond(FULL, FULL | {"family_ids": ["H1", *FULL["family_ids"]]}) == ()


@pytest.mark.parametrize("member", SINGLE)
def test_a_single_member_is_equal_or_beyond(member: str) -> None:
    assert scope_beyond(FULL | {member: "another"}, FULL) == (member,)


@pytest.mark.parametrize("member", [*SINGLE, *LISTS])
def test_an_unknown_member_is_not_within(member: str) -> None:
    assert scope_beyond(FULL | {member: None}, FULL) == (member,)
    assert scope_beyond({k: v for k, v in FULL.items() if k != member}, FULL) == (member,)


@pytest.mark.parametrize("member", LISTS)
def test_a_list_is_named_and_among_the_maximums(member: str) -> None:
    assert scope_beyond(FULL | {member: [*FULL[member], "more"]}, FULL) == (member,)
    assert scope_beyond(FULL | {member: []}, FULL) == (member,), "nothing named is unknown"
    assert scope_beyond(FULL, FULL | {member: []}) == (member,), "a maximum of nothing"
    assert scope_beyond(FULL | {member: []}, FULL | {member: []}) == ()
