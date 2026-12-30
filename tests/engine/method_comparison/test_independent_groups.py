"""A stratum is sufficient by its independent untouched groups, never by its rows (ADR-261 §1;
ADR-262 §2: whole groups over the whole frame first)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_design import UNTOUCHED, untouched_groups
from engine.method_comparison import Comparison
from tests.support.evaluation_design import binomial_protocol, ext_ref, http_protocol, study_bodies
from tests.support.method_comparison import (
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    refused,
)


def _strata(minimum: int, *more: tuple[dict[str, Any], int]) -> dict[str, Any]:
    bodies = study_bodies()
    first = bodies["strata"]["cells"][0]
    cells = [first | {"minimum_count": minimum}, *(first | cell for cell, _ in more)]
    per = [
        {"stratum_id": c["cell_id"], "minimum_count": n, "on_shortfall": "inconclusive"}
        for c, n in zip(cells, (minimum, *(n for _, n in more)), strict=True)
    ]
    return {
        "strata": bodies["strata"] | {"cells": cells},
        "minimum": bodies["minimum"] | {"per_stratum": per},
    }


def _judged(world: ComparisonWorld) -> tuple[Any, Comparison]:
    run = world.lock_all(world.reviewed(SUPPORTED))
    return run, world.compared(run)


def test_rows_of_every_role_never_reach_a_minimum_of_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Five rows of all five roles hold two untouched groups: a minimum of five is not met,
    although the frozen cell counts its five rows as sufficient."""
    world = claimable_world(monkeypatch, **_strata(5))
    assert world.base.frame is not None
    (frozen,) = world.base.frame.frozen["strata"]
    assert (frozen["count"], frozen["state"]) == (5, "sufficient")
    run, comparison = _judged(world)
    assert comparison.blockers == ("stratum_insufficient:S",)
    assert "stratum_independent_groups:S:2_of_5" in comparison.omissions
    with refused("invalid", "claim_blocked:stratum_insufficient:S"):
        world.propose(run, decision="approve")


def test_exactly_the_minimum_of_groups_is_sufficient(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _judged(claimable_world(monkeypatch, **_strata(2)))[1].blockers == ()


def _with_a_development_stratum(monkeypatch: pytest.MonkeyPatch, minimum: int) -> ComparisonWorld:
    """A second required stratum ``T`` whose only row is a development row."""
    bodies = study_bodies()
    rows = [dict(o) for o in bodies["manifest"]["opportunities"]]
    next(o for o in rows if o["opportunity_id"] == "dev")["jurisdiction"] = "elsewhere"
    place = {"dimension": "jurisdiction", "value": "elsewhere"}
    elsewhere = {"cell_id": "T", "minimum_count": minimum, "dimension_values": [place]}

    def protocol(refs: Any) -> Any:
        body = binomial_protocol(http_protocol(refs))
        next(o for o in body["opportunities"] if o["opportunity_id"] == "dev")["stratum_id"] = "T"
        return body

    return claimable_world(
        monkeypatch, manifest=bodies["manifest"] | {"opportunities": rows}, protocol=protocol,
        **_strata(1, (elsewhere, minimum)),
    )  # fmt: skip


def test_a_stratum_of_development_rows_holds_no_group(monkeypatch: pytest.MonkeyPatch) -> None:
    """A required stratum whose only row is a development row supports nothing."""
    comparison = _judged(_with_a_development_stratum(monkeypatch, 1))[1]
    assert "stratum_insufficient:T" in comparison.blockers
    assert "stratum_independent_groups:T:0_of_1" in comparison.omissions


def _row(name: str, role: str = UNTOUCHED, state: str = "unexposed") -> dict[str, Any]:
    return {"opportunity_id": name, "analytic_role": role, "exposure": {"state": state},
            "dependence_group_id": f"g-{name}"}  # fmt: skip


_ROWS = [
    _row("a"), _row("b"), _row("c", state="exposed"), _row("d", "development"),
    _row("e", "calibration"), _row("f", "purposive_challenge"),
]  # fmt: skip


def _source(name: str) -> list[dict[str, Any]]:
    return [ext_ref("Source", name)]


def _count(rows: list[dict[str, Any]], excluded: tuple[str, ...] = (), cell: int = 0,
           **changes: dict[str, Any]) -> int:  # fmt: skip
    """How many untouched groups reach a cell (0: the fixture's own; 1: one ``elsewhere``).
    ``excluded``: opportunities of the frame that no study row names."""
    first = study_bodies()["manifest"]["opportunities"][0]
    names = [r["opportunity_id"] for r in rows] + list(excluded)
    held = {
        n: first | {"opportunity_id": n, "source_refs": _source(n)} | changes.get(n, {})
        for n in names
    }
    split = {
        "grouping_dimensions": ["source"],
        "assignments": [
            {"opportunity_id": r["opportunity_id"], "group_key": r["dependence_group_id"]}
            for r in rows
        ],
    }
    place = ("synthetic", "elsewhere")[cell]
    inside = {
        r["opportunity_id"] for r in rows if held[r["opportunity_id"]]["jurisdiction"] == place
    }
    return sum(1 for group in untouched_groups(rows, held, split) if group & inside)


def test_only_unexposed_untouched_groups_are_counted() -> None:
    assert _count(_ROWS) == 2
    assert _count(_ROWS[2:]) == 0


def test_rows_that_share_a_group_or_a_grouping_value_are_one_group() -> None:
    one = [dict(_ROWS[0]), _ROWS[1] | {"dependence_group_id": "g-a"}]
    assert _count(one) == 1
    assert _count(_ROWS[:2], b={"source_refs": _source("a")}) == 1


def _both(*names: str) -> dict[str, Any]:
    return {"source_refs": [ref for name in names for ref in _source(name)]}


def test_a_chain_of_shared_values_is_one_group() -> None:
    """a and b share nothing, and z shares one value with each: the three are one group. A fourth
    row that shares only with z joins them too, whatever the order the rows come in."""
    rows = [_ROWS[0], _ROWS[1], _ROWS[0] | {"opportunity_id": "z", "dependence_group_id": "g-b"}]
    assert _count(rows, z=_both("a")) == 1
    four = [_row("a"), _row("b"), _row("y"), _row("z")]
    links = {"y": _both("a", "y"), "z": _both("y", "b")}
    assert _count(four, **links) == _count(four[::-1], **links) == 1


ELSEWHERE = {"jurisdiction": "elsewhere"}


def test_a_link_through_another_stratum_still_joins() -> None:
    """The linking row is in another cell: a and b stay one group, which reaches both cells."""
    rows = [_row("a"), _row("b"), _row("z")]
    linked = _both("a", "b") | ELSEWHERE
    assert _count(rows, z=linked) == 1
    assert _count(rows, z=linked, cell=1) == 1
    assert _count(rows, z=ELSEWHERE) == 2


@pytest.mark.parametrize(
    "link",
    [_row("z", state="exposed"), _row("z", state="unknown"), _row("z", "purposive_challenge"),
     _row("z", "development", "exposed")],
    ids=["exposed", "unknown exposure", "challenge", "development"],
)  # fmt: skip
@pytest.mark.parametrize("place", [{}, ELSEWHERE], ids=["same cell", "another cell"])
def test_one_touched_row_spoils_its_whole_group(
    link: dict[str, Any], place: dict[str, Any]
) -> None:
    """a and b each share a source with the touched row: one group, and none untouched. c shares
    nothing with it and is still a group of its own."""
    rows = [_row("a"), _row("b"), _row("c"), link]
    assert _count(rows, z=_both("a", "b") | place) == 1
    assert _count(rows, z=_both("a") | place) == 2
    assert _count(rows, z=place) == 3


def test_a_touched_row_of_the_same_split_group_spoils_it() -> None:
    rows = [_row("a"), _row("b"), _row("z", state="exposed") | {"dependence_group_id": "g-a"}]
    assert _count(rows) == 1


def test_an_excluded_opportunity_links_and_is_no_evidence() -> None:
    """The frame excluded z: no study row names it, but a and b share a source with it."""
    rows = [_row("a"), _row("b") | {"opportunity_id": "b"}]
    assert _count(rows, excluded=("z",), z=_both("a", "b")) == 1
    assert _count(rows, excluded=("z",)) == 2
    # An excluded opportunity in a cell is no evidence there for a group whose rows are elsewhere.
    assert _count(rows, excluded=("z",), z=_both("a") | ELSEWHERE, cell=1) == 0


def _linked(**sources: tuple[str, ...]) -> dict[str, Any]:
    """The study manifest with the named opportunities' sources replaced."""
    manifest = study_bodies()["manifest"]
    rows = [dict(o) for o in manifest["opportunities"]]
    for row in rows:
        if row["opportunity_id"] in sources:
            row["source_refs"] = [r for s in sources[row["opportunity_id"]] for r in _source(s)]
    return {"manifest": manifest | {"opportunities": rows}}


def _one_planned_unit(refs: Any) -> Any:
    """The binomial study with a power plan of one unit (reject on it: type I error 0.25 under
    rate 0.25, power 0.875 under rate 0.875), so its author claims no second independent unit."""
    body = binomial_protocol(http_protocol(refs))
    body["power"][0] |= {
        "null_rate": 0.25, "meaningful_difference": 0.625, "planned_independent_n": 1,
        "rejection_counts": [1], "achieved_power": 0.875, "achieved_type_i_error": 0.25,
    }  # fmt: skip
    return body


LINKED = _linked(u1=("s-1",), u2=("s-2",), challenge=("s-1", "s-2"))


@pytest.mark.parametrize("minimum", [1, 2])
def test_untouched_rows_linked_to_an_exposed_row_support_no_claim(
    monkeypatch: pytest.MonkeyPatch, minimum: int
) -> None:
    """u1 has source s-1, u2 has s-2 and the exposed challenge row has both: one group that was
    looked at. The split and the freeze accept it, as all three rows are held out."""
    world = claimable_world(monkeypatch, protocol=_one_planned_unit, **LINKED, **_strata(minimum))
    run, comparison = _judged(world)
    assert comparison.blockers == ("stratum_insufficient:S",)
    assert f"stratum_independent_groups:S:0_of_{minimum}" in comparison.omissions
    with refused("invalid", "claim_blocked:stratum_insufficient:S"):
        world.propose(run, decision="approve")


def test_the_same_study_with_unlinked_rows_supports_its_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    apart = _linked(u1=("s-1",), u2=("s-2",), challenge=("s-3", "s-4"))
    world = claimable_world(monkeypatch, protocol=_one_planned_unit, **apart, **_strata(2))
    run, comparison = _judged(world)
    assert comparison.blockers == ()
    assert world.propose(run, decision="approve").eligibility == "eligible_scoped"


def test_two_linked_rows_are_one_group_of_a_minimum_of_two(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shared = _linked(u1=("s-1",), u2=("s-1",))
    world = claimable_world(monkeypatch, protocol=_one_planned_unit, **shared, **_strata(2))
    assert "stratum_independent_groups:S:1_of_2" in _judged(world)[1].omissions


def test_a_minimum_of_zero_still_needs_one_group(monkeypatch: pytest.MonkeyPatch) -> None:
    """The packet lets a minimum of zero be authored; a required stratum of exposed rows alone
    still supports nothing."""
    world = _with_a_development_stratum(monkeypatch, 0)
    comparison = _judged(world)[1]
    assert comparison.blockers == ("stratum_insufficient:T",)
    assert "stratum_independent_groups:T:0_of_1" in comparison.omissions
