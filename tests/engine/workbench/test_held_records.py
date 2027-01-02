"""What the readers of stored records ask of open repairs, without a database (ADR-356)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.workbench import held_records as module
from engine.workbench.commands import CommandRefusal
from engine.workbench.commits import owner as commits
from engine.workbench.held_records import UNKNOWN, held_records
from tests.engine.workbench.support import T0
from tests.support.commit_routes import commit_grant
from tests.support.release_holds import NO_HOLDS, FixtureHolds

GRANT = commit_grant("principal", "t1", "scope", T0)


def _raising(error: Exception) -> Any:
    def held(conn: Any, tenant_id: str) -> Any:
        raise error

    return SimpleNamespace(held=held)


@pytest.mark.parametrize(
    "holds",
    [None, SimpleNamespace(held=lambda conn, tenant_id: None), _raising(ValueError("they differ")),
     _raising(CommitRefusal("repair_rows_differ", "unavailable", ""))],
    ids=["nobody", "no-answer", "damaged", "refused"],
)  # fmt: skip
def test_nobody_reads_while_it_is_unknown_what_is_held(holds: Any) -> None:
    with pytest.raises(CommandRefusal) as refused:
        held_records(holds, None, "t1")
    assert (refused.value.status, refused.value.guard) == (503, UNKNOWN)


@pytest.mark.parametrize("answer", [None, 0, 1, "no"])
def test_an_answer_that_is_no_truth_value_is_none(answer: Any) -> None:
    odd = FixtureHolds(lambda node: False, lambda node, scope_id: answer)
    with pytest.raises(CommandRefusal) as refused:
        held_records(odd, None, "t1").any_of([("kind", "one", "1")], ["A"])
    assert refused.value.guard == UNKNOWN


def test_a_record_is_asked_about_in_each_of_its_scopes() -> None:
    held = held_records(FixtureHolds(lambda n: False, lambda n, scope: scope == "B"), None, "t1")
    node = ("kind", "one", "1")
    assert held.any_of([node], ["A", "B"]) and not held.any_of([node], ["A"])


class _Ref(SimpleNamespace):
    def to_json(self) -> dict[str, str]:
        return {"kind": self.kind, "id": self.id, "version": self.version, "digest": self.digest}


def _groups(monkeypatch: Any, count: int) -> list[Any]:
    """``count`` groups of one tenant, listed as the kernel lists them."""
    groups = [
        SimpleNamespace(
            group_id=f"g{n:04d}", members=(("A", n),),
            receipt={"n": n, "effect_ref": {"kind": "Effect", "id": f"e{n}", "version": "1"}},
            receipt_ref=_Ref(kind="Receipt", id=f"r{n}", version="1", digest="a" * 64),
        )
        for n in range(count)
    ]  # fmt: skip

    def listed(conn: Any, tenant: str, *, scope_id: Any, after: str | None, limit: int) -> Any:
        rest = [g for g in groups if after is None or g.group_id > after]
        return rest[:limit], len(rest) > limit

    def one(conn: Any, tenant: str, group_id: str) -> Any:
        return next((g for g in groups if g.group_id == group_id), None)

    monkeypatch.setattr(commits, "list_groups", listed)
    monkeypatch.setattr(commits, "read_group", one)
    monkeypatch.setattr(module, "accepted_by", lambda conn, group_id: frozenset())
    return groups


def _owner(named: Any) -> Any:
    holds = FixtureHolds(lambda node: False, lambda node, scope_id: named(node))
    store = SimpleNamespace(holds=holds, read=lambda tenant, view: view(None))
    return commits.CommitsOwner(store, None)  # type: ignore[arg-type]


def _page(owner: Any, **query: str) -> Any:
    return owner.read("arch_c03_1", GRANT, "", query, T0)


def test_a_page_is_filled_past_what_is_held_and_its_cursor_names_a_told_group(monkeypatch) -> None:
    """Every group from the third to the tenth is held: no page is short, and no cursor, count or
    word of the answer says that something was left out."""
    _groups(monkeypatch, 14)
    owner = _owner(lambda node: node[0] == "Effect" and 2 <= int(node[1][1:]) < 10)
    first = _page(owner, limit="3")
    assert [r["n"] for r in first["items"]] == [0, 1, 10] and first["next_cursor"] == "g0010"
    rest = _page(owner, limit="3", cursor="g0010")
    assert [r["n"] for r in rest["items"]] == [11, 12, 13] and rest["next_cursor"] is None
    assert first["omission_codes"] == rest["omission_codes"] == []
    assert rest["completeness"] == "complete_in_frame"


def test_the_last_told_group_has_no_cursor_when_only_held_ones_follow(monkeypatch) -> None:
    _groups(monkeypatch, 6)
    owner = _owner(lambda node: node[0] == "Receipt" and int(node[1][1:]) >= 3)
    page = _page(owner, limit="3")
    assert [r["n"] for r in page["items"]] == [0, 1, 2] and page["next_cursor"] is None


def test_a_held_group_is_no_cursor(monkeypatch) -> None:
    _groups(monkeypatch, 3)
    owner = _owner(lambda node: node[1] == "e1")
    for cursor in ("g0001", "never"):
        with pytest.raises(CommandRefusal) as refused:
            _page(owner, cursor=cursor)
        assert (refused.value.status, refused.value.guard) == (400, "cursor_parameter")
    assert [r["n"] for r in _page(owner, cursor="g0000")["items"]] == [2]


def test_a_list_that_is_held_almost_whole_is_not_walked_without_end(monkeypatch) -> None:
    monkeypatch.setattr(commits, "LOOKED_MAX", 20)
    _groups(monkeypatch, 60)
    with pytest.raises(CommandRefusal) as refused:
        _page(_owner(lambda node: True), limit="5")
    assert (refused.value.status, refused.value.guard) == (503, "commit_list_too_long")


def test_an_empty_list_ends(monkeypatch) -> None:
    _groups(monkeypatch, 0)
    page = commits.CommitsOwner(
        SimpleNamespace(holds=NO_HOLDS, read=lambda tenant, view: view(None)),  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
    ).read("arch_c03_1", GRANT, "", {}, T0)
    assert (page["items"], page["next_cursor"]) == ([], None)
