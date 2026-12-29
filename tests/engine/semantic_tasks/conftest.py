"""Fixtures of the bounded semantic task execution tests."""

from __future__ import annotations

import pytest

from tests.support.semantic_tasks import SemanticTaskWorld, semantic_task_world


@pytest.fixture
def world() -> SemanticTaskWorld:
    """A fresh world: the real task configuration registry, the real semantic intake with one
    accepted packet, a deterministic procedure, a scripted model gateway, fixture tools and a
    kernel-bridge stand-in."""
    return semantic_task_world()
