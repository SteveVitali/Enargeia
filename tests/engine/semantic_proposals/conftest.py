"""Fixtures of the mapping, joinability and ontology-extension proposal tests."""

from __future__ import annotations

import pytest

from tests.support.semantic_proposals import ProposalsWorld, proposals_world


@pytest.fixture
def proposals() -> ProposalsWorld:
    """A fresh world: the journey's rules, two reviewed profiles, views and fixture seams."""
    return proposals_world()
