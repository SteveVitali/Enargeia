"""Only the sealed build of the pinned bytes with the one validator passes; reads are copies."""

from __future__ import annotations

import copy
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


def _views_with(change: Any) -> Any:
    """The pinned journey's two views with ``change`` applied to a copy of the stdlib view (the
    build's private selection seam ``factory._select`` is called on them directly)."""
    from engine.synthetic.native_starting_state import source

    views = source.load_journey_views(_bytes())
    plain = copy.deepcopy(views.plain)
    plain = change(plain) or plain
    return source.JourneyViews(views.exact, plain)


def test_views_that_disagree_are_an_inventory_problem() -> None:
    """A member whose stdlib view differs from its exact view (a float) is reported."""
    from engine.synthetic.native_starting_state import factory

    def floated(plain: Any) -> None:
        plain["accepted_batch"]["policy_epoch"] = 3.0

    _, problems = factory._select(_views_with(floated))
    assert {(p.check, p.pointer) for p in problems} == {("inventory", "/accepted_batch")}


def test_owned_members_out_of_journey_order_are_an_inventory_problem() -> None:
    """Owned members in another order than the journey's are reported."""
    from engine.synthetic.native_starting_state import factory

    def reordered(plain: Any) -> Any:
        return {"codec": plain["codec"], **{k: v for k, v in plain.items() if k != "codec"}}

    _, problems = factory._select(_views_with(reordered))
    assert [(p.check, p.detail) for p in problems] == [("inventory", "owned members out of order")]
