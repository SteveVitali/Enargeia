"""Fixtures of the semantic-artifact tests: the one sealed build and fresh selection copies."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import (
    OWNED_SELECTORS,
    SemanticArtifacts,
    build_semantic_artifacts,
)
from engine.synthetic.semantic_artifacts.checks import relation_problems, unresolved_problems
from engine.synthetic.semantic_artifacts.owners import owner_problems
from tests.engine.synthetic.mutations import Mutation
from tests.engine.synthetic.semantic_artifacts.support import Judge, bodies_of, judge_with, resealed


@pytest.fixture(scope="session")
def semantic_artifacts(journey_fixture: PopulatedFixture) -> SemanticArtifacts:
    return build_semantic_artifacts(journey_fixture)


@pytest.fixture
def semantic_selection(semantic_artifacts: SemanticArtifacts) -> dict[str, Any]:
    """A fresh deep copy of every owned member (selector -> body), safe to mutate."""
    return {s: semantic_artifacts.selection(s) for s in OWNED_SELECTORS}


@pytest.fixture
def judge(semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture) -> Judge:
    """Applies a mutation to a fresh selection and returns every problem it then has."""
    return judge_with(semantic_selection, journey_fixture)


@pytest.fixture
def judge_relations(semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture) -> Judge:
    """Applies and reseals a mutation; what the relation checks alone then report."""

    def judge(mutate: Mutation) -> list[JourneyProblem]:
        resealed(mutate)(semantic_selection)
        bodies = bodies_of(semantic_selection, journey_fixture)
        return relation_problems(bodies) + unresolved_problems(bodies)

    return judge


@pytest.fixture
def judge_owners(semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture) -> Judge:
    """Applies and reseals a mutation; what the existing owners alone then refuse."""

    def judge(mutate: Mutation) -> list[JourneyProblem]:
        resealed(mutate)(semantic_selection)
        return owner_problems(bodies_of(semantic_selection, journey_fixture))

    return judge
