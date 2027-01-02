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


def test_nothing_is_read_where_nothing_is_held() -> None:
    """No open repair holds anything, so no record of a group is read to ask about it."""
    now = held_records(NO_HOLDS, None, "t1")
    view: Any = object()  # not even looked at
    assert now.weighed(view) == (False, 0) and not now.any_of([("kind", "one", "1")], ["A"])
    for answer in (None, 0, "no"):
        odd = held_records(FixtureHolds(lambda node: False, nothing=answer), None, "t1")
        with pytest.raises(CommandRefusal):
            odd.any_of([], [])


@pytest.mark.parametrize("name", ["h", "o", "b"])
def test_a_native_handle_is_withheld_with_what_it_names(name: str) -> None:
    document = {"observation_refs": [{"id": "o"}], "accepted_batch_refs": [{"id": "b"}]}
    kinds = {"h": module.HANDLE, "o": module.OBSERVATION, "b": module.BATCH}
    holds = FixtureHolds(lambda n: False, lambda node, scope: node == (kinds[name], name, ""))
    held = held_records(holds, None, "t1")
    assert held.handle("h", document, "A") and not held.handle("x", {}, "A")
    assert held.handle("h", {}, "A") == (name == "h")  # damaged: only its own name is known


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
            receipt={"n": n, "effect_ref": _Ref(
                kind="Effect", id=f"e{n}", version="1", digest="e" * 64
            ).to_json()},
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


def _walked(owner: Any, limit: str) -> tuple[list[int], list[Any]]:
    """Every item and every cursor of a list that is read to its end."""
    found: list[int] = []
    cursors: list[Any] = [None]
    while len(cursors) < 50:
        query = {"limit": limit} | ({"cursor": cursors[-1]} if cursors[-1] else {})
        page = _page(owner, **query)
        assert len(page["items"]) <= int(limit) and page["omission_codes"] == []
        found += [r["n"] for r in page["items"]]
        cursors.append(page["next_cursor"])
        if cursors[-1] is None:
            return found, cursors[1:-1]
    raise AssertionError("the list has no end")


def test_a_page_that_looked_at_enough_ends_early_and_the_list_goes_on(monkeypatch) -> None:
    """However much is withheld, every group that may be told is, and no cursor names one that
    may not. A short page does say that there was something to look at."""
    monkeypatch.setattr(commits, "LOOKED_MAX", 20)
    _groups(monkeypatch, 100)
    told = [0, 1, 45, 46, 99]
    owner = _owner(lambda node: node[0] == "Effect" and int(node[1][1:]) not in told)
    found, cursors = _walked(owner, "3")
    assert found == told
    shown = {f"g{n:04d}" for n in told}
    assert all(c in shown or commits._PLACE_NAME.fullmatch(c) for c in cursors)
    assert sum(c not in shown for c in cursors) >= 2 and len(set(cursors)) == len(cursors)
    assert _walked(_owner(lambda node: True), "5")[0] == []


def test_a_page_is_bounded_by_the_records_that_it_has_to_ask_about(monkeypatch) -> None:
    """One receipt may have accepted 5,000 records."""
    asked: list[str] = []
    _groups(monkeypatch, 30)
    accepted = frozenset(("AssertionVersion", f"a{n}", "1") for n in range(50))
    monkeypatch.setattr(module, "accepted_by", lambda conn, group: asked.append(group) or accepted)
    monkeypatch.setattr(commits, "WEIGHED_MAX", 200)
    page = _page(_owner(lambda node: node[1] == "a7"), limit="10")
    assert page["items"] == [] and page["next_cursor"] and len(asked) == 4
    asked.clear()
    found, _ = _walked(_owner(lambda node: False), "10")
    assert found == list(range(30))


def _place(owner: Any, grant: Any = GRANT, **query: str) -> str:
    """The cursor of a first page that ends behind what is withheld."""
    return owner.read("arch_c03_1", grant, "", {"limit": "3"} | query, T0)["next_cursor"]


def test_a_place_is_of_one_list_of_one_caller_and_may_be_forgotten(monkeypatch) -> None:
    monkeypatch.setattr(commits, "LOOKED_MAX", 5)
    monkeypatch.setattr(commits, "PLACES_EACH", 2)
    _groups(monkeypatch, 40)
    owner = _owner(lambda node: True)
    places = [_page(owner, limit="3")["next_cursor"] for _ in range(3)]
    for cursor, status in ((places[0], 410), (commits._PLACE + "0" * 64, 410)):
        with pytest.raises(CommandRefusal) as refused:
            _page(owner, cursor=cursor)
        assert (refused.value.status, refused.value.guard) == (status, "cursor_reset")
    others = [
        (commit_grant("another", "t1", "scope", T0), {}, (410, "cursor_reset")),
        (commit_grant("principal", "t2", "scope", T0), {}, (410, "cursor_reset")),
        (GRANT, {"filter_ref": "A"}, (400, "cursor_parameter")),
    ]
    for grant, more, told in others:
        with pytest.raises(CommandRefusal) as refused:
            owner.read("arch_c03_1", grant, "", {"cursor": places[2]} | more, T0)
        assert (refused.value.status, refused.value.guard) == told
    assert _page(owner, cursor=places[2])["next_cursor"] not in places


def test_nobody_takes_the_place_of_another_but_the_longest_silent_caller_goes(monkeypatch) -> None:
    monkeypatch.setattr(commits, "LOOKED_MAX", 5)
    monkeypatch.setattr(commits, "PLACES_EACH", 2)
    monkeypatch.setattr(commits, "CALLERS_MAX", 2)
    _groups(monkeypatch, 40)
    owner = _owner(lambda node: True)
    second, third = (commit_grant(name, "t1", "scope", T0) for name in ("second", "third"))
    mine = _place(owner)
    theirs = [_place(owner, second) for _ in range(5)][-1]
    assert _place(owner, second, cursor=theirs)
    mine = _place(owner, cursor=mine)  # it is there still, and its caller is heard of again
    _place(owner, third)
    assert _place(owner, cursor=mine)
    with pytest.raises(CommandRefusal) as refused:
        _place(owner, second, cursor=theirs)
    assert refused.value.guard == "cursor_reset"


def test_an_empty_list_ends(monkeypatch) -> None:
    _groups(monkeypatch, 0)
    page = commits.CommitsOwner(
        SimpleNamespace(holds=NO_HOLDS, read=lambda tenant, view: view(None)),  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
    ).read("arch_c03_1", GRANT, "", {}, T0)
    assert (page["items"], page["next_cursor"]) == ([], None)
