"""Recorded plans: what the owner of the records may answer, who a plan belongs to, what takes its
place, and whether it still stands."""

from __future__ import annotations

import threading
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.interpreter import JoinRecord
from engine.relation_planning import FRAME_MAX, Key, PairFacts, Plan, Use
from engine.semantic_proposals import ProposalRefusal
from tests.support.relation_planning import LICENCE, UNKNOWN_EXTENT, PlanWorld, derive_use, entity
from tests.support.semantic_knowledge import OTHER, REALM, TENANT
from tests.support.semantic_proposals import unshared

NOW = datetime(2026, 11, 20, tzinfo=UTC)


def refused(act: Any) -> tuple[str, str]:
    with pytest.raises(ProposalRefusal) as caught:
        act()
    return caught.value.kind, caught.value.code


def _raising() -> Any:
    raise ConnectionError("synthetic")


class _Raises(Mapping[str, Any]):
    """A mapping whose members cannot be read."""

    def __getitem__(self, name: str) -> Any:
        raise RuntimeError("synthetic")

    def __iter__(self) -> Any:
        raise RuntimeError("synthetic")

    def __len__(self) -> int:
        return 2


def _faulty(facts: PairFacts) -> dict[str, Any]:
    """Every answer that is not one about this pair, by what is wrong with it."""
    left, key = facts.left, facts.left.keys[0]
    record = facts.lefts[0]
    other = replace(left, subject=LICENCE, type_id="sites/License")
    use = dict(facts.uses[0].binding)
    return {
        "nothing": None,
        "truthy": True,
        "a_mapping": {"left": left},
        "another_subject": replace(facts, left=other),
        "no_keys": replace(facts, left=replace(left, keys=())),
        "two_keys": replace(facts, left=replace(left, keys=(key, key))),
        "a_key_of_another_type": replace(facts, left=replace(left, keys=("K1",))),
        "a_key_that_is_no_text": replace(facts, left=replace(left, keys=(replace(key, value=1),))),
        "a_basis_nobody_knows": replace(
            facts,
            left=replace(left, keys=(Key("K1", "n", "i", "sure"),)),  # type: ignore[arg-type]
        ),
        "not_in_its_frame": replace(facts, lefts=()),
        "another_key_in_its_frame": replace(facts, lefts=(JoinRecord(record.subject, ("K9",)),)),
        "a_frame_of_other_keys": replace(
            facts, lefts=(record, JoinRecord("entity:x", ("K1", "K1")))
        ),
        "a_record_twice": replace(facts, lefts=(record, record)),
        "a_frame_that_is_a_list": replace(facts, lefts=[record]),
        "complete_as_a_word": replace(facts, complete="yes"),
        "conditions_as_a_number": replace(facts, conditions=1),
        "a_time_nobody_knows": replace(facts, temporal="about then"),
        "no_use": replace(facts, uses=()),
        "a_use_of_no_scope": replace(facts, uses=(Use(None, use),)),  # type: ignore[arg-type]
        "a_use_that_is_no_mapping": replace(facts, uses=(Use("A", object()),)),  # type: ignore[arg-type]
        "a_use_that_is_no_binding": replace(facts, uses=(Use("A", {"gate_act": "derive"}),)),
        "a_use_that_is_no_json": replace(facts, uses=(Use("A", {**use, "a": {1}}),)),
        "a_type_its_subject_denies": replace(facts, left=replace(left, type_id="sites/License")),
        "a_version_its_subject_denies": replace(facts, left=replace(left, type_version="2")),
        "a_subject_of_no_text": replace(
            facts, left=replace(left, subject={"kind": [], "id": {}})
        ),
        "a_subject_that_raises": replace(facts, left=replace(left, subject=_Raises())),
        "a_basis_that_has_no_hash": replace(
            facts, left=replace(left, keys=(replace(key, basis=[]),))
        ),
        "half_a_character": replace(
            facts, lefts=(record, JoinRecord("entity:\ud800", ("K7",))),
            rights=(*facts.rights, JoinRecord("entity:x", ("K7",))),
        ),
        "a_time_that_is_none": replace(facts, extent={"shape": "point"}),
        "a_time_that_is_a_word": replace(facts, extent="yesterday"),  # type: ignore[arg-type]
    }  # fmt: skip


FAULTS = (
    "nothing", "truthy", "a_mapping", "another_subject", "no_keys", "two_keys",
    "a_key_of_another_type", "a_key_that_is_no_text", "a_basis_nobody_knows", "not_in_its_frame",
    "another_key_in_its_frame", "a_frame_of_other_keys", "a_record_twice",
    "a_frame_that_is_a_list", "complete_as_a_word", "conditions_as_a_number",
    "a_time_nobody_knows", "no_use", "a_use_of_no_scope", "a_use_that_is_no_mapping",
    "a_use_that_is_no_binding", "a_use_that_is_no_json", "a_type_its_subject_denies",
    "a_version_its_subject_denies", "a_subject_of_no_text", "a_subject_that_raises",
    "a_basis_that_has_no_hash", "half_a_character", "a_time_that_is_none", "a_time_that_is_a_word",
)  # fmt: skip


@pytest.mark.parametrize("fault", FAULTS)
def test_an_answer_that_is_not_about_the_pair_says_nothing(planning: PlanWorld, fault: str) -> None:
    contract = planning.contract()
    answer = _faulty(planning.facts(contract))[fault]
    planning.pairs.answers = lambda: answer
    assert refused(lambda: planning.create(planning.body(contract))) == (
        "unavailable", "pair_facts_unknown"
    )  # fmt: skip
    assert planning.plans.plans(REALM, tenant_id=TENANT) == ()


def test_every_faulty_answer_is_tried(planning: PlanWorld) -> None:
    assert tuple(_faulty(planning.facts(planning.contract()))) == FAULTS


def test_an_owner_that_raises_or_is_not_connected_says_nothing(planning: PlanWorld) -> None:
    body = planning.body(planning.contract())
    unknown = ("unavailable", "pair_facts_unknown")
    planning.pairs.answers = _raising
    assert refused(lambda: planning.create(body)) == unknown
    planning.plans.observations = None
    assert refused(lambda: planning.create(body)) == unknown


def test_a_frame_beyond_the_limit_is_refused_and_one_at_it_is_judged(planning: PlanWorld) -> None:
    contract = planning.contract()
    facts = planning.facts(contract)
    more = tuple(JoinRecord(f"entity:o{i}", (f"k{i}",)) for i in range(FRAME_MAX - 2))
    planning.pairs.add(replace(facts, lefts=(*facts.lefts, *more)))
    assert planning.create(planning.body(contract)).body()["decision"] == "supported"
    planning.pairs.add(replace(facts, lefts=(*facts.lefts, *more, JoinRecord("entity:x", ("x",)))))
    assert refused(lambda: planning.create(planning.body(contract)))[1] == "pair_facts_unknown"


@pytest.mark.parametrize("answer", [False, None, 1, "yes"])
def test_records_that_may_not_be_used_are_refused_as_unknown(
    planning: PlanWorld, answer: Any
) -> None:
    """Withheld and unknown are one answer, and nothing is recorded."""
    contract = planning.contract()
    planning.facts(contract)
    planning.may_use = answer
    assert refused(lambda: planning.create(planning.body(contract))) == (
        "unavailable", "pair_facts_unknown"
    )  # fmt: skip
    assert planning.plans.plans(REALM, tenant_id=TENANT) == ()


def test_a_plan_is_its_own_tenants_alone(planning: PlanWorld) -> None:
    plan = planning.planned()
    plans = planning.plans
    assert plans.plan(REALM, plan.plan_id, tenant_id=TENANT) == plan
    assert plans.recorded(REALM, plan.ref, tenant_id=TENANT) == plan
    assert plans.plan(REALM, plan.plan_id, tenant_id=OTHER) is None
    assert plans.recorded(REALM, plan.ref, tenant_id=OTHER) is None
    assert plans.plans(REALM, tenant_id=OTHER) == ()
    body = plan.body()
    assert refused(lambda: planning.create(body, tenant=OTHER)) == (
        "invalid", "join_contract_unresolved"
    )  # fmt: skip


@pytest.mark.parametrize("member", ["digest", "version", "id", "kind"])
def test_a_plan_is_named_exactly_or_not_at_all(planning: PlanWorld, member: str) -> None:
    wrong = dict(planning.planned().ref) | {member: "f" * 64}
    assert planning.plans.recorded(REALM, wrong, tenant_id=TENANT) is None


def test_a_contract_is_resolved_exactly(planning: PlanWorld) -> None:
    contract = planning.contract()
    planning.facts(contract)
    for member, value in (("digest", "f" * 64), ("id", "another"), ("version", "2")):
        body = planning.body(contract)
        body["join_contract_ref"][member] = value
        assert refused(lambda b=body: planning.create(b)) == ("invalid", "join_contract_unresolved")  # type: ignore[misc]


def test_a_later_plan_about_the_same_question_takes_the_place_of_the_earlier(
    planning: PlanWorld,
) -> None:
    contract = planning.contract()
    facts = planning.facts(contract)
    body = planning.with_effect(planning.body(contract))
    first = planning.create(body)
    other = planning.facts(contract, entity("P2", "Permit"))
    assert other.left != facts.left
    beside = planning.create(planning.body(contract, entity("P2", "Permit")))
    planning.pairs.add(replace(facts, complete=None))
    second = planning.create(body)

    def now(plan: Plan) -> Plan:
        found = planning.plans.plan(REALM, plan.plan_id, tenant_id=TENANT)
        assert found is not None
        return found

    assert (now(first).state.lifecycle, second.state.lifecycle) == ("superseded", "abstained")
    assert now(beside).state.lifecycle == "supported"
    assert now(first).body() == first.body()  # what it said is kept
    (_, event) = now(first).state.events
    assert (event.action, event.before, event.after) == ("superseded", first.ref, second.ref)
    assert refused(lambda: planning.require_current(now(first), NOW)) == (
        "conflict", "plan_superseded"
    )  # fmt: skip


def test_an_applied_plan_stays_applied_when_a_later_one_is_made(planning: PlanWorld) -> None:
    first = planning.planned()
    receipt = {"kind": "CommitGroupReceipt", "id": "r", "version": "1", "digest": "e" * 64}
    for _ in range(2):  # said again, it changes nothing
        planning.plans.mark_applied(REALM, first, receipt, "applier", NOW)
    contract = first.body()["join_contract_ref"]
    later = planning.create(first.body())
    found = planning.plans.plan(REALM, first.plan_id, tenant_id=TENANT)
    assert found is not None and later.body()["join_contract_ref"] == contract
    assert [e.action for e in found.state.events] == ["created", "applied"]
    assert (found.state.lifecycle, later.state.lifecycle) == ("applied", "supported")


def test_two_extents_that_differ_in_their_words_are_one_question(planning: PlanWorld) -> None:
    first = planning.planned()
    body = first.body() | {"effect": None}
    later = planning.create(body | {"valid_extent": UNKNOWN_EXTENT | {"uncertainty_reason": "x"}})
    found = planning.plans.plan(REALM, first.plan_id, tenant_id=TENANT)
    assert found is not None
    assert (found.state.lifecycle, later.state.lifecycle) == ("superseded", "supported")


def test_two_creations_at_once_leave_one_plan_standing(planning: PlanWorld) -> None:
    """Whichever comes last stands, and the other knows it."""
    contract = planning.contract()
    planning.facts(contract)
    body, count = planning.with_effect(planning.body(contract)), 6
    start = threading.Barrier(count)

    def create(number: int) -> Plan:
        start.wait(timeout=30)
        return planning.plans.create(
            REALM, unshared(body), tenant_id=TENANT, actor="author", command_id=f"at-once-{number}",
            now=NOW, may_use=lambda uses, nodes: True,
        )  # fmt: skip

    with ThreadPoolExecutor(count) as pool:
        made = list(pool.map(create, range(count)))
    states = [p.state.lifecycle for p in planning.plans.plans(REALM, tenant_id=TENANT)]
    assert sorted(states) == ["superseded"] * (count - 1) + ["supported"]
    assert len({p.plan_id for p in made}) == count


def test_a_predicate_that_changed_since_makes_a_plan_stale(planning: PlanWorld) -> None:
    """The request is not at fault: what the plan rests on has moved."""
    plan = planning.planned()

    class Signatures:
        def conforms(self, *_: Any) -> bool:
            return False

    planning.plans.signatures = Signatures()
    assert refused(lambda: planning.require_current(plan, NOW)) == (
        "stale", "plan_no_longer_supported"
    )  # fmt: skip


def test_plans_are_listed_latest_first(planning: PlanWorld) -> None:
    first = planning.planned()
    contract = planning.contract("License")
    planning.facts(contract, LICENCE)
    second = planning.create(planning.body(contract, LICENCE))
    listed = planning.plans.plans(REALM, tenant_id=TENANT)
    assert [p.plan_id for p in listed] == [second.plan_id, first.plan_id]


def test_a_plan_stands_only_while_every_check_still_supports_it(planning: PlanWorld) -> None:
    contract = planning.contract()
    facts = planning.facts(contract)
    plan = planning.create(planning.with_effect(planning.body(contract)))
    stands = lambda: planning.require_current(plan, NOW)  # noqa: E731
    assert stands() == plan.body()
    planning.pairs.add(replace(facts, complete=False))
    assert refused(stands) == ("stale", "plan_no_longer_supported")
    planning.pairs.answers = lambda: None
    assert refused(stands) == ("unavailable", "pair_facts_unknown")


def test_a_plan_does_not_outlive_its_contract(planning: PlanWorld) -> None:
    """The contract's owner no longer vouches for it, or cannot say."""
    plan = planning.planned()
    references = planning.proposals.references
    assert planning.plans.contract_current(REALM, plan, NOW) is True
    references.unknown = True
    assert planning.plans.contract_current(REALM, plan, NOW) is None
    assert refused(lambda: planning.require_current(plan, NOW))[0] == "unavailable"
    references.unknown = False
    references.admitted.clear()
    assert planning.plans.contract_current(REALM, plan, NOW) is False
    assert refused(lambda: planning.require_current(plan, NOW)) == (
        "stale", "join_contract_unresolved"
    )  # fmt: skip


def test_only_a_supported_plan_stands(planning: PlanWorld) -> None:
    plan = planning.planned(complete=None)
    assert refused(lambda: planning.require_current(plan, NOW)) == (
        "conflict", "plan_abstained"
    )  # fmt: skip


def test_the_uses_of_a_plan_are_those_its_facts_were_read_under(planning: PlanWorld) -> None:
    use = derive_use()
    plan = planning.planned(uses=(use,))
    (kept,) = plan.uses
    use.binding["current_policy_epoch_at_gate"] = 99  # type: ignore[index]
    assert kept.scope_id == "A" and kept.binding["current_policy_epoch_at_gate"] == 3
    kinds = {kind for kind, _, _ in plan.nodes}
    assert kinds == {"entity_anchor", "ApprovedJoinContract", "C201.NativeObservationV2"}
