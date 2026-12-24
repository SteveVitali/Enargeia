"""Fixtures of the source profile and knowledge package library tests."""

from __future__ import annotations

import pytest

from tests.support.semantic_knowledge import KnowledgeWorld, knowledge_world


@pytest.fixture
def knowledge() -> KnowledgeWorld:
    """A fresh world: fixture evidence views and artifacts, one active ontology module, the one
    review-decision book with the profile target, and both registries."""
    return knowledge_world()
