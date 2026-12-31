"""Which change it is, by what is known of it (09 §7.2; REQ-EVENT-0002; ADR-295, ADR-298)."""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations
from typing import Any

import pytest

from engine.causal_lineage import (
    TRIGGERS,
    Classified,
    Evidence,
    Graph,
    Unclassified,
    cause_of,
    contain,
    impact,
)
from engine.checkout import repository_root
from engine.codec import parse
from engine.schemas import D202
from tests.support.causal_lineage import assertion

SEEN = Evidence(observed=True, first_look=False, same_signature=False, conflicts=False,
                precedes_known=False)  # fmt: skip
A, R = assertion("A"), assertion("R")


# --- which change it is -----------------------------------------------------------------------
CAUSES: list[tuple[Evidence, str, str | None, str]] = [
    (replace(SEEN, first_look=True), "baseline", None, "none"),
    (replace(SEEN, same_signature=True), "repeated_observation", None, "none"),
    (SEEN, "new_observation", "new_observation", "source"),
    (replace(SEEN, precedes_known=True), "historical_addition", "historical_addition", "source"),
    (replace(SEEN, declared="correction"), "source_correction", "source_correction", "source"),
    (replace(SEEN, declared="retraction"), "source_retraction", "source_retraction", "source"),
    (replace(SEEN, conflicts=True), "conflict", "conflict", "source"),
    (Evidence(observed=True, absent_in="complete"), "view_absence", "new_observation", "source"),
    (Evidence(reinterpreted="SemanticMappingProfile"), "mapping_change", "mapping_change",
     "system_interpretation"),
    (Evidence(reinterpreted="ModelProgramVersion"), "mapping_change", "mapping_change",
     "system_interpretation"),
    (Evidence(reinterpreted="OntologyVersion"), "ontology_migration", "ontology_migration",
     "system_interpretation"),
    (Evidence(reinterpreted="MembershipPlan"), "identity_change", "identity_change", "identity"),
    (Evidence(control="restricted"), "policy_withdrawal", "policy_withdrawal", "policy"),
    (Evidence(control="restored"), "permission_restoration", "permission_restoration", "policy"),
    (Evidence(control="body_lost"), "body_loss", "body_loss", "body"),
]  # fmt: skip


@pytest.mark.parametrize(("evidence", "name", "repair", "origin"), CAUSES)
def test_a_cause_is_read_from_its_evidence(
    evidence: Evidence, name: str, repair: str | None, origin: str
) -> None:
    found = cause_of(evidence)
    assert isinstance(found, Classified)
    trigger = found.trigger
    assert (trigger.name, trigger.cause, trigger.origin) == (name, repair, origin)
    assert found.private_to is None
    private = cause_of(replace(evidence, tenant_id="t"))
    assert private == Classified(trigger, "t")  # a tenant's own, whatever the cause is


@pytest.mark.parametrize("frame", ["partial", "failed", "view_limited"])
def test_a_limited_absence_closes_nothing_and_is_no_event(frame: Any) -> None:
    found = cause_of(Evidence(observed=True, absent_in=frame))
    assert found == Classified(TRIGGERS["limited_absence"])
    trigger = TRIGGERS["limited_absence"]
    assert (trigger.cause, trigger.origin, trigger.closes) == (None, "none", False)


@pytest.mark.parametrize(
    ("evidence", "reason"),
    [
        (Evidence(), "no_cause_stated"),
        (replace(SEEN, control="restricted"), "several_causes_stated"),
        (replace(SEEN, reinterpreted="OntologyVersion"), "several_causes_stated"),
        (Evidence(reinterpreted="something"), "reinterpreted_unknown"),
        (Evidence(control="else"), "control_unknown"),  # type: ignore[arg-type]
        (replace(SEEN, absent_in="gone"), "absent_in_unknown"),  # type: ignore[arg-type]
        (replace(SEEN, declared="typo"), "declared_unknown"),  # type: ignore[arg-type]
        (replace(SEEN, first_look="no"), "first_look_unknown"),  # type: ignore[arg-type]
        (replace(SEEN, conflicts=0), "conflicts_unknown"),  # type: ignore[arg-type]
        (replace(SEEN, observed=None), "observed_unknown"),  # type: ignore[arg-type]
        (Evidence(declared="retraction"), "observation_not_stated"),
        (Evidence(conflicts=True), "observation_not_stated"),
        (Evidence(absent_in="complete"), "observation_not_stated"),
        (Evidence(observed=True), "observation_not_compared"),
        (replace(SEEN, first_look=None), "observation_not_compared"),
        (replace(SEEN, same_signature=None), "observation_not_compared"),
        (replace(SEEN, conflicts=None), "observation_not_compared"),
        (replace(SEEN, precedes_known=None), "observation_not_compared"),
    ],
)
def test_what_the_evidence_does_not_say_is_not_guessed(evidence: Evidence, reason: str) -> None:
    found = cause_of(evidence)
    assert found == Unclassified(reason)
    plan = contain(impact(Graph({}, frozenset({A}), frozenset()), [R]), found, {}, [A])
    assert plan.barrier_first and plan.effective
    assert cause_of(replace(evidence, tenant_id="t")) == Unclassified(reason, "t")


# Each word an observation can say, and the one that stands where two do explain each other.
WORDS: dict[str, Any] = {
    "declared": "correction", "absent_in": "complete", "first_look": True, "conflicts": True,
    "same_signature": True, "precedes_known": True,
}  # fmt: skip
EXPLAINED = {
    frozenset({"declared", "absent_in"}): "source_correction",
    frozenset({"first_look", "conflicts"}): "conflict",
}


@pytest.mark.parametrize("pair", list(combinations(WORDS, 2)), ids="-".join)
def test_two_things_seen_are_one_cause_only_where_one_explains_the_other(
    pair: tuple[str, str],
) -> None:
    found = cause_of(replace(SEEN, **{name: WORDS[name] for name in pair}))
    explained = EXPLAINED.get(frozenset(pair))
    if explained is None:
        assert found == Unclassified("several_causes_stated")
    else:
        assert found == Classified(TRIGGERS[explained])


@pytest.mark.parametrize("word", list(WORDS))
@pytest.mark.parametrize("ours", [{"control": "restored"}, {"reinterpreted": "OntologyVersion"}])
def test_what_a_source_showed_is_never_hidden_by_another_cause(word: str, ours: Any) -> None:
    """With and without the observation itself: a permission that came back beside a retraction
    must not end the holding of what was retracted."""
    for observed in (True, False):
        found = cause_of(Evidence(observed=observed, **{word: WORDS[word]}, **ours))
        assert found == Unclassified("several_causes_stated")


def test_a_permission_and_a_reading_that_changed_together_are_no_one_cause() -> None:
    both = Evidence(control="restored", reinterpreted="OntologyVersion")
    assert cause_of(both) == Unclassified("several_causes_stated")


@pytest.mark.parametrize("missing", ["conflicts", "first_look", "same_signature"])
def test_a_milder_cause_is_not_said_before_the_graver_one_is_excluded(missing: str) -> None:
    for word in ("first_look", "same_signature", "precedes_known"):
        if word != missing:
            seen = replace(SEEN, **{word: True, missing: None})
            found = cause_of(seen)
            if (word, missing) == ("first_look", "same_signature"):
                assert found == Classified(TRIGGERS["baseline"])  # there is nothing it repeats
            else:
                assert found == Unclassified("observation_not_compared"), word


def test_every_cause_of_a_repair_has_its_row_and_only_repairs_may_close() -> None:
    contracts: Any = parse((repository_root() / D202.path).read_bytes())
    causes = set(contracts["$defs"]["RepairPlan"]["properties"]["cause"]["enum"])
    assert {t.cause for t in TRIGGERS.values() if t.cause is not None} == causes
    assert {t.name for t in TRIGGERS.values() if t.closes} == {
        "source_correction", "source_retraction", "mapping_change", "ontology_migration",
        "identity_change",
    }  # fmt: skip
    assert {t.name for t in TRIGGERS.values() if t.containment == "barrier_first"} == {
        "policy_withdrawal", "body_loss"}  # fmt: skip


READINGS = {
    "mapping_change": (
        "SemanticMappingProfile", "MappingProposal", "ApprovedJoinContract", "SemanticRule",
        "EmissionRule", "TransformRule", "OperatorRegistryVersion", "NativePreservationProfile",
        "SemanticProgram", "ModelProgramVersion", "ActivationBinding", "F3.CodeMapping",
    ),
    "ontology_migration": (
        "OntologyVersion", "predicate_revision", "type_revision", "concept_revision",
        "unit_definition",
    ),
    "identity_change": ("MembershipPlan", "ResolutionPolicy", "entity_anchor"),
}  # fmt: skip


@pytest.mark.parametrize(
    ("kind", "name"), [(kind, name) for name, kinds in READINGS.items() for kind in kinds]
)
def test_each_of_our_own_artifacts_changes_a_reading(kind: str, name: str) -> None:
    found = cause_of(Evidence(reinterpreted=kind))
    assert found == Classified(TRIGGERS[name]) and TRIGGERS[name].origin in (
        "system_interpretation", "identity")  # fmt: skip
