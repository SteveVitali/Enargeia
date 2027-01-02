"""One partition compared with its entry, without the union: each difference is refused by the check
of the union that finds it, and nothing is said of the other partitions."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentLimits, Resolved, kept_partitions, verify_partition
from engine.codec import VersionRef, encode
from tests.support.canonical_content import d202_example, resolving, sealed

Body = dict[str, Any]
LIMITS = ContentLimits()


def world() -> tuple[Body, list[Body]]:
    return d202_example(11)["instance"], [d202_example(i)["instance"] for i in (16, 15)]


def ref(part: Body) -> VersionRef:
    return VersionRef.from_json(part["artifact"])


def refusal(ask: Callable[[], object]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        ask()
    return caught.value.code


def test_each_partition_is_found_at_its_ordinal() -> None:
    manifest, parts = world()
    for ordinal, part in enumerate(parts):
        found = verify_partition(manifest, ref(part), resolving(*parts), LIMITS)
        assert (found.ref, found.ordinal, found.byte_count) == (
            ref(part), ordinal, len(encode(part)),
        )  # fmt: skip
    assert kept_partitions(manifest, resolving(*parts), LIMITS) == (True, True)


def test_a_partition_that_is_gone_does_not_hide_the_other() -> None:
    manifest, parts = world()
    for gone in (0, 1):
        found = resolving(parts[1 - gone])
        assert kept_partitions(manifest, found, LIMITS) == (gone == 1, gone == 0)
        verify_partition(manifest, ref(parts[1 - gone]), found, LIMITS)
        asked = refusal(
            lambda g=gone, f=found: verify_partition(manifest, ref(parts[g]), f, LIMITS)
        )
        assert asked == "partition_unavailable"


@pytest.mark.parametrize(
    ("member", "value", "code"),
    [
        ("byte_count", 1, "partition_bytes"),
        ("last_effect_key", "z", "partition_range"),
        ("counts", {"assertions": 2}, "partition_counts"),
        ("dependency_manifest_ref", {"version": "9"}, "partition_dependency"),
    ],
)
def test_an_entry_that_is_wrong_about_its_partition(member: str, value: Any, code: str) -> None:
    manifest, parts = world()
    entry = manifest["partitions"][1]
    entry[member] = entry[member] | value if isinstance(value, dict) else value
    assert refusal(
        lambda: verify_partition(manifest, ref(parts[1]), resolving(*parts), LIMITS)
    ) == code  # fmt: skip
    assert refusal(lambda: kept_partitions(manifest, resolving(*parts), LIMITS)) == code
    first: Any = lambda: verify_partition(manifest, ref(parts[0]), resolving(*parts), LIMITS)  # noqa: E731
    if member == "counts":  # the sums of the entries are then not what the manifest states
        assert refusal(first) == "content_counts"
    else:
        first()


def test_another_body_under_the_reference_is_refused() -> None:
    manifest, parts = world()
    changed = parts[1] | {"partition_id": "other"}
    found: Any = lambda _: Resolved("A", changed)  # noqa: E731
    assert refusal(lambda: verify_partition(manifest, ref(parts[1]), found, LIMITS)) == (
        "partition_digest"
    )


@pytest.mark.parametrize("case", ["another", "twice", "ordinal", "inline"])
def test_a_partition_that_is_not_pinned_once_at_its_ordinal(case: str) -> None:
    manifest, parts = world()
    asked = ref(parts[1])
    if case == "another":
        body = {k: v for k, v in parts[1].items() if k != "artifact"}
        asked = ref(sealed("PartitionContent", "another", body))
    elif case == "twice":
        manifest["partitions"][0]["partition_ref"] = dict(parts[1]["artifact"])
    elif case == "ordinal":
        manifest["partitions"][1]["ordinal"] = 7
    else:
        manifest = d202_example(10)["instance"]
    assert refusal(lambda: verify_partition(manifest, asked, resolving(*parts), LIMITS)) == (
        "partition_unpinned"
    )


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda m: m.update(complete=False), "content_incomplete"),
        (lambda m: m.update(partition_count=3), "partition_count"),
        (lambda m: m["total_counts"].update(assertions=7), "content_counts"),
        (lambda m: m["partitions"][0].update(ordinal=5), "partition_order"),
        (lambda m: m["partitions"][1].update(
            partition_ref=dict(m["partitions"][0]["partition_ref"])), "partition_repeated"),
        (lambda m: m["partitions"][1].update(
            first_effect_key=m["partitions"][0]["last_effect_key"]), "partition_range"),
    ],
)  # fmt: skip
def test_a_manifest_that_disagrees_with_itself_is_refused_without_a_body(
    change: Any, code: str
) -> None:
    """One partition is missing, and the other agrees with its entry."""
    manifest, parts = world()
    change(manifest)
    if code not in ("partition_order", "partition_repeated"):  # the one asked for is unpinned then
        asked, found = ref(parts[0]), resolving(parts[0])
        assert refusal(lambda: verify_partition(manifest, asked, found, LIMITS)) == code
    nothing = resolving()
    assert refusal(lambda: kept_partitions(manifest, nothing, LIMITS)) == code
    assert kept_partitions(world()[0], nothing, LIMITS) == (False, False)


def test_the_entries_are_bounded_before_any_partition_is_asked_for() -> None:
    manifest, parts = world()
    asked = list[VersionRef]()
    found: Any = asked.append
    for limits in (ContentLimits(max_partitions=1), ContentLimits(max_bytes=10),
                   ContentLimits(max_items=1), ContentLimits(max_partition_bytes=10)):  # fmt: skip
        asking = partial(kept_partitions, manifest, found, limits)
        assert refusal(asking) == "content_deferred_oversize"
    few = ContentLimits(max_partition_bytes=10)
    assert refusal(lambda: verify_partition(manifest, ref(parts[0]), found, few)) == (
        "content_deferred_oversize"
    )
    assert asked == []
