"""Only the sealed build of the pinned bytes with the one validator passes; reads are copies."""

from __future__ import annotations

import copy
import dataclasses
from types import MappingProxyType
from typing import Any

import pytest

from engine.codec import JsonNumber, parse
from engine.schemas import SchemaValidator, schema_registry
from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.native_starting_state import (
    D203_JOURNEY_PATH,
    OWNED_SELECTORS,
    SOURCE_CONFLICTS,
    NativeStartingState,
    StartingStateSourceError,
    build_native_starting_state,
    factory,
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
    from engine.synthetic import execution_journey

    views = execution_journey.load_journey_views(_bytes())
    plain = copy.deepcopy(views.plain)
    plain = change(plain) or plain
    return execution_journey.JourneyViews(views.exact, plain)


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


# --- the seal binds every field ``passed`` reads and the bodies exactly (ADR-210 §2) -------------


def _rewritten(change: Any) -> NativeStartingState:
    state = build_native_starting_state()
    assert state.passed is True
    change(state)
    return state


def _reorder_batch_members(state: NativeStartingState) -> None:
    batch: Any = state._bodies["/accepted_batch"]
    items = list(batch.items())[::-1]
    batch.clear()
    batch.update(items)


def _tuple_for_list(state: NativeStartingState) -> None:
    batch: Any = state._bodies["/accepted_batch"]
    batch["observation_refs"] = tuple(batch["observation_refs"])


def _json_number_for_int(state: NativeStartingState) -> None:
    batch: Any = state._bodies["/accepted_batch"]
    exact = parse(str(batch["policy_epoch"]).encode())  # the same value, the codec's exact type
    assert type(batch["policy_epoch"]) is int and type(exact) is JsonNumber
    batch["policy_epoch"] = exact


def _reorder_owned_members(state: NativeStartingState) -> None:
    reordered = dict(reversed(list(state._bodies.items())))
    object.__setattr__(state, "_bodies", MappingProxyType(reordered))


def _plain_dict_bodies(state: NativeStartingState) -> None:
    object.__setattr__(state, "_bodies", dict(state._bodies))


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(_reorder_batch_members, id="member-order-inside-a-body"),
        pytest.param(_tuple_for_list, id="tuple-for-list"),
        pytest.param(_json_number_for_int, id="json-number-for-int"),
        pytest.param(_reorder_owned_members, id="owned-member-order"),
        pytest.param(_plain_dict_bodies, id="mutable-mapping"),
        pytest.param(
            lambda s: object.__setattr__(s, "schema_outcomes", ()), id="schema-outcomes-dropped"
        ),
        pytest.param(
            lambda s: object.__setattr__(s, "schema_outcomes", s.schema_outcomes[::-1]),
            id="schema-outcomes-reordered",
        ),
        pytest.param(
            lambda s: object.__setattr__(s, "source_conflicts", s.source_conflicts[:1]),
            id="source-conflicts-dropped",
        ),
        pytest.param(
            lambda s: object.__setattr__(s, "qualification", "runtime acceptance"),
            id="qualification",
        ),
        pytest.param(
            lambda s: object.__setattr__(s, "selectors", list(s.selectors)), id="selectors-list"
        ),
    ],
)
def test_a_rewritten_sealed_state_never_passes(change: Any) -> None:
    """Every field ``passed`` reads, and the bodies in member order and exact JSON types, are
    bound by the seal: a rewrite through the private mapping or the frozen fields fails it."""
    assert _rewritten(change).passed is False


def test_a_reordered_body_is_not_the_oracle_original() -> None:
    """A rewrite of the bodies stops the state from passing. The oracle reads the current
    (rewritten) bodies, not the seal's copy, so the build's original now differs from them: only a
    passing state's oracle is the original."""
    state = build_native_starting_state()
    original = state.selection("/accepted_batch")
    _reorder_batch_members(state)
    assert state.passed is False
    assert state.oracle_problems("/accepted_batch", original) != []


def test_a_validator_flag_set_after_the_build_never_passes() -> None:
    """A caller-validator build (sealed with ``schema_validated`` false) stays failed when the
    flag is set afterwards."""
    state = build_native_starting_state(validator=SchemaValidator(schema_registry()))
    object.__setattr__(state, "schema_validated", True)
    assert state.passed is False


def _checkout_copy(tmp_path: Any, charter: bytes | None = None) -> Any:
    """A checkout root holding the committed journey and workload files (``charter`` replaces
    the charter's bytes)."""
    packet = build_native_starting_state().selection("/parent_packet")["workload_binding"]
    for name in (D203_JOURNEY_PATH, packet["charter_path"], packet["manifest_path"]):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPO_ROOT / name).read_bytes())
    if charter is not None:
        (tmp_path / packet["charter_path"]).write_bytes(charter)
    return tmp_path


def test_a_build_reads_the_workload_files_of_its_own_root(tmp_path: Any) -> None:
    """``root=`` is the checkout the workload files are read from, never the process checkout:
    a changed charter there is a problem; the unchanged copy passes."""
    assert build_native_starting_state(root=_checkout_copy(tmp_path / "same")).passed is True
    state = build_native_starting_state(root=_checkout_copy(tmp_path / "changed", b"changed"))
    assert [(p.check, p.pointer) for p in state.problems] == [
        ("file:workload_binding", "/parent_packet/workload_binding/charter_sha256")
    ]
    assert state.passed is False


def test_problems_cleared_after_the_build_never_pass(tmp_path: Any) -> None:
    """A sealed state with a problem stays failed when its problems are cleared afterwards."""
    state = build_native_starting_state(root=_checkout_copy(tmp_path, b"changed"))
    assert state.problems
    object.__setattr__(state, "problems", ())
    assert state.passed is False


def test_a_sealed_state_of_other_selectors_never_passes(native_state: NativeStartingState) -> None:
    """Even a state sealed by the factory's own seal passes only with exactly the owned
    selectors (here one member short and nothing else wrong)."""
    short = NativeStartingState(
        OWNED_SELECTORS[:-1],
        (),
        native_state.schema_outcomes,
        MappingProxyType({s: native_state.selection(s) for s in OWNED_SELECTORS[:-1]}),
        source_conflicts=native_state.source_conflicts,
    )
    short._seal_build()
    assert short.passed is False


def test_the_bodies_are_read_only(native_state: NativeStartingState) -> None:
    """The sealed mapping refuses assignment (a ``MappingProxyType``)."""
    bodies: Any = native_state._bodies
    with pytest.raises(TypeError):
        bodies["/codec"] = "changed"
    assert native_state.passed is True


def test_a_sealed_state_without_the_pinned_conflicts_never_passes(
    native_state: NativeStartingState,
) -> None:
    """Even a state sealed by the factory's own seal passes only while it carries exactly the
    pinned source conflicts (here none, and nothing else wrong): a conflict is never dropped."""
    cleared = NativeStartingState(
        native_state.selectors,
        (),
        native_state.schema_outcomes,
        MappingProxyType({s: native_state.selection(s) for s in OWNED_SELECTORS}),
        source_conflicts=(),
    )
    cleared._seal_build()
    assert cleared.passed is False
    object.__setattr__(cleared, "source_conflicts", native_state.source_conflicts)
    assert cleared.passed is False  # the seal binds the conflicts it was built with


@pytest.mark.parametrize(
    "reported",
    [
        pytest.param((*SOURCE_CONFLICTS, SOURCE_CONFLICTS[0]), id="twice"),
        pytest.param(SOURCE_CONFLICTS[::-1], id="reordered"),
    ],
)
def test_a_refusal_reported_twice_or_out_of_order_never_passes(
    monkeypatch: pytest.MonkeyPatch, reported: tuple[JourneyProblem, ...]
) -> None:
    """The state carries what the owner refused as it was refused, so the pinned list is exact."""
    assert len(SOURCE_CONFLICTS) > 1
    monkeypatch.setattr(factory, "intake_problems", lambda *members: list(reported))
    state = build_native_starting_state()
    assert state.problems == ()
    assert state.source_conflicts == reported
    assert state.passed is False
