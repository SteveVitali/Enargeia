"""What joins two rows into one independent group, worked by hand on small frames (ADR-263).

The pure count is ``study_groups``; ``EvaluationDesigns.study_groups`` gives a recorded protocol's
from exactly what its frozen frame cites; a power plan's ``n`` is judged by the same count.
"""

from __future__ import annotations

import random
from dataclasses import replace
from itertools import combinations
from typing import Any

import pytest

from engine.evaluation_design import (
    MANIFEST_KIND,
    UNTOUCHED,
    StudyGroups,
    stated_groups,
    study_groups,
    unstated_dimensions,
)
from tests.engine.evaluation_design.support import refusal
from tests.support import evaluation_design as s
from tests.support.evaluation_design import DesignWorld

Doc = dict[str, Any]
CLUSTERS = ("copy_cluster_id", "entity_cluster_id", "revision_family_id", "correction_family_id")
UNITS = ("dependence_group_id", "sampling_unit_id", *CLUSTERS)


def _row(name: str, **changes: Any) -> Doc:
    """One untouched, unexposed row linked to nothing."""
    row: Doc = {
        "opportunity_id": name, "analytic_role": UNTOUCHED, "exposure": {"state": "unexposed"},
        "dependence_group_id": f"g-{name}", "sampling_unit_id": f"unit-{name}",
        "publisher_lineage_id": None,
    }  # fmt: skip
    return row | dict.fromkeys(CLUSTERS) | changes


def _groups(
    *rows: Doc, plans: tuple[tuple[str, ...], ...] = (), excluded: tuple[str, ...] = (),
    **sources: tuple[str, ...],
) -> StudyGroups:  # fmt: skip
    """The groups of a frame of ``rows`` and ``excluded`` opportunities, grouped by source; each
    opportunity has its own source unless ``sources`` names others."""
    names = [r["opportunity_id"] for r in rows] + list(excluded)
    held = {
        name: {"source_refs": [s.ext_ref("Source", x) for x in sources.get(name, (f"s-{name}",))]}
        for name in names
    }
    split = {
        "grouping_dimensions": ["source"],
        "assignments": [
            {"opportunity_id": r["opportunity_id"], "group_key": r["dependence_group_id"]}
            for r in rows
        ],
    }
    body = {"opportunities": rows, "interval_plans": [{"grouping_dimensions": p} for p in plans]}
    return study_groups(body, held, split)


def test_two_truly_independent_rows_are_two_groups() -> None:
    found = _groups(_row("a"), _row("b"), plans=(("publisher_lineage", "copy_cluster"),))
    assert found.count(["a", "b"]) == found.count(["a", "b"], 0) == 2
    assert (found.count(["a"]), found.count([])) == (1, 0)
    assert len(found.untouched) == 2


@pytest.mark.parametrize("member", UNITS)
def test_rows_that_state_one_value_are_one_group(member: str) -> None:
    """Two declared copies, two revisions of one record, two rows of one sampled unit."""
    found = _groups(_row("a", **{member: "x"}), _row("b", **{member: "x"}), _row("c"))
    assert found.count(["a", "b"]) == 1
    assert found.count(["a", "b", "c"]) == 2
    assert found.untouched == (frozenset("ab"), frozenset("c"))


@pytest.mark.parametrize("member", UNITS)
def test_a_protocol_shows_the_same_links_without_its_frame(member: str) -> None:
    body = {"opportunities": [_row("a", **{member: "x"}), _row("b", **{member: "x"})],
            "interval_plans": []}  # fmt: skip
    assert stated_groups(body).count(["a", "b"]) == 1


def test_a_missing_value_joins_nothing() -> None:
    """Both rows leave all four clusters and the lineage null: that is no shared cluster."""
    assert _groups(_row("a"), _row("b"), plans=(("publisher_lineage",),)).count(["a", "b"], 0) == 2


def test_the_same_word_in_two_members_is_no_link() -> None:
    rows = _row("a", copy_cluster_id="x"), _row("b", entity_cluster_id="x")
    assert _groups(*rows).count(["a", "b"]) == 2


def test_a_plan_joins_on_its_own_dimensions_for_its_own_count() -> None:
    """a and b share a publisher lineage. Only the plan that names it counts them as one."""
    rows = _row("a", publisher_lineage_id="p"), _row("b", publisher_lineage_id="p")
    plans = (("publisher_lineage",), ("sampling_unit",), ("source_cycle", "publisher_lineage"))
    found = _groups(*rows, plans=plans)
    assert [found.count(["a", "b"], plan) for plan in (0, 1, 2, None)] == [1, 2, 1, 2]
    assert len(found.untouched) == 2


def test_a_chain_of_a_source_a_copy_and_a_lineage_is_one_group() -> None:
    """a and z share a source, z and b a copy cluster, b and c a lineage: a and c share nothing.
    Whatever the order of the rows, and although a count reads only the two ends."""
    rows = [_row("a"), _row("b", copy_cluster_id="x", publisher_lineage_id="p"),
            _row("c", publisher_lineage_id="p"), _row("z", copy_cluster_id="x")]  # fmt: skip
    for ordered in (rows, rows[::-1]):
        found = _groups(*ordered, plans=(("publisher_lineage",),), a=("s-1",), z=("s-1",))
        assert found.count(["a", "b"]) == found.count(["a", "c"], 0) == 1
        assert found.count(["a", "c"]) == 2


def test_a_chain_through_an_exposed_row_joins_and_spoils() -> None:
    exposed = _row("z", exposure={"state": "exposed"}, copy_cluster_id="x")
    found = _groups(_row("a", copy_cluster_id="x"), _row("b"), exposed, b=("s-1",), z=("s-1",))
    assert found.count(["a", "b"]) == 1
    assert found.untouched == ()


def test_an_excluded_opportunity_joins_and_is_no_row() -> None:
    found = _groups(_row("a"), _row("b"), excluded=("z",), z=("s-a", "s-b"))
    assert found.count(["a", "b"]) == 1
    assert found.untouched == (frozenset("ab"),)


def test_an_excluded_opportunity_joins_by_its_split_group_key() -> None:
    """z has no row to state its group key: only its split assignment says it is in a's group."""
    held = {n: {"source_refs": [s.ext_ref("Source", x)]} for n, x in zip("abz", "abb", strict=True)}
    split = {
        "grouping_dimensions": ["source"],
        "assignments": [
            {"opportunity_id": n, "group_key": k}
            for n, k in (("a", "g-a"), ("b", "g-b"), ("z", "g-a"))
        ],
    }
    body = {"opportunities": [_row("a"), _row("b")], "interval_plans": []}
    assert study_groups(body, held, split).count(["a", "b"]) == 1


def test_random_frames_match_pairwise_joining() -> None:
    """300 seeded frames of up to eight rows, against merging every pair that shares a value."""
    pick = random.Random(263)
    for _ in range(300):
        rows = [
            _row(f"o{n}") | {
                member: pick.choice([None, "x", "y", "z"])
                for member in (*CLUSTERS, "publisher_lineage_id") if pick.random() < 0.4
            }
            for n in range(pick.randint(1, 8))
        ]  # fmt: skip
        sources = {r["opportunity_id"]: (f"s-{pick.randint(0, 9)}",) for r in rows}
        found = _groups(*rows, plans=(("publisher_lineage",),), **sources)
        read = [r["opportunity_id"] for r in rows if pick.random() < 0.7]
        for plan, members in ((None, CLUSTERS), (0, (*CLUSTERS, "publisher_lineage_id"))):
            merged = [{r["opportunity_id"]} for r in rows]
            for a, b in combinations(rows, 2):
                one, two = a["opportunity_id"], b["opportunity_id"]
                if sources[one] == sources[two] or any(
                    a[m] is not None and a[m] == b[m] for m in members
                ):
                    left, right = (next(g for g in merged if o in g) for o in (one, two))
                    if left is not right:
                        merged.remove(right)
                        left |= right
            assert found.count(read, plan) == sum(1 for g in merged if g & set(read))


# --- the recorded protocol's groups, and the power plan that rests on them -----------------------


def _read(protocol: Any = s.one_unit_protocol, **frame: Doc) -> StudyGroups:
    """The groups of a protocol recorded in a world of its own, by its exact ref."""
    world = s.design_world()
    recorded = world.protocol(protocol(world.study(**frame)))
    found = world.designs.study_groups(
        s.REALM, s.plain_ref(recorded.head.ref), tenant_id=world.tenant
    )
    assert found is not None
    return found


def _sharing(member: str) -> Any:
    return lambda refs: s.sharing(s.one_unit_protocol(refs), member, "u1", "u2")


def test_the_one_read_joins_what_the_frame_and_the_protocol_say() -> None:
    """u1 and u2 have their own split keys and share a source, or a cluster, or a lineage that the
    interval plan names; the other rows stay apart."""
    everyone = ["dev", "cal", "u1", "u2", "challenge"]
    apart = _read()
    assert (apart.count(everyone), apart.count(["u1", "u2"], 0)) == (5, 2)
    source = _read(**s.over_sources(u1=("s-1",), u2=("s-1",)))
    assert (source.count(everyone), source.count(["u1", "u2"], 0)) == (4, 1)
    copies = _read(_sharing("copy_cluster_id"))
    assert (copies.count(everyone), copies.count(["u1", "u2"], 0)) == (4, 1)
    lineage = _read(_sharing("publisher_lineage_id"))
    assert (lineage.count(everyone), lineage.count(["u1", "u2"], 0)) == (5, 1)


def test_only_an_exact_recorded_protocol_has_groups(world: DesignWorld, study_refs: Doc) -> None:
    exact = s.plain_ref(world.protocol(s.one_unit_protocol(study_refs)).head.ref)
    read = world.designs.study_groups
    assert read(s.REALM, exact, tenant_id=world.tenant) is not None
    assert read(s.REALM, exact | {"digest": "0" * 64}, tenant_id=world.tenant) is None
    assert read(s.REALM, exact, tenant_id="another-tenant") is None


@pytest.mark.parametrize("member", ["sampling_unit_id", *CLUSTERS, "publisher_lineage_id"])
def test_a_power_plan_of_two_units_needs_two_groups(
    world: DesignWorld, study_refs: Doc, member: str
) -> None:
    """The binomial plan claims n = 2 over u1 and u2, which state one value of ``member`` (the
    lineage is the one its interval plan groups by)."""
    body = s.sharing(s.binomial_protocol(s.http_protocol(study_refs)), member, "u1", "u2")
    found = refusal(lambda: world.protocol(body))
    assert (found.kind, found.code, found.pointer) == (
        "invalid", "power_n_exceeds_independent_groups", "/power/0/planned_independent_n"
    )  # fmt: skip
    one = s.sharing(s.one_unit_protocol(study_refs), member, "u1", "u2")
    assert world.protocol(one).lifecycle == "proposed"


def test_a_power_plan_is_held_to_every_interval_plan_of_its_estimand(
    world: DesignWorld, study_refs: Doc
) -> None:
    """The first plan does not group by the shared lineage; a second one of the same estimand
    does, and it counts one group."""
    body = s.binomial_protocol(s.http_protocol(study_refs))
    s.sharing(body, "publisher_lineage_id", "u1", "u2")
    first = body["interval_plans"][0]
    body["interval_plans"] = [first | {"grouping_dimensions": ["sampling_unit"]}, first]
    assert refusal(lambda: world.protocol(body)).code == "power_n_exceeds_independent_groups"
    body["interval_plans"] = body["interval_plans"][:1]
    assert world.protocol(body).lifecycle == "proposed"


# --- the fewest groups, unstated dimensions and exact versions (ADR-264) -------------------------


def test_the_fewest_groups_of_several_plans_do_not_depend_on_their_order() -> None:
    """a and b share a lineage, which one plan names: it counts one group, wherever it stands. Of
    equal counts the first plan is named."""
    rows = _row("a", publisher_lineage_id="p"), _row("b", publisher_lineage_id="p")
    lineage, unit = ("publisher_lineage",), ("sampling_unit",)
    assert _groups(*rows, plans=(lineage, unit)).fewest(["a", "b"], [0, 1]) == (0, 1)
    assert _groups(*rows, plans=(unit, lineage)).fewest(["a", "b"], [0, 1]) == (1, 1)
    assert _groups(*rows, plans=(unit, unit)).fewest(["a", "b"], [1, 0]) == (0, 2)


def test_a_dimension_some_row_does_not_state_is_unstated() -> None:
    stated, silent = _row("a", publisher_lineage_id="p"), _row("b")
    plan = {"grouping_dimensions": ["publisher_lineage", "sampling_unit", "source_cycle"]}
    assert unstated_dimensions(plan, [stated]) == ["source_cycle"]
    for rows in ([stated, silent], [silent, silent]):
        assert unstated_dimensions(plan, rows) == ["publisher_lineage", "source_cycle"]


def test_a_later_manifest_or_split_never_changes_a_recorded_study(
    world: DesignWorld, study_refs: Doc
) -> None:
    """The frame was frozen over exact versions in which u1 and u2 share nothing. A later manifest
    gives them one source and a later split one key: the study's groups are still the two."""
    ref = s.plain_ref(world.protocol(s.one_unit_protocol(study_refs)).head.ref)

    def read() -> StudyGroups:
        found = world.designs.study_groups(s.REALM, ref, tenant_id=world.tenant)
        assert found is not None
        return found

    before = read()
    assert before.count(["u1", "u2"], 0) == 2
    linked = s.over_sources(u1=("s-1",), u2=("s-1",))["manifest"]
    world.author(
        MANIFEST_KIND, linked | {"version": "2", "expected_previous": world.refs["manifest"]}
    )
    assert read() == before
    # A split has no revision route; the registry's records can still hold a later version.
    key = (s.REALM, world.tenant, str(world.refs["split"]["id"]))
    split = world.designs._records[key]
    body = split.head.body()
    for assignment in body["assignments"]:
        assignment["group_key"] = "g-one"
    later = replace(split.head, ref=dict(split.head.ref) | {"version": "2"}, _body=body)
    world.designs._records[key] = replace(split, versions=(*split.versions, later))
    assert read() == before
