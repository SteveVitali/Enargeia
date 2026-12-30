"""A malformed, deep, large or hostile selection is reported, never raised; the workload files are
read only as the schema allows; the oracle is exact about number types (ADR-210 §§6-7)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from engine.codec import JsonNumber, parse
from engine.synthetic.execution_journey import workload_files
from engine.synthetic.native_starting_state import (
    NativeStartingState,
    selection_problems,
)
from tests.engine.synthetic.mutations import put
from tests.engine.synthetic.native_starting_state.support import resealed
from tests.support.deadlines import time_limit
from tests.support.paths import REPO_ROOT


def _deep_object(levels: int) -> dict[str, Any]:
    root: dict[str, Any] = {}
    node = root
    for _ in range(levels):
        node["n"] = {}
        node = node["n"]
    return root


def _deep_array(levels: int) -> list[Any]:
    root: list[Any] = []
    node = root
    for _ in range(levels):
        node.append([])
        node = node[0]
    return root


def _wide(count: int) -> list[int]:
    return list(range(count))


@pytest.mark.parametrize(
    ("pointer", "value", "selector", "detail"),
    [
        pytest.param(
            "/source_registry/deep",
            _deep_object(2000),
            "/source_registry",
            "nesting deeper than 127 containers",
            id="2000-deep-registry-body",
        ),
        pytest.param(
            "/source_registry/deep",
            _deep_object(127),
            "/source_registry",
            "nesting deeper than 127 containers",
            id="one-past-the-member-bound",
        ),
        pytest.param(
            "/native_observations/0/anomaly_refs",
            _deep_array(2000),
            "/native_observations",
            "nesting deeper than 127 containers",
            id="2000-deep-observation",
        ),
        pytest.param(
            "/locators/wide",
            _wide(100_001),
            "/locators",
            "more than 100000 values",
            id="too-many-values",
        ),
    ],
)
def test_an_unbounded_member_is_a_problem_not_an_exception(
    owned_selection: dict[str, Any], pointer: str, value: Any, selector: str, detail: str
) -> None:
    put(pointer, value)(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert ("bound", selector, detail) in {(p.check, p.pointer, p.detail) for p in found}
    assert ("bound", "", "the owner and relation checks are blocked") in {
        (p.check, p.pointer, p.detail) for p in found
    }


def test_a_member_at_the_bound_is_checked(owned_selection: dict[str, Any]) -> None:
    """A registry body exactly at the member bound is not a bound problem (its digest-less body
    is unread by every relation)."""
    put("/source_registry/deep", _deep_object(125))(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert found == []


def test_a_cyclic_member_is_bounded(owned_selection: dict[str, Any]) -> None:
    """A self-containing value (not JSON) stops at the value bound instead of looping."""
    cycle: list[Any] = []
    cycle.append(cycle)
    put("/locators/cycle", cycle)(owned_selection)
    with time_limit(30):
        found, _ = selection_problems(owned_selection)
    assert {p.check for p in found} == {"bound"}


MALFORMED = [
    pytest.param("/native_handles", 5, "owner:native_handles", id="handles-not-iterable"),
    pytest.param("/bindings", 5, "owner:native_handles", id="bindings-not-iterable"),
    pytest.param("/native_observations", 5, "owner:native_handles", id="observations-not-iterable"),
    pytest.param(
        "/native_observations/0/id",
        ["obs-P-1"],
        "owner:native_handles",
        id="unhashable-observation-id",
    ),
    pytest.param(
        "/bindings/0/source_subject/id", ["P-1"], "owner:native_handles", id="unhashable-subject-id"
    ),
    pytest.param(
        "/parent_packet", ["not", "a", "packet"], "owner:semantic_intake", id="packet-an-array"
    ),
    pytest.param(
        "/parent_packet/envelope", None, "owner:semantic_intake", id="packet-envelope-null"
    ),
    pytest.param("/accepted_batch", 5, "owner:semantic_intake", id="batch-not-an-object"),
    pytest.param(
        "/consumer_receipt_boundary", 5, "owner:semantic_intake", id="receipt-not-an-object"
    ),
    pytest.param(
        "/parent_packet/workload_binding", 5, "file:workload_binding", id="binding-not-an-object"
    ),
]


@pytest.mark.parametrize(("pointer", "value", "check"), MALFORMED)
def test_a_malformed_member_is_unevaluable_never_raised(
    owned_selection: dict[str, Any], pointer: str, value: Any, check: str
) -> None:
    """Each owner and relation leg runs inside the same wrapper: a body it cannot read is one
    ``unevaluable`` problem of that leg (MINOR-1), never an exception."""
    put(pointer, value)(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert any(p.check == check and p.detail.startswith("unevaluable") for p in found)


def test_a_selection_that_is_not_an_object_is_a_problem() -> None:
    found, outcomes = selection_problems(5)  # type: ignore[arg-type]
    assert [(p.check, p.detail) for p in found] == [("inventory", "the selection is not an object")]
    assert outcomes == []


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(
            str(REPO_ROOT / "docs/design/engine-phase2/B201-workloads.json"), id="absolute"
        ),
        pytest.param("../outside.json", id="parent-step"),
        pytest.param("docs/./design/engine-phase2/B201-workloads.json", id="dot-step"),
        pytest.param("docs//design/engine-phase2/B201-workloads.json", id="empty-step"),
        pytest.param("docs\\design\\x.json", id="backslash"),
        pytest.param("docs/a\x00b", id="nul"),
        pytest.param("", id="empty"),
        pytest.param(5, id="not-a-string"),
        pytest.param("docs/design", id="directory"),
    ],
)
def test_a_workload_path_the_schema_does_not_allow_is_never_read(path: object) -> None:
    with pytest.raises(OSError):
        workload_files.read_checkout_file(REPO_ROOT, path)


def test_a_backslash_path_is_refused_even_when_such_a_file_exists(tmp_path: Path) -> None:
    """A backslash is a separator elsewhere; a POSIX file whose name holds one is never read."""
    (tmp_path / "a\\b.json").write_bytes(b"{}")
    with pytest.raises(OSError, match="not a checkout-relative file path"):
        workload_files.read_checkout_file(tmp_path, "a\\b.json")


def test_a_fifo_workload_path_is_refused_without_blocking(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / "fifo")
    with time_limit(10), pytest.raises(OSError, match="not a regular file"):
        workload_files.read_checkout_file(tmp_path, "fifo")


def test_a_symlink_out_of_the_checkout_is_refused(tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_bytes(b"{}")
    root = tmp_path / "root"
    root.mkdir()
    (root / "link.json").symlink_to(outside)
    with pytest.raises(OSError, match="leaves the checkout"):
        workload_files.read_checkout_file(root, "link.json")


def test_a_workload_file_above_the_size_bound_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "big.json").write_bytes(b"x" * 33)
    monkeypatch.setattr(workload_files, "MAX_WORKLOAD_BYTES", 32)
    with pytest.raises(OSError, match="larger than 32 bytes"):
        workload_files.read_checkout_file(tmp_path, "big.json")
    (tmp_path / "fits.json").write_bytes(b"x" * 32)
    assert workload_files.read_checkout_file(tmp_path, "fits.json") == b"x" * 32


def test_a_committed_workload_file_is_read() -> None:
    data = workload_files.read_checkout_file(
        REPO_ROOT, "docs/design/engine-phase2/B201-workloads.json"
    )
    assert data == (REPO_ROOT / "docs/design/engine-phase2/B201-workloads.json").read_bytes()


def test_a_fifo_named_by_the_packet_is_a_file_problem(
    owned_selection: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The default reader (the checkout) refuses a FIFO the packet names: a problem, quickly."""
    os.mkfifo(tmp_path / "fifo")
    monkeypatch.setattr(workload_files, "repository_root", lambda: tmp_path)
    resealed(put("/parent_packet/workload_binding/charter_path", "fifo"))(owned_selection)
    with time_limit(10):
        found, _ = selection_problems(owned_selection)
    assert any(
        p.check == "file:workload_binding"
        and p.pointer == "/parent_packet/workload_binding/charter_path"
        and "not a regular file" in p.detail
        for p in found
    )


@pytest.mark.parametrize("text", [b"3.0", b"30e-1", b"3"])
def test_the_oracle_refuses_an_exact_number_for_the_original_int(
    native_state: NativeStartingState, text: bytes
) -> None:
    """``typed_problems`` takes a ``JsonNumber`` of equal value; the oracle does not: the
    original ``policy_epoch`` is the exact int 3."""
    batch = native_state.selection("/accepted_batch")
    batch["policy_epoch"] = parse(text)
    assert type(batch["policy_epoch"]) is JsonNumber
    assert native_state.oracle_problems("/accepted_batch", batch) == [
        "/policy_epoch: an exact JsonNumber is not the original int 3"
    ]
