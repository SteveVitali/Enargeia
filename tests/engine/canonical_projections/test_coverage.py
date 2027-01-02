"""How far the index covers the accepted bodies (D-DATA02D-4, rules 20 and 29)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_projections.components import contents
from engine.canonical_projections.coverage import STATES, coverage_of, unknown_coverage
from tests.support.canonical_projections import body, read_row
from tests.support.change_cases import KNOWN_EXTENT, decimal
from tests.support.semantic_eligibility import STATUS

CUT = (("A", 1),)
TEXT, DECIMAL, NATIVE = ((f"predicate.{k}", "1") for k in ("text", "decimal", "native"))


def quantity() -> Any:
    return {"kind": "inherited_native", "value": {
        "kind": "QuantityValue", "native_literal": "12", "decimal_value": "12",
        "unit_code": None, "currency_code": None, "scale_basis": "stated",
        "value_meaning": "count", "native_cell_ref": "cell-1",
    }}  # fmt: skip


def missing() -> Any:
    found = copy.deepcopy(STATUS["value"])
    found["value"]["cell"].update(
        state="source_omitted", native_value=None, representation_value=None
    )
    return found


@pytest.mark.parametrize(
    ("payload", "guess"),
    [(quantity(), {"decimal_value": "12"}), (missing(), {"text_value": ""}),
     (missing(), {"value_state": "present"})],
)  # fmt: skip
def test_a_native_payload_that_was_lost_leaves_no_complete_coverage(
    payload: Any, guess: dict[str, Any]
) -> None:
    """``native-payload-loss`` ends in "no complete index coverage": neither for the guessed row
    nor for the faithful one, which says that it holds no value."""
    found = body("native", payload)
    faithful = coverage_of(CUT, [read_row("a", found)])
    assert faithful.counts["native_only"] + faithful.counts["unavailable"] == 1
    assert faithful.projected and not faithful.complete_for(NATIVE, "eq")
    guessed = coverage_of(CUT, [read_row("a", found, projection_status="lossless", **guess)])
    assert guessed.counts == dict.fromkeys(STATES, 0) | {"not_projected": 1}
    assert not guessed.projected
    assert not any(guessed.complete_for(NATIVE, o) for o in ("eq", "missing", "valid_time"))


def test_one_body_that_is_not_held_takes_the_operator_from_its_predicate_alone() -> None:
    rows = [read_row("a", body()), read_row("b", body(valid_extent=KNOWN_EXTENT)),
            read_row("c", body("decimal"))]  # fmt: skip
    found = coverage_of(CUT, rows)
    assert found.counts == {"held": 2, "native_only": 1, "unavailable": 0, "not_projected": 0}
    assert found.complete_for(TEXT, "eq") is False and found.complete_for(DECIMAL, "eq") is True
    assert coverage_of(CUT, rows[:1]).complete_for(TEXT, "eq") is True


def test_a_sum_needs_a_declared_quantity_of_every_body() -> None:
    declared = read_row("a", body("decimal", decimal("7", quantity_scope="per-unit")))
    other = read_row("b", body("decimal"))
    operator = "sum_declared_quantity"
    assert coverage_of(CUT, [declared]).complete_for(DECIMAL, operator) is True
    assert coverage_of(CUT, [declared, other]).complete_for(DECIMAL, operator) is False


def test_a_row_of_an_older_version_is_not_projected() -> None:
    old: dict[str, Any] = {"projection_version": "assertion-index/1",
           "projection_receipt_ref": "unissued:assertion-index/1"}  # fmt: skip
    found = coverage_of(CUT, [read_row("a", body(), **old), read_row("b", body())])
    assert found.counts["not_projected"] == 1 and found.complete_for(TEXT, "missing") is False


def test_what_nobody_could_read_is_unknown_and_never_complete() -> None:
    found = unknown_coverage(CUT, "accepted_digest_differs")
    assert found.complete_for(TEXT, "eq") is None and not found.projected
    assert coverage_of(CUT, []).complete_for(TEXT, "eq") is True  # covered: there is no body


def test_an_assertion_closed_by_the_cut_is_eligible_no_more() -> None:
    """08 §7.2: "no `assertion_closure` for that exact ID/version with `known_to <= cut[scope]`".
    A version that replaced one the index could not hold gives its operators back."""
    closed = read_row("a", body(valid_extent=KNOWN_EXTENT), known_to=2, cause="superseded")
    cut = (("A", 2),)
    rows = [closed, read_row("b", body())]
    found = coverage_of(cut, rows)
    assert (found.counts["held"], found.counts["native_only"]) == (1, 0)
    assert found.complete_for(TEXT, "eq") is True
    still = coverage_of(cut, [read_row("a", body(valid_extent=KNOWN_EXTENT)), rows[1]])
    assert still.complete_for(TEXT, "eq") is False
    assert contents(rows, [])["canonical_manifest"].rows == 2  # a repair needs the closed one too


def test_coverage_speaks_of_no_unit_and_no_currency() -> None:
    """Whoever orders or sums over the predicate has to part its bodies by both (ADR-321 §9)."""
    rows = [read_row("a", body("decimal", decimal("7", unit="m2"))),
            read_row("b", body("decimal", decimal("7", currency="CAD")))]  # fmt: skip
    assert coverage_of(CUT, rows).complete_for(DECIMAL, "min") is True
