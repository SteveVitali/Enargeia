"""When a later observation supports an accepted assertion (09 §4.3; D202 check 13), over scripted
owners. PostgreSQL's part is ``test_support_pg.py``."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentItem, NativeRef
from engine.codec import VersionRef
from engine.native_handles import Attachment
from engine.reconciliation import Unread, attachment_rows, attachments
from engine.reconciliation.attachments import SupportHandler, SupportReferences, repeats
from engine.semantic_acceptance import AcceptedAssertion, AssertionIdentity
from tests.support.canonical_commits import TENANT, accepted_proposal, decoded
from tests.support.reconciliation import Answers
from tests.support.support_attachments import (
    FIRST,
    HANDLER,
    RESOLVER,
    accepted_status,
    attachment,
    observation,
    with_status,
)

LINEAGE = VersionRef("DependencyManifest", "lineage-AB", "1", "9" * 64)


@dataclass
class World:
    """What each landed owner answers. ``cited``: what earlier attachments cite."""

    assertion: AcceptedAssertion = field(default_factory=accepted_status)
    observations: dict[str, tuple[str, Any]] = field(default_factory=dict)
    of_record: set[str] = field(default_factory=lambda: {FIRST, "again", "changed"})
    corrected: set[str] = field(default_factory=set)
    cited: set[str] = field(default_factory=set)
    closed: bool = False
    restatements: Any = None
    now: datetime = datetime(2026, 11, 12, 13, tzinfo=UTC)
    base: tuple[tuple[str, int], ...] = (("A", 2), ("B", 2))
    owning: tuple[str, ...] = ("A",)

    def __post_init__(self) -> None:
        for body in (observation(FIRST), observation("again"), with_status("changed", "F")):
            self.observations[body["id"]] = ("A", body)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def named(_: Any, tenant: str, name: AssertionIdentity) -> Any:
            return self.assertion if name == self.assertion.identity else None

        def bound(_: Any, tenant: str, record: str) -> Any:
            return tuple(Attachment("a", o, "b", "A", 2) for o in sorted(self.of_record))

        monkeypatch.setattr(attachments, "read_accepted_assertion", named)
        monkeypatch.setattr(attachments, "read_attachments", bound)
        monkeypatch.setattr(attachments, "read_observation",
                            lambda _, tenant, name: self.observations.get(name))  # fmt: skip
        monkeypatch.setattr(attachments, "read_corrections", lambda _, tenant, names: tuple(
            (f"{n}-corrected", n) for n in names if n in self.corrected))  # fmt: skip
        monkeypatch.setattr(attachments, "is_closed", lambda *_: self.closed)

    @property
    def conn(self) -> Any:
        rows = [(name,) for name in sorted(self.cited)]
        return SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchall=lambda: rows))

    def body(self, *names: str, **changes: Any) -> dict[str, Any]:
        return attachment(self.assertion.ref.to_json(), names, LINEAGE.to_json(), **changes)

    def judge(self, *bodies: dict[str, Any]) -> Any:
        proposal = replace(decoded(accepted_proposal()), owning_scopes=self.owning)
        union = SimpleNamespace(dependency_manifest=LINEAGE, base_snapshot=self.base)
        context: Any = SimpleNamespace(
            proposal=proposal, union=union, tenant_id=TENANT, now=self.now
        )
        items = tuple(
            ContentItem("support_attachments", str(i), b, None) for i, b in enumerate(bodies)
        )
        return SupportHandler(HANDLER, self.restatements).judge(self.conn, context, items)


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> World:
    made = World()
    made.install(monkeypatch)
    return made


def _refusal(world: World, *bodies: dict[str, Any]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        world.judge(*bodies)
    return caught.value.disposition, caught.value.code


def test_an_exact_repetition_is_owned_by_the_scope_of_its_assertion(world: World) -> None:
    assert dict(world.judge(world.body("again")).owners) == {"0": "A"}


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        ({"closed": True}, ("stale", "assertion_closed")),
        ({"base": (("A", 1), ("B", 2))}, ("stale", "assertion_not_in_base")),
        ({"base": (("B", 2),)}, ("stale", "assertion_not_in_base")),
        ({"owning": ("B",)}, ("invalid", "attachment_scope")),
        ({"cited": {"again"}}, ("conflict", "observation_already_cited")),
        ({"of_record": {FIRST}}, ("invalid", "observation_of_another_record")),
        ({"corrected": {"again"}}, ("stale", "observation_corrected")),
        ({"now": datetime(2026, 11, 12, 12, tzinfo=UTC)}, ("invalid", "attachment_not_produced")),
        ({"corrected": {FIRST}}, ("stale", "assertion_evidence_corrected")),
        ({"observations": {}}, ("unavailable", "observation_unavailable")),
        ({"observations": {FIRST: ("A", observation(FIRST))}},
         ("unavailable", "observation_unavailable")),
        ({"observations": {FIRST: ("A", observation(FIRST)),
                           "again": ("Z", observation("again"))}},
         ("unavailable", "observation_unavailable")),
        ({"cited": {"nobody reads this one"}}, ("unavailable", "observation_unavailable")),
        ({"assertion": accepted_status(lambda p: p.update(operation="retract"))},
         ("invalid", "attachment_to_retraction")),
        ({"assertion": accepted_status(lambda p: p["subject"].update(kind="entity"))},
         ("unavailable", "subject_binding_unknown")),
    ],
)  # fmt: skip
def test_each_owner_can_refuse(world: World, change: dict[str, Any], refusal: Any) -> None:
    for member, value in change.items():
        setattr(world, member, value)
    assert _refusal(world, world.body("again")) == refusal


def test_the_attachment_names_one_exact_record_and_the_changes_own_lineage(world: World) -> None:
    ref = world.assertion.ref.to_json()
    for wrong in ({"digest": "0" * 64}, {"id": "other"}, {"kind": "Assertion"}):
        body = world.body("again", assertion_ref=ref | wrong)
        assert _refusal(world, body) == ("invalid", "attachment_assertion")
    native = world.body("again", assertion_ref={"kind": ref["kind"], "id": ref["id"]})
    assert _refusal(world, native) == ("invalid", "attachment_assertion")
    other = world.body("again", dependency_manifest_ref=LINEAGE.to_json() | {"id": "other"})
    assert _refusal(world, other) == ("invalid", "attachment_dependency")


def test_every_observation_the_assertion_rests_on_is_asked_for_corrections(
    world: World,
) -> None:
    def twice(body: dict[str, Any]) -> None:
        locator = copy.deepcopy(body["support"][0])
        locator["observation_ref"]["id"] = "zz-last"
        body["support"].append(locator)

    world.assertion = accepted_status(twice)
    world.corrected = {"zz-last"}
    assert _refusal(world, world.body("again")) == ("stale", "assertion_evidence_corrected")


def test_an_observation_supports_an_assertion_once(world: World) -> None:
    assert _refusal(world, world.body("again", "again"))[1] == "observation_already_cited"
    assert _refusal(world, world.body(FIRST))[1] == "observation_already_cited"
    first, second = world.body("again", name="a"), world.body("again", name="b")
    assert _refusal(world, first, second)[1] == "observation_already_cited"


def test_one_capture_is_one_observation_of_support(world: World) -> None:
    """Whatever name a second observation of it has."""
    for body in (
        observation("renamed", origin_observation_id=f"capture-{FIRST}"),
        observation("the-original", origin_observation_id=None),
        observation("read-again", origin_observation_id="the-original"),
    ):
        world.observations[body["id"]] = ("A", body)
        world.of_record.add(body["id"])
    cited = ("conflict", "observation_already_cited")
    assert _refusal(world, world.body("renamed")) == cited  # the assertion's own capture
    assert _refusal(world, world.body("the-original", "read-again")) == cited
    first, second = (world.body(n, name=n) for n in ("the-original", "read-again"))
    assert _refusal(world, first, second) == cited
    assert world.judge(first).owners
    world.cited = {"the-original"}
    assert _refusal(world, second) == cited


def test_what_an_assertion_cites_against_itself_is_cited(world: World) -> None:
    def contrary(proposal: dict[str, Any]) -> None:
        other = copy.deepcopy(proposal["support"][0])
        other["observation_ref"]["id"] = "again"
        proposal["contrary"] = [other]

    world.assertion = accepted_status(contrary)
    assert _refusal(world, world.body("again")) == ("conflict", "observation_already_cited")


def test_only_a_plain_v2_observation_is_read(world: World) -> None:
    for wrong in ({"kind": "F2.NativeObservation", "id": "again"},
                  {"kind": "C201.NativeObservationV2", "id": "again", "version": "1",
                   "digest": "0" * 64}):  # fmt: skip
        body = world.body("again", observation_refs=[wrong])
        assert _refusal(world, body) == ("unavailable", "attachment_observation_kind")


def test_the_changes_derive_use_must_cover_the_observation(world: World) -> None:
    world.observations["again"] = (
        "A", observation("again", resource_ref={"id": "synthetic-resource", "version": "2"}),
    )  # fmt: skip
    assert _refusal(world, world.body("again")) == ("forbidden", "observation_not_covered")


def test_a_use_for_another_act_covers_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(attachments, "covers", lambda use, _: use["gate_act"] == "store")
    assert _refusal(world, world.body("again")) == ("forbidden", "observation_not_covered")


@pytest.mark.parametrize(
    ("answer", "refusal"),
    [
        (False, ("invalid", "meaning_not_restated")),
        (None, ("unavailable", "restatement_unknown")),
        (1, ("unavailable", "restatement_unknown")),
    ],
)
def test_another_statement_of_the_record_needs_an_owner(
    world: World, answer: Any, refusal: tuple[str, str]
) -> None:
    assert _refusal(world, world.body("changed")) == ("unavailable", "restatement_unknown")
    world.restatements = SimpleNamespace(restates=lambda *_: answer)
    assert _refusal(world, world.body("changed")) == refusal
    world.restatements = SimpleNamespace(restates=lambda *_: True)
    assert world.judge(world.body("changed")).owners


def test_only_the_same_statement_under_the_same_contract_repeats(world: World) -> None:
    """Every member of an observation (C201 NativeObservationV2) is either compared or says when,
    where and by which run it was captured."""
    captured = {
        "kind", "id", "run_id", "evidence_object_ref", "row_locator", "observation_clock",
        "policy_binding", "native_preservation_hash", "origin_observation_id",
        "supersedes_native_observation_id", "extraction_ref", "interpretation_created_at",
    }  # fmt: skip
    body = observation("again")
    assert set(attachments._STATED) | captured == set(body)
    assert not set(attachments._STATED) & captured
    proposal = world.assertion.envelope()["proposal"]
    assert repeats(None, TENANT, proposal, body)  # type: ignore[arg-type]
    for member in attachments._STATED:
        other = body | {member: ["another"]}
        assert not repeats(None, TENANT, proposal, other), member  # type: ignore[arg-type]


def test_an_assertion_that_read_more_than_one_record_is_never_repeated_by_one(
    world: World,
) -> None:
    for change in ({"approved_join_ref": {"id": "j"}}, {"rule_model_ref": {"id": "m"}}):
        proposal = world.assertion.envelope()["proposal"] | change
        assert not repeats(None, TENANT, proposal, observation("again"))  # type: ignore[arg-type]
    for member in ("contrary", "observation_clocks", "support"):
        proposal = world.assertion.envelope()["proposal"]
        second = copy.deepcopy(proposal["support"][0])
        second["observation_ref"]["id"] = "again"
        proposal[member] = [*proposal[member], second]
        assert not repeats(None, TENANT, proposal, observation("again"))  # type: ignore[arg-type]


def test_an_observation_resolves_from_the_commit_that_attached_it_to_a_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = (Attachment("a", "again", "b", "A", 2), Attachment("c", "later", "b", "A", 3),
            Attachment("d", "elsewhere", "b", "C", 1))  # fmt: skip
    monkeypatch.setattr(attachments, "read_attachments", lambda *_: held)
    conn: Any = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchall=lambda: [("p",)]))
    refs = tuple(NativeRef("C201.NativeObservationV2", n)
                 for n in ("again", "later", "elsewhere", "unknown"))  # fmt: skip
    record = NativeRef("source_record", "p")
    others: Any = SimpleNamespace(resolve=lambda conn, refs, **_: frozenset(refs))
    found = SupportReferences(RESOLVER, others).resolve(
        conn, (*refs, record), scopes=["A"], base_snapshot=(("A", 2), ("C", 9)), tenant_id=TENANT
    )
    assert found == {refs[0], record}


def _row(body: dict[str, Any], /, **changes: Any) -> list[Any]:
    ref, named = body["artifact"], body["assertion_ref"]
    row = {
        "scope": "A", "sequence": 3, "assertion": named["id"], "assertion_version": "1",
        "body": body, "digest": ref["digest"],
        "observed": [o["id"] for o in body["observation_refs"]], "group": "g",
        "name": ref["id"], "version": ref["version"], "uses": [{"gate_act": "derive"}],
    }  # fmt: skip
    return list((row | changes).values())


def test_a_stored_attachment_is_read_only_when_its_parts_agree(world: World) -> None:
    body = world.body("again", "changed")
    found = attachment_rows._attached(_row(body))
    assert (found.observations, found.assertion) == (("again", "changed"), world.assertion.ref)
    assert found.uses == ({"gate_act": "derive"},)
    assert attachment_rows._attached(_row(body, uses=None)).uses == ()
    late = body | {"produced_at": "2026-11-12T12:18:00Z"}
    for harm, code in (
        ({"observed": ["again"]}, "attachment_rows_differ"),
        ({"observed": ["again", "changed", "x"]}, "attachment_rows_differ"),
        ({"assertion": "other"}, "attachment_rows_differ"),
        ({"assertion_version": "2"}, "attachment_rows_differ"),
        ({"digest": "0" * 64}, "attachment_body_differs"),
        ({"name": "other"}, "attachment_body_differs"),
        ({"version": "2"}, "attachment_body_differs"),
        ({"body": late}, "attachment_body_differs"),
        ({"body": None}, "attachment_body_differs"),
        ({"body": body | {"knowledge_commit": {"scope_id": "A", "sequence": 3}}},
         "attachment_body_differs"),
    ):  # fmt: skip
        with pytest.raises(CommitRefusal) as caught:
            attachment_rows._attached(_row(body, **harm))
        assert (caught.value.disposition, caught.value.code) == ("unavailable", code), harm


def _support(
    monkeypatch: pytest.MonkeyPatch, rows: list[Any], *assertions: AcceptedAssertion,
    group: Any = True,
) -> Any:  # fmt: skip
    def read(*_: Any) -> Any:
        if isinstance(group, Exception):
            raise group
        return group

    monkeypatch.setattr(attachment_rows, "read_group", read)
    conn: Any = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchall=lambda: rows))
    return attachment_rows.support_at(conn, TENANT, assertions, {"A": 9}, 9)


def test_an_attachment_whose_row_was_moved_or_is_gone_is_told_apart_and_never_left_out(
    monkeypatch: pytest.MonkeyPatch, world: World
) -> None:
    body, fine = world.body("again", name="a"), world.body("changed", name="b")
    use = ({"gate_act": "derive"},)
    for harm in ({"assertion": None, "assertion_version": None}, {"assertion": "other"},
                 {"observed": []}, {"scope": "B"}):  # fmt: skip
        lost, kept = _support(monkeypatch, [_row(body, **harm), _row(fine)], world.assertion)
        assert lost == Unread("attachment_rows_differ", "a", harm.get("scope", "A"), use)
        assert kept.observations == ("changed",)
    broken = CommitRefusal("accepted_group_incomplete", "unavailable", "g")
    (lost,) = _support(monkeypatch, [_row(body)], world.assertion, group=broken)
    assert lost == Unread("accepted_group_incomplete", "a", "A", use)
    assert _support(monkeypatch, [_row(body)], world.assertion, group=None) == ()  # another's


def test_attachments_are_read_for_the_exact_version_of_an_assertion(
    monkeypatch: pytest.MonkeyPatch, world: World
) -> None:
    one = world.assertion
    two = replace(one, identity=AssertionIdentity(one.identity.assertion_id, "2"))
    for named in ((one, two), (two, one)):
        (found,) = _support(monkeypatch, [_row(world.body("again"))], *named)
        assert found.observations == ("again",)
    (found,) = _support(monkeypatch, [_row(world.body("again"))], two)
    assert isinstance(found, Unread)
    # the same ID and version, and another record: it repeats what is not accepted
    ref = one.ref.to_json() | {"digest": "0" * 64}
    (found,) = _support(monkeypatch, [_row(world.body("again", assertion_ref=ref))], one)
    assert isinstance(found, Unread) and found.code == "attachment_rows_differ"


def test_the_owners_answer_is_asked_about_the_accepted_envelope(world: World) -> None:
    asked = Answers(True)
    world.restatements = SimpleNamespace(
        restates=lambda _, tenant, envelope, body: asked._give(tenant, envelope, body["id"])
    )
    world.judge(world.body("changed"))
    assert asked.asked == [(TENANT, world.assertion.envelope(), "changed")]
