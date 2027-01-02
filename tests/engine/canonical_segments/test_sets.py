"""The sealed sets of a scope by what the database says of them: records, members, objects and
copies that agree, and each way in which they do not (ADR-335, ADR-340). The rows are answers in
memory; the database tests change real ones."""

from __future__ import annotations

import copy
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import KINDS, Range, SegmentSet, sets
from engine.canonical_segments.layouts import FORMAT, LAYOUT_DIGEST, MEDIA_TYPE
from engine.canonical_segments.record_store import MANIFEST, VALIDATION
from engine.codec import VersionRef
from engine.schemas import D201
from tests.support.canonical_segments import PRODUCER, RETAINED, file_names

SCHEMA = VersionRef("Schema", "urn:of-the-document", "1", "8" * 64)
Doc = dict[str, Any]


class Scope:
    """Two sets, (0, 2] and (2, 4], as their sealing transactions left them."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.records: dict[str, dict[str, tuple[VersionRef, Doc]]] = {MANIFEST: {}, VALIDATION: {}}
        self.members: list[list[Any]] = []
        self.copies: list[list[Any]] = []
        self.asked: list[str] = []
        first = self.sealed("first", 0, 2, None, "a")
        self.sealed("second", 2, 4, first.to_json(), "b")
        monkeypatch.setattr(sets, "read_records", lambda _, scope, kind, *more: self.records[kind])

    def sealed(self, name: str, after: int, upto: int, base: Any, digit: str) -> VersionRef:
        planned = file_names(name)
        listed = [sets.segment_facts(kind, planned[kind], "c" * 64, 100, 1, "d" * 64, "store",
                                     None) for kind in KINDS]  # fmt: skip
        common = {
            "set_id": name, "scope_id": "A", "after": after, "upto": upto, "base": base,
            "format": FORMAT, "layouts": LAYOUT_DIGEST, "retention": RETAINED.to_json(),
            "validator": PRODUCER.to_json(), "segments": listed,
            "left_out": {"SupportAttachment": 2},
            "plan": VersionRef("SegmentSetPlan", f"{name}-1", "1", "e" * 64).to_json(),
        }  # fmt: skip
        validation = VersionRef(VALIDATION, name, "1", digit * 63 + "1")
        manifest = VersionRef(MANIFEST, name, "1", digit * 63 + "2")
        body = copy.deepcopy(common) | {"schema_ref": SCHEMA.to_json()}
        self.records[VALIDATION][name] = (validation, body)
        body = copy.deepcopy(common) | {"validation": validation.to_json()}
        self.records[MANIFEST][name] = (manifest, body)
        for s in listed:
            self.members.append([
                s["segment_id"], upto, "add", s["kind"], 1, "d" * 64, PRODUCER.digest,
                manifest.digest, name, SCHEMA.id, SCHEMA.version, s["object_id"], "c" * 64,
                sets.digest_subject(s["kind"]), 100, MEDIA_TYPE, RETAINED.policy_id, "verified",
            ])  # fmt: skip
            self.copies.append([s["copy_id"], s["object_id"], "store", s["location"], None,
                                RETAINED.policy_id, "verified"])  # fmt: skip
        return manifest

    def execute(self, query: bytes, params: Any) -> Any:
        rows = self.copies if b"object_copy" in query else self.members
        self.asked.append("copies" if b"object_copy" in query else "members")
        return SimpleNamespace(fetchall=lambda: [tuple(row) for row in rows])

    def manifest(self, name: str) -> Doc:
        return self.records[MANIFEST][name][1]

    def read(self) -> tuple[SegmentSet, ...]:
        conn: Any = self
        return sets.read_sets(conn, "t1", "A", 10)


@pytest.fixture
def scope(monkeypatch: pytest.MonkeyPatch) -> Scope:
    return Scope(monkeypatch)


def refusal(act: Callable[[], object]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    assert caught.value.disposition == "unavailable"
    return caught.value.code


def test_sets_that_agree_are_read_in_their_order_with_two_questions(scope: Scope) -> None:
    found = scope.read()
    assert [one.asked for one in found] == [Range("A", 0, 2), Range("A", 2, 4)]
    assert all(s.available for one in found for s in one.segments.values())
    assert found[0].left_out == {"SupportAttachment": 2}
    assert scope.asked == ["members", "copies"]  # however many sets there are


def test_a_tenant_without_a_set_is_told_nothing_of_anothers(scope: Scope) -> None:
    """The members of the scope are another tenant's; they are not even looked at."""
    scope.records = {MANIFEST: {}, VALIDATION: {}}
    assert (scope.read(), scope.asked) == ((), [])
    conn: Any = scope
    assert sets.has_members(conn, "A")
    scope.members = []
    assert not sets.has_members(conn, "A")


def test_a_set_is_compared_with_the_schema_by_which_it_was_validated(scope: Scope) -> None:
    """A later version of the document leaves it readable."""
    assert SCHEMA.id != D201.uri and len(scope.read()) == 2
    scope.records[VALIDATION]["first"][1]["schema_ref"]["version"] = "2"
    assert refusal(scope.read) == "segment_records_differ"
    for row in scope.members[: len(KINDS)]:
        row[10] = "2"
    assert len(scope.read()) == 2


def _without_first(scope: Scope) -> None:
    for kind in (MANIFEST, VALIDATION):
        del scope.records[kind]["first"]
    del scope.members[: len(KINDS)]


def _without_validation(scope: Scope) -> None:
    del scope.records[VALIDATION]["first"]


def _without_manifest(scope: Scope) -> None:
    """Its files are members still."""
    del scope.records[MANIFEST]["second"]
    del scope.records[VALIDATION]["second"]


def _only_a_validation(scope: Scope) -> None:
    del scope.records[MANIFEST]["second"]
    del scope.members[len(KINDS) :]


def _another_base(scope: Scope) -> None:
    scope.manifest("second")["base"]["digest"] = "0" * 64


def _other_files_validated(scope: Scope) -> None:
    scope.records[VALIDATION]["first"][1]["segments"][0]["records"] = 2


def _fewer_files(scope: Scope) -> None:
    for kind in (MANIFEST, VALIDATION):
        scope.records[kind]["first"][1]["segments"].pop()
    del scope.members[len(KINDS) - 1]


def _a_member_twice(scope: Scope) -> None:
    scope.members.append([*scope.members[0]])


def _no_copy(scope: Scope) -> None:
    del scope.copies[0]


@pytest.mark.parametrize(
    "change",
    [_without_first, _without_validation, _without_manifest, _only_a_validation, _another_base,
     _other_files_validated, _fewer_files, _a_member_twice, _no_copy],
)  # fmt: skip
def test_records_that_do_not_agree_make_the_scope_unavailable(
    scope: Scope, change: Callable[[Scope], None]
) -> None:
    change(scope)
    assert refusal(scope.read) == "segment_records_differ"


@pytest.mark.parametrize("name", ["format", "layouts"])
def test_a_set_of_another_format_is_not_adapted(scope: Scope, name: str) -> None:
    scope.manifest("first")[name] = "another"
    assert refusal(scope.read) == "segment_format_unsupported"
