"""Every structural check of the streamed union (D202 x_required_semantic_checks/15, /16;
x-semantic-rules/14, /27): each mutant of the partitioned example (11 with partitions 15 and 16)
or the inline example (10) is refused by exactly its own check, and bounds are enforced before the
work they bound (an overflow defers the whole change, never a first-N acceptance)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentLimits, Resolved, assemble
from engine.codec import VersionRef, encode
from tests.support.canonical_content import d202_example, resolving, sealed

Body = dict[str, Any]


def world() -> tuple[Body, list[Body]]:
    """The partitioned manifest and its two partitions in manifest order (ordinal 0, 1)."""
    return d202_example(11)["instance"], [
        d202_example(16)["instance"],
        d202_example(15)["instance"],
    ]


def reseal(part: Body, entry: Body) -> Body:
    """``part`` resealed under its own id, ``entry`` updated to pin it (ref and bytes)."""
    body = {k: v for k, v in part.items() if k != "artifact"}
    record = sealed("PartitionContent", part["artifact"]["id"], body)
    entry["partition_ref"] = dict(record["artifact"])
    entry["byte_count"] = len(encode(record))
    return record


def refused(manifest: Body, parts: list[Body], limits: ContentLimits | None = None) -> str:
    with pytest.raises(CommitRefusal) as caught:
        assemble(manifest, resolving(*parts), limits or ContentLimits())
    return caught.value.code


def test_the_unchanged_world_assembles() -> None:
    manifest, parts = world()
    assert len(assemble(manifest, resolving(*parts), ContentLimits()).items) == 2


Mutation = Callable[[Body, list[Body]], None]


def swap_ordinals(m: Body, p: list[Body]) -> None:
    m["partitions"][0]["ordinal"], m["partitions"][1]["ordinal"] = 1, 0


def reverse_entries(m: Body, p: list[Body]) -> None:
    m["partitions"].reverse()
    for i, e in enumerate(m["partitions"]):
        e["ordinal"] = i


def repeat_partition(m: Body, p: list[Body]) -> None:
    m["partitions"][1] = copy.deepcopy(m["partitions"][0])
    m["partitions"][1]["ordinal"] = 1


def tamper_body(m: Body, p: list[Body]) -> None:
    p[0]["partition_id"] = "tampered"  # same artifact member, so the digest no longer holds


def off_by_one_bytes(m: Body, p: list[Body]) -> None:
    m["partitions"][0]["byte_count"] += 1


def other_base(m: Body, p: list[Body]) -> None:
    p[0]["base_snapshot"] = [{"scope_id": "fixture-scope", "sequence": 1}]
    p[0] = reseal(p[0], m["partitions"][0])


def other_dependency(m: Body, p: list[Body]) -> None:
    p[0]["dependency_manifest_ref"] = dict(p[0]["dependency_manifest_ref"], version="2")
    p[0] = reseal(p[0], m["partitions"][0])


def other_entry_dependency(m: Body, p: list[Body]) -> None:
    """Review MAJOR-2: the entry's own copy of the dependency manifest is pinned metadata too."""
    entry = m["partitions"][0]
    entry["dependency_manifest_ref"] = dict(entry["dependency_manifest_ref"], version="999")


def overlapping_ranges(m: Body, p: list[Body]) -> None:
    """Review M11: partition 0 holds keys either side of partition 1's only key, so the ranges
    overlap although every key is distinct (canonical §11.4: disjoint and sorted)."""
    extra = copy.deepcopy(p[0]["assertion_effects"][0])
    extra["effect_id"] = "expected-z"
    p[0]["assertion_effects"].append(extra)
    entry = m["partitions"][0]
    p[0] = reseal(p[0], entry)
    entry["counts"] = dict(entry["counts"], assertions=2)
    entry["last_effect_key"] = '["assertion_effects","expected-z"]'
    m["total_counts"] = dict(m["total_counts"], assertions=3)


def incomplete_partition(m: Body, p: list[Body]) -> None:
    p[0]["complete"] = False
    p[0] = reseal(p[0], m["partitions"][0])


def empty_partition(m: Body, p: list[Body]) -> None:
    p[0]["assertion_effects"] = []
    p[0] = reseal(p[0], m["partitions"][0])


def wrong_partition_counts(m: Body, p: list[Body]) -> None:
    m["partitions"][0]["counts"] = dict(m["partitions"][0]["counts"], assertions=0, closures=1)
    m["total_counts"] = dict(m["total_counts"], assertions=1, closures=1)


def wrong_bound(m: Body, p: list[Body]) -> None:
    m["partitions"][0]["last_effect_key"] = '["assertion_effects","expected-scoped-relation-z"]'


def wrong_partition_count(m: Body, p: list[Body]) -> None:
    m["partition_count"] = 3


def wrong_total(m: Body, p: list[Body]) -> None:
    m["total_counts"] = dict(m["total_counts"], assertions=1)


def not_a_partition_ref(m: Body, p: list[Body]) -> None:
    m["partitions"][0]["partition_ref"] = dict(m["partitions"][0]["partition_ref"], kind="Other")


def incomplete_manifest(m: Body, p: list[Body]) -> None:
    m["complete"] = False


@pytest.mark.parametrize(
    ("mutation", "code"),
    [
        (swap_ordinals, "partition_order"),
        (reverse_entries, "partition_range"),
        (repeat_partition, "partition_repeated"),
        (tamper_body, "partition_digest"),
        (off_by_one_bytes, "partition_bytes"),
        (other_base, "partition_base"),
        (other_dependency, "partition_dependency"),
        (other_entry_dependency, "partition_dependency"),
        (overlapping_ranges, "partition_range"),
        (incomplete_partition, "partition_incomplete"),
        (empty_partition, "partition_empty"),
        (wrong_partition_counts, "partition_counts"),
        (wrong_bound, "partition_range"),
        (wrong_partition_count, "partition_count"),
        (wrong_total, "content_counts"),
        (not_a_partition_ref, "partition_shape"),
        (incomplete_manifest, "content_incomplete"),
    ],
    ids=lambda v: v.__name__ if callable(v) else v,
)
def test_each_partition_check_refuses_its_mutant(mutation: Mutation, code: str) -> None:
    manifest, parts = world()
    mutation(manifest, parts)
    assert refused(manifest, parts) == code


def test_a_partition_naming_another_artifact_is_refused() -> None:
    manifest, parts = world()
    held = {VersionRef.from_json(parts[0]["artifact"]): parts[1]}

    def swapped(ref: VersionRef) -> Resolved | None:
        return Resolved("A", held[ref]) if ref in held else None

    with pytest.raises(CommitRefusal) as caught:
        assemble(manifest, swapped, ContentLimits())
    assert caught.value.code == "partition_identity"


def test_a_partition_held_only_in_an_object_is_unavailable() -> None:
    manifest, _ = world()
    with pytest.raises(CommitRefusal) as caught:
        assemble(manifest, lambda ref: Resolved("A", None), ContentLimits())
    assert (caught.value.code, caught.value.disposition) == ("partition_unavailable", "unavailable")


def test_a_key_repeated_in_the_union_is_refused_whatever_the_ranges_say() -> None:
    manifest = d202_example(10)["instance"]
    manifest["assertion_effects"].append(copy.deepcopy(manifest["assertion_effects"][0]))
    assert refused(manifest, []) == "effect_key_duplicate"


@pytest.mark.parametrize(
    "limits",
    [
        ContentLimits(max_partitions=1),
        ContentLimits(max_bytes=12_000),
        ContentLimits(max_partition_bytes=6_000),
        ContentLimits(max_items=1),
    ],
    ids=["partitions", "bytes", "partition-bytes", "items"],
)
def test_an_overflow_defers_the_whole_change(limits: ContentLimits) -> None:
    manifest, parts = world()
    with pytest.raises(CommitRefusal) as caught:
        assemble(manifest, resolving(*parts), limits)
    assert (caught.value.code, caught.value.disposition) == (
        "content_deferred_oversize",
        "unavailable",
    )


def test_declared_bounds_are_checked_before_any_partition_is_resolved() -> None:
    manifest, parts = world()
    asked: list[VersionRef] = []

    def counting(ref: VersionRef) -> Resolved | None:
        asked.append(ref)
        return resolving(*parts)(ref)

    for limits in (
        ContentLimits(max_partitions=1),
        ContentLimits(max_bytes=12_000),
        ContentLimits(max_items=1),
    ):
        with pytest.raises(CommitRefusal):
            assemble(manifest, counting, limits)
    assert asked == []


def test_the_items_bound_counts_an_inline_manifest_too() -> None:
    assert refused(d202_example(10)["instance"], [], ContentLimits(max_items=1)) == (
        "content_deferred_oversize"
    )


@pytest.mark.parametrize(
    "options",
    [
        {"max_partitions": 0},
        {"max_bytes": -1},
        {"max_partition_bytes": 2_000_000},
        {"max_items": 1.5},
        {"max_references": 0},
    ],
)
def test_limits_are_finite_positive_integers(options: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        ContentLimits(**options)


def test_items_within_a_category_are_a_set_not_a_key_order() -> None:
    """ADR-193 §10 (audit 10): the accepted example 10 lists its assertion effects in descending
    key order, so the §11.4 effect order binds the allocation (key-byte order, the transaction's
    check) and the partition ranges, not an item array; the union exposes keys in byte order."""
    manifest = d202_example(10)["instance"]
    ids = [e["effect_id"] for e in manifest["assertion_effects"]]
    assert ids == sorted(ids, reverse=True)
    union = assemble(manifest, resolving(), ContentLimits())
    assert list(union.allocation_keys()) == sorted(
        union.allocation_keys(), key=lambda k: k.encode("utf-8")
    )
