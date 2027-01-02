"""The release manifest against D201's own vectors, and every way in which one is not a release of
the generation as it is now (ADR-324 §§1-2). Nothing here reads a database."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.generation_releases import (
    candidate_problem,
    differences,
    effect_fingerprint,
    manifest_digest,
    manifest_problem,
    release_manifest,
)
from engine.generation_releases.validation import attempted
from tests.support.canonical_commits import d201_registry
from tests.support.generation_releases import example, facts, resealed, serve_binding

DIGEST = "1f8fec31f6d891be37453c680a259ab31a4c0255c21cce85da47402714dac411"
FINGERPRINT = "7221995f938fda456f4ef6b470fa9ef8d594f7271fbdb8aff98acffda0317d33"


def test_the_digests_are_the_ones_of_the_design() -> None:
    body = example()
    assert (manifest_digest(body), effect_fingerprint(body)) == (DIGEST, FINGERPRINT)
    assert manifest_problem(body) is None and candidate_problem(facts(), body) is None


def test_another_attempt_is_the_same_effect_and_another_prior_head_is_not() -> None:
    body = example()
    attempt = body["publish_attempt"] | {"attempt_id": "publish-2"}
    again = resealed(body, publish_attempt=attempt)
    assert (again["manifest_digest"], again["fingerprint"]) == (DIGEST, FINGERPRINT)
    moved = resealed(body, expected_prior_release="release-0")
    assert moved["manifest_digest"] == DIGEST and moved["fingerprint"] != FINGERPRINT


def test_a_manifest_that_is_written_is_the_one_of_the_design() -> None:
    body = example()
    made = release_manifest(
        facts(), body["scope_vector"], body["compiler_ref"], release_id=body["release_id"],
        effect_key=body["effect_key"], prior=body["expected_prior_release"],
        root_id=body["root_budget_id"], attempt=body["publish_attempt"],
    )  # fmt: skip
    assert made == body


def test_an_attempt_that_is_written_makes_a_manifest() -> None:
    """It names its uses twice, and no part of one is the same object as a part of the other."""
    body = example()
    (own,) = body["publish_attempt"]["participants"]
    own = {k: v for k, v in own.items() if k != "current_policy_bindings"} | {"attempt_id": "x"}
    made = attempted(own, [serve_binding(3), serve_binding(4)], datetime(2026, 11, 12, tzinfo=UTC))
    assert made["participants"][0]["current_policy_bindings"] == made["read_policy_bindings"]
    assert manifest_problem(resealed(body, publish_attempt=made)) is None


def test_what_is_no_manifest_is_refused_by_what_is_wrong_with_it() -> None:
    body = example()
    unordered = body | {"scope_vector": list(reversed(body["scope_vector"]))}
    twice = body | {"components": [*body["components"], body["components"][0]]}
    for wrong, problem in (
        ({}, "candidate_malformed"), (None, "candidate_malformed"),
        (body | {"approved": True}, "candidate_malformed"),
        (unordered, "candidate_malformed"), (twice, "candidate_malformed"),
        (body | {"generation_id": "another"}, "manifest_digest_differs"),
        (body | {"manifest_digest": "0" * 64}, "manifest_digest_differs"),
        (body | {"effect_key": "another"}, "fingerprint_differs"),
    ):  # fmt: skip
        assert manifest_problem(wrong) == problem
        assert candidate_problem(facts(), wrong) == problem


def _component(position: int, **changes: Any) -> list[Any]:
    found = example()["components"]
    found[position] = found[position] | changes
    return list(found)


@pytest.mark.parametrize(
    ("changes", "problem"),
    [({"generation_id": "another"}, "candidate_generation_differs"),
     ({"storage_mode": "canonical_segments"}, "candidate_generation_differs"),
     ({"scope_vector": example()["scope_vector"][:1]}, "candidate_vector_differs"),
     ({"vector_validation_ref": d201_registry(10)["artifact"] | {"id": "another"}},
      "vector_validation_differs"),
     ({"components": example()["components"][1:]}, "components_incomplete"),
     ({"components": _component(0, required=False)}, "components_incomplete"),
     ({"components": _component(0, digest="0" * 64)}, "candidate_components_differ"),
     ({"components": _component(0, snapshot_id="AB2-other")}, "candidate_components_differ")],
)  # fmt: skip
def test_a_candidate_with_its_own_right_digests_is_still_judged(
    changes: dict[str, Any], problem: str
) -> None:
    """Its author can compute both digests, so they prove nothing of the generation."""
    assert candidate_problem(facts(), resealed(example(), **changes)) == problem


def test_the_rows_and_the_proof_of_now_decide() -> None:
    body, held = example(), facts()
    kind = body["components"][0]["kind"]
    proof = d201_registry(10)
    for changed, problem in (
        (replace(held, found={**held.found, kind: "0" * 64}), "components_differ"),
        (replace(held, found={k: d for k, d in held.found.items() if k != kind}),
         "components_differ"),
        (replace(held, required=held.required | {"text_index"}), "components_incomplete"),
        (replace(held, proof=proof | {"result": "incoherent"}), "vector_validation_differs"),
        (replace(held, proof=proof | {"missing_or_future_requirements": ["x"]}),
         "vector_validation_differs"),
        (replace(held, proof=proof | {"vector": proof["vector"][:1]}),
         "vector_validation_differs"),
    ):  # fmt: skip
        assert candidate_problem(changed, body) == problem


def test_a_sequence_is_no_truth_value() -> None:
    body = example()
    body["scope_vector"][0]["knowledge_sequence"] = True
    assert manifest_problem(body) == "candidate_malformed"


def test_two_releases_differ_in_what_they_pin_and_not_in_who_published_them() -> None:
    before = example()
    assert differences(before, resealed(before, release_id="another", effect_key="another")) == ()
    scopes = before["scope_vector"]
    after = resealed(
        before, generation_id="generation-2",
        scope_vector=[scopes[0] | {"knowledge_sequence": 3}],
        components=_component(0, digest="0" * 64),
    )  # fmt: skip
    found = {d.path: (d.before, d.after) for d in differences(before, after)}
    name = before["components"][0]["component_id"]
    assert found == {
        "/generation_id": (before["generation_id"], "generation-2"),
        "/scope_vector/A/knowledge_sequence": (2, 3),
        "/scope_vector/B": (scopes[1], None),
        f"/components/{name}/digest": (before["components"][0]["digest"], "0" * 64),
    }
