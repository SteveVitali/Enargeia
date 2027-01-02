"""AC2: the assertion content handler accepts an assertion only under a currently eligible
activation and only as that activation's program, evidence and current use allow."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentHandlers, NativeRef
from engine.semantic_eligibility import PredicateOwners
from tests.support.semantic_eligibility import (
    ACTIVATION,
    NOW,
    POLICY,
    PROGRAM,
    PROMOTION,
    RELATION,
    STATUS,
    TENANT,
    AssertionWorld,
    Doc,
    FakeConnection,
    JourneyChain,
    content_context,
    item,
    rekinded,
)

LATER = "2026-11-12T12:20:00.000001Z"


@pytest.fixture
def assertions(chain: JourneyChain) -> AssertionWorld:
    return AssertionWorld(chain)


def refused(
    world: AssertionWorld, connection: Any, *bodies: Doc, **changes: Any
) -> tuple[str, str, str]:
    with pytest.raises(CommitRefusal) as caught:
        world.handler(**changes).judge(
            connection, content_context(), tuple(item(b) for b in bodies)
        )
    pointer = caught.value.detail.split(" ")[-1]
    return caught.value.disposition, caught.value.code, pointer


def test_the_pinned_assertions_are_accepted_by_their_registered_owners(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    handler = assertions.handler()
    status, relation = item(assertions.assertion(STATUS)), item(assertions.assertion(RELATION))
    found = handler.judge(connection, content_context(), (status, relation))
    assert found.owners == {status.key: "A", relation.key: "B"} and found.head_changes == ()
    assert ContentHandlers().with_handler(handler).categories == ("assertion_effects",)


def test_one_activation_is_judged_once_for_its_items_and_confirmed_after_them(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    items = (item(assertions.assertion(STATUS)), item(assertions.assertion(RELATION)))
    handler = assertions.handler()
    handler.judge(connection, content_context(), items)
    asked = assertions.chain.asked
    assert asked.count("may_promote") == 2 and asked[-1] == "may_promote"
    handler.judge(connection, content_context(), items)  # nothing is remembered between calls
    assert asked.count("may_promote") == 4


def test_an_activation_that_falls_while_the_items_are_judged_refuses_the_change(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    def fall(name: str) -> None:
        if name == "use":  # the last question of the last item
            assertions.chain.head = None

    assertions.chain.before = fall
    found = refused(assertions, connection, assertions.assertion(STATUS))
    assert found[:2] == ("conflict", "activation_head_changed")


def edit(**changes: Any) -> Callable[[Doc], Any]:
    return lambda b: b.update(changes)


def at(*path: Any, value: Any) -> Callable[[Doc], Any]:
    def change(body: Doc) -> None:
        node: Any = body
        for part in path[:-1]:
            node = node[part]
        node[path[-1]] = value

    return change


USE = ("current_policy_binding", "f1_evaluation")
CPB = "/current_policy_binding"
OLD = {"kind": "Assertion", "id": "old", "version": "1", "digest": "e" * 64}
VERSION_REF = {"kind": "ModelProgramVersion", "id": "m", "version": "1", "digest": "d" * 64}

STATUS_RULES: dict[str, tuple[Callable[[Doc], Any], tuple[str, str, str]]] = {
    "malformed": (edit(polarity="maybe"), ("invalid", "assertion_malformed", "/polarity")),
    "unowned predicate": (
        at("predicate", "version", value="2"),
        ("unavailable", "predicate_owner_unregistered", "/predicate"),
    ),
    "another program": (
        at("program_ref", "digest", value="1" * 64),
        ("stale", "program_not_activated", "/program_ref"),
    ),
    "an undeclared rule": (
        at("emission_rule_ref", "digest", value="1" * 64),
        ("stale", "emission_rule_not_in_program", "/emission_rule_ref"),
    ),
    "another profile": (
        at("mapping_ref", "digest", value="1" * 64),
        ("stale", "mapping_not_activated", "/mapping_ref"),
    ),
    "a model behind a deterministic program": (
        edit(rule_model_ref=VERSION_REF), ("forbidden", "model_not_activated", "/rule_model_ref"),
    ),
    "a join it does not use": (
        edit(approved_join_ref=RELATION["approved_join_ref"]),
        ("forbidden", "join_not_activated", "/approved_join_ref"),
    ),
    "no value": (edit(value=None), ("invalid", "assertion_value_not_one", "/value")),
    "no support": (edit(support=[]), ("invalid", "support_missing", "/support")),
    "assert replaces": (
        edit(replaces=[OLD]),
        ("invalid", "replaces_mismatch", "/replaces"),
    ),
    "supersede replaces nothing": (
        edit(operation="supersede", cause="new_information"),
        ("invalid", "replaces_mismatch", "/replaces"),
    ),
    "supersede called initial": (
        edit(operation="supersede", replaces=[OLD]),
        ("invalid", "cause_mismatch", "/cause"),
    ),
    "retract with a value": (
        edit(operation="retract", cause="source_retraction",
             replaces=[OLD]),
        ("invalid", "retraction_with_value", "/value"),
    ),
    "source retraction unsupported": (
        edit(operation="retract", cause="source_retraction", value=None, support=[],
             replaces=[OLD]),
        ("invalid", "support_missing", "/support"),
    ),
    "another retraction unsupported": (
        edit(operation="retract", cause="system_interpretation", value=None, support=[],
             replaces=[OLD]),
        ("invalid", "support_missing", "/support"),
    ),
    "support and contrary": (
        lambda b: b.update(contrary=copy.deepcopy(b["support"])),
        ("invalid", "evidence_both_ways", "/contrary"),
    ),
    "observation without a clock": (
        at("support", 0, "observation_ref", "id", value="native-v2-9"),
        ("invalid", "observation_clock_missing", "/observation_clocks"),
    ),
    "an observation clocked twice": (
        lambda b: b["observation_clocks"].append(copy.deepcopy(b["observation_clocks"][0])),
        ("invalid", "observation_clock_missing", "/observation_clocks"),
    ),
    "use denied": (
        at(*USE, "result", value="deny"), ("forbidden", "use_denied", CPB),
    ),
    "use at an older epoch": (
        at("current_policy_binding", "current_policy_epoch_at_gate", value=2),
        ("stale", "policy_epoch_changed", CPB),
    ),
    "evaluated at an older epoch": (
        at(*USE, "policy_epoch", value=2), ("stale", "policy_epoch_changed", CPB),
    ),
    "use expired": (
        at(*USE, "valid_until", value="2026-11-12T12:20:00Z"), ("stale", "use_expired", CPB),
    ),
    "use scope expired": (
        at(*USE, "request_scope", "valid_until", value="2026-11-12T12:20:00Z"),
        ("stale", "use_expired", CPB),
    ),
    "use evaluated later": (
        at(*USE, "evaluated_at", value=LATER), ("stale", "use_expired", CPB),
    ),
    "use not valid yet": (
        at(*USE, "request_scope", "valid_from", value=LATER), ("stale", "use_expired", CPB),
    ),
    "produced later": (
        edit(produced_at=LATER), ("invalid", "produced_in_future", "/produced_at"),
    ),
    "produced before the activation": (
        edit(produced_at="2026-11-12T12:14:59Z"),
        ("forbidden", "produced_before_activation", "/produced_at"),
    ),
}  # fmt: skip


@pytest.mark.parametrize("rule", STATUS_RULES)
def test_an_assertion_that_breaks_one_rule_refuses(
    assertions: AssertionWorld, connection: FakeConnection, rule: str
) -> None:
    change, expected = STATUS_RULES[rule]
    body = assertions.assertion(STATUS)
    change(body)
    assert refused(assertions, connection, body) == expected


def test_a_supported_replacement_is_accepted(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    old = [OLD]
    superseding = assertions.assertion(
        STATUS, operation="supersede", replaces=old, cause="source_value_difference"
    )
    retracting = assertions.assertion(
        RELATION, operation="retract", replaces=old, cause="system_interpretation", value=None
    )
    found = assertions.handler().judge(
        connection, content_context(), (item(superseding), item(retracting))
    )
    assert set(found.owners.values()) == {"A", "B"}
    withdrawn = assertions.assertion(
        STATUS, operation="retract", replaces=old, cause="source_retraction", value=None
    )
    assert assertions.handler().judge(connection, content_context(), (item(withdrawn),)).owners


def test_a_malformed_document_is_refused_at_its_root(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    del body["polarity"]
    assert refused(assertions, connection, body) == ("invalid", "assertion_malformed", "/")


def test_an_assertion_at_its_very_limits_is_accepted(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    effective, now = "2026-11-12T12:15:00Z", "2026-11-12T12:20:00Z"
    body = assertions.assertion(STATUS, produced_at=effective)
    at(*USE, "evaluated_at", value=now)(body)
    at(*USE, "request_scope", "valid_from", value=now)(body)
    for entry in body["observation_clocks"]:
        entry["clock"].update(lower=None, upper=effective)  # an open start names no instant
        ref = entry["observation_ref"]
        assertions.clocks[(ref["kind"], ref["id"])] = entry["clock"]
    assert assertions.handler().judge(connection, content_context(), (item(body),)).owners


def test_a_link_to_a_source_resource_is_refused_until_an_owner_resolves_it(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(RELATION)
    body["value"]["value"]["target"] = {
        "kind": "source_resource", "ref": {"id": "resource-1", "version": "1"},
    }  # fmt: skip
    found = refused(assertions, connection, body)
    assert found == ("unavailable", "resource_target_unresolved", "/value")


def test_a_use_with_no_end_of_its_own_ends_with_its_evaluation(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    at(*USE, "request_scope", "valid_until", value=None)(body)
    assert assertions.handler().judge(connection, content_context(), (item(body),)).owners


def test_a_plain_value_names_no_record_to_resolve(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    value = {"kind": "literal", "literal": {"kind": "text", "value": "issued"}}
    body = assertions.assertion(STATUS, value=value)
    assert assertions.handler().judge(connection, content_context(), (item(body),)).owners


def test_a_related_predicate_names_its_approved_join(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    expected = ("forbidden", "join_not_activated", "/approved_join_ref")
    body = assertions.assertion(RELATION, approved_join_ref=None)
    assert refused(assertions, connection, body) == expected
    body = assertions.assertion(RELATION)
    body["approved_join_ref"]["digest"] = "1" * 64
    assert refused(assertions, connection, body) == expected


def test_a_rule_emits_only_its_own_predicate(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    body["emission_rule_ref"] = assertions.assertion(RELATION)["emission_rule_ref"]
    assert refused(assertions, connection, body) == (
        "forbidden", "predicate_not_emitted", "/predicate",
    )  # fmt: skip
    newer = assertions.assertion(STATUS)
    newer["predicate"]["version"] = "2"
    owners = PredicateOwners({(newer["predicate"]["id"], "2"): "A"})
    assert refused(assertions, connection, newer, predicates=owners)[1] == "predicate_not_emitted"


def test_a_program_entry_of_another_kind_is_no_emission_rule(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    rekinded("emit-native-status", "TransformLibrary")(assertions.chain)
    body = assertions.assertion(STATUS)
    refs = assertions.chain.records[PROGRAM]["emission_rule_refs"]
    body["emission_rule_ref"] = next(r for r in refs if r["id"] == "emit-native-status")
    assert refused(assertions, connection, body)[1] == "record_wrong_kind"


def test_an_abstaining_rule_emits_nothing(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    assertions.chain.reseal(
        "emit-native-status", lambda b: b.update(action={"op": "abstain", "reason": "unmapped"})
    )
    assert refused(assertions, connection, assertions.assertion(STATUS))[1] == (
        "predicate_not_emitted"
    )


def test_a_rule_that_is_no_longer_its_identity_is_refused(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    assertions.chain.answers["require_program_current"] = None  # only the handler's own link
    body = assertions.assertion(STATUS)
    assertions.chain.change(
        "emit-native-status", lambda b: b["action"]["predicate_ref"].update(digest="1" * 64)
    )
    assert refused(assertions, connection, body)[1] == "record_not_exact"


def test_a_rule_whose_body_names_another_rule_is_refused(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    held = assertions.chain.emission_rule(assertions.chain.realm, TENANT, body["emission_rule_ref"])
    assert held is not None
    renamed = {**held.body, "artifact": {**held.body["artifact"], "id": "another-rule"}}
    assertions.chain.answers["emission_rule"] = replace(held, body=renamed)
    assert refused(assertions, connection, body)[1] == "record_not_exact"


def test_a_rule_that_is_no_rule_or_was_recorded_later_is_refused(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    held = assertions.chain.emission_rule(assertions.chain.realm, TENANT, body["emission_rule_ref"])
    assert held is not None
    answers = assertions.chain.answers
    answers["emission_rule"] = replace(held, body={"artifact": held.body["artifact"]})
    assert refused(assertions, connection, body) == (
        "invalid", "record_malformed", "/emission_rule_ref",
    )  # fmt: skip
    answers["emission_rule"] = replace(held, recorded_at=NOW + timedelta(microseconds=1))
    assert refused(assertions, connection, body)[:2] == ("unavailable", "clock_behind_records")


def test_a_clock_that_is_no_clock_is_unknown_and_not_a_rewrite(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    assertions.chain.answers["clock"] = "2026-11-12T12:00:00Z"
    body = assertions.assertion(STATUS)
    assert refused(assertions, connection, body)[:2] == ("unavailable", "observation_clock_unknown")


def test_an_item_nothing_can_read_is_a_typed_refusal(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    body["itself"] = body
    assert refused(assertions, connection, body) == ("unavailable", "assertion_unjudged", "/")


def test_a_model_assertion_names_a_model_of_its_program(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    chain = assertions.chain
    model = VERSION_REF | {"schema_version": "1"}
    chain.reseal("dependency-closure-1", lambda b: b["entries"].append(
        {"ref": dict(model), "role": "dependency", "schema_def": "ModelProgramVersion",
         "requires": []}))  # fmt: skip
    chain.reseal(PROGRAM, lambda b: b.update(model_program_refs=[dict(model)], deterministic=False))
    chain.reseal(POLICY, lambda b: b.update(allowed_model_program_refs=[dict(model)],
                                            method="fixed_model"))  # fmt: skip
    chain.reseal(PROMOTION, lambda b: b.update(discretion_mode="D2"))
    named = item(assertions.assertion(STATUS, rule_model_ref=dict(VERSION_REF)))
    assertions.handler().judge(connection, content_context(), (named,))
    for other in (None, VERSION_REF | {"id": "another"}):
        body = assertions.assertion(STATUS, rule_model_ref=other)
        assert refused(assertions, connection, body)[1] == "model_not_activated"


@pytest.mark.parametrize(
    ("question", "unknown", "denied"),
    [
        ("conforms", "predicate_signature_unknown", "predicate_signature_mismatch"),
        ("located", "evidence_unknown", "evidence_not_accepted"),
        ("replaced", "replaced_unknown", None),
        ("placed", "assertion_scope_unknown", None),
        ("covered", "use_coverage_unknown", "use_of_another_resource"),
        ("use", "current_use_unknown", "use_denied"),
        ("resolve", "native_reference_unknown", None),
        ("clock", "observation_clock_unknown", None),
        ("emission_rule", "emission_rule_unknown", None),
    ],
)
def test_an_evidence_or_use_owner_that_does_not_know_refuses(
    assertions: AssertionWorld, connection: FakeConnection, question: str, unknown: str,
    denied: str | None,
) -> None:  # fmt: skip
    body = assertions.assertion(STATUS, operation="supersede", cause="new_information",
                                replaces=[OLD])  # fmt: skip
    chain = assertions.chain
    chain.fails = {question}
    assert refused(assertions, connection, body)[:2] == ("unavailable", unknown)
    chain.fails = set()
    chain.answers[question] = None
    if question == "emission_rule":
        unknown = "emission_rule_unresolved"
    assert refused(assertions, connection, body)[1] == unknown
    if denied is not None:
        chain.answers[question] = False
        assert refused(assertions, connection, body)[:2] == ("forbidden", denied)
        chain.answers[question] = "yes"
        assert refused(assertions, connection, body)[:2] == ("unavailable", unknown)


def test_an_observation_the_owner_never_captured_has_no_clock(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    assertions.clocks.clear()
    body = assertions.assertion(STATUS)
    assert refused(assertions, connection, body)[:2] == ("unavailable", "observation_clock_unknown")


@pytest.mark.parametrize("missing", ["source-record-permit-0007", "source-record-licence-L001"])
def test_the_subject_and_the_links_target_must_resolve(
    assertions: AssertionWorld, connection: FakeConnection, missing: str
) -> None:
    assertions.unresolved = {missing}
    found = refused(assertions, connection, assertions.assertion(RELATION))
    assert found == ("absent", "native_reference_unresolved", "/subject")


def test_a_resolver_that_answers_another_type_said_nothing(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    refs = {NativeRef("source_record", "source-record-permit-0007")}
    assertions.chain.answers["resolve"] = refs  # a set, not the resolver's frozenset
    found = refused(assertions, connection, assertions.assertion(STATUS))
    assert found[:2] == ("unavailable", "native_reference_unknown")


def test_an_entity_subject_must_resolve_too(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    subject = {"kind": "entity", "id": "entity-9", "type": {"id": "Permit", "version": "1"},
               "identity_scope": "permits"}  # fmt: skip
    assertions.unresolved = {"entity-9"}
    body = assertions.assertion(STATUS, subject=subject)
    assert refused(assertions, connection, body)[1] == "native_reference_unresolved"


def test_an_observation_captured_after_production_refuses_and_a_date_is_not_compared(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    def clocked(upper: str) -> Doc:
        body = assertions.assertion(STATUS)
        body["observation_clocks"][0]["clock"]["upper"] = upper
        ref = body["observation_clocks"][0]["observation_ref"]
        assertions.clocks[(ref["kind"], ref["id"])] = body["observation_clocks"][0]["clock"]
        return body

    for later in ("2026-11-12T12:16:01Z", "2030-01-01", "2026-11-14", "2026-12", "2027"):
        assert refused(assertions, connection, clocked(later))[1] == "observed_after_produced"
    assert refused(assertions, connection, clocked("about noon"))[1] == "instant_invalid"
    for same in ("2026-11-12", "2026-11-13", "2026-11", "2026"):  # it may have begun by then
        day = (item(clocked(same)),)
        assert assertions.handler().judge(connection, content_context(), day).owners


def test_the_checks_refusal_reaches_the_kernel_unchanged(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    assertions.chain.answers["may_promote"] = False
    assert refused(assertions, connection, body) == (
        "forbidden", "authority_denied", "/authority_ref",
    )  # fmt: skip
    assertions.chain.answers.clear()
    assert refused(assertions, connection, body, effect="publish")[1] == "effect_not_allowed"


def test_the_activation_is_judged_for_the_changes_tenant_scopes_and_instant(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = item(assertions.assertion(STATUS))
    handler = assertions.handler()
    with pytest.raises(CommitRefusal) as caught:
        handler.judge(connection, content_context(tenant="tenant-other"), (body,))
    assert caught.value.code == "activation_unresolved" and TENANT != "tenant-other"
    connection.rows["B"] = (3, False, False)  # an owning scope whose control is unavailable
    with pytest.raises(CommitRefusal) as caught:
        handler.judge(connection, content_context(), (body,))
    assert caught.value.code == "control_unavailable"
    connection.rows["B"] = (3, True, False)
    with pytest.raises(CommitRefusal) as caught:
        handler.judge(connection, content_context(NOW + timedelta(days=1)), (body,))
    assert caught.value.code == "activation_expired"


def test_ownership_is_an_exact_registered_version(assertions: AssertionWorld) -> None:
    table = {("predicate.x", "1"): "A"}
    owners = PredicateOwners(table)
    table[("predicate.x", "2")] = "B"  # the registry keeps its own copy
    assert owners.owner({"id": "predicate.x", "version": "1"}) == "A"
    assert owners.owner({"id": "predicate.x", "version": "2"}) is None


def test_a_suspended_activation_authorizes_no_assertion(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    assertions.chain.reseal(ACTIVATION, lambda b: b.update(state="suspended"))
    body = assertions.assertion(STATUS)
    assert refused(assertions, connection, body)[1] == "activation_not_active"
