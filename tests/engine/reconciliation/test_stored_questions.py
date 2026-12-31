"""What the store makes of two landed readers' answers. That they answer so over real rows is shown
by ``test_questions_pg.py`` alone. Synthetic only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.reconciliation import StoredQuestions, stored_questions

CONN: Any = object()


def test_the_corrected_observation_is_named_and_not_its_correction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pairs = (("later", "first"), ("latest", "later"))  # (the correction, what it corrects)
    monkeypatch.setattr(stored_questions, "read_corrections", lambda conn, tenant, names: pairs)
    store = StoredQuestions()
    assert store.corrected(CONN, "t", ["first"]) == {"first"}
    assert store.corrected(CONN, "t", ["first", "later", "latest"]) == {"first", "later"}
    assert store.corrected(CONN, "t", ["latest"]) == set()
    assert store.corrected(CONN, "t", []) == set()


@pytest.mark.parametrize(
    ("result", "said"), [("coherent", True), ("inconsistent", False), ("unavailable", None)]
)
def test_a_vector_nobody_can_judge_is_neither_coherent_nor_torn(
    monkeypatch: pytest.MonkeyPatch, result: str, said: bool | None
) -> None:
    asked = []

    def validate(conn: Any, vector: Any) -> Any:
        asked.append(vector)
        return SimpleNamespace(result=result, coherent=result == "coherent")

    monkeypatch.setattr(stored_questions, "validate_vector", validate)
    assert StoredQuestions().coherent(CONN, {"B": 2, "A": 1}) is said
    assert asked == [[("A", 1), ("B", 2)]]
