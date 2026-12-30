"""Every member of every semantic body is held by a named check or said to be held by the exact
oracle alone. The list is complete against the committed bodies and each line of it is executed on
the last body, and the last item, that has the member."""

from __future__ import annotations

import copy
from collections.abc import Iterator
from typing import Any

import pytest

from engine.synthetic.execution_journey import split_conflicts
from engine.synthetic.semantic_artifacts import ORACLE_ONLY, SemanticArtifacts
from engine.synthetic.semantic_artifacts.findings import PINNED_FINDINGS
from tests.engine.synthetic.mutations import Mutation, Selection, checks_of
from tests.engine.synthetic.semantic_artifacts.member_coverage import HELD_BY, WHOLE
from tests.engine.synthetic.semantic_artifacts.support import Judge, ref_of, resealed

Path = tuple[str | int, ...]
HELD = [
    pytest.param(kind, path, check, id=f"{kind}/{path}")
    for kind, checks in HELD_BY.items()
    for check, paths in checks.items()
    for path in paths
]


def _is_ref(value: Any) -> bool:
    return isinstance(value, dict) and {"kind", "digest"} <= value.keys()


def _members(value: Any, path: Path = ()) -> Iterator[Path]:
    """Every member of a body: into objects and lists of objects, to a reference or a whole."""
    whole = bool(path) and path[-1] in WHOLE
    if isinstance(value, dict) and not _is_ref(value) and not whole:
        for name, member in value.items():
            yield from _members(member, (*path, name))
    elif (isinstance(value, list) and value and isinstance(value[0], dict)
          and not _is_ref(value[0]) and not whole):  # fmt: skip
        for index, item in enumerate(value):
            yield from _members(item, (*path, index))
    else:
        yield path


def _name(path: Path) -> str:
    return "/".join(step for step in path if isinstance(step, str))


def _places(rows: list[Any], *, last: bool = True) -> dict[tuple[str, str], tuple[int, Path]]:
    """``(kind, member) -> (row, path)`` of the last (or first) body and item with the member."""
    found: dict[tuple[str, str], tuple[int, Path]] = {}
    for index, row in enumerate(rows):
        body = row["instance"]
        kind = body["artifact"]["kind"]
        if kind == "SemanticRule":
            kind = f"{kind}:{body['body']['kind']}"
        for path in _members({k: v for k, v in body.items() if k != "artifact"}):
            if last or (kind, _name(path)) not in found:
                found[kind, _name(path)] = (index, path)
    return found


def _changed(value: Any, other: Any) -> Any:
    """Another value of the same shape: ``other`` for a reference, a later instant, one item
    less, an item where there was none."""
    if _is_ref(value):
        return other
    if isinstance(value, bool):
        return not value
    if value is None:
        return "changed"
    if isinstance(value, int):
        return value + 1
    if isinstance(value, str):
        return "2026-11-14T00:00:00Z" if value.startswith("2026-11-1") else f"{value}x"
    if isinstance(value, list):
        return value[:-1] if value else ["x"]
    first = next(iter(value))
    return {**value, first: _changed(value[first], other)}


def _change(kind: str, member: str, *, last: bool = True) -> Mutation:
    def mutate(selection: Selection) -> None:
        index, path = _places(selection["/artifacts"], last=last)[kind, member]
        node = selection["/artifacts"][index]["instance"]
        for step in path[:-1]:
            node = node[step]
        value = copy.deepcopy(node[path[-1]])
        other = "nyc-charter" if _is_ref(value) and value["id"] == "nyc-frame" else "nyc-frame"
        node[path[-1]] = _changed(value, ref_of(selection, other))
        assert node[path[-1]] != value

    return resealed(mutate)


def _oracle_only() -> set[tuple[str, str]]:
    """``ORACLE_ONLY`` by the kinds of this table (a semantic rule by its body's kind)."""
    rules = {"body/source_time_role": "valid_extent", "body/output_grain": "multiplicity_policy",
             "body/deduplicate_witnesses_by": "multiplicity_policy"}  # fmt: skip
    return {
        (f"{kind}:{rules[member]}" if kind == "SemanticRule" else kind, member)
        for kind, member in ORACLE_ONLY
    }


def test_the_list_names_every_member_exactly_once(semantic_artifacts: SemanticArtifacts) -> None:
    held = [(kind, path) for kind, checks in HELD_BY.items() for p in checks.values() for path in p]
    assert len(held) == len(set(held))
    assert set(held).isdisjoint(_oracle_only())
    assert set(held) | _oracle_only() == set(_places(semantic_artifacts.selection("/artifacts")))


@pytest.mark.parametrize(("kind", "member", "check"), HELD)
def test_a_changed_member_is_reported_by_its_check(
    judge: Judge, judge_relations: Judge, judge_owners: Judge, kind: str, member: str, check: str
) -> None:
    if check.startswith("schema:"):
        found = judge(_change(kind, member))
    else:
        owners = check.startswith("owner:")
        pinned = [p for p in PINNED_FINDINGS if p.check.startswith("owner:") is owners]
        raw = (judge_owners if owners else judge_relations)(_change(kind, member))
        _, found = split_conflicts(raw, pinned)
    assert check in checks_of(found)


@pytest.mark.parametrize("owners", [True, False], ids=["owners", "relations"])
def test_unchanged_bodies_report_only_the_pinned_findings(
    judge_relations: Judge, judge_owners: Judge, owners: bool
) -> None:
    """The control of the list above: without a change nothing is left to report."""
    pinned = [p for p in PINNED_FINDINGS if p.check.startswith("owner:") is owners]
    raw = (judge_owners if owners else judge_relations)(lambda selection: None)
    assert split_conflicts(raw, pinned) == (pinned, [])


@pytest.mark.parametrize(("kind", "member"), sorted(_oracle_only()), ids=str)
def test_a_member_only_the_oracle_holds_is_said_to_be(
    semantic_selection: dict[str, Any], judge: Judge, semantic_artifacts: SemanticArtifacts,
    kind: str, member: str,
) -> None:  # fmt: skip
    """No check reports the change (else it belongs in the list above); the oracle does."""
    assert judge(_change(kind, member, last=False)) == []
    changed = semantic_selection["/artifacts"]
    assert semantic_artifacts.oracle_problems("/artifacts", changed) != []
