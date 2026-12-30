"""The companion's failure tests, at the static layer: each named failure is refused, and one that
only the complete original can tell fails the exact oracle."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.semantic_artifacts import ARTIFACT_ROWS, SemanticArtifacts
from tests.engine.synthetic.mutations import Mutation, checks_of, combined, drop, put, swap
from tests.engine.synthetic.semantic_artifacts.support import Judge, cite, place, resealed


@pytest.mark.parametrize("name", [name for name, _ in ARTIFACT_ROWS])
def test_a_changed_body_with_its_digest_unchanged_is_refused(judge: Judge, name: str) -> None:
    """Every body: a member added under the old digest is refused at that body's digest."""
    found = judge(put(place(name, "/note"), "changed"))
    assert ("digest:body", place(name, "/artifact/digest")) in {(p.check, p.pointer) for p in found}


@pytest.mark.parametrize("member", ["id", "version", "kind", "schema_version", "digest"])
def test_a_reference_that_differs_in_one_member_is_refused(judge: Judge, member: str) -> None:
    """Identity is all five members: a citation differing in one names no body."""
    at = place("nyc-activation", "/program_ref")
    found = judge(resealed(put(f"{at}/{member}", "0" * 64)))
    assert JourneyProblem("reference:bodies", at, "no exact body") in found
    assert JourneyProblem("chain:identities", at, "activation_of_another") in found


@pytest.mark.parametrize("member", ["version", "schema_version"])
def test_a_newer_body_is_not_the_cited_one(judge: Judge, member: str) -> None:
    """A body re-issued under a new version is found by no citation of the old one."""
    found = judge(put(place("nyc-program", f"/artifact/{member}"), "2"))
    unresolved = {p.pointer for p in found if p.check == "reference:bodies"}
    assert {place("nyc-activation", "/program_ref"), place("nyc-compile", "/program_ref")} <= (
        unresolved
    )


@pytest.mark.parametrize(
    ("mutate", "checks"),
    [
        pytest.param(cite("nyc-activation", "/expected_previous_binding_ref", "nyc-oracle"),
                     {"chain:replay", "chain:promotion"}, id="another-head"),
        pytest.param(put(place("nyc-activation", "/control_generation"), 4),
                     {"chain:promotion"}, id="another-control-generation"),
        pytest.param(put(place("nyc-task", "/expiry"), "2026-11-12T12:14:00Z"),
                     {"owner:task_policy", "clock:order"}, id="policy-expired"),
        pytest.param(put(place("proposal-BIN", "/left_key_components"), ["other"]),
                     {"owner:join_contracts"}, id="wrong-native-key"),
        pytest.param(put(place("join-BIN", "/right_grain"), "NYCPLUTOContext"),
                     {"owner:join_contracts"}, id="wrong-grain"),
        pytest.param(put(place("nyc-compile", "/compiled_at"), "2026-11-12T12:16:00Z"),
                     {"clock:order"}, id="wrong-clock"),
        pytest.param(put(place("nyc-promotion", "/allowed_effects"), ["emit_assertion"]),
                     {"chain:promotion"}, id="forbidden-effect"),
        pytest.param(put(place("nyc-task", "/canonical_write_authority"), True),
                     {"chain:policy", "owner:task_policy"}, id="canonical-write"),
        pytest.param(put(place("nyc-closure", "/resolution"), "latest"),
                     {"schema:DependencyManifest"}, id="latest-resolution"),
        pytest.param(combined(drop(place("nyc-program", "/approved_join_refs/2")),
                              drop(place("nyc-program", "/emission_rule_refs/2"))),
                     {"owner:program"}, id="missing-relation"),
    ],
)  # fmt: skip
def test_a_changed_state_is_refused_by_its_owner_or_relation(
    judge: Judge, mutate: Mutation, checks: set[str]
) -> None:
    assert checks <= checks_of(judge(resealed(mutate)))


@pytest.mark.parametrize(
    ("selector", "change"),
    [
        pytest.param("/artifacts", lambda rows: rows.pop(), id="missing-body"),
        pytest.param("/artifacts", lambda rows: rows.insert(0, rows.pop()), id="reordered-bodies"),
        pytest.param("/imports", lambda rows: rows.pop(), id="missing-import"),
        pytest.param("/artifacts",
                     lambda rows: rows[56]["instance"]["affected_assertion_ids"].reverse(),
                     id="reordered-assertions"),
        pytest.param("/artifacts", lambda rows: rows[58]["instance"].update(policy_epoch=4),
                     id="another-policy-epoch"),
        pytest.param("/artifacts", lambda rows: rows[58]["instance"].update(policy_epoch=3.0),
                     id="another-json-type"),
        pytest.param("/artifacts", lambda rows: rows[55]["instance"].pop("completed_at"),
                     id="missing-null"),
    ],
)  # fmt: skip
def test_the_oracle_is_the_exact_member(
    semantic_artifacts: SemanticArtifacts, selector: str, change: Any
) -> None:
    """The original passes; a changed, missing, reordered or retyped value of it does not."""
    produced = semantic_artifacts.selection(selector)
    assert semantic_artifacts.oracle_problems(selector, produced) == []
    change(produced)
    assert semantic_artifacts.oracle_problems(selector, produced) != []


def test_reordered_edges_and_joins_are_refused(judge: Judge) -> None:
    found = judge(resealed(swap(place("nyc-mapping", "/edges"), 0, 1)))
    assert {"relation:join_statements", "owner:program"} <= checks_of(found)
