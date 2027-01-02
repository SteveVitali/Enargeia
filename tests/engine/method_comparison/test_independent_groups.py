"""A stratum is sufficient by its independent untouched groups, never by its rows (ADR-261 §1;
ADR-262 §2: whole groups over the whole frame first; ADR-263: the one grouping)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_design import UNTOUCHED, study_groups
from engine.method_comparison import Comparison
from tests.support.evaluation_design import (
    binomial_protocol,
    ext_ref,
    http_protocol,
    one_unit_protocol,
    over_sources,
    sharing,
    study_bodies,
)
from tests.support.evaluation_runs import count_by_split_keys
from tests.support.method_comparison import (
    METHOD_OF,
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


CLUSTERS = (
    "copy_cluster_id", "entity_cluster_id", "revision_family_id", "correction_family_id"
)  # fmt: skip


def _row(name: str, role: str = UNTOUCHED, state: str = "unexposed") -> dict[str, Any]:
    return {"opportunity_id": name, "analytic_role": role, "exposure": {"state": state},
            "dependence_group_id": f"g-{name}", "sampling_unit_id": f"unit-{name}",
            } | dict.fromkeys(CLUSTERS)  # fmt: skip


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
    body = {"opportunities": rows, "interval_plans": []}
    return sum(1 for group in study_groups(body, held, split).untouched if group & inside)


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
    rows = [_ROWS[0], _ROWS[1], _row("z") | {"dependence_group_id": "g-b"}]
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


INCONCLUSIVE = tuple(f"readout_inconclusive:{arm}" for arm in METHOD_OF)
LINKED = over_sources(u1=("s-1",), u2=("s-2",), challenge=("s-1", "s-2"))


@pytest.mark.parametrize("minimum", [1, 2])
def test_untouched_rows_linked_to_an_exposed_row_support_no_claim(
    monkeypatch: pytest.MonkeyPatch, minimum: int
) -> None:
    """u1 has source s-1, u2 has s-2 and the exposed challenge row has both: one group that was
    looked at. The split and the freeze accept it, as all three rows are held out."""
    world = claimable_world(monkeypatch, protocol=one_unit_protocol, **LINKED, **_strata(minimum))
    run, comparison = _judged(world)
    # Each arm's readout counts the one group too, so it is inconclusive besides (ADR-263 §3).
    assert comparison.blockers == ("stratum_insufficient:S", *INCONCLUSIVE)
    assert f"stratum_independent_groups:S:0_of_{minimum}" in comparison.omissions
    with refused("invalid", "claim_blocked:stratum_insufficient:S"):
        world.propose(run, decision="approve")


def test_the_same_study_with_unlinked_rows_supports_its_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    apart = over_sources(u1=("s-1",), u2=("s-2",), challenge=("s-3", "s-4"))
    world = claimable_world(monkeypatch, protocol=one_unit_protocol, **apart, **_strata(2))
    run, comparison = _judged(world)
    assert comparison.blockers == ()
    assert world.propose(run, decision="approve").eligibility == "eligible_scoped"


def test_two_linked_rows_are_one_group_of_a_minimum_of_two(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shared = over_sources(u1=("s-1",), u2=("s-1",))
    world = claimable_world(monkeypatch, protocol=one_unit_protocol, **shared, **_strata(2))
    assert "stratum_independent_groups:S:1_of_2" in _judged(world)[1].omissions


@pytest.mark.parametrize("member", CLUSTERS)
def test_rows_their_protocol_puts_in_one_cluster_are_one_group(
    monkeypatch: pytest.MonkeyPatch, member: str
) -> None:
    """u1 and u2 keep their own split keys and sources and state one cluster: a minimum of two
    groups is not met, and no approval rests on them."""
    world = claimable_world(
        monkeypatch, protocol=lambda refs: sharing(one_unit_protocol(refs), member, "u1", "u2"),
        **_strata(2),
    )  # fmt: skip
    run, comparison = _judged(world)
    assert "stratum_independent_groups:S:1_of_2" in comparison.omissions
    assert comparison.blockers == ("stratum_insufficient:S", *INCONCLUSIVE)
    with refused("invalid", "claim_blocked:stratum_insufficient:S"):
        world.propose(run, decision="approve")


def _one_minimum(refs: Any) -> Any:
    body = one_unit_protocol(refs)
    body["interval_plans"][0]["minimum_independent_groups"] = 1
    return body


@pytest.mark.parametrize("name", ["source", "copy cluster", "publisher lineage"])
def test_linked_rows_reach_a_minimum_of_one_and_still_support_no_claim(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """D-EVAL02B-6: every minimum is one and the author plans one unit. The one group is enough
    for the stratum, but two linked rows are no exact-binomial sample of any size."""
    frame = over_sources(u1=("s-1",), u2=("s-1",)) if name == "source" else {}
    member = {"copy cluster": "copy_cluster_id", "publisher lineage": "publisher_lineage_id"}

    def protocol(refs: Any) -> Any:
        body = _one_minimum(refs)
        return body if name == "source" else sharing(body, member[name], "u1", "u2")

    world = claimable_world(monkeypatch, protocol=protocol, **frame, **_strata(1))
    run, comparison = _judged(world)
    assert comparison.blockers == INCONCLUSIVE
    for arm in comparison.arms:
        assert arm.outcome.head_readout is not None
        (metric,) = arm.outcome.head_readout.body["document"]["metrics"]
        assert metric["independent_group_count"] == 1
        assert (metric["confidence_lower"], metric["confidence_upper"]) == (None, None)
        assert metric["reason_codes"] == ["invalid_sampling_design"]
    with refused("invalid", "claim_blocked:readout_inconclusive:arm-baseline"):
        world.propose(run, decision="approve")


def test_a_readout_counted_by_another_rule_is_no_comparison(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its rows were counted by their split keys alone. The comparison refuses it as it stands; it
    is never read again under the frame's rule."""
    shared = over_sources(u1=("s-1",), u2=("s-1",))
    world = claimable_world(monkeypatch, protocol=_one_minimum, **shared)
    with monkeypatch.context() as earlier:
        count_by_split_keys(earlier)
        run = world.reviewed(SUPPORTED)
    before = [outcome.readout for outcome in run.outcomes]
    with refused("conflict", "readout_not_frozen:independent_group_count:accuracy"):
        world.compared(run)
    held = world.base.runs.run(world.realm, run.run_id, tenant_id=world.tenant)
    assert held is not None and [outcome.readout for outcome in held.outcomes] == before


def test_a_minimum_of_zero_still_needs_one_group(monkeypatch: pytest.MonkeyPatch) -> None:
    """The packet lets a minimum of zero be authored; a required stratum of exposed rows alone
    still supports nothing."""
    world = _with_a_development_stratum(monkeypatch, 0)
    comparison = _judged(world)[1]
    assert comparison.blockers == ("stratum_insufficient:T",)
    assert "stratum_independent_groups:T:0_of_1" in comparison.omissions
