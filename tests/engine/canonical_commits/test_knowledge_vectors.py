"""Knowledge vectors are validated against complete retained frontiers, never repaired (D201 §4.5,
D202 §7.5)."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from engine.canonical_commits import CommitRefusal, check_vector, member_frontier
from tests.support.canonical_commits import d202_scenario, two_scope_trace

Cut = tuple[str, int]


def trace_state() -> tuple[dict[str, int], frozenset[Cut], dict[Cut, dict[str, int]]]:
    """The D201 two-scope trace: A:1/B:1 registrations, then its listed frontiers."""
    requirements: dict[Cut, dict[str, int]] = {("A", 1): {"A": 1}, ("B", 1): {"B": 1}}
    for row in two_scope_trace()["frontiers"]:
        requirements[row["scope"], row["cut"]] = {
            c["scope_id"]: c["sequence"] for c in row["requires"]
        }
    return {"A": 4, "B": 4}, frozenset(requirements), requirements


def d202_state() -> tuple[dict[str, int], frozenset[Cut], dict[Cut, dict[str, int]]]:
    """D202 §7.5's separate fixture: A:2 depends on B:3; group G at A:3/B:4."""
    requirements: dict[Cut, dict[str, int]] = {
        ("A", 1): {"A": 1},
        ("A", 2): {"A": 2, "B": 3},
        ("A", 3): {"A": 3, "B": 4},
        ("B", 1): {"B": 1},
        ("B", 2): {"B": 2},
        ("B", 3): {"B": 3},
        ("B", 4): {"A": 3, "B": 4},
    }
    return {"A": 3, "B": 4}, frozenset(requirements), requirements


def check(state: tuple[Mapping[str, int], frozenset[Cut], Mapping[Cut, Mapping[str, int]]],
          vector: list[Cut]) -> tuple[str, tuple[Cut, ...]]:  # fmt: skip
    high, retained, requirements = state
    result = check_vector(vector, high_water=high, retained=retained, requirements=requirements)
    return result.result, result.missing


def test_scenario_r33_a_future_dependency_vector_is_rejected() -> None:
    """D202 scenarios/32 (R33): A2 depends on B3; the requested {A2, B1} is rejected, naming the
    missing requirement, and is not advanced to B3."""
    scenario = d202_scenario(32)
    assert scenario["id"] == "R33"
    assert check(d202_state(), [("A", 2), ("B", 1)]) == ("inconsistent", (("B", 3),))


def test_scenario_r34_a_torn_atomic_group_is_rejected() -> None:
    """D202 scenarios/33 (R34): group G at A3/B4; the requested {A3, B3} is torn although both
    cuts exist."""
    assert d202_scenario(33)["id"] == "R34"
    assert check(d202_state(), [("A", 3), ("B", 3)]) == ("inconsistent", (("B", 4),))


@pytest.mark.parametrize("vector", [[("A", 2), ("B", 3)], [("A", 3), ("B", 4)]])
def test_the_coherent_before_and_after_vectors_pass(vector: list[Cut]) -> None:
    assert check(d202_state(), vector) == ("coherent", ())


def test_the_d201_trace_negatives_are_rejected_with_their_requirement() -> None:
    """The D201 trace's own state (not combined with D202's numbers): {A3, B2} needs B3
    (future parent) and {A4, B3} needs B4 (torn G4)."""
    trace = two_scope_trace()
    future = [(c["scope_id"], c["sequence"]) for c in trace["future_parent_negative"]["requested"]]
    torn = [(c["scope_id"], c["sequence"]) for c in trace["torn_correction_negative"]["requested"]]
    assert check(trace_state(), future) == ("inconsistent", (("B", 3),))
    assert check(trace_state(), torn) == ("inconsistent", (("B", 4),))
    assert check(trace_state(), [("A", 2), ("B", 2)]) == ("coherent", ())


def test_a_missing_retained_frontier_is_unavailable_never_an_empty_one() -> None:
    high, retained, requirements = trace_state()
    del requirements["B", 3]
    result = check_vector(
        [("A", 3), ("B", 3)], high_water=high, retained=retained, requirements=requirements
    )
    assert (result.result, result.unavailable) == ("unavailable", (("B", 3),))


def test_a_cut_whose_commit_is_gone_is_unavailable() -> None:
    high, retained, requirements = trace_state()
    result = check_vector(
        [("A", 2), ("B", 2)], high_water=high, retained=retained - {("A", 2)},
        requirements=requirements,
    )  # fmt: skip
    assert result.result == "unavailable"


@pytest.mark.parametrize(
    ("vector", "missing"),
    [
        pytest.param([("A", 5), ("B", 4)], (("A", 5),), id="a-future-cut"),
        pytest.param([("A", 1), ("C", 0)], (("C", 0),), id="an-unknown-scope"),
        pytest.param([("A", 2)], (("B", 2),), id="a-required-scope-absent"),
    ],
)
def test_future_cuts_unknown_scopes_and_absent_required_scopes_are_inconsistent(
    vector: list[Cut], missing: tuple[Cut, ...]
) -> None:
    assert check(trace_state(), vector) == ("inconsistent", missing)


def test_zero_is_the_empty_prefix_of_a_known_scope() -> None:
    assert check(trace_state(), [("A", 1), ("B", 0)]) == ("coherent", ())


@pytest.mark.parametrize(
    "vector",
    [[("B", 1), ("A", 1)], [("A", 1), ("A", 2)], [], [("A", -1)]],
    ids=["unsorted", "duplicate-scope", "empty", "negative"],
)
def test_a_noncanonical_vector_is_refused_not_merged(vector: list[Cut]) -> None:
    high, retained, requirements = trace_state()
    with pytest.raises(CommitRefusal) as caught:
        check_vector(vector, high_water=high, retained=retained, requirements=requirements)
    assert caught.value.code == "noncanonical_order"


def test_a_members_frontier_is_its_prefix_its_parents_and_every_co_member() -> None:
    """G4 of the trace: A:4 after A:3 (which requires B:3), co-member B:4."""
    frontier = member_frontier(("A", 4), {"A": 3, "B": 3}, [{"B": 3}], [("A", 4), ("B", 4)])
    assert frontier == {"A": 4, "B": 4}
    assert member_frontier(("B", 1), None, [], [("B", 1)]) == {"B": 1}


def test_a_member_after_an_unretained_prefix_is_refused() -> None:
    with pytest.raises(CommitRefusal) as caught:
        member_frontier(("A", 3), None, [], [("A", 3)])
    assert caught.value.code == "frontier_unavailable"
