"""Relation plans accepted by the one act on PostgreSQL: with their effect, in its commit, kept as
they were and told with their change. Synthetic fixture state only."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentHandlers
from engine.codec import VersionRef
from engine.content_inspection import AcceptedContent, StoredContent
from engine.normalization import database_clock
from engine.reconciliation import SupportReferences
from engine.relation_planning import Plan, RelationHandler, RelationPlans, RelationRows
from engine.semantic_acceptance import (
    AssertionIdentity,
    SemanticAcceptance,
    StoredAssertions,
    StoredHandles,
)
from engine.semantic_eligibility import PredicateOwners, StoredControls
from tests.support.canonical_commits import (
    TENANT,
    CommitWorld,
    FixtureUse,
    available_witness,
    gates,
)
from tests.support.canonical_content import content_validator, sealed
from tests.support.relation_planning import journey_plan, journey_plans
from tests.support.release_holds import NO_HOLDS
from tests.support.semantic_acceptance import UNTIL
from tests.support.semantic_eligibility import RELATION, AssertionWorld
from tests.support.support_attachments import RESOLVER, later_change

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection]
HANDLER = VersionRef("ContentHandler", "relation-plans", "1", "d" * 64)
ROWS = ("assertion_version", "accepted_artifact", "commit_group")
OWNERS = PredicateOwners(AssertionWorld.owners() | {(RELATION["predicate"]["id"], "1"): "A"})


def act_over(
    assertions: AssertionWorld, plans: RelationPlans, **changes: Any
) -> SemanticAcceptance:
    """The one act with the plans' handler and rows installed."""
    own = RelationHandler(HANDLER, plans, assertions.chain.realm, changes.get("owners", OWNERS))
    handlers = ContentHandlers().with_handler(assertions.handler(predicates=OWNERS))
    validator = content_validator(
        handlers.with_handler(own),
        native_references=SupportReferences(RESOLVER, StoredHandles(RESOLVER)),
        record_references=StoredAssertions(),
    )
    return SemanticAcceptance(validator, gates(), changes.get("rows", (RelationRows(),)))


def holding(conn: Any, assertions: AssertionWorld, name: str, effects: Any, *plans: Any) -> Any:
    return later_change(conn, assertions, "assertion_effects", lambda _: effects, 2, name,
                        beside={"relation_plans": [copy.deepcopy(p) for p in plans]})  # fmt: skip


def rows(conn: Any) -> dict[str, int]:
    found = {t: CommitWorld(conn).count(f"engine_p2.{t}") for t in ROWS}
    conn.rollback()
    return found


def names(plan: Plan) -> dict[str, AssertionIdentity]:
    return {plan.body()["effect"]["effect_id"]: AssertionIdentity(f"edge-{plan.plan_id}", "1")}


@pytest.fixture
def conn(support_scopes: Connect) -> Any:
    return support_scopes()


def test_a_plan_is_accepted_with_its_effect_and_told_with_its_change(
    conn: Any, assertions: AssertionWorld
) -> None:
    plans = journey_plans(assertions)
    plan = journey_plan(plans, assertions, "edge", UNTIL)
    body, before = plan.body(), rows(conn)
    act = act_over(assertions, plans)
    proposal = holding(conn, assertions, "edge", [body["effect"]], body)
    accepted = act.commit(conn, proposal, names(plan), tenant_id=TENANT)
    (edge,) = accepted.assertions
    assert edge.envelope()["proposal"]["approved_join_ref"] == body["join_contract_ref"]
    assert rows(conn) == before | {
        "assertion_version": before["assertion_version"] + 1,
        "accepted_artifact": before["accepted_artifact"] + 2,
        "commit_group": before["commit_group"] + 1,
    }  # fmt: skip
    stored = conn.execute(
        b"SELECT a.body, a.producer, c.scope_id, c.knowledge_sequence"
        b" FROM engine_p2.accepted_artifact c"
        b" JOIN engine_p2.artifact_version a USING (scope_id, kind, artifact_id, version)"
        b" WHERE c.kind = 'RelationPlan'"
    ).fetchall()
    conn.rollback()
    assert stored == [(body, "engine.relation_planning", "A", 3)]
    replayed = act.commit(conn, proposal, names(plan), tenant_id=TENANT)
    assert replayed.acceptance.replayed

    reader = AcceptedContent(StoredContent(), FixtureUse(), StoredControls(available_witness, None),
                             NO_HOLDS)  # type: ignore[arg-type]  # fmt: skip
    found = reader.reading(conn, TENANT, database_clock(conn)).commit("group-edge")
    conn.rollback()
    assert found.whole and found.change.plans == (("RelationPlan", plan.plan_id, "1"),)
    assert found.body["relation_plans"] == [body]


def _refused(conn: Any, act: Any, proposal: Any, named: Any) -> tuple[str, str]:
    before = rows(conn)
    with pytest.raises(CommitRefusal) as caught:
        act.commit(conn, proposal, named, tenant_id=TENANT)
    assert rows(conn) == before
    return caught.value.disposition, caught.value.code


def test_what_is_not_exactly_a_standing_plan_is_not_accepted(
    conn: Any, assertions: AssertionWorld
) -> None:
    plans = journey_plans(assertions)
    plan = journey_plan(plans, assertions, "edge", UNTIL)
    body, named, act = plan.body(), names(plan), act_over(assertions, plans)
    effect = body["effect"]

    def said(name: str, effects: Any, *held: Any) -> tuple[str, str]:
        return _refused(conn, act, holding(conn, assertions, name, effects, *held), named)

    invented = sealed("RelationPlan", "invented",
                      {k: v for k, v in body.items() if k != "artifact"})  # fmt: skip
    assert said("invented", [effect], invented) == ("invalid", "plan_unrecorded")
    other = effect | {"output_grain": "another"}
    assert said("differs", [other], body) == ("invalid", "plan_effect_differs")

    contracts: Any = plans.contracts
    pairs: Any = plans.observations
    standing = holding(conn, assertions, "standing", [effect], body)
    ((key, facts),) = pairs.pairs.items()
    pairs.pairs[key] = replace(facts, complete=None)
    assert _refused(conn, act, standing, named) == ("stale", "plan_no_longer_supported")
    pairs.pairs[key] = facts
    contracts.current = ConnectionError("synthetic")
    assert _refused(conn, act, standing, named) == ("unavailable", "join_contract_unknown")
    contracts.current = None
    nobody = act_over(assertions, plans, owners=PredicateOwners({}))
    assert _refused(conn, nobody, standing, named) == (
        "unavailable", "predicate_owner_unregistered"
    )  # fmt: skip
    journey_plan(plans, assertions, "later", UNTIL)  # about the same question
    assert _refused(conn, act, standing, named) == ("conflict", "plan_superseded")


def test_rows_that_differ_from_the_plan_refuse_the_whole_change(
    conn: Any, assertions: AssertionWorld
) -> None:
    """The act compares what was written before it commits."""
    plans = journey_plans(assertions)
    plan = journey_plan(plans, assertions, "edge", UNTIL)
    body = plan.body()

    class Forgetful(RelationRows):
        def write(self, *_: Any) -> None:
            return None

    act = act_over(assertions, plans, rows=(Forgetful(),))
    proposal = holding(conn, assertions, "edge", [body["effect"]], body)
    assert _refused(conn, act, proposal, names(plan)) == ("unavailable", "plan_rows_differ")
