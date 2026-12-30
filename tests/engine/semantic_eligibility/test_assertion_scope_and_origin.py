"""AC2: an assertion is judged against the scope its activation was approved for, for what it
replaces, and for what its program and its evidence's time can say (ADR-267 §1, §7, §8)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from tests.support.semantic_eligibility import (
    ACTIVATION,
    MODEL,
    OTHER,
    RELATION,
    STATUS,
    AssertionWorld,
    Doc,
    FakeConnection,
    JourneyChain,
    approved_for,
    content_context,
    item,
    journey_chain,
    modelled,
)

SCOPE_AT = "/activation_ref/scope"
SOURCE = {"kind": "SourceContract", "id": "permits-source", "version": "1",
          "schema_version": "1", "digest": "5" * 64}  # fmt: skip
NARROW: Doc = {"source_refs": [SOURCE], "representation_versions": ["export-1"],
               "jurisdictions": ["synthetic-jurisdiction"]}  # fmt: skip
OLD = {"kind": "Assertion", "id": "old", "version": "1", "digest": "e" * 64}


@pytest.fixture
def assertions(chain: JourneyChain) -> AssertionWorld:
    return AssertionWorld(chain)


@pytest.fixture
def narrow(offline: None) -> AssertionWorld:
    """An activation approved for one source, representation and jurisdiction, and an assertion
    whose evidence is recorded there."""
    world = AssertionWorld(approved_for(journey_chain(), **NARROW))
    world.placement.update(copy.deepcopy(NARROW))
    return world


def accepted(world: AssertionWorld, connection: Any, *bodies: Doc) -> dict[str, str]:
    items = tuple(item(b) for b in bodies)
    found = world.handler().judge(connection, content_context(), items)
    return dict(found.owners)


def refused(world: AssertionWorld, connection: Any, body: Doc) -> tuple[str, str, str]:
    with pytest.raises(CommitRefusal) as caught:
        world.handler().judge(connection, content_context(), (item(body),))
    return caught.value.disposition, caught.value.code, caught.value.detail.split(" ")[-1]


# --- the approved scope ----------------------------------------------------------------------


def test_an_assertion_within_a_narrow_scope_is_accepted(
    narrow: AssertionWorld, connection: FakeConnection
) -> None:
    assert accepted(narrow, connection, narrow.assertion(STATUS))


@pytest.mark.parametrize(
    ("member", "value"),
    [
        ("source_refs", [SOURCE | {"id": "another-source"}]),
        ("source_refs", [SOURCE, SOURCE | {"version": "2"}]),  # one of two is outside
        ("source_refs", []),  # it names no source: not shown to be the approved one
        ("jurisdictions", ["elsewhere"]),
        ("jurisdictions", []),
        ("representation_versions", ["export-2"]),
        ("representation_versions", []),
        ("family_ids", ["H9"]),
        ("task_kind", "another-task"),
        ("relation_class", "same_operator"),
        ("consequence_class", "identity"),
        ("population_ref", OTHER),
    ],
)
def test_an_assertion_outside_the_approved_scope_is_refused(
    narrow: AssertionWorld, connection: FakeConnection, member: str, value: Any
) -> None:
    narrow.placement[member] = value
    found = refused(narrow, connection, narrow.assertion(STATUS))
    assert found == ("forbidden", "scope_beyond", SCOPE_AT)


def test_one_item_outside_refuses_the_whole_change(
    narrow: AssertionWorld, connection: FakeConnection
) -> None:
    """The scope is judged for each item, not once for the activation they share."""
    placed = narrow.placed

    def elsewhere(conn: Any, body: Doc, scope: Doc, context: Any) -> Any:
        found = placed(conn, body, scope, context)
        outside = body["effect_id"] == RELATION["effect_id"]
        return found | {"jurisdictions": ["elsewhere"]} if outside else found

    narrow.placed = elsewhere  # type: ignore[method-assign]
    accepted(narrow, connection, narrow.assertion(STATUS))
    items = (item(narrow.assertion(STATUS)), item(narrow.assertion(RELATION)))
    with pytest.raises(CommitRefusal) as caught:
        narrow.handler().judge(connection, content_context(), items)
    assert caught.value.code == "scope_beyond" and items[1].key in caught.value.detail


def test_a_source_the_approved_scope_does_not_name_is_not_within_it(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    """The pinned journey's approval names no source, so nothing can be shown to be its source."""
    assertions.placement["source_refs"] = [SOURCE]
    assert refused(assertions, connection, assertions.assertion(STATUS))[1] == "scope_beyond"


@pytest.mark.parametrize(
    "answer",
    [
        None,
        True,
        {},
        {"jurisdictions": ["synthetic-jurisdiction"]},
        {**AssertionWorld(journey_chain()).placement, "observed_in": "somewhere"},
        {**AssertionWorld(journey_chain()).placement, "jurisdictions": "synthetic-jurisdiction"},
        {**AssertionWorld(journey_chain()).placement, "source_refs": None},
        {**AssertionWorld(journey_chain()).placement, "task_kind": ["semantic_mapping"]},
    ],
)
def test_a_scope_nobody_can_state_in_full_is_unknown(
    assertions: AssertionWorld, connection: FakeConnection, answer: Any
) -> None:
    assertions.chain.answers["placed"] = answer
    found = refused(assertions, connection, assertions.assertion(STATUS))
    assert found == ("unavailable", "assertion_scope_unknown", SCOPE_AT)


def test_a_use_that_covers_other_resources_is_not_this_assertions_use(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    assertions.chain.answers["covered"] = False
    found = refused(assertions, connection, assertions.assertion(STATUS))
    assert found == ("forbidden", "use_of_another_resource", "/current_policy_binding")


# --- replacement -----------------------------------------------------------------------------


def replacing(world: AssertionWorld, operation: str, *refs: Doc) -> Doc:
    changes: Doc = {"operation": operation, "replaces": list(refs) or [OLD],
                    "cause": "source_value_difference"}  # fmt: skip
    return world.assertion(STATUS, **changes, **({"value": None} if operation == "retract" else {}))


@pytest.mark.parametrize("operation", ["supersede", "retract"])
@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({}, None),
        ({"effective": False}, "replaced_not_effective"),
        ({"subject": {"kind": "source_record", "id": "another-permit"}}, "replaced_another"),
        ({"predicate": {"id": "predicate.another", "version": "1"}}, "replaced_another"),
        ({"predicate": {"id": STATUS["predicate"]["id"], "version": "0"}}, "replaced_another"),
        ({"owner": "B"}, "replaced_another"),
    ],
)
def test_a_replacement_is_of_an_effective_assertion_about_the_same_thing(
    assertions: AssertionWorld, connection: FakeConnection, operation: str, changes: Doc,
    code: str | None,
) -> None:  # fmt: skip
    body = replacing(assertions, operation)
    assertions.accepted["old"] = assertions.replacement(body, **changes)
    if code is None:
        assert accepted(assertions, connection, body)
    else:
        assert refused(assertions, connection, body) == ("forbidden", code, "/replaces/0")


def test_an_entity_is_the_same_subject_under_a_later_version_of_its_type(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    subject = {"kind": "entity", "id": "permit-7", "type": {"id": "Permit", "version": "2"},
               "identity_scope": "permits"}  # fmt: skip
    body = replacing(assertions, "supersede") | {"subject": subject}
    before = subject | {"type": {"id": "Permit", "version": "1"}}
    assertions.accepted["old"] = assertions.replacement(body, subject=before)
    assert accepted(assertions, connection, body)
    assertions.accepted["old"] = assertions.replacement(
        body, subject=before | {"identity_scope": "licences"}
    )
    assert refused(assertions, connection, body)[1] == "replaced_another"


def test_every_replaced_assertion_is_judged_and_named_once(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = replacing(assertions, "supersede", OLD, OLD | {"id": "older"})
    assert accepted(assertions, connection, body)
    assertions.accepted["older"] = assertions.replacement(body, owner="B")
    assert refused(assertions, connection, body)[1:] == ("replaced_another", "/replaces/1")
    twice = replacing(assertions, "supersede", OLD, OLD)
    assert refused(assertions, connection, twice) == ("invalid", "replaces_repeated", "/replaces")


def test_a_retraction_states_no_value_for_the_signature_owner_to_check(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    """``engine.ontology.check_proposal`` answers ``literal_type_mismatch`` for a null value, so
    asking it would refuse every retraction; what it replaces fixes the subject and predicate."""
    assertions.chain.answers["conforms"] = False
    assert accepted(assertions, connection, replacing(assertions, "retract"))
    assert "conforms" not in assertions.chain.asked
    found = refused(assertions, connection, replacing(assertions, "supersede"))
    assert found[1] == "predicate_signature_mismatch"


# --- origin and the emitted shape ------------------------------------------------------------


@pytest.mark.parametrize("origin", ["inference", "native_field", "adjudication"])
def test_a_program_that_runs_no_model_only_maps(
    assertions: AssertionWorld, connection: FakeConnection, origin: str
) -> None:
    body = assertions.assertion(STATUS, origin=origin)
    assert refused(assertions, connection, body) == ("forbidden", "origin_not_executed", "/origin")


@pytest.mark.parametrize(
    ("origin", "allowed"),
    [("source_semantic_mapping", True), ("inference", True), ("native_field", False),
     ("adjudication", False)],
)  # fmt: skip
def test_a_program_that_runs_a_model_may_also_infer(
    connection: FakeConnection, origin: str, allowed: bool
) -> None:
    world = AssertionWorld(modelled(journey_chain()))
    body = world.assertion(STATUS, origin=origin, rule_model_ref=dict(MODEL))
    if allowed:
        assert accepted(world, connection, body)
    else:
        assert refused(world, connection, body)[1] == "origin_not_executed"


ENTITY = {"kind": "entity", "id": "licence-1", "type": {"id": "License", "version": "1"},
          "identity_scope": "licences"}  # fmt: skip
TEXT = {"kind": "literal", "literal": {"kind": "text", "value": "issued"}}


def test_a_relation_rule_emits_a_relation_and_a_value_rule_no_entity(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    plain_value = assertions.assertion(RELATION, value=dict(TEXT))
    assert refused(assertions, connection, plain_value) == (
        "forbidden", "emission_shape_mismatch", "/value",
    )  # fmt: skip
    assert accepted(assertions, connection, assertions.assertion(RELATION, value=None,
                                                                 object=dict(ENTITY)))  # fmt: skip
    entity = assertions.assertion(STATUS, value=None, object=dict(ENTITY))
    assert refused(assertions, connection, entity) == (
        "forbidden", "emission_shape_mismatch", "/object",
    )  # fmt: skip


# --- the inherited extent --------------------------------------------------------------------

DAY = {"domain": "date", "literal": "2026-01-02", "precision": "day", "timezone_basis": None}
CLOCK = {"native_value": "2026-01-02", "lower": "2026-01-02", "upper": "2026-01-02",
         "precision": "day", "timezone": None, "role": "effective", "evidence_refs": [],
         "unknown_reason": None}  # fmt: skip
KNOWN = {"state": "known", "clock": CLOCK, "unknown": None}
OPEN = {"state": "unbounded", "clock": None, "unknown": None}


def interval(bounds: str = "[)", inherited: str = "closed_open") -> Doc:
    """A state that began on a day and is still open, in both vocabularies."""
    return {
        "valid_extent": {
            "shape": "state_interval", "lower": dict(DAY), "upper": None, "lower_state": "known",
            "upper_state": "unbounded", "bounds": bounds, "uncertainty_reason": None,
        },
        "inherited_valid_extent": {
            "kind": "state_interval", "domain": "calendar_date", "start": copy.deepcopy(KNOWN),
            "end": copy.deepcopy(OPEN), "bounds": inherited, "limitations": [],
            "uncertainty_basis": "explicit_source_interval", "meaning": "in force from",
            "evidence_refs": [],
        },
    }  # fmt: skip


def point() -> Doc:
    """One day: both ends known and the same (D201 x-semantic-rules/5), as the interpreter emits."""
    found = interval("closed_point", "closed_point")
    found["valid_extent"].update(shape="point", upper_state="known", upper=dict(DAY))
    found["inherited_valid_extent"].update(kind="point", end=copy.deepcopy(KNOWN))
    return found


@pytest.mark.parametrize(
    "extents",
    [interval(), interval("(]", "open_closed"), interval("[]", "closed_closed"), point()],
)
def test_an_extent_carried_without_loss_is_accepted(
    assertions: AssertionWorld, connection: FakeConnection, extents: Doc
) -> None:
    assert accepted(assertions, connection, assertions.assertion(STATUS, **copy.deepcopy(extents)))


EXTENTS: dict[str, tuple[Callable[[Doc], Any], str]] = {
    "another shape": (lambda e: e["inherited_valid_extent"].update(kind="change_window"), "shape"),
    "other bounds": (
        lambda e: e["inherited_valid_extent"].update(bounds="closed_closed"), "bounds",
    ),
    "bounds nothing inherited names": (lambda e: e["valid_extent"].update(bounds="()"), "bounds"),
    "an end the source left open stated as unknown": (
        lambda e: e["valid_extent"].update(upper_state="unknown"), "upper_state",
    ),
    "a start the source did not know": (
        lambda e: e["inherited_valid_extent"]["start"].update(state="unknown", clock=None),
        "lower_state",
    ),
    "a day called an instant": (
        lambda e: e["inherited_valid_extent"].update(domain="absolute_instant"), "lower",
    ),
    "a day of an unknown domain": (
        lambda e: e["inherited_valid_extent"].update(domain="unknown"), "lower",
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", EXTENTS)
def test_an_extent_that_says_something_else_than_the_inherited_one_is_refused(
    assertions: AssertionWorld, connection: FakeConnection, name: str
) -> None:
    edit, member = EXTENTS[name]
    extents = interval()
    edit(extents)
    found = refused(assertions, connection, assertions.assertion(STATUS, **extents))
    assert found == ("invalid", "extent_not_bridged", f"/valid_extent/{member}")


POINTS: dict[str, tuple[Callable[[Doc, Doc], Any], str]] = {
    "an upper end nobody knows": (
        lambda e, i: e.update(upper_state="unknown", upper=None), "upper_state",
    ),
    "an unbounded upper end": (
        lambda e, i: e.update(upper_state="unbounded", upper=None), "upper_state",
    ),
    "another day at its upper end": (
        lambda e, i: e.update(upper=DAY | {"literal": "2031-12-31"}), "upper",
    ),
    "an inherited end the source left open": (
        lambda e, i: i.update(end=copy.deepcopy(OPEN)), "upper_state",
    ),
    "both ends open in both vocabularies": (
        lambda e, i: (e.update(upper_state="unbounded", upper=None),
                      i.update(end=copy.deepcopy(OPEN))), "upper_state",
    ),
    "an unknown start in both vocabularies": (
        lambda e, i: (e.update(lower_state="unknown", lower=None),
                      i["start"].update(state="unknown", clock=None)), "lower_state",
    ),
    "the bounds of an interval in both vocabularies": (
        lambda e, i: (e.update(bounds="[]"), i.update(bounds="closed_closed")), "bounds",
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", POINTS)
def test_a_point_is_one_known_instant(
    assertions: AssertionWorld, connection: FakeConnection, name: str
) -> None:
    edit, member = POINTS[name]
    extents = point()
    edit(extents["valid_extent"], extents["inherited_valid_extent"])
    found = refused(assertions, connection, assertions.assertion(STATUS, **extents))
    assert found == ("invalid", "extent_not_bridged", f"/valid_extent/{member}")


# --- what every port is given ----------------------------------------------------------------


def test_the_ports_that_judge_an_assertion_are_given_it_and_the_approved_scope(
    narrow: AssertionWorld, connection: FakeConnection
) -> None:
    body = replacing(narrow, "supersede")
    body["contrary"] = copy.deepcopy(RELATION["support"][1:])
    body["observation_clocks"] = narrow.assertion(RELATION)["observation_clocks"]
    assert accepted(narrow, connection, body)
    chain = narrow.chain
    scope = chain.records[ACTIVATION]["scope"]
    assert scope["source_refs"] == [SOURCE]
    assert chain.asked_with("placed") == [(body, scope)]
    assert chain.asked_with("conforms") == [(chain.realm, body, scope)]
    assert chain.asked_with("located") == [((*body["support"], *body["contrary"]), body, scope)]
    assert chain.asked_with("replaced") == [(OLD, body, scope)]
    assert chain.asked_with("covered") == [(body,)]
    observed = [c["observation_ref"] for c in body["observation_clocks"]]
    assert [given[0] for given in chain.asked_with("clock")] == observed
    tenant, now = chain.tenant, content_context().now
    binding = body["current_policy_binding"]
    assert chain.asked_with("use") == [(binding, "A", tenant, now)]
    ((refs, where),) = chain.asked_with("resolve")
    assert [r.id for r in refs] == ["source-record-permit-0007"]
    assert where == {"scopes": ("A", "B"), "base_snapshot": (("A", 1), ("B", 1)),
                     "tenant_id": tenant}  # fmt: skip


def test_the_use_of_a_relation_is_judged_for_its_own_owner(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    accepted(assertions, connection, assertions.assertion(RELATION))
    assert [given[1] for given in assertions.chain.asked_with("use")] == ["B"]
    ((refs, _),) = assertions.chain.asked_with("resolve")
    assert {r.id for r in refs} == {"source-record-permit-0007", "source-record-licence-L001"}


def test_contrary_evidence_needs_its_capture_clock_too(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = assertions.assertion(STATUS)
    body["contrary"] = copy.deepcopy(RELATION["support"][1:])
    assert refused(assertions, connection, body)[1:] == (
        "observation_clock_missing", "/observation_clocks",
    )  # fmt: skip


def test_an_answer_that_is_no_replaced_assertion_is_unknown(
    assertions: AssertionWorld, connection: FakeConnection
) -> None:
    body = replacing(assertions, "supersede")
    for answer in (True, {"effective": True}, None):
        assertions.chain.answers["replaced"] = answer
        assert refused(assertions, connection, body)[:2] == ("unavailable", "replaced_unknown")
    assertions.chain.answers["replaced"] = replace(assertions.replacement(body), effective=False)
    assert refused(assertions, connection, body)[1] == "replaced_not_effective"
