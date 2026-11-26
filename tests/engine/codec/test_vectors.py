"""Every declared D201 codec case and digest conformance vector, read from the exact pinned
accepted sources and never adjusted, plus checks that the oracle itself is not vacuous (FUND02
AC1, AC3).

The source files are frozen accepted design artifacts pinned by SHA-256, so asserting their case
counts and ids is an assertion over a frozen artifact, not over a living record.
"""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import conformance, load_pinned_json
from engine.codec.digests import PROFILES, digest, preimage
from tests.support.paths import REPO_ROOT

POSITIVE_IDS = [
    "nested-key-array-order",
    "decimal-equivalence",
    "unicode-not-normalized",
    "unicode-key-scalar-order",
    "own-digest-only",
    "decimal-strings-preserved",
]
NEGATIVE_IDS = [
    ("duplicate-decoded-key", "reject_duplicate_decoded_key"),
    ("lone-surrogate", "reject_lone_surrogate"),
    ("nonfinite", "reject_non_json_number"),
    ("numeric-token-bound", "reject_numeric_token_limit"),
    ("bom", "reject_utf8_bom"),
]
DIGEST_IDS = [
    ("proposal-stable", "canonical-change/2"),
    ("proposal-refenced", "canonical-change/2"),
    ("proposal-dependency-change", "canonical-change/2"),
    ("accepted-semantic", "accepted-assertion-semantic/1"),
    ("accepted-record", "accepted-assertion-record/1"),
    ("release-manifest", "release-manifest/2"),
    ("release-effect", "release-effect/2"),
    ("query-effect", "query-effect/1"),
    ("repair-stable", "repair-effect/1"),
    ("repair-retry", "repair-effect/1"),
    ("release-record", "release-record/1"),
    ("release-refenced", "release-effect/2"),
    ("query-same-key-changed-purpose", "query-effect/1"),
    ("normalization-stable", "normalize-effect/1"),
]


def test_the_sources_are_the_pinned_accepted_bytes() -> None:
    for path, sha in (
        (conformance.D201_CONTRACTS_PATH, conformance.D201_CONTRACTS_SHA256),
        (conformance.D201_FIXTURES_PATH, conformance.D201_FIXTURES_SHA256),
    ):
        assert hashlib.sha256((REPO_ROOT / path).read_bytes()).hexdigest() == sha
    with pytest.raises(ValueError, match="pinned"):
        load_pinned_json(b"{}", conformance.D201_CONTRACTS_SHA256, "altered")


def test_the_declared_case_set_is_complete(d201_contracts: Any, d201_fixtures: Any) -> None:
    vectors = d201_contracts["x-codec-vectors"]
    assert [case["id"] for case in vectors["positive"]] == POSITIVE_IDS
    assert [(c["id"], c["expected"]) for c in vectors["negative"]] == NEGATIVE_IDS
    cases = d201_fixtures["digest_vectors"]
    assert [(case["id"], case["profile"]) for case in cases] == DIGEST_IDS
    # Original qualification is retained, not upgraded by passing the vectors.
    assert vectors["status"] == (
        "designed exact byte/hash expectations; no production codec implementation run"
    )


def test_all_six_positive_and_five_negative_codec_cases(d201_contracts: Any) -> None:
    assert conformance.codec_vector_problems(d201_contracts["x-codec-vectors"]) == []


@pytest.mark.parametrize(("vector_id", "profile_id"), DIGEST_IDS)
def test_digest_vector(vectors: dict[str, Any], vector_id: str, profile_id: str) -> None:
    case = vectors[vector_id]
    assert case["profile"] == profile_id and profile_id in PROFILES
    out = preimage(profile_id, case["payload"])
    assert out == case["expected_preimage_utf8"].encode("utf-8")
    assert out.hex() == case["expected_preimage_hex"]
    assert digest(profile_id, case["payload"]).hex == case["expected_sha256"]
    assert hashlib.sha256(out).hexdigest() == case["expected_sha256"]


def test_all_fourteen_digest_vectors_and_their_relations(d201_fixtures: Any) -> None:
    cases = d201_fixtures["digest_vectors"]
    assert conformance.digest_vector_problems(cases) == []
    assert conformance.relation_problems(cases) == []


def test_vectors_hold_from_the_stdlib_view_too(d201_fixtures_stdlib: Any) -> None:
    """The same payloads decoded by stdlib json (ints, no floats) hash identically."""
    assert conformance.digest_vector_problems(d201_fixtures_stdlib["digest_vectors"]) == []


def _mutations(case: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for key in ("expected_preimage_utf8", "expected_preimage_hex", "expected_sha256"):
        changed = copy.deepcopy(case)
        value = changed[key]
        changed[key] = value[:-1] + ("1" if value[-1] != "1" else "2")
        out.append(changed)
    return out


def test_the_digest_oracle_flags_every_altered_expectation(d201_fixtures: Any) -> None:
    for case in d201_fixtures["digest_vectors"]:
        for changed in _mutations(case):
            assert conformance.digest_vector_problems([changed]), case["id"]
        unregistered = dict(case, profile="logical-artifact/9")
        assert conformance.digest_vector_problems([unregistered])


def test_the_codec_oracle_flags_altered_cases(d201_contracts: Any) -> None:
    vectors = d201_contracts["x-codec-vectors"]
    for index in range(len(vectors["positive"])):
        for changed in _mutations(vectors["positive"][index]):
            altered = copy.deepcopy(vectors)
            altered["positive"][index] = changed
            assert conformance.codec_vector_problems(altered)
    for index in range(len(vectors["negative"])):
        altered = copy.deepcopy(vectors)
        altered["negative"][index]["expected"] = "reject_something_else"
        assert conformance.codec_vector_problems(altered)
    accepted = copy.deepcopy(vectors)
    accepted["negative"][0]["input_json_text"] = '{"a":1}'
    assert conformance.codec_vector_problems(accepted)


def test_the_relation_oracle_flags_a_broken_relation(d201_fixtures: Any) -> None:
    cases = copy.deepcopy(d201_fixtures["digest_vectors"])
    by_id = {case["id"]: case for case in cases}
    by_id["proposal-refenced"]["expected_sha256"] = by_id["proposal-dependency-change"][
        "expected_sha256"
    ]
    assert conformance.relation_problems(cases)


def test_any_altered_payload_value_changes_the_digest(vectors: dict[str, Any]) -> None:
    """Hashes bind the whole subject: changing one leaf anywhere changes the digest."""

    def leaves(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        if isinstance(value, dict):
            return [p for k, v in value.items() for p in leaves(v, (*path, k))]
        if isinstance(value, list):
            return [p for i, v in enumerate(value) for p in leaves(v, (*path, i))]
        return [path]

    for case in vectors.values():
        base = digest(case["profile"], case["payload"]).hex
        paths = leaves(case["payload"])
        for path in paths[:: max(1, len(paths) // 25)]:
            changed = copy.deepcopy(case["payload"])
            target = changed
            for step in path[:-1]:
                target = target[step]
            old = target[path[-1]]
            target[path[-1]] = (old + "x") if isinstance(old, str) else "changed"
            assert digest(case["profile"], changed).hex != base, (case["id"], path)


def test_payloads_rendered_through_stdlib_json_are_not_preimages(vectors: dict[str, Any]) -> None:
    """A different serializer (stdlib json) is not engine-cjson/1, whatever its options."""
    case = vectors["normalization-stable"]
    stdlib = json.dumps(
        json.loads(cjson.encode(case["payload"])), sort_keys=True, separators=(",", ":")
    ).encode()
    assert b"enargeia/normalize-effect/1\n" + stdlib != preimage(case["profile"], case["payload"])
