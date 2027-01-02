"""What the owners are told: only what the exact body of the asked kind states. Each question here
is one the journey's own bodies never ask, so no change of them would show a wrong answer."""

from __future__ import annotations

from typing import Any

import pytest

from engine.ontology import OntologyRegistry
from engine.semantic_proposals import ProposalRefusal
from engine.synthetic import REALM
from engine.synthetic.execution_journey import utc_instant
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts.answers import (
    TENANT,
    JourneyAnswers,
    JourneyJoins,
    JourneyProfiles,
    JourneyResolver,
    JourneyRules,
)
from tests.engine.synthetic.mutations import Selection, at, put
from tests.engine.synthetic.semantic_artifacts.support import bodies_of, place, ref_of, reseal

NOW = utc_instant("2026-01-01T00:00:00Z")


@pytest.fixture
def answers(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> JourneyAnswers:
    return JourneyAnswers(bodies_of(semantic_selection, journey_fixture))


def _resolver(answers: JourneyAnswers) -> JourneyResolver:
    rules, profiles = JourneyRules(answers, NOW), JourneyProfiles(answers, NOW)
    return JourneyResolver(rules, profiles, answers, answers, ontology=OntologyRegistry())


def _says(answers: JourneyAnswers, member: str, value: Any) -> bool:
    return answers.resolves(REALM, TENANT, member, value)


def test_a_body_of_another_kind_is_no_view_and_no_rule(
    answers: JourneyAnswers, semantic_selection: Selection
) -> None:
    view = ref_of(semantic_selection, "view-NYCDOBPermitOccurrence")
    rule = answers.bodies.of_kind("EmissionRule")[0].ref
    assert answers.view(REALM, TENANT, view, NOW) is not None
    assert answers.view(REALM, TENANT, rule, NOW) is None
    assert answers.rule(REALM, TENANT, rule) is not None
    assert answers.rule(REALM, TENANT, view) is None


def test_only_the_bound_workload_and_a_known_question_are_answered(
    answers: JourneyAnswers,
) -> None:
    binding = answers.workload_binding()
    assert _says(answers, "workload_binding", binding)
    assert not _says(answers, "workload_binding", {**binding, "other": "member"})
    assert not _says(answers, "another_statement", binding)


def test_a_grain_needs_both_claims_of_its_profile(
    semantic_selection: Selection, journey_fixture: PopulatedFixture
) -> None:
    """The namespace claim alone does not state it."""
    profile, grain = "profile-NYCDOBPermitOccurrence", "NYCDOBPermitOccurrence"

    def asked() -> bool:
        reseal(semantic_selection)
        question = {"grain_ref": ref_of(semantic_selection, profile), "grain": grain}
        held = JourneyAnswers(bodies_of(semantic_selection, journey_fixture))
        return _says(held, "grain", question)

    assert asked()
    claims = at(semantic_selection, place(profile, "/claims"))
    (index,) = [i for i, claim in enumerate(claims) if claim["dimension"] == "grain"]
    put(place(profile, f"/claims/{index}/claim_id"), "another-grain")(semantic_selection)
    assert not asked()


@pytest.mark.parametrize("member", ["allowed_subject_types", "allowed_target_types"])
def test_a_relation_has_one_type_at_each_end(answers: JourneyAnswers, member: str) -> None:
    join = answers.bodies.of_kind("ApprovedJoinContract")[0].body
    members = ("relation_predicate_ref", "allowed_subject_types", "allowed_target_types")
    stated = {name: join[name] for name in members}
    assert _says(answers, "relation_endpoints", stated)
    twice = [*stated[member], "Another"]
    assert not _says(answers, "relation_endpoints", {**stated, member: twice})


def test_an_unknown_profile_is_refused_before_its_review_is_asked(
    answers: JourneyAnswers, semantic_selection: Selection
) -> None:
    resolver = _resolver(answers)
    ref = ref_of(semantic_selection, "profile-NYCDOBPermitOccurrence")
    assert resolver.profile_reviewed(REALM, TENANT, ref, "/ref")
    with pytest.raises(ProposalRefusal) as refused:
        resolver.profile_reviewed(REALM, TENANT, ref | {"id": "another"}, "/ref")
    assert refused.value.code == "profile_unresolved"


def test_a_proposal_has_the_status_its_body_states(
    semantic_selection: Selection, journey_fixture: PopulatedFixture
) -> None:
    put(place("proposal-BBL", "/status"), "opportunity_only")(semantic_selection)
    reseal(semantic_selection)
    held = JourneyAnswers(bodies_of(semantic_selection, journey_fixture))
    joins = JourneyJoins(_resolver(held), held, NOW)
    states = [joins.proposal(REALM, f"proposal-{n}", tenant_id=TENANT) for n in ("BIN", "BBL")]
    assert [s and s.lifecycle for s in states] == ["proposed", "opportunity_only"]
