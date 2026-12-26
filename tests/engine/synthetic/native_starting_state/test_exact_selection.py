"""The native starting state is the exact owned slice of the pinned D203 journey, and the three
journey producers' slices assemble the complete original."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest

from engine.codec import typed_problems
from engine.schemas import schema_validator
from engine.synthetic.native_starting_state import (
    D203_JOURNEY_PATH,
    D203_JOURNEY_SHA256,
    OTHER_PRODUCER_SELECTORS,
    OWNED_SELECTORS,
    SCHEMA_ASSIGNMENTS,
    SHARED_SELECTORS,
    UNASSIGNED,
    NativeStartingState,
)
from tests.engine.synthetic.support import decode_corpus_companion
from tests.support.paths import REPO_ROOT, packet

# The three journey producers' packets (planning inputs; their companions select the members).
PRODUCER_PACKETS = ("DATA00J1", "DATA00J2", "DATA00J3")


def _journey() -> Any:
    return json.loads((REPO_ROOT / D203_JOURNEY_PATH).read_bytes())


def _companion_selections(name: str) -> list[dict[str, Any]]:
    roots, _ = decode_corpus_companion(packet(name) / "companion.json")
    return list(roots["selections"])


def test_the_build_passes_with_no_problem(native_state: NativeStartingState) -> None:
    """The sealed build of the committed journey has no problem and passes."""
    assert native_state.problems == ()
    assert native_state.passed is True
    assert native_state.schema_validated is True


def test_the_pin_is_the_committed_journey() -> None:
    """The factory's pin is the SHA-256 of the committed bytes, the packet closure's source hash."""
    closure = json.loads((packet("DATA00J2") / "closure.json").read_bytes())
    data = (REPO_ROOT / D203_JOURNEY_PATH).read_bytes()
    assert hashlib.sha256(data).hexdigest() == D203_JOURNEY_SHA256 == closure["source_sha256"]
    assert closure["source"] == D203_JOURNEY_PATH


def test_owned_selectors_are_the_companion_selections_in_order() -> None:
    """The owned selectors are exactly this factory's companion selections, in companion order,
    and each companion body (losslessly decoded) is the factory's member exactly."""
    selections = _companion_selections("DATA00J2")
    assert tuple(s["selector"] for s in selections) == OWNED_SELECTORS
    assert {s["path"] for s in selections} == {D203_JOURNEY_PATH}


def test_each_member_is_the_exact_companion_body(native_state: NativeStartingState) -> None:
    """Every owned member is the decoded companion body exactly: value, JSON type, member and
    array order, null."""
    for selection in _companion_selections("DATA00J2"):
        body = native_state.selection(selection["selector"])
        assert typed_problems(selection["body"], body) == []


def test_each_member_is_the_exact_journey_member(native_state: NativeStartingState) -> None:
    """Every owned member is the journey's member exactly, member order included."""
    journey = _journey()
    for selector in OWNED_SELECTORS:
        assert typed_problems(journey[selector[1:]], native_state.selection(selector)) == []


def test_the_three_producers_assemble_the_complete_journey() -> None:
    """The three producers' selections cover every journey member exactly once in the journey's
    order (the shared evidence class and codec in each, equal), so their assembly is the complete
    original; this factory's declared other-producer members are exactly the others'."""
    journey = _journey()
    selected = {
        name: [s["selector"] for s in _companion_selections(name)] for name in PRODUCER_PACKETS
    }
    union: list[str] = []
    for selectors in selected.values():
        assert tuple(selectors[:2]) == SHARED_SELECTORS
        union += [s for s in selectors if s not in SHARED_SELECTORS]
    assert sorted(union) == sorted(set(union))
    order = [f"/{name}" for name in journey]
    assert list(SHARED_SELECTORS) + sorted(union, key=order.index) == order
    others = [s for name in ("DATA00J1", "DATA00J3") for s in selected[name][2:]]
    assert sorted(others) == sorted(s for group in OTHER_PRODUCER_SELECTORS.values() for s in group)
    bodies: dict[str, Any] = {}
    for name in PRODUCER_PACKETS:
        for selection in _companion_selections(name):
            selector = selection["selector"]
            if selector in bodies:  # a shared member: every producer's body is the same exactly
                assert selector in SHARED_SELECTORS
                assert typed_problems(bodies[selector], selection["body"]) == []
            bodies[selector] = selection["body"]
    assembled = {selector[1:]: bodies[selector] for selector in order}
    assert typed_problems(journey, assembled) == []


def test_other_producers_members_are_never_selected(native_state: NativeStartingState) -> None:
    """No member of another producer is reachable from the state."""
    for group in OTHER_PRODUCER_SELECTORS.values():
        for selector in group:
            with pytest.raises(LookupError):
                native_state.selection(selector)


def test_every_owned_member_is_assigned_or_says_why() -> None:
    """Each owned member has a registered schema assignment or a stated reason, never both."""
    assigned = {a.selector for a in SCHEMA_ASSIGNMENTS}
    assert assigned.isdisjoint(UNASSIGNED)
    assert assigned | set(UNASSIGNED) == set(OWNED_SELECTORS)


def test_every_assigned_body_was_validated(native_state: NativeStartingState) -> None:
    """Every assigned body (each item of an array member) has a valid outcome under the exact
    registered definition of the one validator."""
    expected = []
    for assignment in SCHEMA_ASSIGNMENTS:
        body = native_state.selection(assignment.selector)
        uri = f"{assignment.document.uri}#{assignment.fragment}"
        if assignment.each:
            expected += [(f"{assignment.selector}/{i}", uri) for i in range(len(body))]
        else:
            expected.append((assignment.selector, uri))
        schema_validator().registry.require(
            assignment.document.uri,
            assignment.fragment,
            version=assignment.document.version,
            digest=assignment.document.sha256,
        )
    assert [(o.pointer, o.schema_uri) for o in native_state.schema_outcomes] == expected
    assert all(o.valid for o in native_state.schema_outcomes)
