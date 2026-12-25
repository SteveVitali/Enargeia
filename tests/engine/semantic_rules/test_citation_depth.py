"""MINOR-1 of the SEM02A re-review (ADR-187): the chain of records one record rests on is bounded.

A record's citation depth is 1 when it cites no record of this owner, else one more than the
deepest record it cites (a transform's binding registry versions included). A record deeper than
``MAX_CITATION_DEPTH`` is refused ``citation_too_deep`` at the citation that makes it so, before
anything it cites is re-judged, and nothing is recorded; so every read re-judges a bounded chain.
"""

from __future__ import annotations

import sys
from typing import Any

import pytest

from engine.semantic_rules import MAX_CITATION_DEPTH, RULE_KIND
from tests.engine.semantic_rules.support import refused
from tests.support.deadlines import time_limit
from tests.support.semantic_rules import REALM, TENANT, RulesWorld, condition, read

FIELD = read("permit:/fields/status")


def _case(ref: Any) -> dict[str, Any]:
    return {
        "op": "case",
        "condition_rule_ref": dict(ref),
        "then": FIELD,
        "else": {"op": "abstain", "reason": "x"},
    }


def _citing(*refs: Any) -> dict[str, Any]:
    """A condition rule whose ``eq`` cites each of ``refs`` (one or two) through a ``case``."""
    left = _case(refs[0])
    right = _case(refs[1]) if len(refs) > 1 else FIELD
    return condition({"op": "eq", "left": left, "right": right})


def _chain(rules: RulesWorld, first: Any, length: int) -> list[Any]:
    """``first``, then ``length - 1`` condition rules each citing the one before."""
    chain = [first]
    while len(chain) < length:
        chain.append(rules.rule(_citing(chain[-1].ref)))
    return chain


def _recorded(rules: RulesWorld) -> int:
    return len(rules.rules.records(REALM, RULE_KIND, tenant_id=TENANT))


@pytest.fixture
def at_bound(rules: RulesWorld) -> list[Any]:
    """A chain of condition rules whose tail is exactly ``MAX_CITATION_DEPTH`` deep."""
    with time_limit(20):
        first = rules.rule(condition({"op": "is_known", "input": FIELD}))
        return _chain(rules, first, MAX_CITATION_DEPTH)


def test_each_link_is_one_deeper_up_to_the_bound(rules: RulesWorld, at_bound: list[Any]) -> None:
    depths = [rules.rules.citation_depth(REALM, r) for r in at_bound]
    assert depths == list(range(1, MAX_CITATION_DEPTH + 1))


def test_a_chain_one_past_the_bound_is_refused_and_nothing_is_recorded(
    rules: RulesWorld, at_bound: list[Any]
) -> None:
    before = _recorded(rules)
    with time_limit(5):
        outcome = refused(lambda: rules.rule(_citing(at_bound[-1].ref)))
    assert outcome == ("invalid", "citation_too_deep", "/body/expression/left/condition_rule_ref")
    assert _recorded(rules) == before


def test_the_pointer_names_the_citation_that_makes_it_too_deep(
    rules: RulesWorld, at_bound: list[Any]
) -> None:
    shallow = at_bound[0].ref
    outcome = refused(lambda: rules.rule(_citing(shallow, at_bound[-1].ref)))
    assert outcome == ("invalid", "citation_too_deep", "/body/expression/right/condition_rule_ref")
    # One link short of the tail is still within the bound, whichever side cites it.
    assert rules.rule(_citing(shallow, at_bound[-2].ref)).kind == RULE_KIND


def test_the_depth_is_refused_before_anything_cited_is_re_judged(
    rules: RulesWorld, at_bound: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def never(*_: Any) -> Any:
        raise AssertionError("a record past the bound re-judged its chain")

    monkeypatch.setattr(rules.rules, "currentness", never)
    outcome = refused(lambda: rules.rule(_citing(at_bound[-1].ref)))
    assert outcome[1] == "citation_too_deep"


def test_a_read_of_the_deepest_record_is_bounded(rules: RulesWorld, at_bound: list[Any]) -> None:
    """The tail's re-judgement walks at most the bound: it completes well inside a recursion
    budget a few frames per link wide."""
    frames = 0
    frame = sys._getframe()
    while frame is not None:
        frames += 1
        frame = frame.f_back  # type: ignore[assignment]
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(frames + 12 * MAX_CITATION_DEPTH)
    try:
        with time_limit(5):
            judged = rules.rules.currentness(REALM, at_bound[-1])
    finally:
        sys.setrecursionlimit(limit)
    assert (judged.omissions, judged.unknown, judged.disabled) == ((), False, False)


def test_a_transform_counts_its_binding_registry(rules: RulesWorld) -> None:
    """A registry version is 1 deep, a transform bound through it 2 and a rule citing that
    transform 3: so a chain from it reaches the bound two links sooner."""
    registry = rules.registry("normalize_text")
    transform = rules.transform("normalize_text")
    node = {"op": "normalize_text", "input": FIELD, "transform_rule_ref": dict(transform.ref)}
    first = rules.rule(condition({"op": "is_known", "input": node}))
    depth = rules.rules.citation_depth
    assert [depth(REALM, r) for r in (registry, transform, first)] == [1, 2, 3]
    with time_limit(20):
        chain = _chain(rules, first, MAX_CITATION_DEPTH - 2)
    assert depth(REALM, chain[-1]) == MAX_CITATION_DEPTH
    outcome = refused(lambda: rules.rule(_citing(chain[-1].ref)))
    assert outcome == ("invalid", "citation_too_deep", "/body/expression/left/condition_rule_ref")
