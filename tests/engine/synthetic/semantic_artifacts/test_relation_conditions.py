"""Every condition of every relation check has a change that it reports, exactly: the check, the
place and the reason. The change is resealed, so no digest or citation refuses it first, and a
condition that is removed fails its case here."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import CHECKS, IMPORT_ROWS
from engine.synthetic.semantic_artifacts.checks import relation_problems
from engine.synthetic.semantic_artifacts.findings import PINNED_FINDINGS
from tests.engine.synthetic.mutations import (
    Mutation,
    Selection,
    at,
    combined,
    drop,
    edit,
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

_IMPORT = {row[0]: index for index, row in enumerate(IMPORT_ROWS)}
ANOTHER_PACKET = {
    "kind": "native_batch_ready", "id": "another", "version": "1",
    "digest": {"algorithm": "sha256", "hex": "0" * 64, "subject": "manifest"},
}  # fmt: skip
ONE_KEY = "not one, for the join's one key"
VIEW, PROFILE = "view-NYCFootprintRecord", "profile-NYCFootprintRecord"


def _case(check: str, name: str, rest: str, detail: str, mutate: Mutation, label: str = "") -> Any:
    suffix = f"-{label}" if label else ""
    return pytest.param(
        mutate, (check, place(name, rest), detail), id=f"{check}{rest or '/' + name}{suffix}"
    )


def _set(check: str, name: str, rest: str, value: Any, detail: str, label: str = "") -> Any:
    """The member itself is changed and is where the problem is."""
    return _case(check, name, rest, detail, put(place(name, rest), value), label)


def _cited(check: str, name: str, rest: str, other: str, detail: str, *, many: bool = False) -> Any:
    """The member cites another held body and is where the problem is."""
    return _case(check, name, rest, detail, cite(name, rest, other, many=many))


def _add(name: str, rest: str, value: Any) -> Mutation:
    return edit(place(name, rest), lambda items: items.append(value))


def _sample(member: str, value: Any, label: str) -> Any:
    return _case(
        "evidence:views", VIEW, "/sample", "not a complete census",
        put(place(VIEW, f"/sample/{member}"), value), label,
    )  # fmt: skip


def _uncited_import(selection: Selection) -> None:
    """The policy cites its result schema twice; the manifest leaves the input schema out."""
    gone = ref_of(selection, "task-policy-1-input_schema_ref")
    cite("nyc-task", "/input_schema_ref", "task-policy-1-result_schema_ref")(selection)
    _drop_entry("task-policy-1-input_schema_ref")(selection)
    for entry in at(selection, place("nyc-closure", "/entries")):
        entry["requires"] = [r for r in entry["requires"] if r != gone]


def _repeat_entry(selection: Selection) -> None:
    edit(place("nyc-closure", "/entries"), lambda e: e.__setitem__(1, e[0]))(selection)


def _drop_entry(name: str) -> Mutation:
    def mutate(selection: Selection) -> None:
        ref = ref_of(selection, name)
        edit(place("nyc-closure"), lambda body: body.update(
            entries=[e for e in body["entries"] if e["ref"] != ref]
        ))(selection)  # fmt: skip

    return mutate


def _types_with_their_predicate(selection: Selection) -> None:
    """The join's endpoint types and the predicate's own words for them change together."""
    predicate = place("nyc:permit_references_footprint", "/purpose")
    text = at(selection, predicate)
    words = "source_link NYCDOBPermitOccurrence -> NYCFootprintRecord"
    assert words in text
    changed = "source_link NYCPLUTOContext -> NYCPLUTOContext"
    put(predicate, text.replace(words, changed))(selection)
    for member in ("allowed_subject_types", "allowed_target_types"):
        put(place("join-BIN", f"/{member}"), ["NYCPLUTOContext"])(selection)


def _requires_uncited(selection: Selection) -> None:
    ref = ref_of(selection, "nyc-oracle")
    edit(place("nyc-closure", "/entries/0/requires"), lambda r: r.append(ref))(selection)


EVIDENCE = [
    _set("reference:bodies", "nyc-program", "/compiler_ref",
         {"id": "program-compiler_ref", "version": "2", "kind": "ArtifactDescriptor",
          "schema_version": "1", "digest": "0" * 64}, "no exact body"),
    pytest.param(
        _uncited_import,
        ("reference:bodies", f"/imports/{_IMPORT['task-policy-1-input_schema_ref']}/body",
         "an import nothing cites"), id="reference:bodies-uncited-import",
    ),
    _case("evidence:views", VIEW, "/parent_packet_ref", "not the one packet's",
          put(place(VIEW, "/parent_packet_ref/id"), "D203-other")),
    _set("evidence:views", VIEW, "/parent_packet_kind", "other", "not the one packet's"),
    _set("evidence:views", VIEW, "/parent_packet_kind", "other", "not the packet's kind", "own"),
    _case("evidence:views", VIEW, "/consumer_receipt_ref", "not the one packet's",
          put(place(VIEW, "/consumer_receipt_ref/id"), "D203-other")),
    _case("evidence:views", VIEW, "/parent_packet_fingerprint", "not the packet's digest",
          put(place(VIEW, "/parent_packet_fingerprint/hex"), "0" * 64)),
    _sample("availability", "unavailable", "availability"),
    _sample("selection_method", "random", "method"),
    _sample("selected_count", 1, "partial"),
    _case("evidence:views", VIEW, "/sample", "not a complete census",
          combined(put(place(VIEW, "/sample/selected_count"), 0),
                   put(place(VIEW, "/sample/population_count"), 0)), "empty"),
    _sample("truncated", True, "truncated"),
    _sample("seed", 7, "seed"),
    _sample("missing_reason", "unknown", "missing"),
    _cited("evidence:views", VIEW, "/sample/frame_ref", "nyc-oracle", "not the frame"),
    _cited("evidence:views", VIEW, "/coverage_refs", "nyc-oracle", "not the frame", many=True),
    _cited("evidence:views", VIEW, "/source_contracts", "nyc-oracle", "not the scope's sources",
           many=True),
    _cited("evidence:views", VIEW, "/current_use_refs", "nyc-oracle", "not the evidence's",
           many=True),
    _cited("evidence:views", VIEW, "/retention_refs", "nyc-oracle", "not the use's", many=True),
    _set("evidence:views", VIEW, "/excluded_scope_reasons", ["x"],
         "not empty in a whole population"),
    _set("evidence:views", VIEW, "/extraction_versions", ["1"], "not empty in a whole population"),
    pytest.param(drop(f"/artifacts/{19}"),
                 ("evidence:views", "/artifacts", "not one profile per view"),
                 id="evidence:views-count"),
    _case("evidence:views", PROFILE, "", "not its view's source type",
          put(place(PROFILE, "/artifact/id"), "profile-Other")),
    _cited("evidence:views", PROFILE, "/packet_ref", "view-NYCPLUTOContext", "not its view"),
    _case("evidence:views", PROFILE, "/claims", "not one claim of each dimension",
          swap(place(PROFILE, "/claims"), 0, 1), "order"),
    _case("evidence:views", PROFILE, "/claims", "not one claim of each dimension",
          drop(place(PROFILE, "/claims/5")), "missing"),
    _set("evidence:views", PROFILE, "/source_semantics_effective_interval", {"kind": "unknown"},
         "an effective interval no source states"),
    _set("evidence:views", PROFILE, "/claims/2/claim_id", "x",
         "not the source type's claim of its dimension"),
    *(
        _case("evidence:views", PROFILE, "/claims/2",
              "an open claim in a profile that states none",
              put(place(PROFILE, f"/claims/2/{member}"), ["x"]), member)
        for member in ("contrary", "alternatives", "unknowns")
    ),
    _case("evidence:items", "proposal-BBL", "/namespace_evidence/0",
          "not the journey's one evidence item",
          put(place("proposal-BBL", "/namespace_evidence/0/locator"), "/other")),
    _case("evidence:items", "nyc-mapping", "/edges/1/support/0",
          "not the journey's one evidence item",
          drop(place("nyc-mapping", "/edges/1/support/0/capture_ref")), "no-capture"),
    _case("evidence:items", "nyc-mapping", "/edges/1/support/0",
          "not the journey's one evidence item",
          drop(place("nyc-mapping", "/edges/1/support/0/representation_ref")), "no-representation"),
    *(
        _case("evidence:items", "view-NYCDOBPermitOccurrence", "/evidence/0",
              "not the source document",
              cite("view-NYCDOBPermitOccurrence", f"/evidence/0/{member}", "nyc-oracle"), member)
        for member in ("capture_ref", "representation_ref")
    ),
    _case("scope:one", PROFILE, "/claims/3/scope", "scope_beyond",
          put(place(PROFILE, "/claims/3/scope/family_ids"), ["H2"])),
    _case("scope:one", "nyc-evaluation", "/eligible_scope", "scope_beyond",
          put(place("nyc-evaluation", "/eligible_scope/family_ids"), ["H2"])),
    _case("workload:one", "proposal-BIN", "/workload_binding", "not the journey's one binding",
          put(place("proposal-BIN", "/workload_binding/workload_ids"), ["Q03"])),
    _set("workload:one", "nyc-replay", "/affected_query_ids/1", "Q99",
         "not a workload of the binding"),
    _case("producer:statements", VIEW, "/sample/population_count", "not the native handles'",
          combined(put(place(VIEW, "/sample/selected_count"), 200),
                   put(place(VIEW, "/sample/population_count"), 200))),
    _case("producer:statements", "nyc-mapping", "/unmapped_selectors",
          "not the emission batch's: physical_operating_state, other",
          _add("nyc-mapping", "/unmapped_selectors", "other")),
    _set("producer:statements", "nyc-activation", "/policy_epoch", 4, "not the accepted batch's"),
]  # fmt: skip

REVIEW = "review-BBL"
RELATIONS = [
    _cited("review:decisions", REVIEW, "/subject_ref", "nyc-null", "review_of_another"),
    _set("review:decisions", REVIEW, "/decision", "rejected", "review_not_approving"),
    _set("review:decisions", REVIEW, "/independent_of_author", False, "review_not_independent"),
    _set("review:decisions", REVIEW, "/reviewer_id", "author-from-native-packet-1",
         "review_not_independent"),
    _set("review:decisions", REVIEW, "/required_unresolveds", ["x"],
         "review_unresolved_required"),
    _cited("review:decisions", REVIEW, "/evidence_refs", "nyc-oracle", "not the source document",
           many=True),
    _set("review:decisions", REVIEW, "/canonical_activation", True, "an activation claim"),
    _cited("review:decisions", REVIEW, "/reviewer_authority_ref", "nyc-authority",
           "not the review authority"),
    _set("review:decisions", "proposal-BBL", "/status", "opportunity_only",
         "opportunity_not_reviewable"),
    pytest.param(cite(REVIEW, "/subject_ref", "proposal-BIN"),
                 ("review:decisions", "/artifacts", "a subject decided twice"),
                 id="review:decisions-twice"),
    _set("relation:join_rules", "nyc-null", "/body/null_equals_null", True, "widens the join"),
    _set("relation:join_rules", "nyc-ambiguity", "/body/auto_select_first", True,
         "widens the join"),
    _set("relation:join_rules", "nyc-multiplicity", "/body/aggregate", "sum", "widens the join"),
    _cited("relation:join_rules", "nyc-multiplicity", "/body/measure_rule_ref", "nyc-null",
           "widens the join"),
    _set("relation:join_rules", "join-BUSINESS", "/grants_identity_equivalence", True,
         "grants identity"),
    *(
        _set("relation:join_rules", "nyc-mapping", f"/meaning_applicability/{member}", "other",
             "not the valid-extent rule's")
        for member in ("kind", "domain", "bounds", "uncertainty_basis", "meaning", "limitations")
    ),
    _set("relation:join_rules", "nyc-validity", "/body/extent/evidence_refs", [],
         "not the source document"),
    _case("relation:join_rules", "nyc-mapping", "/meaning_applicability/evidence_refs",
          "not the valid-extent rule's: synthetic-codebook, D203-source-document",
          _add("nyc-mapping", "/meaning_applicability/evidence_refs", "D203-source-document")),
    *(
        _case("relation:join_statements", "join-BIN", f"/{member}", "not its side's source type",
              _types_with_their_predicate)
        for member in ("allowed_subject_types", "allowed_target_types")
    ),
    pytest.param(drop("/artifacts/48"),
                 ("relation:join_statements", "/artifacts/48/instance/edges",
                  "not one join, edge and emission rule per relation"),
                 id="relation:join_statements-count"),
    _case("relation:join_statements", "nyc-mapping", "/joinability_proposal_refs",
          "not the joins'", swap(place("nyc-mapping", "/joinability_proposal_refs"), 0, 1)),
    _cited("relation:join_statements", "join-BBL", "/review_ref", "review-BIN",
           "review_of_another"),
    _case("relation:join_statements", "condition-BBL", "/body/expression", "not the key pair",
          put(place("condition-BBL", "/body/expression/right/selector"), "right:/fields/other")),
    _set("relation:join_statements", "join-BBL", "/condition_rule_refs", [], ONE_KEY, "none"),
    _case("relation:join_statements", "join-BBL", "/condition_rule_refs", ONE_KEY,
          edit(place("join-BBL", "/condition_rule_refs"), lambda rules: rules.append(rules[0])),
          "two"),
    _case("relation:join_statements", "join-BBL", "/key_pairs", ONE_KEY,
          edit(place("join-BBL", "/key_pairs"), lambda pairs: pairs.append(pairs[0])), "two"),
    _cited("relation:join_statements", "join-BBL", "/evidence_selector_refs", "evidence-BBL",
           "not one selector per side", many=True),
    _case("relation:join_statements", "evidence-right-BBL", "/body", "not the side's key cell",
          put(place("evidence-right-BBL", "/body/observation_alias"), "left"), "alias"),
    _case("relation:join_statements", "evidence-right-BBL", "/body", "not the side's key cell",
          put(place("evidence-right-BBL", "/body/cell_or_region_selectors"), ["/fields/other"]),
          "cell"),
    *(
        _set("relation:join_statements", "emit-BBL", f"/action/{member}",
             {"op": "read", "selector": "left:/fields/other"}, "not the approved join's")
        for member in ("subject_expression", "target_expression")
    ),
    _cited("relation:join_statements", "emit-BBL", "/action/relation_ref",
           "nyc:permit_references_footprint", "not the approved join's"),
    _cited("relation:join_statements", "emit-BBL", "/action/valid_extent_rule_ref", "nyc-null",
           "not the approved join's"),
    _case("relation:join_statements", "emit-BBL", "/action/support_selector_refs",
          "not the approved join's",
          swap(place("emit-BBL", "/action/support_selector_refs"), 0, 1)),
    _cited("relation:join_statements", "emit-BBL", "/action/contrary_selector_refs",
           "evidence-BBL", "not the approved join's", many=True),
    _cited("relation:join_statements", "nyc-mapping", "/edges/1/target_predicate_ref",
           "nyc:permit_references_footprint", "not the approved join's"),
    _cited("relation:join_statements", "nyc-mapping", "/edges/1/condition_rule_refs",
           "condition-BIN", "not the approved join's", many=True),
    _case("relation:join_statements", "nyc-mapping", "/edges/1/source_expression",
          "not the approved join's",
          put(place("nyc-mapping", "/edges/1/source_expression/selector"), "left:/fields/other")),
    _cited("relation:join_statements", "nyc-mapping", "/edges/1/native_preservation_rule_ref",
           "nyc-null", "not the approved join's"),
    *(
        _set("relation:join_statements", "nyc-mapping", f"/edges/1/{member}", ["x"],
             "not the approved join's")
        for member in ("contrary", "unresolveds")
    ),
    _set("descriptor:fixture_only", "nyc-oracle", "/runtime_authority", True,
         "claims runtime authority"),
    _set("descriptor:fixture_only", "nyc-oracle", "/content_status", "adopted",
         "not fixture text"),
    *(
        _set("descriptor:fixture_only", "nyc-oracle", f"/{member}", "other",
             "not the journey's one descriptor form")
        for member in ("owner", "contract")
    ),
    _set("descriptor:fixture_only", "nyc-oracle", "/purpose", "D203 fixture nyc-charter; x",
         "does not describe itself"),
    _case("descriptor:fixture_only", "nyc:permit_references_footprint", "/purpose",
          "does not describe itself",
          edit(place("nyc:permit_references_footprint"), lambda body: body.update(
              purpose=body["purpose"].replace("grants_identity=false", "grants_identity=true"))),
          "identity"),
]  # fmt: skip


def _chain(name: str, member: str, code: str) -> Any:
    many = member == "evaluation_refs"
    return _cited("chain:identities", name, f"/{member}", "nyc-oracle", code, many=many)


PROGRAM_CONTRACTS = (
    "compiler_ref", "runtime_ref", "transform_library_ref", "input_schema_ref",
    "output_schema_ref",
)  # fmt: skip
CHAIN = [
    _case("closure:members", "nyc-closure", "/entries/3/ref", "not a body the program needs",
          put(place("nyc-closure", "/entries/3/ref/digest"), "0" * 64)),
    _case("closure:members", "nyc-closure", "/entries/1/ref", "an entry repeated", _repeat_entry),
    _case("closure:members", "nyc-closure", "/entries", "without ['nyc-null']",
          _drop_entry("nyc-null")),
    _case("closure:members", "nyc-closure", "/entries", "not in the journey's order",
          swap(place("nyc-closure", "/entries"), 40, 41), "owned-order"),
    _case("closure:members", "nyc-closure", "/entries", "not in the journey's order",
          swap(place("nyc-closure", "/entries"), 1, 2), "imports-order"),
    _set("closure:members", "nyc-closure", "/entries/33/schema_def", "SemanticRule",
         "SemanticRule, not its kind publisher_documentation", "document"),
    _set("closure:members", "nyc-closure", "/entries/20/schema_def", "SemanticRule",
         "SemanticRule, not its kind ArtifactDescriptor", "descriptor"),
    _case("closure:members", "nyc-closure", "/entries/34/requires",
          "not its body's citations in their order",
          _add("nyc-closure", "/entries/34/requires", ANOTHER_PACKET), "native"),
    _case("closure:members", "nyc-closure", "/entries/0/requires",
          "not its body's citations in their order", _requires_uncited),
    _case("closure:members", "nyc-closure", "/entries/34/requires",
          "not its body's citations in their order",
          drop(place("nyc-closure", "/entries/34/requires/5")), "repeat"),
    _chain("nyc-program", "dependency_manifest_ref", "manifest_of_another"),
    *(_chain("nyc-compile", m, "compile_of_another")
      for m in ("program_ref", "dependency_manifest_ref")),
    *(_chain("nyc-evaluation", m, "evaluation_of_another")
      for m in ("program_ref", "dependency_manifest_ref", "task_policy_ref")),
    *(_chain("nyc-replay", m, "replay_of_another")
      for m in ("program_ref", "dependency_manifest_ref")),
    *(_chain("nyc-activation", m, "activation_of_another")
      for m in ("program_ref", "dependency_manifest_ref", "compile_record_ref", "evaluation_refs",
                "replay_impact_ref", "promotion_decision_ref", "task_policy_ref")),
    _cited("chain:identities", "nyc-activation", "/profile_review_ref", "review-BIN",
           "review_of_another"),
    *(
        _cited("chain:targets", "nyc-program", f"/{member}",
               f"program-{PROGRAM_CONTRACTS[i - 1]}", "the contract of another member")
        for i, member in enumerate(PROGRAM_CONTRACTS)
    ),
    _cited("chain:targets", "nyc-program", "/operator_registry_ref", "nyc-oracle",
           "not an operator registry"),
    _cited("chain:targets", "nyc-task", "/input_schema_ref", "task-policy-1-result_schema_ref",
           "the contract of another member"),
    _cited("chain:targets", "nyc-task", "/result_schema_ref", "task-policy-1-input_schema_ref",
           "the contract of another member"),
    _cited("chain:policy", "nyc-task", "/budget_ref", "nyc-oracle", "not the program's budget"),
    _set("chain:policy", "nyc-task", "/method", "model_assisted", "method_mismatch"),
    _cited("chain:policy", "nyc-task", "/allowed_model_program_refs", "nyc-oracle",
           "model_not_allowed", many=True),
    _set("chain:policy", "nyc-task", "/allowed_tools", ["x"], "a tool nothing uses"),
    _set("chain:policy", "nyc-task", "/canonical_write_authority", True,
         "claims canonical write authority"),
    _set("chain:policy", "nyc-task", "/output_sink", "canonical_store", "writes past proposals"),
    _set("chain:policy", "nyc-program", "/deterministic", False, "deterministic_mismatch"),
    *(
        _set("chain:evaluation", "nyc-evaluation", f"/{member}", value,
             "claims an executed evaluation")
        for member, value in (
            ("evidence_class", "observed"), ("result", "passed"), ("truth_basis", "human"),
            ("completed_at", "2026-11-12T12:13:00Z"), ("metric_readout_refs", ["x"]),
        )
    ),
    *(
        _cited("chain:evaluation", "nyc-evaluation", f"/{member}", "nyc-frame",
               "not the journey's own")
        for member in ("charter_ref", "oracle_ref", "input_manifest_ref")
    ),
    _set("chain:replay", "nyc-replay", "/replay_status", "passed", "claims an executed replay"),
    _cited("chain:replay", "nyc-replay", "/baseline_program_ref", "nyc-oracle",
           "replay_baseline_changed"),
    _case("chain:replay", "nyc-replay", "/baseline_program_ref", "replay_baseline_changed",
          cite("nyc-activation", "/expected_previous_binding_ref", "nyc-oracle"), "activation"),
    _set("chain:replay", "nyc-replay", "/correction_cause", "source_correction",
         "replay_cause_mismatch"),
    _set("chain:replay", "nyc-replay", "/withheld_count", 1, "impact_incomplete"),
    _set("chain:replay", "nyc-replay", "/unavailable_reasons", ["x"], "impact_incomplete"),
    _set("chain:replay", "nyc-replay", "/complete_scope", False, "impact_incomplete"),
    _cited("chain:replay", "nyc-replay", "/expected_head_refs", "nyc-oracle",
           "a head a first mapping replaces", many=True),
    _cited("chain:replay", "nyc-replay", "/repair_plan_ref", "nyc-frame", "not the journey's own"),
    _set("chain:replay", "nyc-replay", "/input_batch_refs", [], "not the one batch", "none"),
    _cited("chain:replay", "nyc-replay", "/input_batch_refs", "nyc-oracle", "not the one batch",
           many=True),
    _cited("chain:replay", "nyc-replay", "/affected_dependency_refs/1", "nyc-closure",
           "not a dependency of the program"),
    _case("chain:replay", "nyc-replay", "/affected_dependency_refs/2", "a dependency again",
          edit(place("nyc-replay", "/affected_dependency_refs"), lambda r: r.append(r[0]))),
    _set("chain:replay", "nyc-replay", "/affected_dependency_refs", [],
         "impact_incomplete: without profile-NYCDOBPermitOccurrence, without join-BIN, "
         "without join-BBL, without join-BUSINESS", "none"),
    _case("chain:replay", "nyc-replay", "/affected_dependency_refs",
          "impact_incomplete: without join-BBL, without join-BUSINESS, in another order",
          swap(place("nyc-replay", "/affected_dependency_refs"), 0, 1), "order"),
    _set("chain:replay", "nyc-replay", "/affected_assertion_ids", [],
         "names no assertion of this program: ", "none"),
    _set("chain:replay", "nyc-replay", "/affected_assertion_ids",
         ["expected-status", "expected-relation", "nyc-oracle"],
         "names no assertion of this program: expected-status, expected-relation, nyc-oracle",
         "held-name"),
    _set("chain:replay", "nyc-replay", "/affected_assertion_ids",
         [*(f"nyc-link-{i}" for i in range(7)), "nyc-link-0", "expected-status"],
         "impact_incomplete: without nyc-link-7, with expected-status, an item again", "partial"),
    _set("chain:promotion", "nyc-promotion", "/decision", "deny", "promotion_not_allowed"),
    *(
        _cited("chain:promotion", "nyc-promotion", f"/{member}", "nyc-frame",
               "promotion_of_another", many=member == "readout_refs")
        for member in ("program_ref", "proposal_ref", "dependency_manifest_ref", "readout_refs",
                       "replay_ref", "impact_ref", "policy_ref", "authority_ref",
                       "prior_binding_ref")
    ),
    _set("chain:promotion", "nyc-promotion", "/current_control_generation", 4,
         "promotion_of_another"),
    _set("chain:promotion", "nyc-promotion", "/discretion_mode", "D1", "discretion_exceeded"),
    _case("chain:promotion", "nyc-promotion", "/discretion_mode", "discretion_exceeded",
          cite("nyc-program", "/model_program_refs", "nyc-oracle", many=True), "model"),
    _set("chain:promotion", "nyc-promotion", "/allowed_effects", ["emit_proposal", "write"],
         "effect_not_allowed"),
    _cited("chain:promotion", "nyc-promotion", "/rollback_plan_ref", "nyc-frame",
           "not the journey's own"),
    _case("chain:promotion", "nyc-promotion", "/authority_ref", "not the journey's own",
          combined(cite("nyc-promotion", "/authority_ref", "nyc-review-authority"),
                   cite("nyc-activation", "/authority_ref", "nyc-review-authority")), "own"),
    _case("chain:promotion", "nyc-promotion", "/required_approval_refs",
          "approvals_not_exact: without review-BIN, without review-BBL, without review-BUSINESS, "
          "with nyc-frame",
          cite("nyc-promotion", "/required_approval_refs", "nyc-profile-review", "nyc-frame",
               many=True)),
    _case("chain:promotion", "nyc-promotion", "/required_approval_refs",
          "approvals_not_exact: without review-BBL, without review-BUSINESS, an item again",
          edit(place("nyc-promotion", "/required_approval_refs"), lambda r: r.append(r[1])),
          "again"),
    _case("chain:promotion", "nyc-promotion", "/required_approval_refs",
          "approvals_not_exact: without review-BBL, without review-BUSINESS, in another order",
          swap(place("nyc-promotion", "/required_approval_refs"), 0, 1), "order"),
    _set("chain:effect", "nyc-activation", "/state", "proposed", "activation_not_active"),
    _set("chain:effect", "nyc-activation", "/environment", "production", "environment_mismatch"),
    _set("chain:effect", "nyc-activation", "/writer", "other", "another writer"),
    _set("clock:order", "review-BBL", "/decided_at", "2026-11-12T12:12:01Z",
         "after the compile that rests on it"),
    _set("clock:order", "review-BBL", "/decided_at", "2026-11-12T12:02:59Z",
         "before the receipt of what it reviews", "early"),
    _set("clock:order", "nyc-activation", "/effective_at", "2026-11-12T12:11:59Z",
         "activation_precedes_evidence"),
    _set("clock:order", "nyc-activation", "/expires_at", "2026-11-12T12:15:00Z",
         "activation_expired"),
    _set("clock:order", "nyc-task", "/expiry", "2026-11-13T11:59:59Z",
         "activation_outlives_policy"),
    _set("clock:order", "nyc-promotion", "/expires_at", "2026-11-13T11:59:59Z",
         "activation_outlives_promotion"),
    pytest.param(
        put(place("nyc-activation", "/expires_at"), "2126-11-13T12:00:00Z"),
        ("clock:order", f"/imports/{_IMPORT['fixture-budget']}/body/expires_at",
         "activation_outlives_budget"), id="clock:order-budget",
    ),
]  # fmt: skip
NAMED = [
    _case("unresolved:reference", "view-NYCDOBPermitOccurrence", "/evidence/0/representation_ref",
          "publisher_documentation D203-source-document",
          cite("view-NYCDOBPermitOccurrence", "/evidence/0/capture_ref", "nyc-oracle"), "moved"),
    _case("unresolved:statement", "join-BIN", "/key_pairs/0/namespace",
          "D203:BIN of another-publisher",
          put(place("join-BIN", "/key_pairs/0/issuer"), "another-publisher")),
    _set("unresolved:name", "nyc-activation", "/outbox_ref", "other", "other"),
    _set("unresolved:name", "nyc-mapping", "/author_task_id", "other", "other"),
    _set("unresolved:name", "nyc-mapping", "/author_task_id", "nyc-oracle", "nyc-oracle", "held"),
    _set("unresolved:place", "nyc-oracle", "/schema_location", "design://nyc-charter",
         "design://nyc-charter"),
]  # fmt: skip


@pytest.mark.parametrize(("mutate", "expected"), EVIDENCE + RELATIONS + CHAIN + NAMED)
def test_a_broken_condition_is_reported_exactly(
    judge_relations: Judge, mutate: Mutation, expected: tuple[str, str, str]
) -> None:
    assert JourneyProblem(*expected) not in PINNED_FINDINGS
    assert JourneyProblem(*expected) in judge_relations(mutate)


def test_a_join_without_a_condition_leaves_the_next_joins_judged(judge_relations: Judge) -> None:
    """It is reported once, as what it is, and the joins after it are still compared."""
    found = judge_relations(
        combined(
            put(place("join-BIN", "/condition_rule_refs"), []),
            put(place("join-BUSINESS", "/condition_rule_refs"), []),
        )
    )
    stated = [p for p in found if p.check == "relation:join_statements" and p.detail == ONE_KEY]
    assert [p.pointer for p in stated] == [
        place("join-BIN", "/condition_rule_refs"), place("join-BUSINESS", "/condition_rule_refs"),
    ]  # fmt: skip


def test_every_check_has_a_condition_case() -> None:
    cased = {case.values[1][0] for case in EVIDENCE + RELATIONS + CHAIN}
    assert cased == {name for name, _ in CHECKS}


@pytest.mark.parametrize(
    ("member", "value", "detail"),
    [
        pytest.param("runtime_authority", True, "claims runtime authority", id="authority"),
        pytest.param("content_status", "adopted", "not fixture text", id="status"),
    ],
)
def test_an_imported_descriptor_is_fixture_text_too(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture,
    member: str, value: Any, detail: str,
) -> None:  # fmt: skip
    bodies = bodies_of(semantic_selection, journey_fixture)
    index = _IMPORT["program-compiler_ref"]
    held = bodies.imported[index]
    changed = dataclasses.replace(held, body={**held.body, member: value})
    imported = (*bodies.imported[:index], changed, *bodies.imported[index + 1 :])
    found = relation_problems(dataclasses.replace(bodies, imported=imported))
    at = f"/imports/{index}/body/{member}"
    assert JourneyProblem("descriptor:fixture_only", at, detail) in found


def test_an_effect_is_compared_with_other_programs_activations_only(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> None:
    """The same program's activation may hold the same effect; without any other activation the
    effect is not judged, which is a problem and not a pass."""
    bodies = bodies_of(semantic_selection, journey_fixture)
    own = bodies.only("ActivationBinding")

    def effect(*others: Any) -> list[str]:
        found = relation_problems(dataclasses.replace(bodies, other_activations=others))
        return [p.detail for p in found if p.check == "chain:effect"]

    assert effect(own.body) == []
    assert effect() == ["no other activation to compare with"]
    assert effect(*bodies.other_activations) == [
        "the effect key of another activation", "the effect fingerprint of another activation",
    ]  # fmt: skip
