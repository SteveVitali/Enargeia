"""Every later change the database tests commit, as far as it goes without a database: it decodes,
its content assembles, its real handler takes it and the kernel's own checks before the first write
let it through, over the frontiers the first change left. A case that is itself wrong fails here,
not first on a server."""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentContext, ContentLimits, assemble, effect_key
from engine.codec import owner_digest
from engine.native_handles import Attachment
from engine.reconciliation import CATEGORY, attachment_rows, attachments
from engine.semantic_acceptance import AssertionIdentity, owners
from engine.semantic_acceptance.accepted_content import change_content
from engine.semantic_acceptance.act import _require_writable, _retention_id
from engine.semantic_eligibility import Act
from engine.semantic_rules import plain
from tests.support import support_attachments
from tests.support.accepted_questions import QuestionWorld
from tests.support.canonical_commits import TENANT
from tests.support.change_cases import Staging
from tests.support.first_change import HEAD, FirstChange, Reached, go_through
from tests.support.paths import REPO_ROOT
from tests.support.semantic_acceptance import LICENCE, PERMIT, UNTIL
from tests.support.semantic_eligibility import ACTIVATION, STATUS, AssertionWorld, FakeConnection
from tests.support.support_attachments import (
    FIRST,
    accepted_status,
    attach,
    attachment,
    later_status,
    native_status,
    observation,
    support_act,
    with_status,
)

NOW = datetime(2026, 12, 31, 9, tzinfo=UTC)


class Later(Staging):
    """The staging of a change on what the first one left."""

    def value(self, query: str, *_: Any) -> Any:
        return super().value() if "'ContentManifest'" in query else None

    def stage_sealed(self, kind: str, name: str, body: Mapping[str, Any], *_: Any) -> Any:
        record = copy.deepcopy(dict(body))
        record["artifact"] = {"kind": kind, "id": name, "version": "1", "digest": "0" * 64}
        record["artifact"]["digest"] = owner_digest("logical-artifact/1", record).hex
        self.stage(record)
        return dict(record["artifact"])

    def head(self, scope: str) -> tuple[str, int]:
        return HEAD

    def content(self) -> Any:
        (body,) = [s for s in self.staged if s["artifact"]["kind"] == "ContentManifest"]
        return assemble(body, lambda _: None, ContentLimits())

    def allocated(self) -> set[str]:
        (last,) = [s for s in self.staged if s["artifact"]["id"].startswith("allocation-")
                   and s["artifact"]["id"] != "allocation-A"]  # fmt: skip
        return {a["effect_key"] for a in last["allocations"]}


@pytest.mark.parametrize("members", [{}, {"value": native_status("F")}], ids=["same", "another"])
def test_a_later_status_is_eligible(assertions: AssertionWorld, members: dict[str, Any]) -> None:
    world = Later()
    proposal = later_status(world, assertions, "later", 2, **members)
    union = world.content()
    assert union.base_snapshot == proposal.input_vector == (("A", 2), ("B", 2))
    connection: Any = FakeConnection()
    context = ContentContext(proposal, union, TENANT, NOW)
    found = assertions.handler().judge(connection, context, union.items)
    assert set(found.owners.values()) == {"A"} and proposal.owning_scopes == ("A",)
    assert set(found.owners) == world.allocated()


def test_an_attachment_assembles_as_the_one_item_of_its_change(assertions: AssertionWorld) -> None:
    world, status = Later(), accepted_status()
    proposal = attach(world, assertions, status, "again")
    (item,) = world.content().items
    assert (item.category, item.body["assertion_ref"]) == (CATEGORY, status.ref.to_json())
    assert world.allocated() == {effect_key(CATEGORY, item.body)} == {item.key}
    assert proposal.group_id == "group-attach"


NODE = ("Assertion", "any", "1")


def test_the_reader_judges_what_these_changes_state_as_current(assertions: AssertionWorld) -> None:
    """The uses of the fixture are dated: the database's clock is the real one."""
    world = Later()
    proposal = attach(world, assertions, accepted_status(), "again")
    uses = [b for p in proposal.participants for b in p.bindings if b["gate_act"] == "derive"]
    uses.append(assertions.standing_assertion(STATUS, UNTIL)["current_policy_binding"])
    reader = QuestionWorld().reader()
    for use in uses:
        assert reader._uses(FakeConnection(), TENANT, NOW, True).stands(use, ["A"], NODE) is True  # type: ignore[arg-type]
    assert len(uses) == 2


RECORDED = {
    o["id"]: (o, record)
    for o, record in (
        (observation(FIRST), PERMIT), (observation("again"), PERMIT),
        (observation("once-more"), PERMIT), (with_status("changed", "F"), PERMIT),
        (observation("other-epoch", resource_epoch="epoch-b"), LICENCE),
        (observation("unbound"), None),
    )
}  # fmt: skip


@dataclass
class Kernel:
    """The kernel's checks over what the fixture ``observed_again`` holds."""

    monkeypatch: pytest.MonkeyPatch
    assertions: AssertionWorld
    world: Later = field(default_factory=Later)
    status: Any = field(default_factory=accepted_status)
    corrected: set[str] = field(default_factory=set)
    cited: list[str] = field(default_factory=list)
    closed: bool = False
    restatements: Any = None
    accepted: int = 0  # how many later changes of A came before

    def outcome(self, proposal: Any) -> tuple[str, str] | None:
        """The refusal, or ``None``: it reached the write."""
        held = [self.assertions.chain.ref(ACTIVATION), self.assertions.chain.held(ACTIVATION).body]
        assert held[0] == held[1]["artifact"]
        conn = FirstChange(self.world.staged, {
            "SELECT DISTINCT source_record_id": [(PERMIT,), (LICENCE,)],
            "FROM engine_p2.support_attachment": [(name,) for name in self.cited],
            "FROM engine_p2.assertion_closure": [(1,)] if self.closed else [],
        })  # fmt: skip
        for later in range(self.accepted):
            conn.accept("A", (("A", 2 + later), ("B", 2)))
        patch = self.monkeypatch.setattr
        for module in (attachments, owners):
            patch(
                module,
                "read_accepted_assertion",
                lambda _, t, name: self.status if name == self.status.identity else None,
            )
        patch(
            attachments,
            "read_attachments",
            lambda _, t, record: tuple(
                Attachment(f"bound-{n}", n, f"batch-{n}", "A", 2)
                for n, (_, of) in RECORDED.items()
                if of == record
            ),
        )
        patch(
            attachments,
            "read_observation",
            lambda _, t, name: ("A", RECORDED[name][0]) if name in RECORDED else None,
        )
        patch(
            attachments,
            "read_corrections",
            lambda _, t, names: tuple(("later", n) for n in names if n in self.corrected),
        )
        validators = support_act(self.assertions, self.restatements)._validators
        try:
            go_through(self.monkeypatch, conn, proposal, validators, NOW)
        except Reached:
            return None
        except CommitRefusal as refusal:
            return refusal.disposition, refusal.code
        raise AssertionError("neither refused nor let through")


@pytest.fixture
def kernel(monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld) -> Kernel:
    return Kernel(monkeypatch, assertions)


@pytest.mark.parametrize("before", [0, 1, 2])
def test_the_kernel_lets_each_later_change_through(kernel: Kernel, before: int) -> None:
    kernel.accepted, base = before, 2 + before
    again = attach(kernel.world, kernel.assertions, kernel.status, "again", base=base)
    assert kernel.outcome(again) is None
    kernel.world = Later()
    one = later_status(kernel.world, kernel.assertions, "later", base, value=native_status("F"))
    assert kernel.outcome(one) is None


def test_the_kernel_refuses_a_base_that_leaves_out_the_other_scope(kernel: Kernel) -> None:
    """The first change was one group over A and B, so nothing of A holds without B:2."""
    torn = ("invalid", "inconsistent_knowledge_vector")
    kernel.monkeypatch.setattr(support_attachments, "BESIDE", ("B", 1))
    assert kernel.outcome(attach(kernel.world, kernel.assertions, kernel.status, "again")) == torn
    kernel.monkeypatch.undo()
    kernel.world = Later()
    future = attach(kernel.world, kernel.assertions, kernel.status, "again", base=3)
    assert kernel.outcome(future) == torn


@pytest.mark.parametrize(
    ("name", "refusal"),
    [
        ("other-epoch", ("invalid", "observation_of_another_record")),
        ("unbound", ("invalid", "reference_unresolved")),
        ("nowhere", ("invalid", "reference_unresolved")),
        ("changed", ("unavailable", "restatement_unknown")),
        (FIRST, ("conflict", "observation_already_cited")),
        ("again", None),
    ],
)
def test_what_the_database_tests_expect_of_each_observation(
    kernel: Kernel, name: str, refusal: Any
) -> None:
    proposal = attach(kernel.world, kernel.assertions, kernel.status, name)
    assert kernel.outcome(proposal) == refusal


@pytest.mark.parametrize(
    ("answer", "refusal"),
    [
        (False, ("invalid", "meaning_not_restated")),
        (None, ("unavailable", "restatement_unknown")),
        ("yes", ("unavailable", "restatement_unknown")),
        (True, None),
    ],
)
def test_what_the_database_tests_expect_of_an_owner_of_restatements(
    kernel: Kernel, answer: Any, refusal: Any
) -> None:
    kernel.restatements = SimpleNamespace(restates=lambda *_: answer)
    proposal = attach(kernel.world, kernel.assertions, kernel.status, "changed")
    assert kernel.outcome(proposal) == refusal


def test_what_the_database_tests_expect_once_something_changed(kernel: Kernel) -> None:
    def refusal(*names: str, **state: Any) -> Any:
        kernel.world = Later()
        for member, value in state.items():
            setattr(kernel, member, value)
        base = 2 + kernel.accepted
        return kernel.outcome(attach(kernel.world, kernel.assertions, kernel.status, *names,
                                     base=base))  # fmt: skip

    assert refusal("again", corrected={"again"}) == ("stale", "observation_corrected")
    assert refusal("once-more") is None
    cited = ("conflict", "observation_already_cited")
    assert refusal("once-more", accepted=1, cited=["once-more"]) == cited
    assert refusal("again", corrected=set(), closed=True) == ("stale", "assertion_closed")


@pytest.mark.parametrize("change", [{"digest": "0" * 64}, {"version": "2"}, {"kind": "Assertion"}])
def test_another_record_of_the_assertion_resolves_nowhere(
    kernel: Kernel, change: dict[str, str]
) -> None:
    ref = kernel.status.ref.to_json() | change
    proposal = attach(kernel.world, kernel.assertions, kernel.status,
                      items=lambda lineage: [attachment(ref, ["again"], lineage)])  # fmt: skip
    assert kernel.outcome(proposal) == ("invalid", "reference_unresolved")


def test_the_act_may_write_each_later_change(assertions: AssertionWorld) -> None:
    """Its activation is eligible with B only read, its content cites that one and no other, and
    it stores under the one registered retention policy."""
    ref, world = assertions.chain.ref(ACTIVATION), Later()
    proposal = attach(world, assertions, accepted_status(), "again")
    act = Act(assertions.chain.realm, TENANT, proposal.owning_scopes, assertions.handler().effect,
              NOW, proposal.read_only_scopes)  # fmt: skip
    assert proposal.read_only_scopes == ("B",)
    connection: Any = FakeConnection()
    assert assertions.chain.check().require_current(connection, ref, act)
    content = change_content(FirstChange(world.staged, {}), proposal, ContentLimits())  # type: ignore[arg-type]
    assert content.others == (CATEGORY,) and content.assertions == {}
    _require_writable(content, proposal, {}, {CATEGORY: [ref]})
    assert _retention_id(proposal) == "scenario-retention"
    world = Later()
    later = later_status(world, assertions, "later")
    content = change_content(FirstChange(world.staged, {}), later, ContentLimits())  # type: ignore[arg-type]
    assert content.others == ()
    named = {"effect-later": AssertionIdentity("later", "1")}
    _require_writable(content, later, named)


def test_what_the_owner_writes_of_an_attachment_is_what_it_reads(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld
) -> None:
    """Each row by the columns of the pinned storage SQL, then read back as PostgreSQL would
    answer. That it does is shown only by the database tests."""
    world, status, written = Later(), accepted_status(), dict[str, dict[str, Any]]()
    proposal = attach(world, assertions, status, "again")
    (item,) = world.content().items
    ddl = (REPO_ROOT / "engine/database/storage/sql/engine_storage.sql").read_text("utf-8")

    def execute(query: bytes, params: Any = ()) -> Any:
        text = query.decode()
        if text.startswith("INSERT"):
            found = re.match(r"INSERT INTO engine_p2\.(\w+) \(([^)]*)\)", text)
            assert found is not None and text.count("%s") == len(params)
            table, columns = found[1], found[2].split(", ")
            stated = ddl.split(f"CREATE TABLE engine_p2.{table} (")[1].split("PRIMARY KEY")[0]
            assert all(re.search(rf"\b{column} [\w.]+ NOT NULL", stated) for column in columns)
            assert stated.count("NOT NULL") == len(columns)
            written[table] = dict(zip(columns, params, strict=True))
        return SimpleNamespace(fetchone=lambda: (NOW,))

    ref = item.body["artifact"]
    monkeypatch.setattr(attachment_rows, "store_artifact", lambda *_, **__: ref)
    monkeypatch.setattr(attachment_rows, "accept_artifact", lambda *_: ("A", 3))
    conn: Any = SimpleNamespace(execute=execute)
    attachment_rows.SupportRows().write(conn, dict(item.body), ("A", 3), proposal)
    row, observed = written["support_attachment"], written["support_observation"]
    names = ("scope_id", "attachment_id", "version")
    assert [row[n] for n in names] == [observed[n] for n in names]
    found = attachment_rows._attached((
        row["scope_id"], row["knowledge_sequence"], row["assertion_id"], row["assertion_version"],
        plain(item.body), ref["digest"], observed["observation_id"], "group", ref["id"],
        ref["version"], None,
    ))  # fmt: skip
    assert (found.assertion, found.observations) == (status.ref, ("again",))
    assert (found.scope_id, found.sequence) == ("A", 3)


@pytest.mark.parametrize("lineage", [
    {"edges": []}, {"edges": [], "unknown_influence_reason": "labels not recorded"},
])  # fmt: skip
def test_a_change_with_a_lineage_of_its_own_reaches_the_act(
    kernel: Kernel, lineage: dict[str, Any]
) -> None:
    """``test_claims_pg`` commits such changes; what their manifest says is judged by the act."""
    proposal = attach(
        kernel.world, kernel.assertions, kernel.status, "again", name="own", lineage=lineage
    )
    named = proposal.references["lineage_manifest"]
    assert named.id == "lineage-own"
    (item,) = kernel.world.content().items
    assert item.body["dependency_manifest_ref"] == named.to_json()
    assert kernel.outcome(proposal) is None
