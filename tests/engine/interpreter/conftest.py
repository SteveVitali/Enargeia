"""Fixtures of the interpreter tests (builders in ``tests.support.interpreter``)."""

from __future__ import annotations

import pytest

from tests.support.interpreter import InterpreterWorld
from tests.support.interpreter import interpreter_world as build_world


@pytest.fixture
def interpreter_world() -> InterpreterWorld:
    """A fresh rule world whose registry version binds every operator the tests run."""
    return build_world()
