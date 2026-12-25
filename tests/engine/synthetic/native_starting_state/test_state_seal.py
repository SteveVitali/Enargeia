"""Only the sealed build of the pinned bytes with the one validator passes; reads are copies."""

from __future__ import annotations

import dataclasses
from types import MappingProxyType
from typing import Any

import pytest

from engine.schemas import SchemaValidator, schema_registry
from engine.synthetic.native_starting_state import (
    D203_JOURNEY_PATH,
    OWNED_SELECTORS,
    NativeStartingState,
    StartingStateSourceError,
    build_native_starting_state,
)
from tests.support.paths import REPO_ROOT


def _bytes() -> bytes:
    return (REPO_ROOT / D203_JOURNEY_PATH).read_bytes()


def test_selection_returns_a_fresh_copy(native_state: NativeStartingState) -> None:
    """Changing a read body changes neither the state nor its passing."""
    body = native_state.selection("/native_handles")
    body[0]["id"] = "changed"
    assert native_state.selection("/native_handles")[0]["id"] == "P-1"
    assert native_state.passed is True


def test_a_constructed_state_never_passes(native_state: NativeStartingState) -> None:
    """A state not built (sealed) by the factory does not pass, even with identical fields."""
    copy = NativeStartingState(
        native_state.selectors,
        native_state.problems,
        native_state.schema_outcomes,
        MappingProxyType({s: native_state.selection(s) for s in OWNED_SELECTORS}),
    )
    assert copy.passed is False
    assert dataclasses.replace(native_state).passed is False


def test_a_body_changed_after_the_build_stops_passing() -> None:
    """Changing a sealed body through its private mapping fails the seal."""
    state = build_native_starting_state()
    inner: Any = state._bodies["/accepted_batch"]
    inner["run_id"] = "other-run"
    assert state.passed is False


def test_a_caller_validator_is_recorded_and_never_passes() -> None:
    """A validator other than the one ``schema_validator()`` is used, recorded and never passes."""
    state = build_native_starting_state(validator=SchemaValidator(schema_registry()))
    assert state.problems == ()
    assert state.schema_validated is False
    assert state.passed is False


@pytest.mark.parametrize(
    ("data", "code"),
    [
        pytest.param(_bytes() + b" ", "source-hash", id="changed-bytes"),
        pytest.param(bytearray(_bytes()), "source-type", id="bytearray"),
        pytest.param(type("B", (bytes,), {})(_bytes()), "source-type", id="bytes-subclass"),
    ],
)
def test_bytes_other_than_the_pinned_original_are_refused(data: Any, code: str) -> None:
    """Only exactly the pinned bytes are parsed."""
    with pytest.raises(StartingStateSourceError) as refused:
        build_native_starting_state(data=data)
    assert refused.value.code == code


def test_a_missing_checkout_file_is_refused(tmp_path: Any) -> None:
    """A checkout without the journey is a source-path refusal, never an empty state."""
    with pytest.raises(StartingStateSourceError) as refused:
        build_native_starting_state(root=tmp_path)
    assert refused.value.code == "source-path"
