"""Fixtures of the typed rule, transform and operator-registry library tests."""

from __future__ import annotations

import pytest

from tests.support.semantic_rules import RulesWorld, rules_world


@pytest.fixture
def rules() -> RulesWorld:
    """A fresh registry over fixture artifacts pinned as reviewed for two tenants."""
    return rules_world()
