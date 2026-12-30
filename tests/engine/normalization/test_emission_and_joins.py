"""What a program emits, what it abstains from and why: per observation, per edge and per pair.
Nothing is guessed, first-matched, merged across occurrences or dropped without a reason."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.normalization import EmissionWords, NormalizationRefusal
from engine.normalization.joins import key_text
from engine.semantic_rules import plain
from tests.support.normalization import (
    LICENCE,
    LICENCE_RECORD,
    PERMIT,
    PERMIT_RECORD,
    NormalizationWorld,
)
from tests.support.semantic_eligibility import JOIN, PROGRAM, modelled

from .support import (
    SITE,
    STATUS,
    Edit,
    absent,
    another,
    batch,
    cell,
    of,
    ran,
    reasons,
    recorded_like,
    second_licence,
    second_permit,
)

# --- values ------------------------------------------------------------------------------------


@pytest.mark.parametrize("state", ["source_omitted", "explicit_null", "policy_omitted"])
def test_a_native_state_is_no_value(world: NormalizationWorld, state: str) -> None:
    changes = absent(state) | ({"native_type": "null"} if state == "explicit_null" else {})
    cell(world, PERMIT, "status", **changes)
    result = ran(world)
    found = result["emission_batch"]
    assert of(found, STATUS) == [] and len(of(found, SITE)) == 1
    (reason,) = [r for o, s, r in reasons(found) if s == "/fields/status"]
    assert reason.startswith(state)
    assert [v["native_state"] for v in result["values"]] == [state]


def test_each_observation_keeps_its_own_trace(world: NormalizationWorld) -> None:
    """Two captures of one record state two assertions of it, in the bytewise order of their IDs,
    each with its own clock and evidence; neither is picked or merged."""
    another(world, "a-later-capture", PERMIT, None, status="I")
    world.native.observation("a-later-capture")["observation_clock"].update(
        lower="2026-11-12T12:00:30Z", upper="2026-11-12T12:00:30Z"
    )
    found = of(batch(world), STATUS)
    assert [p["support"][0]["observation_ref"]["id"] for p in found] == ["a-later-capture", PERMIT]
    assert {p["subject"]["id"] for p in found} == {PERMIT_RECORD}
    assert [p["value"]["value"]["cell"]["native_value"] for p in found] == ["I", "P"]
    assert [p["observation_clocks"][0]["clock"]["lower"] for p in found] == [
        "2026-11-12T12:00:30Z", "2026-11-12T12:00:00Z",
    ]  # fmt: skip
    assert len({p["effect_id"] for p in found}) == 2


def test_an_edge_reads_only_its_own_source(world: NormalizationWorld) -> None:
    """The permit's status edge says nothing of a licence: no value and no abstention there."""
    found = batch(world)
    assert not [r for r in reasons(found) if r[0] == LICENCE]


def edge(**changes: Any) -> Edit:
    return lambda w: w.program(lambda b: b["mapping_edges"][0].update(changes))


def test_an_equivalent_edge_emits_its_target_without_an_abstention(
    world: NormalizationWorld,
) -> None:
    ref = world.chain.ref(STATUS)
    edge(target_predicate_ref=ref, relation="equivalent_in_scope")(world)
    found = batch(world)
    (status,) = of(found, STATUS)
    assert status["anomaly_codes"] == []
    assert not [r for r in reasons(found) if r[1] == "/fields/status"]


@pytest.mark.parametrize("relation", ["source_broader_than_target", "approximate"])
def test_a_broad_edge_never_states_its_target(world: NormalizationWorld, relation: str) -> None:
    edge(target_predicate_ref=world.chain.ref(STATUS), relation=relation)(world)
    found = batch(world)
    assert of(found, STATUS) == []
    assert (PERMIT, "/fields/status", f"target_not_emitted:{relation}") in reasons(found)


@pytest.mark.parametrize("order", [1, -1])
def test_a_rule_two_edges_reach_states_one_assertion(world: NormalizationWorld, order: int) -> None:
    """The broader edge still marks it, in whichever order the program lists the two."""

    def both(body: Any) -> None:
        exact = copy.deepcopy(body["mapping_edges"][0])
        exact.update(edge_id="exact", target_predicate_ref=ref, relation="equivalent_in_scope")
        body["mapping_edges"] = [body["mapping_edges"][0], exact][::order]

    ref = world.chain.ref(STATUS)
    world.program(both)
    (status,) = of(batch(world), STATUS)
    assert status["anomaly_codes"] == ["BROADER_CODE_NOT_NARROWED"]


def test_a_selector_without_an_alias_reads_the_programs_own_source(
    world: NormalizationWorld,
) -> None:
    """Never the licence, which has another source profile."""
    world.program(lambda b: b["mapping_edges"][0]["source_expression"].update(
        selector="/fields/status"))  # fmt: skip
    found = batch(world)
    assert len(of(found, STATUS)) == 1
    assert not [r for r in reasons(found) if r[0] == LICENCE]


def test_an_abstention_is_said_once(world: NormalizationWorld) -> None:
    def twice(body: Any) -> None:
        body["mapping_edges"].append(body["mapping_edges"][0] | {"edge_id": "again"})

    world.program(twice)
    found = batch(world)
    assert len(found["abstentions"]) == len(reasons(found)) == 1


@pytest.mark.parametrize(
    ("member", "expression", "reason"),
    [
        pytest.param(
            "value_expression", {"op": "literal", "value": "issued"},
            "derived_value_of_another_predicate", id="a value of a predicate no edge targets",
        ),
        pytest.param(
            "subject_expression", {"op": "read", "selector": "permit:/fields/status"},
            "subject_not_native", id="a cell for a subject",
        ),
    ],
)  # fmt: skip
def test_a_rule_states_only_what_its_edge_reviewed_of_a_native_subject(
    world: NormalizationWorld, member: str, expression: Any, reason: str
) -> None:
    world.program(  # the journey's registry binds no operator that derives a value
        lambda b: b["operators"].append(b["operators"][0] | {"op": "literal"}), "operators-1"
    )
    world.program(lambda b: b["action"].update({member: expression}), "emit-native-status")
    found = batch(world)
    assert of(found, STATUS) == [] and len(of(found, SITE)) == 1
    assert (PERMIT, "/fields/status", reason) in reasons(found)


def test_a_condition_nobody_can_decide_abstains(
    world: NormalizationWorld,
) -> None:
    crossref = world.chain.ref("crossref-equality")
    edge(condition_rule_refs=[crossref])(world)
    # the condition reads the licence's alias, which a permit alone does not have: unknown
    with_condition = batch(world)
    assert of(with_condition, STATUS) == []
    assert [r for r in reasons(with_condition) if r[1] == "/fields/status"]


def test_a_condition_that_is_false_was_decided_and_abstains_nothing(
    world: NormalizationWorld,
) -> None:
    def compare(body: Any) -> None:
        body["body"]["expression"]["left"]["selector"] = "permit:/fields/record_id"
        body["body"]["expression"]["right"]["selector"] = "permit:/fields/status"

    world.program(compare, "crossref-equality")
    edge(condition_rule_refs=[world.chain.ref("crossref-equality")])(world)
    found = batch(world)
    assert of(found, STATUS) == []
    assert not [r for r in reasons(found) if r[1] == "/fields/status"]


# --- evidence, extent and texts ----------------------------------------------------------------


def test_an_assertion_without_its_evidence_abstains(world: NormalizationWorld) -> None:
    world.program(
        lambda b: b["body"].update(cell_or_region_selectors=["permit:/fields/nothing"]),
        "status-selector",
    )
    found = batch(world)
    assert of(found, STATUS) == []
    assert (PERMIT, "/fields/status", "evidence_unavailable") in reasons(found)


def test_evidence_against_that_cannot_be_read_abstains(world: NormalizationWorld) -> None:
    """What would speak against the assertion is missing: that is not the absence of evidence."""
    against = [world.chain.ref("crossref-selector")]
    world.program(
        lambda b: b["action"].update(contrary_selector_refs=against), "emit-native-status"
    )
    found = batch(world)
    assert of(found, STATUS) == []
    assert (PERMIT, "/fields/status", "evidence_unavailable") in reasons(found)


def test_a_cell_without_a_value_is_no_evidence(world: NormalizationWorld) -> None:
    """The relation's cells are present; one cell its evidence rule names besides them is not."""
    world.program(lambda b: b["body"].update(
        observation_alias="permit", cell_or_region_selectors=["/fields/status"]),
        "crossref-selector")  # fmt: skip
    assert len(of(batch(world), SITE)) == 1
    world.runs.rows.clear()
    cell(world, PERMIT, "status", **absent())
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, "/fields/record_id", "evidence_unavailable") in reasons(found)


def test_evidence_of_a_source_that_is_not_read_abstains(world: NormalizationWorld) -> None:
    world.program(lambda b: b["body"].update(observation_alias="licence"), "status-selector")
    found = batch(world)
    assert of(found, STATUS) == []


def test_evidence_both_for_and_against_abstains(world: NormalizationWorld) -> None:
    selector = world.chain.ref("status-selector")
    world.program(lambda b: b["action"].update(contrary_selector_refs=[selector]),
                  "emit-native-status")  # fmt: skip
    found = batch(world)
    assert of(found, STATUS) == []
    assert (PERMIT, "/fields/status", "evidence_both_ways") in reasons(found)


def extent(**changes: Any) -> Edit:
    return lambda w: w.program(lambda b: b["body"].update(changes), "unknown-validity")


def half_known(w: NormalizationWorld) -> None:
    end = {"state": "unbounded", "clock": None, "unknown": None}
    w.program(lambda b: b["body"]["extent"].update(end=end), "unknown-validity")


@pytest.mark.parametrize(
    "stated",
    [
        pytest.param(extent(mode="point_from_field", start_selector="permit:/fields/status"),
                     id="an endpoint cell"),
        pytest.param(half_known, id="one end stated"),
    ],
)  # fmt: skip
def test_an_extent_no_rule_can_read_abstains(world: NormalizationWorld, stated: Edit) -> None:
    """An endpoint cell has no landed grammar: unknown is not substituted for it."""
    stated(world)
    found = batch(world)
    assert found["proposals"] == []
    assert (PERMIT, "/fields/status", "valid_extent_not_readable") in reasons(found)


FACTS: dict[str, tuple[Edit, str, str]] = {
    "no words": (lambda w: w.facts.answers.update(words=None), "unavailable",
                 "emission_words_unknown"),
    "words that are none": (lambda w: w.facts.answers.update(words="x"), "unavailable",
                            "emission_words_unknown"),
    "a relation without its scope": (
        lambda w: w.facts.answers.update(words=EmissionWords("g", "u")), "unavailable",
        "emission_words_unknown"),
    "no locator": (lambda w: w.facts.answers.update(locator=None), "unavailable",
                   "evidence_locator_unknown"),
    "no stream of a profile": (lambda w: w.facts.answers.update(streams=None), "unavailable",
                               "profile_streams_unknown"),
    "a stream no profile covers": (
        lambda w: w.facts.answers.update(streams=frozenset()), "invalid", "observation_not_mapped"),
    "a stream two profiles cover": (
        lambda w: w.facts.answers.update(
            streams=frozenset({("permit-stream", "1"), ("licence-stream", "1")})),
        "unavailable", "alias_ambiguous"),
    "a key nobody vouches for": (lambda w: w.facts.answers.update(key_authority=None),
                                 "unavailable", "key_authority_unknown"),
}  # fmt: skip


@pytest.mark.parametrize("case", FACTS)
def test_what_nobody_states_is_never_made_up(world: NormalizationWorld, case: str) -> None:
    edit, kind, code = FACTS[case]
    edit(world)
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == (kind, code)


@pytest.mark.parametrize("member", ["observation_ref", "batch_ref", "selector"])
def test_a_locator_of_another_cell_is_refused(world: NormalizationWorld, member: str) -> None:
    ours = world.facts.locator

    def locator(*where: Any) -> Any:
        found = ours(*where)
        found[member] = "/fields/other" if member == "selector" else {
            "kind": found[member]["kind"], "id": "other"}  # fmt: skip
        return found

    world.facts.locator = locator  # type: ignore[method-assign]
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == ("invalid", "evidence_locator_differs")


@pytest.mark.parametrize(
    "texts", [("", "u", None), ("g", "", None), ("g", "u", ""), (1, "u", None)]
)
def test_words_are_words(texts: Any) -> None:
    with pytest.raises(TypeError):
        EmissionWords(*texts)


# --- rules and program -------------------------------------------------------------------------


def test_an_abstaining_rule_abstains_with_its_own_reason(world: NormalizationWorld) -> None:
    world.program(lambda b: b.update(action={"op": "abstain", "reason": "not reviewed"}),
                  "emit-native-status")  # fmt: skip
    found = batch(world)
    assert of(found, STATUS) == [] and len(of(found, SITE)) == 1
    assert (PERMIT, "/fields/status", "not reviewed") in reasons(found)


PROGRAMS: dict[str, tuple[Edit, str, str]] = {
    "a program that runs a model": (
        lambda w: (modelled(w.chain), w.rebind()), "unavailable",
        "model_execution_unavailable"),
    "two names for the program's own source": (
        lambda w: w.program(lambda b: b["mapping_edges"][0]["source_expression"].update(
            selector="other:/fields/status")), "invalid", "alias_ambiguous"),
    "an edge of an undeclared rule": (
        lambda w: w.program(lambda b: b["emission_rule_refs"].pop(0)), "invalid",
        "emission_rule_not_in_program"),
    "a declared rule that is no emission rule": (
        lambda w: w.program(lambda b: b["emission_rule_refs"].append(w.chain.ref("null-abstain"))),
        "invalid", "emission_rule_not_in_program"),
    "a value rule no edge reaches": (
        lambda w: w.program(lambda b: b["mapping_edges"][0].update(
            emission_rule_ref=w.chain.ref("emit-scoped-relation"))), "invalid",
        "emission_rule_not_reached"),
    "a relation no approved join states": (
        lambda w: w.program(lambda b: b.update(
            relation_predicate_ref=w.chain.ref("predicate.review_pending")), JOIN), "forbidden",
        "relation_without_approved_join"),
    "a join of another extent rule": (
        lambda w: w.program(lambda b: b.update(valid_extent_rule_ref=w.chain.ref("null-abstain")),
                            JOIN),
        "invalid", "extent_rule_differs"),
    "a witness key nobody knows": (
        lambda w: w.program(lambda b: b["body"].update(deduplicate_witnesses_by=["permit.other"]),
                            "relation-witness-grain"),
        "unavailable", "witness_key_unknown"),
    "a join that aggregates": (
        lambda w: w.program(lambda b: b["body"].update(aggregate="distinct_subject_count"),
                            "relation-witness-grain"),
        "unavailable", "aggregate_unavailable"),
    "a key that is no native key": (
        lambda w: w.program(lambda b: b["key_pairs"][0].update(
            key_rule_ref=w.chain.ref("null-abstain")), JOIN),
        "invalid", "rule_kind_mismatch"),
}  # fmt: skip


@pytest.mark.parametrize("case", PROGRAMS)
def test_a_program_nothing_can_execute_is_refused_whole(
    world: NormalizationWorld, case: str
) -> None:
    edit, kind, code = PROGRAMS[case]
    edit(world)
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == (kind, code), str(refused.value)


def test_a_rule_that_changed_since_is_refused(world: NormalizationWorld) -> None:
    """The emission rule the owner holds is no longer the one the program names."""
    ours = world.chain.emission_rule

    def changed(realm: str, tenant_id: str, ref: Any) -> Any:
        held = ours(realm, tenant_id, ref)
        return type(held)(held.body, "0" * 64, held.author_ids)

    world.chain.emission_rule = changed  # type: ignore[method-assign]
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert refused.value.kind == "stale"


# --- joins -------------------------------------------------------------------------------------


def test_a_pair_is_one_relation_however_often_it_was_observed(world: NormalizationWorld) -> None:
    """A second capture of the same licence witnesses the same relation; it is no second one."""
    another(world, "licence-again", LICENCE, None)
    (site,) = of(batch(world), SITE)
    assert [e["observation_ref"]["id"] for e in site["support"]] == [
        PERMIT, "licence-again", LICENCE,
    ]  # fmt: skip
    assert len(site["observation_clocks"]) == 3
    assert site["value"]["value"]["target"]["id"] == LICENCE_RECORD


def test_many_licences_of_one_permit_are_each_a_relation(world: NormalizationWorld) -> None:
    second_licence(world)
    world.request["limits"]["max_output_assertions"] = 3
    found = of(batch(world), SITE)
    assert {p["value"]["value"]["target"]["id"] for p in found} == {
        LICENCE_RECORD, "record-licence-b",
    }  # fmt: skip


def test_two_permits_of_one_licence_break_the_cardinality(world: NormalizationWorld) -> None:
    """The contract says one permit per licence: neither pair is picked."""
    second_permit(world)
    found = batch(world)
    assert of(found, SITE) == [] and len(of(found, STATUS)) == 2
    named = {o for o, _, r in reasons(found) if r.startswith("join_ambiguous")}
    assert named == {PERMIT, "permit-b"}


def test_a_retained_candidate_is_not_a_relation(world: NormalizationWorld) -> None:
    world.program(lambda b: b["body"].update(multiple_matches="retain_candidates"),
                  "ambiguity-abstain")  # fmt: skip
    second_permit(world)
    found = batch(world)
    assert of(found, SITE) == []
    assert any(r.startswith("join_candidate_retained") for _, _, r in reasons(found))


@pytest.mark.parametrize("value", [absent("explicit_null") | {"native_type": "null"}, absent()])
def test_a_null_key_joins_nothing(world: NormalizationWorld, value: dict[str, Any]) -> None:
    cell(world, LICENCE, "related_permit_id", **value)
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, "/fields/record_id", "join_abstained_missing_key") in reasons(found)


def test_an_excluded_missing_key_is_recorded_and_hides_no_pair(world: NormalizationWorld) -> None:
    world.program(lambda b: b["body"].update(missing_key="exclude_with_reason"), "null-abstain")
    second_licence(world)
    cell(world, "licence-b", "related_permit_id", **absent())
    found = batch(world)
    assert len(of(found, SITE)) == 1
    assert ("licence-b", "/fields/related_permit_id", "join_missing_key") in reasons(found)


def test_an_empty_or_unlike_key_is_no_match(world: NormalizationWorld) -> None:
    cell(world, LICENCE, "related_permit_id", native_value="7")
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert [d["code"] for d in result["diagnostics"]] == ["join_unmatched"]


@pytest.mark.parametrize(
    ("change", "reason"),
    [(lambda w: w.facts.authority.update({LICENCE: ("other", "synthetic-publisher")}), "pair_"),
     (lambda w: w.facts.authority.update({LICENCE: ("synthetic-publisher:permits", "other")}),
      "pair_"),
     (lambda w: w.native.observation(LICENCE)["observation_clock"].update(
         lower="2026-11-12T12:00:10Z", upper="2026-11-12T12:00:20Z"), "pair_"),
     (lambda w: w.native.observation(LICENCE)["observation_clock"].update(lower=None), "pair_"),
     (lambda w: w.native.observation(LICENCE)["observation_clock"].update(lower="2026-11-12"),
      "pair_")],
)  # fmt: skip
def test_equal_keys_are_not_yet_the_relation(
    world: NormalizationWorld, change: Edit, reason: str
) -> None:
    """Another key authority, another time and an unknown time each refuse the pair."""
    change(world)
    found = batch(world)
    assert of(found, SITE) == [] and len(of(found, STATUS)) == 1
    assert any(r.startswith(reason) for _, _, r in reasons(found))


@pytest.mark.parametrize("record", [PERMIT_RECORD, LICENCE_RECORD])
def test_a_pair_of_other_endpoint_types_is_refused(world: NormalizationWorld, record: str) -> None:
    name = PERMIT if record == PERMIT_RECORD else LICENCE
    world.native.handles[record]["body"]["record_kind"] = "Notice"
    world.native.bindings[name]["registered_type"] = "Notice"
    for binding in world.execution["native_subject_bindings"]:
        if binding["observation_id"] == name:
            binding["registered_type"] = "Notice"
    found = batch(world)
    assert of(found, SITE) == []
    assert any(r.startswith("pair_refused") for _, _, r in reasons(found))


@pytest.mark.parametrize(("literal", "truth"), [("elsewhere", "false"), (None, "unknown")])
def test_a_join_condition_must_hold_of_the_pair(
    world: NormalizationWorld, literal: str | None, truth: str
) -> None:
    """A second condition on a cell of the pair; only ``true`` supports the relation."""
    expression = copy.deepcopy(world.chain.records["crossref-equality"]["body"]["expression"])
    expression["left"]["selector"] = "permit:/fields/status"
    if literal is None:
        cell(world, PERMIT, "status", **absent())
    world.program(lambda b: b["body"].update(expression=expression), "crossref-equality")
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, "/fields/record_id", f"join_condition_{truth}") in reasons(found)


@pytest.mark.parametrize("like", [PERMIT, LICENCE])
def test_every_witness_of_a_pair_is_judged(world: NormalizationWorld, like: str) -> None:
    """The first witnesses agree; a later one was captured at another time."""
    later_one = "zz-" + like
    another(world, later_one, like, None)
    world.native.observation(later_one)["observation_clock"].update(
        lower="2026-11-12T12:00:10Z", upper="2026-11-12T12:00:20Z")  # fmt: skip
    found = batch(world)
    assert of(found, SITE) == []
    assert any(r.startswith("pair_refused") for _, _, r in reasons(found))


def test_the_contract_says_which_witnesses_are_one(world: NormalizationWorld) -> None:
    """Counted by permit alone, two licences of one permit are one relation of it."""
    world.program(lambda b: b["body"].update(deduplicate_witnesses_by=["permit.occurrence"]),
                  "relation-witness-grain")  # fmt: skip
    second_licence(world)
    world.request["limits"]["max_output_assertions"] = 3
    assert len(of(batch(world), SITE)) == 1


@pytest.mark.parametrize("swapped", ["subject_expression", "target_expression"])
def test_a_relation_joins_the_two_occurrences_of_its_pair(
    world: NormalizationWorld, swapped: str
) -> None:
    """Both ends are native handles, and one is not the end the contract names."""
    other = "licence" if swapped == "subject_expression" else "permit"
    world.program(lambda b: b["action"][swapped].update(selector=f"{other}:$source_record"),
                  "emit-scoped-relation")  # fmt: skip
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, "/fields/record_id", "relation_endpoint_not_native") in reasons(found)


NATIVE_KEY = {"state": "present", "native_type": "string", "native_value": "0007"}


@pytest.mark.parametrize(
    "changes",
    [{"state": "unavailable"}, {"native_type": "number"}, {"native_value": ""},
     {"native_value": 7}],
)  # fmt: skip
def test_only_a_present_native_string_is_a_key(changes: dict[str, Any]) -> None:
    assert key_text(NATIVE_KEY) == "0007" and key_text(None) is None
    assert key_text(NATIVE_KEY | changes) is None


def test_a_frame_that_is_not_whole_supports_no_pair(world: NormalizationWorld) -> None:
    """A batch member the request leaves out could be a second match."""
    world.native.add("licence-hidden", LICENCE, "record-hidden")
    found = batch(world)
    assert of(found, SITE) == [] and found["complete_in_declared_frame"] is False
    assert (PERMIT, "/fields/record_id", "join_frame_incomplete") in reasons(found)


# --- status ------------------------------------------------------------------------------------


def test_only_a_run_that_leaves_nothing_out_is_a_success(world: NormalizationWorld) -> None:
    world.program(lambda b: b.update(unmapped_selectors=[]), "mapping-proposal-1")
    assert batch(world)["status"] == "partial"  # the abstention on review_pending remains
    edge(target_predicate_ref=world.chain.ref(STATUS), relation="equivalent_in_scope")(world)
    world.runs.rows.clear()
    assert batch(world)["status"] == "success"
    world.runs.rows.clear()
    world.program(lambda b: b.update(unmapped_selectors=["x"]), "mapping-proposal-1")
    assert batch(world)["status"] == "partial"


def test_a_run_that_withheld_something_is_no_success(world: NormalizationWorld) -> None:
    """The withheld permit is no reason of any abstention, yet the run is not whole."""
    world.program(lambda b: b.update(unmapped_selectors=[]), "mapping-proposal-1")
    world.facts.outside.add(PERMIT)
    found = batch(world)
    assert (found["abstentions"], found["withheld_observations"]) == ([], 1)
    assert found["status"] == "partial"


def test_the_lineage_names_the_evidence_against_a_proposal_too(world: NormalizationWorld) -> None:
    """The dependency manifest is what a later change is traced by: a cell that would speak
    against the assertion is an input of it."""
    against = recorded_like(
        world, "against", "status-selector",
        body=copy.deepcopy(world.chain.records["status-selector"]["body"])
        | {"cell_or_region_selectors": ["permit:/fields/record_id"]},
    )  # fmt: skip
    world.program(
        lambda b: b["action"].update(contrary_selector_refs=[against]), "emit-native-status"
    )
    (status,) = of(batch(world), STATUS)
    assert [e["selector"] for e in status["contrary"]] == ["/fields/record_id"]
    (edges,) = world.facts.lineages
    (derived,) = [d for d in edges["derived"] if d["effect_id"] == status["effect_id"]]
    assert derived["from"] == [[PERMIT, "/fields/status"], [PERMIT, "/fields/record_id"]]


@pytest.mark.parametrize("reads", ["permit", "licence"])
def test_a_literal_edge_is_tried_only_where_its_rule_applies(
    world: NormalizationWorld, reads: str
) -> None:
    """It reads no cell, so its rule says which source it is about."""
    literal = {"op": "literal", "value": "ACTIVE"}
    world.program(
        lambda b: b["operators"].append(b["operators"][0] | {"op": "literal"}), "operators-1"
    )
    world.program(
        lambda b: b["action"].update(
            value_expression=literal,
            subject_expression={"op": "read", "selector": f"{reads}:$source_record"},
        ),
        "emit-native-status",
    )
    world.program(lambda b: b["body"].update(observation_alias=reads,
        cell_or_region_selectors=["/fields/status" if reads == "permit" else "/fields/licence_id"]),
        "status-selector")  # fmt: skip
    edge(source_expression=literal, target_predicate_ref=world.chain.ref(STATUS),
         relation="equivalent_in_scope")(world)  # fmt: skip
    found = batch(world)
    named = PERMIT if reads == "permit" else LICENCE
    (status,) = of(found, STATUS)
    assert status["support"][0]["observation_ref"]["id"] == named
    assert reasons(found) == set()


def test_the_program_judged_is_the_program_run(world: NormalizationWorld) -> None:
    """The run asks no second reader for the program: what the eligibility check answered."""
    world.run()
    assert world.chain.ref(PROGRAM) == plain(world.execution["program_ref"])
    assert world.chain.asked.count("compiled") == 3  # required, unmapped selectors, confirmed
