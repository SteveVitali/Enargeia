"""What is told is the stored body itself, compared again by its owner, or a refusal by its code
(ADR-308 §2)."""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentLimits
from engine.codec import encode, owner_digest
from engine.content_inspection import KINDS, UNKNOWN, Attached, Reading
from tests.support.canonical_content import d202_example, sealed
from tests.support.content_inspection import (
    INLINE,
    PARTITIONED,
    PARTITIONS,
    ContentWorld,
    content,
    effect,
    node_of,
    pinning,
    support,
)
from tests.support.normalization import AT
from tests.support.semantic_eligibility import TENANT

MANIFEST = ("ContentManifest", "m", "1")


def reading(world: ContentWorld) -> Reading:
    return world.reader().reading(world.conn, TENANT, AT)


def parts(count: int = 2) -> list[dict[str, Any]]:
    return [
        content("PartitionContent", f"p-{n}", [effect(f"e-{n}")], partition_id=str(n))
        for n in range(count)
    ]


@pytest.fixture
def world() -> ContentWorld:
    world, two = ContentWorld(), parts()
    world.records.accept("g", pinning("m", two), *two)
    return world


def refused(world: ContentWorld, name: str = "p-1") -> dict[str, str]:
    """The code of each way to ask; ``told`` where it is told."""
    found = {}
    for way, ask in {
        "commit": lambda r: r.commit("g"),
        "partition": lambda r: r.partition(("PartitionContent", name, "1")),
        "bytes": lambda r: r.artifact(("PartitionContent", name, "1")),
    }.items():
        try:
            ask(reading(world))
            found[way] = "told"
        except CommitRefusal as refusal:
            found[way] = refusal.code
    return found


def test_the_oracles_bodies_are_told_member_by_member() -> None:
    """D202-fixtures.json, schema examples 10, 11, 15 and 16."""
    world = ContentWorld()
    world.accept_example()
    inline = d202_example(INLINE)["instance"]
    found = reading(world).commit("inline")
    assert (found.body, found.manifest.to_json()) == (inline, inline["artifact"])
    assert (found.kept, found.whole) == ((), True)
    told = reading(world).artifact(node_of(inline))
    assert (told.data, told.ref.digest) == (encode(inline), inline["artifact"]["digest"])
    pinned = reading(world).commit("parts")
    assert pinned.body == d202_example(PARTITIONED)["instance"]
    assert (pinned.kept, pinned.whole) == ((True, True), True)
    for index in PARTITIONS:
        body = d202_example(index)["instance"]
        assert reading(world).partition(node_of(body)).body == body
        data = reading(world).artifact(node_of(body)).data
        assert data == encode(body)
        assert owner_digest("logical-artifact/1", body).hex == body["artifact"]["digest"]


def test_an_attachments_bytes_are_its_body() -> None:
    world, one = ContentWorld(), support("later", "c")
    world.records.accept("g", content("ContentManifest", "m", [], [one]))
    assert reading(world).artifact(node_of(one)).data == encode(one)


def test_no_other_kind_is_told() -> None:
    world = ContentWorld()
    world.accept_example()
    for kind in ("DependencyManifest", "CommitGroupReceipt", "AssertionVersion"):
        assert kind not in KINDS
        with pytest.raises(CommitRefusal, match="absent"):
            reading(world).artifact((kind, "d202-content-1", "1"))
    with pytest.raises(CommitRefusal, match="absent"):
        reading(world).partition(("ContentManifest", "d202-content-1", "1"))
    assert world.records.asked == []  # nobody is asked whether there is one


def test_a_partition_that_is_gone_is_counted_and_its_own_reads_say_so(world: ContentWorld) -> None:
    world.records.keep(None, ("PartitionContent", "p-1", "1"))
    found = reading(world).commit("g")
    assert (found.kept, found.whole) == ((True, False), False)
    assert refused(world) == {"commit": "told"} | dict.fromkeys(
        ("partition", "bytes"), "content_not_kept"
    )
    assert refused(world, "p-0")["partition"] == "told"


def test_a_gone_partition_hides_no_changed_one(world: ContentWorld) -> None:
    world.records.keep(None, ("PartitionContent", "p-0", "1"))
    changed = parts()[1] | {"partition_id": "other"}
    world.records.keep(changed, ("PartitionContent", "p-1", "1"))
    assert refused(world)["commit"] == "content_body_differs"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda b: b.update(partition_id="other"), "content_body_differs"),
        (lambda b: b["artifact"].update(id="another"), "content_body_differs"),
        (lambda b: b["artifact"].update(digest="0" * 64), "content_body_differs"),
        (lambda b: b["assertion_effects"].clear(), "content_body_differs"),
        (lambda b: b["assertion_effects"][0].update(effect_id=0.5), "content_not_exact"),
    ],
)
def test_a_changed_partition_is_refused_and_never_told(
    world: ContentWorld, change: Any, code: str
) -> None:
    body = parts()[1]
    change(body)
    world.records.keep(body, ("PartitionContent", "p-1", "1"))
    found = refused(world)
    assert (found["partition"], found["bytes"]) == (code, code)
    assert found["commit"] not in ("told", "partition_unavailable")


def test_a_body_under_an_unknown_digest_profile_is_not_called_exact(world: ContentWorld) -> None:
    world.records.keep(parts()[1], ("PartitionContent", "p-1", "1"), profile="raw-file/1")
    assert refused(world)["partition"] == "content_digest_unknown"


def test_a_partition_is_compared_with_its_entry(world: ContentWorld) -> None:
    """One that hashes to its own digest, which is not the one that the manifest pins."""
    other = content("PartitionContent", "p-1", [effect("e-1", polarity="denies")], partition_id="1")
    world.records.keep(other)
    assert refused(world)["partition"] == "partition_unpinned"


@pytest.mark.parametrize("member", ["byte_count", "first_effect_key", "counts"])
def test_an_entry_that_is_wrong_about_its_partition_is_refused(member: str) -> None:
    world, two = ContentWorld(), parts()
    manifest = pinning("m", two)
    wrong: dict[str, Any] = {
        "byte_count": 1, "first_effect_key": '["assertion_effects","a"]',
        "counts": manifest["partitions"][1]["counts"] | {"assertions": 2},
    }  # fmt: skip
    manifest["partitions"][1][member] = wrong[member]
    manifest["artifact"]["digest"] = owner_digest("logical-artifact/1", manifest).hex
    world.records.accept("g", manifest, *two)
    found = refused(world)
    assert set(found.values()).isdisjoint({"told"}), found


def test_records_that_nobody_judged_are_never_told(world: ContentWorld) -> None:
    """A row is missing: the body names an assertion for which nobody was asked."""
    change = world.records.changes[TENANT, "g"]
    fields = {f: getattr(change, f) for f in change.__slots__}
    world.records.changes[TENANT, "g"] = type(change)(**fields | {"effects": frozenset({"e-0"})})
    assert set(refused(world).values()) == {"accepted_rows_differ"}
    named = type(change)(**fields | {"effects": frozenset({"e-0", "other"})})
    world.records.changes[TENANT, "g"] = named
    assert refused(world)["partition"] == "accepted_rows_differ"


def test_an_entry_that_names_a_record_nobody_judged_is_not_told(world: ContentWorld) -> None:
    """As many rows as records, and one of them is another."""
    change = world.records.changes[TENANT, "g"]
    fields = {f: getattr(change, f) for f in change.__slots__}
    other = type(change)(**fields | {"effects": frozenset({"e-0", "other"})})
    world.records.changes[TENANT, "g"] = other
    assert set(refused(world, "p-0").values()) == {"accepted_rows_differ"}


def test_an_accepted_row_that_no_body_names_is_no_answer(world: ContentWorld) -> None:
    change = world.records.changes[TENANT, "g"]
    fields = {f: getattr(change, f) for f in change.__slots__}
    more = type(change)(**fields | {"effects": change.effects | {"another"}})
    world.records.changes[TENANT, "g"] = more
    assert set(refused(world).values()) == {"accepted_rows_differ"}


def judged_instead(world: ContentWorld, **members: Any) -> None:
    change = world.records.changes[TENANT, "g"]
    fields = {f: getattr(change, f) for f in change.__slots__}
    world.records.changes[TENANT, "g"] = type(change)(**fields | members)


def test_an_inline_body_names_only_records_that_were_judged() -> None:
    world = ContentWorld()
    world.records.accept("g", content("ContentManifest", "m", [effect("a")]))
    judged_instead(world, effects=frozenset({"other"}))
    for ask in (lambda r: r.commit("g"), lambda r: r.artifact(MANIFEST)):
        with pytest.raises(CommitRefusal, match="accepted_rows_differ"):
            ask(reading(world))


def test_a_record_between_the_ends_of_a_partition_is_compared_too() -> None:
    world = ContentWorld()
    part = content("PartitionContent", "p-1", [effect(n) for n in "abc"], partition_id="1")
    world.records.accept("g", pinning("m", [part]), part)
    judged_instead(world, effects=frozenset({"a", "other", "c"}))
    for ask in (lambda r: r.partition(node_of(part)), lambda r: r.artifact(node_of(part))):
        with pytest.raises(CommitRefusal, match="accepted_rows_differ"):
            ask(reading(world))


def test_an_attachment_that_supports_another_assertion_than_was_judged_is_not_told() -> None:
    world = ContentWorld()
    part = content("PartitionContent", "p-1", [], [support("s", "b")], partition_id="1")
    world.records.accept("g", pinning("m", [part]), part)
    judged_instead(world, attachments=frozenset({Attached("s", "1", "other", "1")}))
    with pytest.raises(CommitRefusal, match="accepted_rows_differ"):
        reading(world).artifact(("SupportAttachment", "s", "1"))


def test_an_attachment_of_another_shape_is_not_told() -> None:
    """Its digest is right, and nobody can read from it what it supports."""
    world = ContentWorld()
    manifest = content("ContentManifest", "m", [], [support("s", "b")])
    world.records.accept("g", manifest)
    body = {k: v for k, v in support("s", "b").items() if k != "artifact"}
    world.records.keep(sealed("SupportAttachment", "s", body | {"more": 1}))
    with pytest.raises(CommitRefusal, match="attachment_body_differs"):
        reading(world).artifact(("SupportAttachment", "s", "1"))


def test_two_readings_that_disagree_are_no_answer(world: ContentWorld) -> None:
    """The one misses a partition, and the other finds them all."""
    inspected = world.records.inspected

    def missing(*asked: Any) -> Any:
        return replace(inspected(*asked), structural="partition_unavailable")

    world.records.inspected = missing  # type: ignore[method-assign]
    assert refused(world) == {"commit": UNKNOWN, "partition": "told", "bytes": "told"}


def test_a_category_that_nobody_owns_is_not_told() -> None:
    world = ContentWorld()
    reset = [{"kind": "ReleaseManifest", "id": "released", "version": "1", "digest": "a" * 64}]
    body = content("ContentManifest", "m", [effect("a")], publication_reset_obligations=reset)
    world.records.accept("g", body)
    with pytest.raises(CommitRefusal) as caught:
        reading(world).commit("g")
    assert (caught.value.code, caught.value.disposition) == ("content_use_unstated", "unavailable")


def test_a_manifest_that_is_gone_is_refused(world: ContentWorld) -> None:
    world.records.keep(None, MANIFEST)
    assert set(refused(world).values()) == {"content_not_kept"}


def test_content_beyond_the_owners_bounds_is_refused_whole(world: ContentWorld) -> None:
    world.records.limits = ContentLimits(max_partitions=1)
    assert refused(world)["commit"] == "content_deferred_oversize"
    assert refused(world)["partition"] == "told"  # its own comparison reads only itself


def test_a_body_nested_beyond_what_the_codec_reads_is_refused(world: ContentWorld) -> None:
    deep: Any = {}
    for _ in range(400):
        deep = {"a": deep}
    body = copy.deepcopy(parts()[1]) | {"partition_id": deep}
    world.records.keep(body, ("PartitionContent", "p-1", "1"))
    assert refused(world)["partition"] == "content_body_differs"


def test_partitions_of_another_commit_are_not_this_ones(world: ContentWorld) -> None:
    change = world.records.changes[TENANT, "g"]
    found = world.records._inspected(TENANT, world.records.artifacts[MANIFEST].ref)
    world.records.answers["inspected"] = found
    fields = {f: getattr(change, f) for f in change.__slots__}
    world.records.changes[TENANT, "g"] = type(change)(**fields | {"members": {"A": 99}})
    assert refused(world)["commit"] == "partition_of_another_commit"
