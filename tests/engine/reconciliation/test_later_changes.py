"""Every later change the database tests commit, as far as it goes without a database: it decodes,
its content assembles and its real handler takes it. A case that is itself wrong fails here, not
first on a server."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_content import ContentContext, ContentLimits, assemble, effect_key
from engine.codec import owner_digest
from engine.reconciliation import CATEGORY
from tests.support.accepted_questions import QuestionWorld
from tests.support.canonical_commits import TENANT
from tests.support.change_cases import Staging
from tests.support.semantic_acceptance import UNTIL
from tests.support.semantic_eligibility import STATUS, AssertionWorld, FakeConnection
from tests.support.support_attachments import (
    accepted_status,
    attach,
    later_status,
    native_status,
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
        return "the-first-change", 2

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
    assert union.base_snapshot == proposal.input_vector == (("A", 2),)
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


def test_the_reader_judges_what_these_changes_state_as_current(assertions: AssertionWorld) -> None:
    """The uses of the fixture are dated: the database's clock is the real one."""
    world = Later()
    proposal = attach(world, assertions, accepted_status(), "again")
    uses = [b for p in proposal.participants for b in p.bindings if b["gate_act"] == "derive"]
    uses.append(assertions.standing_assertion(STATUS, UNTIL)["current_policy_binding"])
    reader = QuestionWorld().reader()
    for use in uses:
        assert reader._uses(FakeConnection(), TENANT, NOW, True).stands(use, ["A"]) is True  # type: ignore[arg-type]
    assert len(uses) == 2
