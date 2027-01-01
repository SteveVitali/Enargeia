"""What ``StoredContent`` makes of the rows that its statements answer, on each side of a bound.
The rows are scripted: ``test_stored_content_pg.py`` shows whether the statements give them."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.content_inspection import Change, Partly, StoredContent, Under, stored
from tests.support.content_inspection import ContentWorld, use
from tests.support.normalization import AT
from tests.support.release_holds import NO_HOLDS, FixtureHolds
from tests.support.semantic_eligibility import TENANT

Row = tuple[Any, ...]


@dataclass
class Rows:
    """One answer to each statement, cut where the statement's own bound cuts it: the records
    before they are grouped, the groups after it."""

    manifests: list[Row] = field(default_factory=lambda: [("A", "ContentManifest", "m", "1")])
    own: list[Row] = field(default_factory=lambda: [("A", use("change"))])
    assertions: list[Row] = field(default_factory=list)  # scope, use, ID, version, effect
    attachments: list[Row] = field(default_factory=list)  # its scope, use, then the five columns
    accepted: list[Row] = field(default_factory=lambda: [("A", "ContentManifest", "m", "1", 4)])

    def execute(self, statement: bytes, params: Row) -> Any:
        if statement == stored._MANIFEST:
            return _answer(self.manifests)
        if statement == stored._CHANGE_USES:
            return _answer(self.own[: params[1]])
        if statement == stored._ACCEPTED:
            return _answer(self.accepted[: params[1]])
        assert statement in (stored._ASSERTIONS, stored._ATTACHMENTS)
        records = self.assertions if statement == stored._ASSERTIONS else self.attachments
        groups = dict[tuple[str, str], list[Row]]()
        for row in records[: params[1]]:
            groups.setdefault((str(row[0]), repr(row[1])), []).append(row)
        return _answer([
            (rows[0][0], rows[0][1], *map(list, zip(*(r[2:] for r in rows), strict=True)))
            for rows in list(groups.values())[: params[2]]
        ])  # fmt: skip


def _answer(rows: list[Row]) -> Any:
    return SimpleNamespace(fetchall=lambda: rows)


def assertions(count: int, *uses: str) -> list[Row]:
    return [("A", use(uses[n % len(uses)]), f"a-{n}", "1", f"e-{n}") for n in range(count)]


def attachments(count: int, *uses: str) -> list[Row]:
    return [
        ("A", use(uses[n % len(uses)]), "A", f"s-{n}", "1", uses[n % len(uses)], "1")
        for n in range(count)
    ]


@pytest.fixture(autouse=True)
def view(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """The group: ``read_group`` is the kernel's, with its own tests."""
    found = SimpleNamespace(
        members=(("A", 4),), accepted_at=AT, outboxes=(),
        receipt_ref=VersionRef("CommitGroupReceipt", "receipt:g", "1", "c" * 64),
    )  # fmt: skip
    monkeypatch.setattr(stored, "read_group", lambda *_: found)
    return found


def change(rows: Rows) -> Change | Partly | None:
    conn: Any = rows
    return StoredContent().change(conn, TENANT, "g")


def asked(rows: Rows, *denied: str, holds: Any = NO_HOLDS) -> tuple[str, str]:
    world = ContentWorld(holds=holds)
    world.use.denied |= set(denied)
    records: Any = StoredContent()
    world.records, world.conn = records, rows
    with pytest.raises(CommitRefusal) as refused:
        world.reader().reading(world.conn, TENANT, AT).commit("g")
    return refused.value.disposition, refused.value.code


@pytest.mark.parametrize("count", [999, 1_001, 5_000])
def test_one_use_of_many_attachments_is_one_use(count: int) -> None:
    found = change(Rows(attachments=attachments(count, "same")))
    assert type(found) is Change and len(found.attachments) == count
    own = tuple(("SupportAttachment", f"s-{n}", "1") for n in range(count))
    same = Under("A", use("same"), (("AssertionVersion", "same", "1"),))
    assert found.under == (Under("A", use("change"), own), same)


def test_equal_uses_are_one_wherever_they_are_stated() -> None:
    """Of the change, of an assertion and of what an attachment supports."""
    rows = Rows([("A", "ContentManifest", "m", "1")], [("A", use("one"))],
                assertions(2, "one"), attachments(1, "one"))  # fmt: skip
    found = change(rows)
    assert type(found) is Change
    (under,) = found.under
    assert {node[1] for node in under.nodes} == {"s-0", "a-0", "a-1", "one"}


def test_equal_uses_of_two_scopes_are_judged_in_each() -> None:
    rows = Rows(own=[("A", use("one")), ("B", use("one"))], assertions=[
        ("A", use("one"), "a-0", "1", "e-0"), ("B", use("one"), "b-0", "1", "e-1"),
    ])  # fmt: skip
    found = change(rows)
    assert type(found) is Change
    assert found.under == tuple(
        Under(scope, use("one"), (("AssertionVersion", name, "1"),))
        for scope, name in (("A", "a-0"), ("B", "b-0"))
    )


@pytest.mark.parametrize("name", ["m", "receipt:g"])
def test_what_could_only_be_half_read_is_held_by_a_repair_that_names_its_content(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """What the change accepted, and its receipt."""
    rows = Rows(assertions=assertions(1, "x"))
    monkeypatch.setattr(stored, "RECORDS_MAX", 0)
    assert asked(rows) == ("unavailable", "content_unknown")
    holds = FixtureHolds(lambda node: False, lambda node, scope: (node[1], scope) == (name, "A"))
    assert asked(rows, holds=holds) == ("absent", "content_absent")


@pytest.mark.parametrize(
    ("states", "owed"), [((), False), (("done", "done"), False), (("done", "pending"), True)]
)
def test_a_publication_is_owed_until_every_outbox_is_done(
    view: SimpleNamespace, states: tuple[str, ...], owed: bool
) -> None:
    view.outboxes = tuple((f"outbox-{n}", state) for n, state in enumerate(states))
    found = change(Rows())
    assert type(found) is Change and found.owed is owed


@pytest.mark.parametrize("bound", ["RECORDS_MAX", "USES_MAX", "ARTIFACTS_MAX"])
def test_as_many_as_a_bound_are_read_and_no_more(
    monkeypatch: pytest.MonkeyPatch, bound: str
) -> None:
    """Three records under four different uses, and two artifacts."""
    rows = Rows(assertions=assertions(2, "x", "y"), attachments=attachments(1, "z"))
    rows.accepted.append(("A", "ImpactManifest", "i", "1", 4))
    whole = change(rows)
    many = {"RECORDS_MAX": 3, "USES_MAX": 4, "ARTIFACTS_MAX": 2}[bound]
    monkeypatch.setattr(stored, bound, many)
    assert type(whole) is Change and change(rows) == whole
    monkeypatch.setattr(stored, bound, many - 1)
    assert type(change(rows)) is Partly
    assert asked(rows) == ("unavailable", "content_unknown")
    assert asked(rows, "use-change") == ("absent", "content_absent")


def test_a_registration_has_no_content_and_two_manifests_are_no_answer() -> None:
    assert change(Rows(manifests=[("A", "NativeHandlePlan", "p", "1")])) is None
    two = Rows(manifests=[("A", "ContentManifest", "m", "1"), ("A", "ContentManifest", "n", "1")])
    for rows in (two, Rows(manifests=[])):
        assert asked(rows) == ("unavailable", "content_unknown")
        assert asked(rows, "use-change") == ("absent", "content_absent")


def test_a_member_without_a_use_is_kept_as_one_that_nobody_can_judge() -> None:
    found = change(Rows(own=[("A", use("change")), ("B", None)]))
    assert type(found) is Change
    assert [(one.scope_id, one.use is None) for one in found.under] == [("A", False), ("B", True)]
