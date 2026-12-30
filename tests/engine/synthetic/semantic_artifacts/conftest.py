"""Fixtures of the semantic-artifact tests: the one sealed build and fresh selection copies."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import (
    OWNED_SELECTORS,
    SemanticArtifacts,
    build_semantic_artifacts,
)
from tests.engine.synthetic.semantic_artifacts.support import Judge, judge_with


@pytest.fixture(scope="session")
def semantic_artifacts() -> SemanticArtifacts:
    return build_semantic_artifacts()


@pytest.fixture
def semantic_selection(semantic_artifacts: SemanticArtifacts) -> dict[str, Any]:
    """A fresh deep copy of every owned member (selector -> body), safe to mutate."""
    return {s: semantic_artifacts.selection(s) for s in OWNED_SELECTORS}


@pytest.fixture
def judge(semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture) -> Judge:
    """Applies a mutation to a fresh selection and returns every problem it then has."""
    return judge_with(semantic_selection, journey_fixture)
