"""D202 scenario R05: what the constraint checks say of a pair, and each way a supported association
stops being one (synthetic contract evidence only)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.interpreter import JoinRecord
from engine.relation_planning import APART, CODES, PairFacts, decide, subject_name
from tests.support.relation_planning import (
    AT_SITE,
    CANDIDATE,
    LICENCE,
    PERMIT,
    SITE,
    UNKNOWN_EXTENT,
    PlanWorld,
    entity,
    plan_world,
    record_contract,
    verdicts,
)
from tests.support.semantic_knowledge import REALM, TENANT

Change = Callable[[PairFacts], PairFacts]


def test_the_two_supported_edges_of_r05_and_its_candidate(planning: PlanWorld) -> None:
    """Two supported associations with a shared site, no identity, and ``U`` a candidate only."""
    permits, licences = planning.contract(), planning.contract("License")
    edges = []
    for contract, left in ((permits, PERMIT), (licences, LICENCE)):
        planning.facts(contract, left)
        edges.append(planning.create(planning.with_effect(planning.body(contract, left))))
    alike = planning.facts(permits, PERMIT, CANDIDATE)
    planning.pairs.add(with_key(alike, "right", basis="approximate"))
    candidate = planning.create(planning.with_effect(planning.body(permits, PERMIT, CANDIDATE)))

    paths = [(p.body()["left"]["id"], p.body()["predicate"]["id"], p.body()["right"]["id"])
             for p in edges]  # fmt: skip
    assert paths == [("P", AT_SITE["id"], "Z"), ("L", AT_SITE["id"], "Z")]
    assert [p.body()["decision"] for p in edges] == ["supported", "supported"]
    assert candidate.body()["decision"] == "candidate" and candidate.body()["effect"] is None
    assert all(p.body()["identity_claim"] is False for p in (*edges, candidate))


def test_every_check_is_stated_with_its_reason_and_what_it_rests_on(planning: PlanWorld) -> None:
    plan = planning.planned()
    body = plan.body()
    assert [c["code"] for c in body["checks"]] == list(CODES)
    assert set(verdicts(plan).values()) == {"pass"}
    contract = {k: body["join_contract_ref"][k] for k in ("kind", "id", "version", "digest")}
    for check in body["checks"]:
        assert check["reason"] and check["evidence_refs"][0] == contract
    (time,) = [c for c in body["checks"] if c["code"] == "valid_time"]
    assert time["evidence_refs"][1:] == body["evidence_refs"]


def with_key(facts: PairFacts, side: str, **changes: Any) -> PairFacts:
    """``facts`` with one member of the ``side``'s key changed, in the frame too."""
    operand = getattr(facts, side)
    keys = (replace(operand.keys[0], **changes),)
    frame = tuple(replace(r, key=(keys[0].value,)) for r in getattr(facts, f"{side}s"))
    return replace(facts, **{side: replace(operand, keys=keys), f"{side}s": frame})


def _key(side: str, **changes: Any) -> Change:
    return lambda facts: with_key(facts, side, **changes)


def _facts(**changes: Any) -> Change:
    return lambda facts: replace(facts, **changes)


def _operand(side: str, **changes: Any) -> Change:
    return lambda facts: replace(facts, **{side: replace(getattr(facts, side), **changes)})


def _also(side: str, *keys: str | None) -> Change:
    """Other records of the frame, with these keys."""

    def change(facts: PairFacts) -> PairFacts:
        more = tuple(JoinRecord(f"entity:other-{i}", (k,)) for i, k in enumerate(keys))
        return replace(facts, **{side: (*getattr(facts, side), *more)})

    return change


CASES = [
    # change, check, its verdict, the decision
    (_key("right", basis="approximate"), "key_authority", "fail", "candidate"),
    (_key("left", basis="reused"), "key_authority", "fail", "candidate"),
    (_key("left", issuer="another"), "key_authority", "fail", "candidate"),
    (_key("right", namespace="another"), "key_authority", "fail", "candidate"),
    (_key("left", basis="unknown"), "key_authority", "unknown", "abstained"),
    (_key("right", value="K2"), "key_equality", "fail", "contradicted"),
    (_key("right", value=None), "key_equality", "unknown", "abstained"),
    (_facts(conditions=False), "contract_conditions", "fail", "contradicted"),
    (_facts(conditions=None), "contract_conditions", "unknown", "abstained"),
    (_facts(complete=None), "frame_complete", "unknown", "abstained"),
    (_facts(complete=False), "frame_complete", "unknown", "abstained"),
    (_facts(temporal="unknown"), "valid_time", "unknown", "abstained"),
    (_facts(temporal=APART), "valid_time", "fail", "contradicted"),
    (_facts(extent=None), "valid_time", "unknown", "abstained"),
    (_operand("left", grain="one building"), "operand_grain", "fail", "candidate"),
    (_operand("right", grain="one building"), "operand_grain", "fail", "candidate"),
    (_operand("left", type_id="sites/License", subject=entity("P", "License")), "endpoint_types",
     "fail", "candidate"),
    (_operand("right", type_id="sites/Address", subject=entity("Z", "Address")), "endpoint_types",
     "fail", "candidate"),
    (_operand("right", subject=SITE | {"identity_scope": "x"}), "endpoint_types", "fail",
     "candidate"),
    (_operand("left", evidence=frozenset()), "required_evidence", "fail", "candidate"),
    (_operand("right", evidence=frozenset()), "required_evidence", "fail", "candidate"),
    (_also("lefts", "K1"), "cardinality", "unknown", "abstained"),
    (_also("lefts", None), "cardinality", "unknown", "abstained"),
]  # fmt: skip


@pytest.mark.parametrize(("change", "code", "verdict", "decision"), CASES)
def test_one_thing_wrong_is_never_supported(
    planning: PlanWorld, change: Change, code: str, verdict: str, decision: str
) -> None:
    contract = planning.contract()
    planning.pairs.add(change(planning.facts(contract)))
    plan = planning.create(planning.with_effect(planning.body(contract)))
    assert verdicts(plan)[code] == verdict
    assert (plan.body()["decision"], plan.body()["effect"]) == (decision, None)


def test_why_nobody_can_say_the_cardinality_is_told_apart(planning: PlanWorld) -> None:
    """A frame with a keyless record and a frame with a second match are both unknown."""
    contract, reasons = planning.contract(), set[str]()
    for key in (None, "K1"):
        planning.pairs.add(_also("lefts", key)(planning.facts(contract)))
        checks = planning.create(planning.body(contract)).body()["checks"]
        reasons |= {c["reason"] for c in checks if c["code"] == "cardinality"}
    assert reasons == {
        "a record of the frame has no whole key, and the null rule abstains",
        "the frame does not hold this pair, or its ambiguity rule abstains",
    }


def test_keys_that_differ_contradict_only_where_they_identify(planning: PlanWorld) -> None:
    """Two addresses written otherwise say nothing about the two sites."""
    contract = planning.contract()
    facts = with_key(planning.facts(contract), "right", value="Main St.", basis="approximate")
    planning.pairs.add(facts)
    plan = planning.create(planning.body(contract))
    assert (verdicts(plan)["key_equality"], plan.body()["decision"]) == ("unknown", "candidate")


def test_many_matches_are_kept_as_candidates_and_none_is_chosen(planning: PlanWorld) -> None:
    """The contract's ambiguity rule keeps candidates: the pair fails, however it is asked for."""
    rule = planning.rule("ambiguity_rule_ref", "retain", multiple_matches="retain_candidates")
    contract = planning.contract(**rule)
    planning.pairs.add(_also("lefts", "K1")(planning.facts(contract)))
    plan = planning.create(planning.with_effect(planning.body(contract)))
    assert verdicts(plan)["cardinality"] == "fail"
    assert (plan.body()["decision"], plan.body()["effect"]) == ("candidate", None)


def test_an_observation_of_neither_subject_is_not_evidence_of_the_pair(
    planning: PlanWorld,
) -> None:
    contract = planning.contract()
    planning.facts(contract)
    plan = planning.create(planning.body(contract, PERMIT, SITE, "E1", "E0", "E9"))
    assert verdicts(plan)["required_evidence"] == "fail"


def test_evidence_of_one_side_says_nothing_of_the_other(planning: PlanWorld) -> None:
    contract = planning.contract()
    planning.facts(contract)
    for side in ("E1", "E0"):
        plan = planning.create(planning.body(contract, PERMIT, SITE, side))
        assert verdicts(plan)["required_evidence"] == "fail"
        assert plan.body()["decision"] == "candidate"


def test_a_source_record_is_no_object_of_a_predicate_between_entities(
    planning: PlanWorld,
) -> None:
    contract = planning.contract()
    record = {"kind": "source_record", "id": "record-of-Z"}
    facts = planning.facts(contract, PERMIT, record)
    planning.pairs.add(replace(facts, right=replace(facts.right, type_id="sites/Site")))
    plan = planning.create(planning.body(contract, PERMIT, record))
    assert verdicts(plan)["endpoint_types"] == "fail"
    assert plan.body()["decision"] == "candidate"


def test_a_direction_that_the_predicate_does_not_register_is_a_candidate(
    planning: PlanWorld,
) -> None:
    """A site is not ``at_site`` a permit, whatever the two records share."""
    contract = planning.contract("Site", "Permit")
    planning.facts(contract, SITE, PERMIT)
    plan = planning.create(planning.body(contract, SITE, PERMIT))
    assert verdicts(plan)["endpoint_types"] == "fail"
    assert plan.body()["decision"] == "candidate"


def test_a_module_that_is_no_longer_active_registers_no_relation(planning: PlanWorld) -> None:
    contract = planning.contract()
    planning.facts(contract)
    registry = planning.plans.registry
    found = registry.resolve_predicate(REALM, AT_SITE["id"], "1")
    assert found is not None
    answers = iter([replace(found, active=False), None])

    class Registry:
        resolve_type = staticmethod(registry.resolve_type)

        def resolve_predicate(self, *_: Any) -> Any:
            return next(answers)

    planning.plans.registry = Registry()  # type: ignore[assignment]
    inactive, unregistered = (planning.create(planning.body(contract)) for _ in range(2))
    for plan in (inactive, unregistered):
        assert verdicts(plan)["predicate_signature"] == "fail"
        assert plan.body()["decision"] == "candidate"


def _instant(text: str) -> dict[str, Any]:
    return {"domain": "date", "literal": text, "precision": "day", "timezone_basis": None}


def point(text: str) -> dict[str, Any]:
    return {"shape": "point", "lower": _instant(text), "upper": _instant(text),
            "lower_state": "known", "upper_state": "known", "bounds": "closed_point",
            "uncertainty_reason": None}  # fmt: skip


def span(shape: str, start: str) -> dict[str, Any]:
    return {"shape": shape, "lower": _instant(start), "upper": None, "lower_state": "known",
            "upper_state": "unbounded", "bounds": "[)", "uncertainty_reason": None}  # fmt: skip


START, END = {"start_selector": "/fields/issued"}, {"end_selector": "/fields/expires"}
DAY = "2026-01-02"
MODES = {  # the members of the contract's rule, and a time that it can give
    "point_from_field": (START, point(DAY)),
    "interval_from_fields": (START | END, span("state_interval", DAY)),
    "explicit_relation_scope": ({}, span("change_window", DAY)),
    "unknown": ({}, UNKNOWN_EXTENT),
}


def timed(mode: str, *, registered: str | None = None, kind: str | None = None) -> tuple[Any, Any]:
    """A planner whose contract has an extent rule of ``mode``, and that contract."""
    members, extent = MODES[mode]
    planning = plan_world(mode=registered or extent["shape"])
    if mode == "unknown":
        return planning, planning.contract()
    usual = planning.rule("temporal_rule_ref", "usual")["temporal_rule_ref"]
    held = planning.proposals.resolver.rules.resolve(REALM, usual, tenant_id=TENANT)
    assert held is not None
    given = held.document()["body"]["extent"] | {"kind": kind or extent["shape"]}
    rule = planning.rule("temporal_rule_ref", "timed", mode=mode, extent=given, **members)
    return planning, planning.contract(**rule)


def judged(planning: Any, contract: Any, stated: Any, observed: Any) -> tuple[str, str]:
    planning.facts(contract, extent=observed, temporal="overlapping")
    plan = planning.create(planning.with_effect(planning.body(contract, valid_extent=stated)))
    return verdicts(plan)["valid_time"], plan.body()["decision"]


@pytest.mark.parametrize("mode", MODES)
def test_a_valid_time_is_what_the_contracts_rule_gives_this_pair(mode: str) -> None:
    planning, contract = timed(mode)
    time = MODES[mode][1]
    assert judged(planning, contract, time, time) == ("pass", "supported")
    assert judged(planning, contract, time, None) == ("unknown", "abstained")
    other = UNKNOWN_EXTENT if mode != "unknown" else point(DAY)
    assert judged(planning, contract, time, other) == ("fail", "contradicted")
    for said in ("1900-01-01", "2999-12-31"):
        if mode != "unknown":
            moved = point(said) if mode == "point_from_field" else span(time["shape"], said)
            assert judged(planning, contract, moved, time) == ("fail", "contradicted")


def test_every_bound_of_a_time_counts_and_its_words_do_not() -> None:
    planning, contract = timed("interval_from_fields")
    time = MODES["interval_from_fields"][1]
    closed = time | {"upper": _instant("2026-02-01"), "upper_state": "known"}
    for other in (closed, time | {"upper_state": "unknown"}, time | {"bounds": "unknown"}):
        assert judged(planning, contract, time, other)[0] == "fail"
    worded = time | {"uncertainty_reason": "other words"}
    assert judged(planning, contract, time, worded) == ("pass", "supported")


@pytest.mark.parametrize(
    ("mode", "kind"),
    [("point_from_field", "state_interval"), ("interval_from_fields", "point"),
     ("interval_from_fields", "unknown")],
)  # fmt: skip
def test_a_rule_gives_no_time_that_its_fields_cannot_state(mode: str, kind: str) -> None:
    """One field is a point and two are a span, whatever kind the rule says beside them."""
    time = {"state_interval": span(kind, DAY), "point": point(DAY), "unknown": UNKNOWN_EXTENT}[kind]
    planning, contract = timed(mode, registered=kind, kind=kind)
    assert judged(planning, contract, time, time) == ("unknown", "abstained")


@pytest.mark.parametrize(
    ("registered", "stated"), [("unknown", "point"), ("point", "point"), ("point", "unknown")]
)
def test_a_valid_time_needs_the_contract_and_the_predicate(registered: str, stated: str) -> None:
    """The contract's rule asserts no valid time: a stated one is unknown even where the predicate
    is registered for it, and so is none where the predicate needs one."""
    planning = plan_world(mode=registered)
    time = UNKNOWN_EXTENT if stated == "unknown" else point(DAY)
    assert judged(planning, planning.contract(), time, time) == ("unknown", "abstained")


def test_a_predicate_that_takes_one_value_is_not_given_two() -> None:
    """The contract allows many; the registry does not. Neither of the two is chosen."""
    planning = plan_world(cardinality="one")
    contract = planning.contract(cardinality="many_many")
    another = entity("Z2", "Site")
    both = tuple(JoinRecord(subject_name(s), ("K1",)) for s in (SITE, another))
    for right in (SITE, another):
        planning.facts(contract, PERMIT, right, rights=both)
        plan = planning.create(planning.with_effect(planning.body(contract, PERMIT, right)))
        assert verdicts(plan)["cardinality"] == "fail"
        assert (plan.body()["decision"], plan.body()["effect"]) == ("candidate", None)
    planning.facts(contract)  # one site is what it takes, and two permits at it break nothing
    planning.pairs.add(_also("lefts", "K1")(planning.facts(contract)))
    alone = planning.create(planning.with_effect(planning.body(contract)))
    assert alone.body()["decision"] == "supported"


def test_contrary_evidence_abstains_and_says_why(planning: PlanWorld) -> None:
    contract = planning.contract()
    planning.facts(contract)
    body = planning.with_effect(planning.body(contract))
    located = body["effect"]["support"]
    for support, contrary in ((located[:1], located[1:]), (located, located[:1])):
        body["effect"] |= {"support": support, "contrary": contrary}
        plan = planning.create(body)
        (said,) = [c for c in plan.body()["checks"] if c["code"] == "required_evidence"]
        assert said["verdict"] == "unknown" and "against the relation" in said["reason"]
        assert (plan.body()["decision"], plan.body()["effect"]) == ("abstained", None)


def test_the_effect_locates_the_cells_that_the_contract_requires(planning: PlanWorld) -> None:
    """The licence's own link to the permit is the contract's required cell."""
    contract = planning.contract()
    planning.facts(contract)
    body = planning.with_effect(planning.body(contract))
    body["effect"]["support"][1]["selector"] = "/fields/record_id"
    plan = planning.create(body)
    assert verdicts(plan)["required_evidence"] == "fail"
    assert plan.body()["decision"] == "candidate"


def test_an_unregistered_type_is_not_believed_where_the_predicate_names_none(
    planning: PlanWorld,
) -> None:
    """``states_site`` has no object type, so only the contract's word would stand."""
    contract = record_contract(planning.proposals, "sites/states_site", "Permit", "Site")
    record = {"kind": "source_record", "id": "record-of-Z"}
    facts = planning.facts(contract, PERMIT, record)
    predicate = {"id": "sites/states_site", "version": "1"}
    said = []
    for name, version in (("sites/Site", "1"), ("anything/Site", "1"), ("sites/Site", "9")):
        right = replace(facts.right, type_id=name, type_version=version)
        planning.pairs.add(replace(facts, right=right))
        body = planning.body(contract, PERMIT, record, predicate=predicate)
        said.append(verdicts(planning.create(body))["endpoint_types"])
    assert said == ["pass", "fail", "fail"]


def test_no_count_of_passes_outweighs_one_failure() -> None:
    passed: dict[str, Any] = dict.fromkeys(CODES, "pass")
    assert decide(passed) == "supported"
    assert decide(passed | {"operand_grain": "fail"}) == "candidate"
    assert decide(passed | {"operand_grain": "fail", "valid_time": "fail"}) == "contradicted"
    assert decide(passed | {"operand_grain": "unknown"}) == "abstained"
    assert decide(passed | {"operand_grain": "fail", "valid_time": "unknown"}) == "candidate"


def test_a_subject_is_read_at_the_type_the_predicate_registers(planning: PlanWorld) -> None:
    """``at_site`` is registered for a credential: a licence is one, an address is not."""
    for subject, name, verdict in ((LICENCE, "License", "pass"),
                                   (entity("A", "Address"), "Address", "fail")):  # fmt: skip
        contract = planning.contract(name)
        planning.facts(contract, subject)
        plan = planning.create(planning.body(contract, subject))
        assert verdicts(plan)["endpoint_types"] == verdict
