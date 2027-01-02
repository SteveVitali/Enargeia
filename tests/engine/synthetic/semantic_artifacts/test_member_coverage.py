"""What holds every member of every semantic body, executed for each other value it can take.

A change counts only by a finding about that member; that a pinned finding no longer holds never
does. The digests, the citations and the manifest's entry of the changed body follow the change,
so nothing is reported merely because the bodies no longer fit each other's identities."""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

import pytest

from engine.schemas import schema_validator
from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import ARTIFACT_ROWS, ORACLE_ONLY, SemanticArtifacts
from engine.synthetic.semantic_artifacts.bodies import JourneyBodies
from engine.synthetic.semantic_artifacts.checks import relation_problems, unresolved_problems
from engine.synthetic.semantic_artifacts.findings import PINNED_FINDINGS
from engine.synthetic.semantic_artifacts.owners import owner_problems
from tests.engine.synthetic.mutations import Selection
from tests.engine.synthetic.semantic_artifacts.member_changes import (
    Changes,
    Path,
    follow_citations,
    last_places,
    member_pointer,
    replaced,
)
from tests.engine.synthetic.semantic_artifacts.member_coverage import (
    COMPARED_WITH_CODE,
    ELSEWHERE,
    HELD_BY,
    NO_OTHER_VALUE,
    PIN_OF_THE_SAME_TEXT,
)
from tests.engine.synthetic.semantic_artifacts.support import bodies_of, reseal

HELD = {
    (kind, member): check
    for table in (HELD_BY, ELSEWHERE)
    for kind, checks in table.items()
    for check, members in checks.items()
    for member in members
}
_MANIFEST = [kind for _, kind in ARTIFACT_ROWS].index("DependencyManifest")


@pytest.fixture(scope="module")
def member_changes(
    semantic_artifacts: SemanticArtifacts,
) -> Changes:
    selection = {"/imports": semantic_artifacts.selection("/imports"),
                 "/artifacts": semantic_artifacts.selection("/artifacts")}  # fmt: skip
    return Changes(selection, schema_validator())


def _changed(selection: Selection, row: int, path: Path, value: Any) -> Selection:
    """The selection with one member changed and everything that cites its body following."""
    rows = [{**r} for r in selection["/artifacts"]]
    before = rows[row]["instance"]
    rows[_MANIFEST] = copy.deepcopy(rows[_MANIFEST])
    rows[row]["instance"] = replaced(before, path, value)
    changed = {"/imports": selection["/imports"], "/artifacts": rows}
    follow_citations(changed, ARTIFACT_ROWS[row][0], before)
    reseal(changed)
    return changed


def _findings(bodies: JourneyBodies, *, owners: bool) -> list[JourneyProblem]:
    if owners:
        return owner_problems(bodies)
    return relation_problems(bodies) + unresolved_problems(bodies)


def _about(problem: JourneyProblem, row: int, path: Path) -> bool:
    """Whether the finding stands in the changed body, at the member, in it or around it."""
    at, body = f"{problem.pointer}/", member_pointer(row, ()) + "/"
    member = member_pointer(row, path) + "/"
    return at != body and (member.startswith(at) or at.startswith(member)) and at.startswith(body)


class _Outcome:
    """What the checks report of one change beyond the pinned findings: the checks that report it
    at the member, those that report it at another body, and whether only a pin's text changes (it
    no longer holds, or what nothing gives a body to has another name)."""

    def __init__(self, bodies: JourneyBodies, row: int, path: Path, owners_first: bool) -> None:
        self.here: set[str] = set()
        self.elsewhere: set[str] = set()
        self.unpinned = False
        for owners in (owners_first, not owners_first):
            found = _findings(bodies, owners=owners)
            for problem in found:
                if problem in PINNED_FINDINGS or problem.detail.startswith("unevaluable"):
                    continue
                if problem.check.startswith("unresolved:"):
                    self.unpinned = True
                    continue
                (self.here if _about(problem, row, path) else self.elsewhere).add(problem.check)
            mine = [p for p in PINNED_FINDINGS if p.check.startswith("owner:") is owners]
            self.unpinned |= any(p not in found for p in mine)
            if self.here:
                return


def test_the_tables_name_every_member_once(semantic_artifacts: SemanticArtifacts) -> None:
    every = set(last_places(semantic_artifacts.selection("/artifacts")))
    listed = [*HELD, *NO_OTHER_VALUE, *PIN_OF_THE_SAME_TEXT, *(ORACLE_ONLY.keys() - HELD.keys())]
    assert len(listed) == len(set(listed))
    assert set(listed) == every
    assert set(HELD) >= COMPARED_WITH_CODE


def test_unchanged_bodies_report_only_the_pinned_findings(
    semantic_selection: Selection, journey_fixture: PopulatedFixture
) -> None:
    """The control of the test below: without a change nothing is left to report."""
    bodies = bodies_of(semantic_selection, journey_fixture)
    found = _findings(bodies, owners=True) + _findings(bodies, owners=False)
    assert sorted(found, key=repr) == sorted(PINNED_FINDINGS, key=repr)


def _outcomes(
    changes: Changes, member: tuple[str, str], contracts: PopulatedFixture, selection: Selection
) -> list[tuple[Any, _Outcome]]:
    row, _ = changes.places[member]
    owners_first = HELD.get(member, "").startswith("owner:")
    return [
        (value, _Outcome(bodies_of(_changed(selection, row, path, value), contracts),
                         row, path, owners_first))
        for path, value in changes.of(member)
    ]  # fmt: skip


def _silent(outcomes: Sequence[tuple[Any, _Outcome]]) -> list[Any]:
    return [v for v, o in outcomes if not (o.here or o.elsewhere or o.unpinned)]


@pytest.mark.parametrize(
    "member", sorted({*HELD, *ORACLE_ONLY, *PIN_OF_THE_SAME_TEXT}), ids="/".join
)
def test_a_member_is_held_by_what_the_tables_say(
    semantic_selection: Selection, journey_fixture: PopulatedFixture, member_changes: Changes,
    member: tuple[str, str],
) -> None:  # fmt: skip
    """Every other value is reported by a finding about the member (or, where the tables say so,
    at another body), unless ``ORACLE_ONLY`` says that some pass."""
    outcomes = _outcomes(member_changes, member, journey_fixture, semantic_selection)
    assert outcomes
    kind = member[0]
    if member in HELD:
        reported = [o.elsewhere if member[1] in ELSEWHERE.get(kind, {}).get(HELD[member], ())
                    else o.here for _, o in outcomes]  # fmt: skip
        assert any(HELD[member] in checks for checks in reported)
    if member in PIN_OF_THE_SAME_TEXT:
        assert all(o.unpinned and not o.here and not o.elsewhere for _, o in outcomes)
    assert bool(_silent(outcomes)) is (member in ORACLE_ONLY)


@pytest.mark.parametrize("member", sorted(NO_OTHER_VALUE), ids="/".join)
def test_a_member_with_no_other_value_is_held_by_its_schema(
    member_changes: Changes, member: tuple[str, str]
) -> None:
    assert member_changes.of(member) == []


def _everywhere(value: Any, name: str, stated: Any, other: Any) -> Any:
    """``value`` with every member ``name`` (or list item) equal to ``stated`` made ``other``."""
    if isinstance(value, list):
        return [_everywhere(v, name, stated, other) for v in value]
    if not isinstance(value, dict):
        return value
    return {
        k: other if k == name and v == stated else _everywhere(v, name, stated, other)
        for k, v in value.items()
    }


@pytest.mark.parametrize(
    ("name", "other"),
    [("jurisdictions", ["another-jurisdiction"]), ("consequence_class", "another-consequence"),
     ("locator", "/another/place"), ("contract", "another fixture")],
)  # fmt: skip
def test_what_only_agreement_among_the_bodies_holds_passes_when_all_change_together(
    semantic_selection: Selection, journey_fixture: PopulatedFixture, name: str, other: Any
) -> None:
    """The tables' word for these members is agreement, no more: the oracle alone reports it."""
    rows = semantic_selection["/artifacts"]
    (stated,) = {repr(v): v for v in _values(rows, name)}.values()
    semantic_selection["/artifacts"] = _everywhere(rows, name, stated, other)
    reseal(semantic_selection)
    bodies = bodies_of(semantic_selection, journey_fixture)
    found = _findings(bodies, owners=True) + _findings(bodies, owners=False)
    assert sorted(found, key=repr) == sorted(PINNED_FINDINGS, key=repr)


def _values(value: Any, name: str) -> list[Any]:
    if isinstance(value, list):
        return [found for v in value for found in _values(v, name)]
    if not isinstance(value, dict):
        return []
    return [*([value[name]] if name in value else []),
            *(found for v in value.values() for found in _values(v, name))]  # fmt: skip
