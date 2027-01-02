"""Fixtures of the task configuration library tests."""

from __future__ import annotations

import pytest

from tests.support.task_configuration import TaskWorld, task_world


@pytest.fixture
def tasks() -> TaskWorld:
    """A fresh world: fixture budgets, references and processor permission, the real knowledge
    package registry and one task configuration registry."""
    return task_world()
