"""One store has the accepted bodies of a generation, and it is never both (ADR-338)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections.generations import STORAGE
from engine.canonical_segments import ROWS, SegmentAssertion, body_authority
from engine.semantic_acceptance import AcceptedAssertion


def generation(**body: Any) -> Any:
    return SimpleNamespace(body=lambda: body)


def test_the_rows_count_for_every_generation_that_is_built() -> None:
    assert STORAGE == ROWS == body_authority(generation(storage_mode=STORAGE))


@pytest.mark.parametrize(
    ("body", "code"),
    [({"storage_mode": "canonical_segments"}, "storage_mode_unsupported"),
     ({"storage_mode": "both"}, "storage_mode_unknown"), ({}, "storage_mode_unknown"),
     ({"storage_mode": ["relational_rows"]}, "storage_mode_unknown")],
)  # fmt: skip
def test_any_other_mode_is_refused_and_falls_back_to_nothing(body: Any, code: str) -> None:
    with pytest.raises(CommitRefusal) as caught:
        body_authority(generation(**body))
    assert (caught.value.code, caught.value.disposition) == (code, "unavailable")


def test_a_copy_is_no_accepted_row() -> None:
    assert not issubclass(SegmentAssertion, AcceptedAssertion)
    assert not issubclass(AcceptedAssertion, SegmentAssertion)
