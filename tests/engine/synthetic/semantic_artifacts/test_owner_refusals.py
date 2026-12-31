"""Every owner is asked: each leg has changes the existing owner refuses by its own code, at the
body's place in the journey. A leg that is removed, or an owner that is not asked about one of its
bodies, fails here."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.ontology import RegistryRefusal
from engine.semantic_programs import check_manifest
from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import LEGS, SOURCE_CONFLICTS, owners
from engine.synthetic.semantic_artifacts.answers import JourneyJoins
from engine.synthetic.semantic_artifacts.findings import PINNED_FINDINGS
from engine.synthetic.semantic_artifacts.owners import MAX_REPAIRS, owner_problems
from tests.engine.synthetic.mutations import (
    Mutation,
    Selection,
    at,
    checks_of,
    combined,
    drop,
    put,
    swap,
)
from tests.engine.synthetic.semantic_artifacts.support import (
    Judge,
    bodies_of,
    cite,
    place,
    ref_of,
)

MADE = "not what the owner makes of its inputs"


def _refused(check: str, name: str, rest: str, code: str, mutate: Mutation, label: str = "") -> Any:
    ident = f"{check}-{label or code}"
    return pytest.param(mutate, (check, place(name, rest), code), id=ident)


def _put(check: str, name: str, rest: str, value: Any, code: str, label: str = "") -> Any:
    return _refused(check, name, rest, code, put(place(name, rest), value), label)


def _cited(check: str, name: str, rest: str, other: str, code: str) -> Any:
    return _refused(check, name, rest, code, cite(name, rest, other))


def _without_entry(selection: Selection) -> None:
    ref = ref_of(selection, "condition-BIN")
    body = at(selection, place("nyc-closure"))
    body["entries"] = [e for e in body["entries"] if e["ref"] != ref]


def _unheld_leaf(selection: Selection) -> None:
    """The mapping, its entry's citations and the descriptor's own entry name one more descriptor
    that no producer holds: the manifest is closed and only the leaf itself can say so."""
    held = ref_of(selection, "nyc-task-trace")
    unheld = held | {"digest": "0" * 64}
    put(place("nyc-mapping", "/production_trace_refs/0"), unheld)(selection)
    for entry in at(selection, place("nyc-closure", "/entries")):
        entry["ref"] = unheld if entry["ref"] == held else entry["ref"]
        entry["requires"] = [unheld if r == held else r for r in entry["requires"]]


REFUSED = [
    _put("owner:semantic_rules", "evidence-BIN", "/body/cell_or_region_selectors/0", "fields",
         "selector_malformed"),
    _refused("owner:semantic_rules", "nyc-validity", "/body", "rule_schema_invalid",
             put(place("nyc-validity", "/body/mode"), "explicit")),
    _cited("owner:semantic_rules", "nyc-multiplicity", "/body/measure_rule_ref", "nyc-null",
           "measure_rule_mismatch"),
    _refused("owner:emission_rules", "emit-BUSINESS", "/action", "emission_schema_invalid",
             put(place("emit-BUSINESS", "/action/support_selector_refs"), [])),
    _refused("owner:source_profiles", "profile-NYCDCWPPermission",
             "/required_unresolved_claims/0", "required_unresolved_unknown",
             put(place("profile-NYCDCWPPermission", "/required_unresolved_claims"), ["x"])),
    _put("owner:source_profiles", "profile-NYCPLUTOContext", "/review_state", "active",
         "profile_schema_invalid"),
    _cited("owner:source_profiles", "profile-NYCPLUTOContext", "/packet_ref", "nyc-null",
           "packet_ref_wrong_kind"),
    _cited("owner:joinability", "proposal-BIN", "/temporal_rule_ref", "nyc-null",
           "rule_wrong_kind"),
    _cited("owner:joinability", "proposal-BBL", "/left_grain_ref", "profile-NYCDCWPPermission",
           "grain_not_source_profile"),
    _refused("owner:joinability", "proposal-BIN", "/right_key_components",
             "key_components_unpaired",
             put(place("proposal-BIN", "/left_key_components"), ["a", "b"])),
    _put("owner:joinability", "proposal-BUSINESS", "/status", "approved", "status_unsupported"),
    _put("owner:join_contracts", "join-BIN", "/cardinality", "one_one",
         "contract_differs_from_proposal"),
    _cited("owner:join_contracts", "join-BIN", "/review_ref", "review-BBL",
           "approving_review_unresolved"),
    _put("owner:join_contracts", "join-BBL", "/left_grain", "NYCDCWPPermission",
         "grain_not_proposed"),
    _refused("owner:join_contracts", "join-BBL", "/allowed_subject_types",
             "endpoint_types_not_declared",
             put(place("join-BBL", "/allowed_target_types"), ["NYCDCWPPermission"])),
    _refused("owner:join_contracts", "join-BUSINESS", "/left_grain", "grain_not_proposed",
             put(place("profile-NYCDCWPPermission", "/claims/2/statement"), "D203:Other"),
             "namespace-claim"),
    _put("owner:join_contracts", "join-BBL", "/key_pairs/0/left_selector", "/fields/other",
         "key_pairs_differ_from_proposal"),
    _put("owner:join_contracts", "join-BUSINESS", "/key_pairs/0/namespace", "D203:other",
         "key_authority_not_evidenced", "namespace"),
    _refused("owner:join_contracts", "join-BUSINESS", "/key_pairs/0/namespace",
             "key_authority_not_evidenced",
             put(place("join-BUSINESS", "/key_pairs/0/issuer"), "other"), "issuer"),
    _cited("owner:mapping", "nyc-mapping", "/evidence_view_ref", "view-NYCPLUTOContext",
           "evidence_view_differs"),
    _put("owner:mapping", "nyc-mapping", "/status", "approved", "status_unsupported"),
    _refused("owner:mapping", "nyc-mapping", "/edges/1", "edge_id_repeated",
             put(place("nyc-mapping", "/edges/1/edge_id"), "BIN")),
    _refused("owner:mapping", "nyc-program", "/emission_rule_refs/2", "emission_rule_unresolved",
             cite("nyc-program", "/emission_rule_refs", "emit-BIN", "emit-BBL", "nyc-null",
                  many=True)),
    _cited("owner:task_policy", "nyc-task", "/budget_ref", "nyc-null", "budget_unresolved"),
    _put("owner:task_policy", "nyc-task", "/expiry", "2026-11-12T12:15:00Z", "policy_expired"),
    _put("owner:task_policy", "nyc-task", "/method", "model_assisted", "policy_schema_invalid"),
    _refused("owner:task_policy", "nyc-task", "/budget_ref", "budget_expired",
             combined(put(place("nyc-activation", "/effective_at"), "2026-11-13T12:00:00Z"),
                      put(place("nyc-task", "/expiry"), "2126-01-01T00:00:00Z"))),
    _refused("owner:closure", "nyc-closure", "/entries/51/requires/5", "manifest_not_closed",
             _without_entry),
    pytest.param(
        _without_entry,
        ("owner:closure",
         place("nyc-closure") + "/proposal_ref/edges/0/condition_rule_refs/0",
         "dependency_missing"), id="owner:closure-walk",
    ),
    _put("owner:closure", "nyc-closure", "/entries/0/role", "other", "manifest_role_mismatch"),
    _refused("owner:closure", "nyc-closure", "/entries/1/schema_def",
             "manifest_schema_def_mismatch: program-compiler_ref as SemanticRule",
             put(place("nyc-closure", "/entries/1/schema_def"), "SemanticRule")),
    _refused("owner:closure", "nyc-closure", "/entries/73/requires",
             "manifest_requires_incomplete: nyc-task without nyc-source-schema, "
             "nyc-frame, task-policy-1-input_schema_ref, task-policy-1-result_schema_ref, "
             "fixture-budget",
             put(place("nyc-closure", "/entries/73/requires"), []), "unreached"),
    _refused("owner:closure", "nyc-closure", "/proposal_ref/production_trace_refs/0",
             "leaf_unresolved", _unheld_leaf),
    _refused("owner:closure", "nyc-closure", "/entries/52/requires",
             "manifest_requires_incomplete: join-BIN without review-BBL",
             cite("join-BIN", "/review_ref", "review-BBL"), "requires"),
    _cited("owner:program", "nyc-program", "/source_profile_ref", "profile-NYCPLUTOContext", MADE),
    _refused("owner:program", "nyc-program", "/approved_join_refs", MADE,
             swap(place("nyc-program", "/approved_join_refs"), 0, 1), "joins"),
    _refused("owner:program", "nyc-program", "/mapping_edges", MADE,
             drop(place("nyc-program", "/mapping_edges/2")), "edges"),
    _put("owner:program", "nyc-program", "/deterministic", False, MADE, "deterministic"),
    _put("owner:program", "nyc-program", "/note", "x", MADE, "extra-member"),
    _refused("owner:program", "nyc-program", "/execution_mode", MADE,
             drop(place("nyc-program", "/execution_mode")), "missing-member"),
    _refused("owner:compile_record", "nyc-compile", "/checks", MADE,
             drop(place("nyc-compile", "/checks/0")), "checks"),
    _put("owner:compile_record", "nyc-compile", "/status", "failed", MADE, "status"),
    _cited("owner:compile_record", "nyc-compile", "/compiler_ref", "program-runtime_ref", MADE),
]  # fmt: skip


@pytest.mark.parametrize(("mutate", "expected"), REFUSED)
def test_the_owner_refuses_by_its_own_code(
    judge_owners: Judge, mutate: Mutation, expected: tuple[str, str, str]
) -> None:
    assert JourneyProblem(*expected) not in PINNED_FINDINGS
    assert JourneyProblem(*expected) in judge_owners(mutate)


def test_every_leg_has_a_refusal() -> None:
    cased = {case.values[1][0] for case in REFUSED}
    assert cased == {name for name, _ in LEGS} | {"owner:program", "owner:compile_record"}


def test_the_owners_refuse_exactly_the_pinned_conflicts(judge_owners: Judge) -> None:
    """Of the unchanged bodies every owner refuses what is pinned, once each and nothing else."""
    found = judge_owners(lambda selection: None)
    assert found == [p for p in SOURCE_CONFLICTS if p.check.startswith("owner:")]


def test_an_unreadable_instant_blocks_the_owners(judge_owners: Judge) -> None:
    """Without the instant the owners judge at, none is asked and that is the problem."""
    (problem,) = judge_owners(put(place("nyc-activation", "/effective_at"), "today"))
    assert problem.check == "owner:instant"
    assert problem.detail.startswith("unevaluable: ValueError")


def test_a_body_a_leg_cannot_read_is_that_legs_problem(judge_owners: Judge) -> None:
    """One unreadable body is reported by its leg; the other legs still judge."""
    found = judge_owners(put(place("condition-BIN", "/body/expression/op"), "other"))
    assert ("owner:semantic_rules", "rule_schema_invalid") in {(p.check, p.detail) for p in found}
    assert ("owner:mapping", "unevaluable: KeyError: 'other'") in {
        (p.check, p.detail) for p in found
    }
    assert "owner:closure" in {p.check for p in found}


def _profile_ref(**changed: str) -> Mutation:
    def mutate(selection: Selection) -> None:
        ref = ref_of(selection, "profile-NYCDOBPermitOccurrence") | changed
        put(place("proposal-BIN", "/source_profile_refs/0"), ref)(selection)

    return mutate


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        pytest.param(put(place("nyc-profile-review", "/decision"), "reject"),
                     "profile_withdrawn", id="review-rejects"),
        pytest.param(put(place("profile-NYCDOBPermitOccurrence"), None),
                     "profile_unresolved", id="profile-unreadable"),
        pytest.param(_profile_ref(digest="0" * 64), "profile_unresolved", id="another-digest"),
        pytest.param(_profile_ref(kind="ArtifactDescriptor"), "profile_ref_wrong_kind",
                     id="another-kind"),
    ],
)  # fmt: skip
def test_a_refusal_never_leaves_the_checks(judge: Judge, mutate: Mutation, code: str) -> None:
    """The profile owner's refusal is a problem at the citation, and a fault elsewhere, which only
    a later leg and a relation check see, is reported as well."""
    second = put(place("nyc-task", "/method"), "model_assisted")
    found = judge(combined(mutate, second))
    at_ref = place("proposal-BIN", "/source_profile_refs/0")
    assert JourneyProblem("owner:joinability", at_ref, code) in found
    assert {"owner:task_policy", "chain:policy"} <= checks_of(found)


def test_whatever_an_owner_raises_is_its_legs_problem(
    judge_owners: Judge, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Raised where a leg expects no refusal, or as no refusal at all: named, and the legs after
    it still judge."""

    def refuse(*args: Any, **named: Any) -> Any:
        raise RegistryRefusal("invalid", "module_unknown")

    monkeypatch.setattr(owners, "compile_record_body", refuse)
    monkeypatch.setattr(JourneyJoins, "check", refuse)
    found = judge_owners(lambda selection: None)
    raised = "unevaluable: RegistryRefusal: invalid: module_unknown"
    assert JourneyProblem("owner:closure", "", raised) in found
    assert [p.pointer for p in found if p.detail == raised and p.check == "owner:joinability"] == [
        place(f"proposal-{name}") for name in ("BIN", "BBL", "BUSINESS")
    ]
    assert "owner:mapping" in checks_of(found)


def test_what_a_leg_found_before_a_failure_is_kept(
    judge_owners: Judge, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(manifest: Any) -> None:
        raise RuntimeError("no manifest")

    monkeypatch.setattr(owners, "check_manifest", fail)
    found = judge_owners(put(place("nyc-compile", "/status"), "failed"))
    status = JourneyProblem("owner:compile_record", place("nyc-compile", "/status"), MADE)
    failed = JourneyProblem("owner:closure", "", "unevaluable: RuntimeError: no manifest")
    assert found[-2:] == [status, failed]


def test_the_policys_budget_is_the_exact_imported_body(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> None:
    """A budget body that its cited identity does not name is refused where the policy cites it."""
    bodies = bodies_of(semantic_selection, journey_fixture)
    budget = bodies.imported[0]
    assert budget.kind == "BudgetProfile"
    changed = dataclasses.replace(budget, body={**budget.body, "output_records": 11})
    found = owner_problems(dataclasses.replace(bodies, imported=(changed, *bodies.imported[1:])))
    refused = [p.detail for p in found if p.check == "owner:task_policy"]
    assert [detail.startswith("unevaluable: ") for detail in refused] == [True]


def test_the_work_of_a_wrong_manifest_is_bounded(
    judge_owners: Judge, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every entry wrong: the owner is asked ``MAX_REPAIRS`` times, and that it was asked no more
    is itself reported."""
    asked = []

    def counted(manifest: Any) -> None:
        asked.append(len(manifest["entries"]))
        check_manifest(manifest)

    def wrong(selection: Selection) -> None:
        for entry in at(selection, place("nyc-closure", "/entries")):
            entry["schema_def"] = "EmissionRule"

    monkeypatch.setattr(owners, "check_manifest", counted)
    found = [p for p in judge_owners(wrong) if p.check == "owner:closure"]
    assert asked == [74] * MAX_REPAIRS
    last = f"refused {MAX_REPAIRS} times: not asked further"
    assert JourneyProblem("owner:closure", place("nyc-closure"), last) in found
