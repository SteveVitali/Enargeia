"""The D202 cases this ticket is given besides R17 (``test_judgement.py``): what it adds to each,
and what it does not claim. R01's attachments on PostgreSQL are ``test_support_pg.py``."""

from __future__ import annotations

import pytest

from engine.canonical_commits import conforms
from engine.schemas import D202
from tests.support.canonical_commits import d202_scenario
from tests.support.canonical_content import d202_example
from tests.support.reconciliation import UNDATED, copied, judged, names, statement, text


def test_r01_a_repeated_capture_is_one_basis_and_another_epoch_is_another() -> None:
    """O2 repeats O1's row under a new contract version, O3 is a documented fresh allocation. The
    same capture earns nothing twice; no identity is made of the equal values."""
    expected = d202_scenario(0)["expected"]
    assert expected["occurrence_sets"] == [["O1", "O2"], ["O3"]]
    first = statement("O1", text("open"), origin="row")
    again = statement("O2", text("open"), origin="row")
    fresh = statement("O3", text("open"))
    found = judged(first, again, fresh)
    assert [names(g) for g in found.groups] == expected["occurrence_sets"]
    assert [names(a.support) for a in found.alternatives] == [["O1", "O2", "O3"]]
    assert "independence_unknown" in found.reasons
    assert expected["identity_edges"] == []


def test_r13_a_reinterpretation_stands_beside_the_first_reading_and_replaces_nothing() -> None:
    """The mismatch itself is refused by the kernel (RES01E). Here: a corrected meaning, once
    accepted, is another assertion with its own cause, and arrival does not make it win."""
    expected = d202_scenario(12)["expected"]
    assert expected["source_events"] == []
    old = statement("m1", text("open"))
    new = statement("m2", text("closed"), cause=expected["proper_M2_cause"])
    for order in ((old, new), (new, old)):
        found = judged(*order)
        assert (found.state, len(found.alternatives)) == ("conflict", 2)
    undated = judged(*(statement(n, text(v), valid_extent=UNDATED)
                       for n, v in (("m1", "open"), ("m2", "closed"))))  # fmt: skip
    assert undated.state == "unknown"


def test_a_copy_of_a_copy_is_still_the_one_basis() -> None:
    found = judged(statement("a"), statement("b"), statement("c"),
                   assignments=(copied("b", "a"), copied("c", "b")))  # fmt: skip
    assert [names(g) for g in found.groups] == [["a", "b", "c"]]


@pytest.mark.parametrize("number", [12, 14])
def test_the_schema_examples_are_schema_only_here(number: int) -> None:
    """Their guards are the normalization kernel's (12: RES01B) and the interpreter's (14: RES01A).
    20 and 21 are requests of that kernel; the registry does not hold their definition. A
    structural pass is no semantic pass."""
    example = d202_example(number)
    assert conforms(example["instance"], D202, example["definition"]) is example["schema_valid"]
