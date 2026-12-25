"""Fixtures of the compiler and IR registry tests. Fixtures only; builders are
``tests.support.semantic_programs``."""

from __future__ import annotations

import pytest

from tests.support.network_guard import forbid_network
from tests.support.semantic_programs import ProgramsWorld, programs_world


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every compiler test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def programs() -> ProgramsWorld:
    """A fresh world: the landed semantic owners, emission rules, manifests and the compiler."""
    return programs_world()


@pytest.fixture
def full_programs() -> ProgramsWorld:
    """The same world over the interpreter tests' full operator registry."""
    return programs_world(full_registry=True)
