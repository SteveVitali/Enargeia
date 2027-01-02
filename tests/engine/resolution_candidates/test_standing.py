"""What a task has to fit, and when the generation of a frame still stands, asked of scripted rows.
The statements themselves are ``test_runs_pg.py``."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.resolution_candidates import Side, runs
from engine.resolution_candidates.record_store import TASK_KIND, store_record
from tests.support.canonical_projections import BUILDER
from tests.support.resolution_candidates import PERMIT_TYPE, frame_of, ref

OTHER = Side(PERMIT_TYPE, "another")


class Rows:
    """A connection that answers each statement with the next row."""

    def __init__(self, *rows: Any) -> None:
        self.rows = list(rows)

    def execute(self, query: bytes, params: Sequence[Any]) -> Any:
        row = self.rows.pop(0)
        return SimpleNamespace(fetchone=lambda: row)


def fitting(right: Side | None, *rows: Any) -> bool:
    frame = frame_of(right=right)
    conn: Any = Rows(*rows)
    return runs._require_fitting(conn, frame.task, frame.policy, frame.population)


def test_only_a_relation_of_no_identity_has_a_direction() -> None:
    assert fitting(None, ("object", "identity"), (True,), (True,)) is False
    assert fitting(OTHER, ("object", "association"), (True,), (True,)) is True


@pytest.mark.parametrize(
    ("right", "rows", "code"),
    [
        (OTHER, [("object", "identity")], "identity_has_one_population"),
        (None, [None], "relation_unregistered"),
        (None, [("identifier", "none")], "relation_unregistered"),
        (None, [("object", "identity"), (False,)], "relation_endpoint_differs"),
        (None, [("object", "identity"), (True,), (False,)], "relation_endpoint_differs"),
    ],
)
def test_a_relation_has_to_be_about_the_populations(
    right: Side | None, rows: list[Any], code: str
) -> None:
    with pytest.raises(CommitRefusal) as refused:
        fitting(right, *rows)
    assert refused.value.code == code


def test_a_generation_that_was_rebuilt_or_lost_does_not_stand(monkeypatch) -> None:
    frame, conn = frame_of(), Rows()
    same = SimpleNamespace(ref=frame.generation)
    another = SimpleNamespace(ref=ref("GenerationManifest", digest="9"))
    for found, stands in ((same, True), (another, False), (None, False)):
        monkeypatch.setattr(runs, "current_generation", lambda *_, _found=found: _found)
        assert runs.generation_stands(conn, "t1", frame) is stands  # type: ignore[arg-type]


def test_a_name_that_somebody_took_since_it_was_read_is_a_conflict() -> None:
    """Two first commands of one task with two effect keys: no lock holds the second one back."""

    def taken(query: Any, params: Any = None) -> Any:
        raise psycopg.errors.UniqueViolation("artifact_version_pkey")

    conn: Any = SimpleNamespace(execute=taken)
    with pytest.raises(CommitRefusal) as refused:
        store_record(conn, BUILDER, {"tenant_id": "t1"}, TASK_KIND, "task-1", datetime.now(UTC))
    assert (refused.value.code, refused.value.disposition) == ("candidate_record_taken", "conflict")
