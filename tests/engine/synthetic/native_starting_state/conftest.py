"""Fixtures of the native starting-state tests: the one sealed build and fresh selection copies."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.native_starting_state import (
    OWNED_SELECTORS,
    NativeStartingState,
    build_native_starting_state,
)


@pytest.fixture(scope="session")
def native_state() -> NativeStartingState:
    return build_native_starting_state()


@pytest.fixture
def owned_selection(native_state: NativeStartingState) -> dict[str, Any]:
    """A fresh deep copy of every owned member (selector -> body), safe to mutate."""
    return {s: native_state.selection(s) for s in OWNED_SELECTORS}
