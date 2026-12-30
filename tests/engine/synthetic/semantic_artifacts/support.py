"""Places, references and resealing of the semantic bodies used by their adverse tests."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from engine.codec import C202ArtifactRef, fixture_python_json_ascii_sha256
from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import ARTIFACT_ROWS, selection_problems
from engine.synthetic.semantic_artifacts.bodies import HeldBody, JourneyBodies, held_rows
from tests.engine.synthetic.mutations import Mutation, Selection, at, put

Judge = Callable[[Mutation], list[JourneyProblem]]
_PLACE = {name: index for index, (name, _) in enumerate(ARTIFACT_ROWS)}


def place(name: str, rest: str = "") -> str:
    """The journey pointer of ``rest`` in the body ``name``."""
    return f"/artifacts/{_PLACE[name]}/instance{rest}"


def ref_of(selection: Selection, name: str) -> Any:
    """A copy of the reference the body (or import) ``name`` is cited by."""
    if name in _PLACE:
        return copy.deepcopy(at(selection, place(name, "/artifact")))
    (row,) = [r for r in selection["/imports"] if r["ref"]["id"] == name]
    return copy.deepcopy(row["ref"])


def cite(name: str, rest: str, *cited: str, many: bool = False) -> Mutation:
    """Make the member ``rest`` of ``name`` cite the bodies ``cited`` (a list with ``many``)."""

    def mutate(selection: Selection) -> None:
        refs = [ref_of(selection, c) for c in cited]
        put(place(name, rest), refs if many else refs[0])(selection)

    return mutate


def _rewritten(value: Any, moved: dict[tuple[str, str, str], str]) -> Any:
    if isinstance(value, list):
        return [_rewritten(v, moved) for v in value]
    if not isinstance(value, dict):
        return value
    out = {k: _rewritten(v, moved) for k, v in value.items()}
    key = (str(value.get("kind")), str(value.get("id")), str(value.get("digest")))
    return out | {"digest": moved[key]} if key in moved else out


def reseal(selection: Selection) -> None:
    """Give every changed body its new identity and every citation of it the same one, until
    nothing moves: a selection consistent with itself, which only a semantic check refuses."""
    for _ in range(len(ARTIFACT_ROWS)):
        moved = {}
        for row in selection["/artifacts"]:
            body, ref = row["instance"], row["instance"]["artifact"]
            subject = body | {"artifact": {k: v for k, v in ref.items() if k != "digest"}}
            digest = fixture_python_json_ascii_sha256(subject)
            if digest != ref["digest"]:
                moved[(ref["kind"], ref["id"], ref["digest"])] = digest
        if not moved:
            return
        selection["/artifacts"] = _rewritten(selection["/artifacts"], moved)
    raise AssertionError("the bodies cite each other in a cycle")


def resealed(mutate: Mutation) -> Mutation:
    """``mutate``, then ``reseal``."""

    def apply(selection: Selection) -> None:
        mutate(selection)
        reseal(selection)

    return apply


def judge_with(selection: Selection, contracts: PopulatedFixture) -> Judge:
    def judge(mutate: Mutation) -> list[JourneyProblem]:
        mutate(selection)
        found, _ = selection_problems(selection, contracts=contracts)
        return found

    return judge


def bodies_of(selection: Selection, contracts: PopulatedFixture) -> JourneyBodies:
    """The bodies of a selection as the checks and the owners' legs take them."""
    imported = [
        HeldBody(
            f"/imports/{i}/body",
            row["ref"],
            contracts.registry.resolve(C202ArtifactRef(**row["ref"])).body(),
        )
        for i, row in enumerate(selection["/imports"])
    ]
    others = [r.body() for r in contracts.registry if r.identity.kind == "ActivationBinding"]
    return JourneyBodies.of(held_rows(selection["/artifacts"], "/artifacts", "instance"),
                            imported, others)  # fmt: skip
