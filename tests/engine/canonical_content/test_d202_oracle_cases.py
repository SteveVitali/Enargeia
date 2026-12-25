"""The D202 content oracle cases DATA02C owns (D202-fixtures.json ``oracle_rules`` and schema
examples 10, 11, 13, 15, 16, 22, 23 and 28), executed against the streamed union validator.

Each case records its schema verdict (the one validator over the registered definitions, and
the independent oracle for the two definitions the production registry does not hold) apart from
its implemented structural/semantic verdict: oracle rule 5, a structural schema pass is not a
semantic pass. The semantic verdicts here are the content owner's own structural union and
allocation checks with fixture-registered owners; assertion meaning, evidence and current
authority are the registered handlers' (none here is a real one). Synthetic fixture state only.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, decode_allocation
from engine.canonical_content import (
    ContentLimits,
    assemble,
    decode_manifest,
    decode_partition,
    references,
    require_bijection,
    require_references,
)
from engine.codec import VersionRef
from engine.schemas import D201, D202
from tests.support.canonical_content import (
    d202_example,
    d202_oracle_rules,
    oracle_valid,
    resolving,
)

LIMITS = ContentLimits()
RELATION = '["assertion_effects","expected-scoped-relation"]'
STATUS = '["assertion_effects","expected-status"]'


def instance(index: int) -> dict[str, Any]:
    return d202_example(index)["instance"]


def partitions() -> Any:
    return resolving(instance(15), instance(16))


def as_set(items: Any) -> set[tuple[str, str, str]]:
    """Items compared as a declared set (oracle rule 1: only set order is normalized)."""
    from engine.codec import encode

    return {(i.category, i.key, encode(dict(i.body)).decode()) for i in items}


def test_the_oracle_rules_are_the_pinned_five() -> None:
    rules = d202_oracle_rules()
    assert len(rules) == 5
    assert rules[4] == (
        "A structural schema pass is not a semantic pass; schema_valid and semantic_valid are"
        " distinct."
    )


@pytest.mark.parametrize(
    ("index", "definition", "document"),
    [
        (10, "ContentManifest", D202),
        (11, "ContentManifest", D202),
        (13, "ContentManifest", D202),
        (22, "ContentManifest", D202),
        (15, "PartitionContent", D202),
        (16, "PartitionContent", D202),
        (23, "EffectAllocationManifest", D201),
        (28, "EffectAllocationManifest", D201),
    ],
)
def test_each_case_is_schema_valid_as_declared(index: int, definition: str, document: Any) -> None:
    case = d202_example(index)
    assert case["definition"] == definition
    assert case["schema_valid"] is True
    assert oracle_valid(case["instance"], document, definition)
    decoder = {
        "ContentManifest": decode_manifest,
        "PartitionContent": decode_partition,
        "EffectAllocationManifest": decode_allocation,
    }[definition]
    decoder(case["instance"])  # the production composition agrees with the oracle


def test_case_10_the_inline_two_effect_manifest_assembles_completely() -> None:
    union = assemble(instance(10), resolving(), LIMITS)
    assert union.storage_form == "inline"
    assert union.allocation_keys() == (RELATION, STATUS)
    assert dict(union.counts)["assertions"] == 2
    assert union.base_snapshot == (("fixture-scope", 0),)
    assert union.partitions == ()


def test_case_11_the_partitioned_manifest_holds_the_same_exact_effects_as_inline() -> None:
    union = assemble(instance(11), partitions(), LIMITS)
    inline = assemble(instance(10), resolving(), LIMITS)
    assert as_set(union.items) == as_set(inline.items)
    assert [(p.ordinal, p.partition_id, p.first_effect_key) for p in union.partitions] == [
        (0, "p1", RELATION),
        (1, "p0", STATUS),
    ]
    assert [p.byte_count for p in union.partitions] == [6864, 5770]


@pytest.mark.parametrize("missing", [15, 16])
def test_case_11_has_no_acceptance_until_both_partitions_are_validated(missing: int) -> None:
    present = instance(16 if missing == 15 else 15)
    with pytest.raises(CommitRefusal) as caught:
        assemble(instance(11), resolving(present), LIMITS)
    assert (caught.value.code, caught.value.disposition) == ("partition_unavailable", "unavailable")


def test_case_13_counts_fail_partition_body_reconciliation_despite_a_correct_top_hash() -> None:
    case = d202_example(13)
    assert (case["schema_valid"], case["semantic_valid"]) == (True, False)
    from engine.codec import owner_digest

    body = case["instance"]
    assert owner_digest("logical-artifact/1", body).hex == body["artifact"]["digest"]
    with pytest.raises(CommitRefusal) as caught:
        assemble(body, partitions(), LIMITS)
    assert caught.value.code == "content_counts"


@pytest.mark.parametrize("index", [15, 16])
def test_cases_15_16_a_partition_has_no_standalone_acceptance(index: int) -> None:
    decode_partition(instance(index))
    with pytest.raises(CommitRefusal) as caught:
        assemble(instance(index), resolving(), LIMITS)
    assert caught.value.code == "content_shape"


def base_of(*targets: dict[str, Any]) -> Any:
    """An ``AcceptedInBase`` holding exactly ``targets`` (the declared initial state: old-A
    accepted in A and old-B in B, at or below the base snapshot)."""
    held = {VersionRef.from_json(t) for t in targets}
    return lambda refs: frozenset(r for r in refs if r in held)


def closures() -> list[dict[str, Any]]:
    return list(instance(22)["closure_refs"])


def test_case_22_the_closure_targets_resolve_in_the_base_snapshot() -> None:
    """D202 check 15: the exact old-A/old-B closure targets resolve across the generation."""
    union = assemble(instance(22), resolving(), LIMITS)
    assert [r.target for r in references(union)] == [VersionRef.from_json(c) for c in closures()]
    require_references(union, base_of(*closures()), None, LIMITS)


@pytest.mark.parametrize("missing", [0, 1], ids=["old-A", "old-B"])
def test_case_22_an_unknown_closure_rejects_the_whole_generation(missing: int) -> None:
    """Canonical §11.4: "unknown closure ... rejects the whole generation even if individual
    schema/hash checks pass"."""
    union = assemble(instance(22), resolving(), LIMITS)
    present = [c for i, c in enumerate(closures()) if i != missing]
    with pytest.raises(CommitRefusal) as caught:
        require_references(union, base_of(*present), None, LIMITS)
    assert (caught.value.code, caught.value.disposition) == ("closure_unknown", "invalid")


def test_case_22_23_the_allocation_is_bijective_with_independently_registered_owners() -> None:
    union = assemble(instance(22), resolving(), LIMITS)
    allocation = decode_allocation(instance(23))
    assert [k for k, _ in allocation.rows] == list(union.allocation_keys())
    owners = {union.allocation_keys()[0]: "A", union.allocation_keys()[1]: "B"}  # old-A, old-B
    require_bijection(union, owners, allocation.rows)


def test_case_28_a_wrong_closure_owner_rejects_the_whole_group() -> None:
    case = d202_example(28)
    assert case["schema_valid"] is True
    union = assemble(instance(22), resolving(), LIMITS)
    owners = {union.allocation_keys()[0]: "A", union.allocation_keys()[1]: "B"}
    with pytest.raises(CommitRefusal) as caught:
        require_bijection(union, owners, decode_allocation(case["instance"]).rows)
    assert caught.value.code == "allocation_owner_mismatch"


def test_the_case_verdict_table_keeps_schema_and_semantic_validity_distinct() -> None:
    """Oracle rule 5 over the whole owned set: (schema_valid, implemented verdict)."""
    union22 = assemble(instance(22), resolving(), LIMITS)
    owners = {union22.allocation_keys()[0]: "A", union22.allocation_keys()[1]: "B"}

    def verdict(run: Any) -> str:
        try:
            run()
        except CommitRefusal as refusal:
            return refusal.code
        return "pass"

    table = {
        10: verdict(lambda: assemble(instance(10), resolving(), LIMITS)),
        11: verdict(lambda: assemble(instance(11), partitions(), LIMITS)),
        13: verdict(lambda: assemble(instance(13), partitions(), LIMITS)),
        15: verdict(lambda: assemble(instance(15), resolving(), LIMITS)),
        16: verdict(lambda: assemble(instance(16), resolving(), LIMITS)),
        22: verdict(
            lambda: require_references(
                assemble(instance(22), resolving(), LIMITS), base_of(*closures()), None, LIMITS
            )
        ),
        23: verdict(
            lambda: require_bijection(union22, owners, decode_allocation(instance(23)).rows)
        ),
        28: verdict(
            lambda: require_bijection(union22, owners, decode_allocation(instance(28)).rows)
        ),
    }
    assert all(d202_example(i)["schema_valid"] is True for i in table)
    assert table == {
        10: "pass",
        11: "pass",
        13: "content_counts",
        15: "content_shape",
        16: "content_shape",
        22: "pass",
        23: "pass",
        28: "allocation_owner_mismatch",
    }
