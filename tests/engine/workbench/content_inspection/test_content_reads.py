"""``e201_commit_content``, ``e201_content_partition`` and ``e201_artifact_content``: the stored
body or a refusal, and one answer for all that may not be told."""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import replace

import psycopg
import pytest

from engine.canonical_content import ContentLimits
from engine.codec import encode, owner_digest
from engine.workbench.commands import CommandRefusal
from engine.workbench.content_inspection import CONTENT_PURPOSE, READS
from engine.workbench.content_inspection.owner import BEYOND, GONE, NOT_EXACT
from engine.workbench.content_inspection.projection import (
    MISSING,
    NOT_COMPARED,
    TOO_LARGE,
    UNNAMED,
)
from engine.workbench.path_names import named_by, path_name
from engine.workbench.runtime import Runtime
from tests.support.content_inspection import (
    LINEAGE,
    content,
    effect,
    node_of,
    pinning,
    support,
    use,
)
from tests.support.content_routes import commit_path, pages_path, partition_path
from tests.support.normalization import AT
from tests.support.release_holds import FixtureHolds

from .support import WIRES, wire_valid

COMMIT, PARTITION, PAGES = WIRES


def _parts(count, prefix="p"):
    return [
        content("PartitionContent", f"{prefix}-{n:04}", [effect(f"e-{prefix}-{n:04}")],
                partition_id=f"{n:04}")
        for n in range(count)
    ]  # fmt: skip


def test_the_shipped_runtime_connects_nothing(routes) -> None:
    assert Runtime.content_inspection is None
    routes.mount.content_inspection = None
    for path in routes.paths().values():
        assert routes.problem(path) == (503, "dependency_unavailable")


def test_an_inline_commit_is_told_whole(routes) -> None:
    answer = routes.json(commit_path("inline"))
    assert wire_valid(answer, COMMIT) == []
    document, state = answer["document"], answer["state"]
    assert document["manifest"] == routes.inline
    assert owner_digest("logical-artifact/1", document["manifest"]).hex == state["ref"]["digest"]
    assert document["accepted_commit"] == {"scope_id": "A", "sequence": 1}
    assert [r["id"] for r in document["validation_receipt_refs"]] == ["receipt:inline"]
    assert (document["storage_form"], document["staging_only"]) == ("inline", False)
    assert (document["available_partition_refs"], document["missing_partition_count"]) == ([], 0)
    assert (state["availability"], state["omissions"], state["lifecycle"], state["actions"]) == (
        "available", [], "accepted", [],
    )  # fmt: skip


def test_a_partitioned_commit_names_its_partitions_in_order_and_links_each(routes) -> None:
    answer = routes.json(commit_path("parts"))
    assert wire_valid(answer, COMMIT) == []
    document = answer["document"]
    assert document["manifest"] == routes.pinned
    assert document["available_partition_refs"] == routes.pinned["partitions"]
    assert (document["missing_partition_count"], document["next_partition_cursor"]) == (0, None)
    links = {(k["operation_id"], k["resource_id"]) for k in answer["state"]["links"]}
    assert links == {("e201_artifact_content", path_name(node_of(routes.pinned)))} | {
        ("e201_content_partition", path_name(node_of(body))) for body in routes.parts
    }


def test_each_partition_is_its_stored_body_member_by_member(routes) -> None:
    for body in routes.parts:
        answer = routes.json(partition_path(body))
        assert wire_valid(answer, PARTITION) == []
        assert answer["document"] == body
        assert answer["state"]["etag"] == body["artifact"]["digest"]


def test_the_pages_put_together_are_the_exact_bytes(routes) -> None:
    attached = [support(f"s-{n:04}", "c") for n in range(150)]
    large = content("PartitionContent", "large", [effect(f"e-{n}") for n in range(40)], attached,
                    partition_id="large")  # fmt: skip
    routes.mounted.accept("large", pinning("m-large", [large]), large)
    for body in (*routes.parts, routes.inline, routes.pinned, large):
        data, seen, cursor = b"", 0, None
        while True:
            answer = routes.json(pages_path(body, **({"cursor": cursor} if cursor else {})))
            assert wire_valid(answer, PAGES) == []
            page = answer["document"]
            chunk = base64.b64decode(page["chunk"], validate=True)
            assert (page["byte_offset"], page["byte_count"]) == (len(data), len(chunk))
            assert 1 <= len(chunk) <= 65_536
            assert page["total_bytes"] == len(encode(body))
            assert page["projection_sha256"] == hashlib.sha256(encode(body)).hexdigest()
            assert page["digest_subject"] == "exact_registered_body"
            assert page["projection_ref"] == page["artifact_ref"]
            assert page["artifact_ref"]["digest"] == body["artifact"]["digest"]
            data, seen, cursor = data + chunk, seen + 1, page["next_cursor"]
            assert (cursor is None) == (len(data) == page["total_bytes"])
            if cursor is None:
                break
        assert data == encode(body)
        assert seen == -(-len(data) // 65_536)
    assert seen > 1  # the last one took several


def test_a_body_of_exactly_one_page_has_no_second(routes) -> None:
    def sized(fill: int):
        effects = [effect(f"e-{n}") for n in range(9)]
        effects[0]["effect_id"] += "x" * fill
        return content("ContentManifest", "exact", effects)

    body = sized(65_536 - len(encode(sized(0))))
    assert len(encode(body)) == 65_536
    routes.mounted.accept("exact", body)
    page = routes.json(pages_path(body))["document"]
    assert (page["byte_count"], page["next_cursor"]) == (65_536, None)
    longer = content("ContentManifest", "longer", body["assertion_effects"])
    routes.mounted.accept("longer", longer)
    assert len(encode(longer)) == 65_537
    first = routes.json(pages_path(longer))["document"]
    last = routes.json(pages_path(longer, cursor=first["next_cursor"]))["document"]
    assert (last["byte_offset"], last["byte_count"], last["next_cursor"]) == (65_536, 1, None)


@pytest.mark.parametrize("gone", [0, 1])
def test_a_missing_partition_is_counted_and_not_linked(routes, gone) -> None:
    whole = routes.json(commit_path("parts"))["state"]["etag"]
    routes.records.keep(None, node_of(routes.parts[gone]))
    answer = routes.json(commit_path("parts"))
    assert wire_valid(answer, COMMIT) == []
    assert answer["state"]["etag"] != whole
    document, state = answer["document"], answer["state"]
    assert document["missing_partition_count"] == 1
    assert document["available_partition_refs"] == [routes.pinned["partitions"][1 - gone]]
    assert (state["availability"], state["omissions"]) == ("partial", [MISSING, NOT_COMPARED])
    assert path_name(node_of(routes.parts[gone])) not in json.dumps(state)
    for path in (partition_path(routes.parts[gone]), pages_path(routes.parts[gone])):
        response = routes.get(path)
        assert (response.status_code, json.loads(response.content)["code"]) == (
            503, "dependency_unavailable",
        )  # fmt: skip


def test_changed_content_is_refused_by_every_read(routes) -> None:
    changed = routes.parts[0] | {"partition_id": "other"}
    routes.records.keep(changed, node_of(routes.parts[0]))
    for name, path in routes.paths().items():
        if name == "manifest pages":  # the manifest itself did not change
            assert routes.get(path).status_code == 200
            continue
        response = routes.get(path)
        assert response.status_code == 503, name
        assert b"other" not in response.content


@pytest.mark.parametrize("why", ["ended", "held", "change"])
def test_what_may_not_be_told_is_what_never_was_byte_for_byte(routes, why) -> None:
    """Its counts, its size, its digest and its name are not told by a refusal either."""
    never = {
        "commit": commit_path("never"),
        "partition": partition_path(content("PartitionContent", "never")),
        "manifest pages": pages_path(content("ContentManifest", "never")),
        "partition pages": pages_path(content("PartitionContent", "never")),
    }
    if why == "held":
        routes.mounted.owner.store.reader = _with(
            routes, holds=FixtureHolds(lambda node: node[1] == "assertion-expected-status")
        )
    else:
        routes.world.use.denied.add("use-expected-status" if why == "ended" else "change-parts")
        _own_uses(routes)
    for name, path in routes.paths().items():
        withheld, none = routes.get(path), routes.get(never[name])
        assert withheld.status_code == none.status_code == 404, name
        assert _same(withheld) == _same(none)


def test_another_tenant_finds_nothing(routes) -> None:
    for path in (*routes.paths().values(), commit_path("inline"), pages_path(routes.inline)):
        assert routes.problem(path, "other") == (404, "absent")


def test_one_change_is_told_or_not_by_all_its_reads_at_once(routes) -> None:
    _own_uses(routes)
    routes.world.use.denied.add("use-expected-scoped-relation")
    for body in routes.parts:  # also the one that holds the other assertion
        assert routes.problem(partition_path(body)) == (404, "absent")
        assert routes.problem(pages_path(body)) == (404, "absent")
    assert routes.problem(commit_path("parts")) == (404, "absent")


def test_where_nobody_can_say_it_is_503_and_never_empty(routes) -> None:
    _own_uses(routes)
    routes.world.use.unknown.add("use-expected-status")
    for path in routes.paths().values():
        assert routes.problem(path) == (503, "current_authority_unknown")


@pytest.mark.parametrize("asked", ["change", "accepting", "artifact", "inspected"])
def test_a_store_that_fails_is_503(routes, asked) -> None:
    routes.records.fails.add(asked)
    path = routes.paths()["partition" if asked == "accepting" else "commit"]
    assert routes.problem(path) == (503, "current_authority_unknown")


def test_a_database_that_fails_is_503(routes) -> None:
    def broken(name):
        raise psycopg.OperationalError("synthetic")

    routes.records.before = broken
    for path in routes.paths().values():
        assert routes.problem(path) == (503, "dependency_unavailable")
    routes.mounted.refuses_connections = True
    for path in routes.paths().values():
        assert routes.problem(path) == (503, "dependency_unavailable")


def test_a_clock_that_fails_is_503(routes) -> None:
    def broken(conn):
        raise RuntimeError("synthetic")

    routes.owner.store.clock = broken
    for path in routes.paths().values():
        assert routes.problem(path) == (503, "dependency_unavailable")


def test_a_use_that_ends_while_the_content_is_read_ends_the_answer(routes) -> None:
    """Judged again in the second transaction, which begins after the content was found."""
    _own_uses(routes)
    routes.mounted.at_begin = lambda n: (
        routes.world.use.denied.add("use-expected-status") if n % 2 == 0 else None
    )
    for path in routes.paths().values():
        routes.world.use.denied.clear()
        routes.mounted.begun.clear()
        assert routes.problem(path) == (404, "absent")


def test_a_refusal_about_stored_content_is_released_like_the_content(routes) -> None:
    """Whose use ended meanwhile is not told that its body is gone either."""
    _own_uses(routes)
    routes.records.keep(None, node_of(routes.pinned))
    for path in routes.paths().values():
        assert routes.problem(path) == (503, "dependency_unavailable")
    routes.mounted.at_begin = lambda n: (
        routes.world.use.denied.add("use-expected-status") if n % 2 == 0 else None
    )
    for path in routes.paths().values():
        routes.world.use.denied.clear()
        routes.mounted.begun.clear()
        assert routes.problem(path) == (404, "absent")


def test_each_refusal_about_stored_content_has_its_own_words(routes) -> None:
    path = partition_path(routes.parts[0])

    def said() -> str:
        return json.loads(routes.get(path).content)["detail"]

    routes.records.keep(None, node_of(routes.parts[0]))
    gone = said()
    routes.records.keep(routes.parts[0] | {"partition_id": "x"}, node_of(routes.parts[0]))
    assert [gone, said()] == [GONE, NOT_EXACT]
    routes.records.limits = ContentLimits(max_partitions=1)
    path = commit_path("parts")
    assert said() == BEYOND


@pytest.mark.parametrize("bound", [1, 200, 201])
def test_partitions_come_200_at_a_time(routes, bound) -> None:
    parts = _parts(bound, "q")
    manifest = pinning(f"m-{bound}", parts)
    routes.mounted.accept("many", manifest, *parts)
    answer = routes.json(commit_path("many"))
    assert wire_valid(answer, COMMIT) == []
    shown, cursor = answer["document"]["available_partition_refs"], answer["document"][
        "next_partition_cursor"]  # fmt: skip
    assert len(shown) == min(bound, 200)
    assert (cursor is None) == (bound <= 200)
    if cursor:
        second = routes.json(commit_path("many", cursor=cursor))
        assert second["document"]["next_partition_cursor"] is None
        assert second["state"]["etag"] == answer["state"]["etag"]
        shown += second["document"]["available_partition_refs"]
        routes.records.keep(None, node_of(parts[0]))  # the content changed between the pages
        assert routes.problem(commit_path("many", cursor=cursor)) == (410, "expired")
    assert shown == manifest["partitions"]


def test_a_partition_missing_from_the_first_page_takes_none_from_the_second(routes) -> None:
    parts = _parts(201, "r")
    manifest = pinning("m-gap", parts)
    routes.mounted.accept("gap", manifest, *parts)
    routes.records.keep(None, node_of(parts[0]))
    first = routes.json(commit_path("gap"))["document"]
    assert first["available_partition_refs"] == manifest["partitions"][1:200]
    second = routes.json(commit_path("gap", cursor=first["next_partition_cursor"]))["document"]
    assert second["available_partition_refs"] == manifest["partitions"][200:]
    assert (first["missing_partition_count"], second["missing_partition_count"]) == (1, 1)


def test_a_manifest_no_answer_can_hold_is_read_in_pages(routes) -> None:
    large = content("ContentManifest", "large", [effect(f"e-{n}") for n in range(300)])
    routes.mounted.accept("large", large)
    response = routes.get(commit_path("large"))
    answer = json.loads(response.content)
    assert len(response.content) <= 1 << 20
    assert wire_valid(answer, COMMIT) == []
    assert answer["document"]["manifest"] is None
    assert answer["document"]["manifest_ref"]["digest"] == large["artifact"]["digest"]
    assert (answer["state"]["availability"], answer["state"]["omissions"]) == (
        "partial", [TOO_LARGE],
    )  # fmt: skip
    assert routes.get(pages_path(large)).status_code == 200


def test_a_partition_no_answer_can_hold_is_refused_and_says_where_to_read_it(routes) -> None:
    """The owner keeps a partition under 1 MiB, but the answer writes each ``é`` as six bytes."""
    effects = [effect(f"e-{n}", effect_id=f"e-{n}" + "é" * 3_000) for n in range(60)]
    large = content("PartitionContent", "large", effects, partition_id="large")
    assert len(encode(large)) < 1 << 20
    routes.mounted.accept("large", pinning("m-large", [large]), large)
    response = routes.get(partition_path(large))
    body = json.loads(response.content)
    assert (response.status_code, body["next_operation_ids"]) == (503, ["e201_artifact_content"])
    assert routes.get(pages_path(large)).status_code == 200


def test_a_partition_whose_name_no_path_can_carry_is_named_without_a_link(routes) -> None:
    named = content("PartitionContent", "n" * 200, [effect("a")], partition_id="0")
    routes.mounted.accept("long", pinning("m-long", [named]), named)
    answer = routes.json(commit_path("long"))
    assert wire_valid(answer, COMMIT) == []
    assert answer["state"]["omissions"] == [UNNAMED]
    assert len(answer["document"]["available_partition_refs"]) == 1


def test_a_name_longer_than_the_contract_allows_is_refused_and_never_cut(routes) -> None:
    routes.mounted.accept("long", content("ContentManifest", "m" * 257, [effect("a")]))
    assert routes.problem(commit_path("long")) == (503, "dependency_unavailable")
    group = "g" * 250  # the receipt's name is this one and a prefix
    routes.mounted.accept(group, content("ContentManifest", "short", [effect("a")]))
    assert routes.problem(commit_path(group)) == (503, "dependency_unavailable")


def test_only_content_and_its_attachments_have_pages(routes) -> None:
    """A lineage manifest names parents that may be withheld (ADR-298 §10)."""
    for name in (LINEAGE["id"], "never"):
        path = f"/v1/engine/artifacts/{path_name(('DependencyManifest', name, '1'))}/content-pages"
        response = routes.get(path + "?kind=DependencyManifest")
        body = json.loads(response.content)
        assert (response.status_code, body["field_errors"][0]["code"]) == (
            422, "artifact_kind_not_served",
        )  # fmt: skip
    assert routes.records.asked == []


@pytest.mark.parametrize(
    "query",
    ["", "kind=", "kind=PartitionContent", "kind=ContentManifest&version=2",
     "kind=ContentManifest&cursor=x", "kind=ContentManifest&limit=1", "kind=Content%00Manifest"],
)  # fmt: skip
def test_parameters_that_are_not_of_the_named_artifact_are_400(routes, query) -> None:
    path = pages_path(routes.inline).partition("?")[0]
    assert routes.problem(f"{path}?{query}") == (400, "invalid_request")
    assert routes.records.asked == []


@pytest.mark.parametrize("path", ["commit", "partition"])
def test_the_other_reads_take_no_other_parameter(routes, path) -> None:
    assert routes.problem(routes.paths()[path] + "?version=1") == (400, "invalid_request")


@pytest.mark.parametrize(
    "identifier", ["plain", "partition-0", "W10", "WyJhIl0", "_-_-", "a" * 300]
)
def test_an_identifier_that_names_no_artifact_finds_none(routes, identifier) -> None:
    for path in (
        f"/v1/engine/content-partitions/{identifier}",
        f"/v1/engine/artifacts/{identifier}/content-pages?kind=ContentManifest",
    ):
        status, code = routes.problem(path)
        assert (status, code) in ((404, "absent"), (400, "invalid_request"))
        assert (status == 400) == (len(identifier) > 256)


def test_a_manifest_is_no_partition(routes) -> None:
    assert routes.problem(partition_path(routes.pinned)) == (404, "absent")


def _large(routes):
    body = content("PartitionContent", "large", [effect(f"e-{n}") for n in range(40)],
                   partition_id="large")  # fmt: skip
    routes.mounted.accept("large", pinning("m-large", [body]), body)
    return body, routes.json(pages_path(body))["document"]["next_cursor"]


def test_a_cursor_is_of_one_caller_one_artifact_and_one_epoch(routes) -> None:
    body, cursor = _large(routes)
    assert len(cursor) <= 256
    other = content("PartitionContent", "second", body["assertion_effects"], partition_id="large")
    routes.mounted.accept("second", pinning("m-second", [other]), other)
    assert routes.problem(pages_path(other, cursor=cursor)) == (400, "invalid_request")
    assert routes.problem(commit_path("large", cursor=cursor)) == (400, "invalid_request")
    assert routes.problem(pages_path(body, cursor=cursor), "other") == (400, "invalid_request")
    assert routes.problem(pages_path(body, cursor=f"9{cursor}")) == (400, "invalid_request")
    assert routes.get(pages_path(body, cursor=cursor)).status_code == 200
    routes.provider.epoch = "6"
    assert routes.problem(pages_path(body, cursor=cursor)) == (410, "expired")


def test_the_next_page_of_another_body_under_the_same_name_is_expired(routes) -> None:
    """Pages of two bodies are never put together."""
    body, cursor = _large(routes)
    changed = content("PartitionContent", "large", body["assertion_effects"][1:],
                      partition_id="large")  # fmt: skip
    routes.mounted.accept("large", pinning("m-large", [changed]), changed)
    assert routes.get(pages_path(changed)).status_code == 200
    assert routes.problem(pages_path(changed, cursor=cursor)) == (410, "expired")


def test_a_wrong_cursor_says_nothing_of_what_is_there(routes) -> None:
    """It is refused before anything is read, whether there is such a commit or not."""
    for group in ("parts", "never"):
        found = routes.problem(commit_path(group, cursor="never-given"))
        assert found == (400, "invalid_request")


def test_every_page_asks_again_whether_it_may_be_told(routes) -> None:
    body, cursor = _large(routes)
    _own_uses(routes)
    routes.world.use.denied.add("use-e-3")
    assert routes.problem(pages_path(body, cursor=cursor)) == (404, "absent")


def test_an_epoch_that_moves_while_the_answer_is_built_releases_nothing(routes) -> None:
    for path in routes.paths().values():
        routes.provider.asked, routes.provider.moves_after = 0, 1
        assert routes.problem(path) == (412, "stale_version")


def test_a_grant_without_a_tenant_or_the_permission_is_refused(routes) -> None:
    routes.provider.platform = True
    context = routes.sessions["author"][1]
    grant = routes.provider.current(context, "synthetic", CONTENT_PURPOSE, routes.mount.now())
    for operation in READS:
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(operation, grant, "parts", {})
        assert (told.value.status, told.value.guard) == (403, "platform_scope_required")
    routes.provider.platform = False
    routes.provider.operations = frozenset(READS) - {"e201_artifact_content"}
    assert routes.get(routes.paths()["commit"]).status_code == 200
    assert routes.get(routes.paths()["partition pages"]).status_code in (403, 404)


def test_reads_change_nothing_and_leave_no_connection_open(routes) -> None:
    for path in routes.paths().values():
        routes.json(path)
    assert all(conn.ended[-1] == "close" for conn in routes.mounted.connections)
    for path in routes.paths().values():
        assert routes.sessions["author"][0].client.post(path).status_code in (403, 404, 405)


def test_the_path_name_of_an_artifact_is_exact() -> None:
    node = ("PartitionContent", "scope/name é", "1")
    assert named_by(path_name(node)) == node
    for wrong in (path_name(node) + "=", path_name(node)[:-1], "", "W10"):
        assert named_by(wrong) is None
    with pytest.raises(CommandRefusal):
        path_name(("PartitionContent", "n" * 256, "1"))


def _with(routes, **ports):
    return replace(routes.mounted.owner.store.reader, **ports)


def _own_uses(routes) -> None:
    """The oracle's assertions all state one use: give each its own, for the judgement only."""
    key = (routes.tenant, "parts")
    change = routes.records.changes[key]
    own = tuple(
        replace(u, use=use(u.nodes[0][1].removeprefix("assertion-")))
        if u.nodes[0][0] == "AssertionVersion" and i
        else u
        for i, u in enumerate(change.under)
    )
    routes.records.changes[key] = replace(change, under=own)


def _same(response):
    """What a refusal says, without the identifiers of the request itself."""
    body = json.loads(response.content)
    return {k: v for k, v in body.items() if k not in ("request_id", "instance", "occurred_at")}


def test_the_moment_it_was_judged_is_told(routes) -> None:
    assert routes.json(commit_path("inline"))["state"]["observed_at"] == (
        AT.isoformat().replace("+00:00", "Z")
    )
