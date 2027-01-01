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
from engine.workbench.content_inspection.owner import (
    BEYOND,
    GONE,
    NOBODY_SAYS,
    NOT_EXACT,
    STATE_VERSION,
)
from engine.workbench.content_inspection.projection import (
    MISSING,
    NOT_COMPARED,
    OWED,
    SEVERAL,
    TOO_LARGE,
    UNLINKED,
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
PAGES_READ = "e201_artifact_content"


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
    assert links == {
        ("e201_artifact_content", "d202-partitioned"),
        ("arch_c03_2", "parts"), ("arch_c03_3", "parts"),
    } | {("e201_content_partition", path_name(node_of(body))) for body in routes.parts}  # fmt: skip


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
            assert page["complete_projection"] is True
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


def test_an_answer_leaves_room_for_its_state(routes) -> None:
    """A body that alone would fit the response is refused once its state does not fit beside it."""

    def sized(fill: int):
        effects = [effect(f"e-{n}", effect_id=f"e-{n}-" + "x" * 2_000) for n in range(137)]
        effects[0]["effect_id"] += "x" * fill
        return content("PartitionContent", "edge", effects, partition_id="edge")

    most = (1 << 20) - (1 << 14)
    missing = most - len(json.dumps(sized(0)))
    for over in (0, 1):
        body = sized(missing + over)
        assert len(json.dumps(body)) == most + over
        routes.mounted.accept("edge", pinning("m-edge", [body]), body)
        response = routes.get(partition_path(body))
        assert response.status_code == (200, 503)[over]
        assert len(response.content) <= 1 << 20


def test_partitions_that_no_answer_can_hold_even_without_the_manifest(routes) -> None:
    """The entries of one page name the first and last record, and each ``é`` is six bytes."""
    parts = [
        content("PartitionContent", f"w-{n:02}", [effect("a", effect_id=f"{n:02}" + "é" * 3_000)],
                partition_id=str(n))
        for n in range(60)
    ]  # fmt: skip
    manifest = pinning("m-wide", parts)
    assert len(encode(manifest)) < 1 << 20
    routes.mounted.accept("wide", manifest, *parts)
    response = routes.get(commit_path("wide"))
    body = json.loads(response.content)
    assert (response.status_code, body["next_operation_ids"]) == (503, [PAGES_READ])


def test_a_partition_whose_name_no_path_can_carry_is_named_without_a_link(routes) -> None:
    """On both sides of the limit: 256 characters of base64url are 192 bytes of JSON."""
    for size, operations in ((165, ["e201_content_partition"]), (166, [])):
        named = content("PartitionContent", "n" * size, [effect("a")], partition_id="0")
        assert (len(encode(list(node_of(named)))) <= 192) == (operations != [])
        routes.mounted.accept("long", pinning("m-long", [named]), named)
        answer = routes.json(commit_path("long"))
        assert wire_valid(answer, COMMIT) == []
        state = answer["state"]
        found = [k["operation_id"] for k in state["links"]]
        assert [o for o in found if o == "e201_content_partition"] == operations
        assert state["omissions"] == ([] if operations else [UNLINKED])
        assert state["availability"] == "available"  # the content is all there
        assert len(answer["document"]["available_partition_refs"]) == 1


@pytest.mark.parametrize(
    ("name", "linked"), [("m" * 167, True), ("m" * 256, True), ("scope:m", False), ("a/b", False)]
)
def test_a_manifest_whose_name_no_path_can_carry_is_told_without_a_link(
    routes, name, linked
) -> None:
    routes.mounted.accept("named", content("ContentManifest", name, [effect("a")]))
    answer = routes.json(commit_path("named"))
    assert wire_valid(answer, COMMIT) == []
    state = answer["state"]
    pages = [k["resource_id"] for k in state["links"] if k["operation_id"] == PAGES_READ]
    assert pages == [name] * linked
    assert state["omissions"] == [UNLINKED] * (not linked)
    assert answer["document"]["manifest"]["artifact"]["id"] == name
    if linked:
        body = content("ContentManifest", name, [effect("a")])
        assert routes.get(pages_path(body)).status_code == 200


def test_the_commit_of_a_partition_is_linked_only_where_a_path_can_name_it(routes) -> None:
    for group, linked in (("g" * 256, True), ("g" * 257, False), ("g:1", False)):
        part = content("PartitionContent", "short", [effect("a")], partition_id="0")
        routes.mounted.accept(group, pinning("m-short", [part]), part)
        for path in (partition_path(part), pages_path(part)):
            state = routes.json(path)["state"]
            found = [k["resource_id"] for k in state["links"] if k["rel"] == "commit"]
            assert found == [group] * linked
            assert state["omissions"] == [UNLINKED] * (not linked)


def test_a_commit_of_several_members_says_that_one_of_them_is_named(routes) -> None:
    routes.records.alter("parts", members={"A": 2, "B": 7})
    answer = routes.json(commit_path("parts"))
    assert answer["document"]["accepted_commit"] == {"scope_id": "A", "sequence": 2}
    assert (answer["state"]["availability"], answer["state"]["omissions"]) == (
        "available", [SEVERAL],
    )  # fmt: skip


def test_a_publication_that_is_still_owed_is_said(routes) -> None:
    routes.records.alter("parts", owed=True)
    state = routes.json(commit_path("parts"))["state"]
    assert (state["availability"], state["omissions"]) == ("available", [OWED])


def test_a_category_without_an_owner_is_current_authority_that_nobody_knows(routes) -> None:
    reset = [{"kind": "ReleaseManifest", "id": "released", "version": "1", "digest": "a" * 64}]
    body = content("ContentManifest", "reset", [effect("a")], publication_reset_obligations=reset)
    routes.mounted.accept("reset", body)
    for path in (commit_path("reset"), pages_path(body)):
        response = routes.get(path)
        problem = json.loads(response.content)
        assert wire_valid(problem, "Problem") == []
        assert (response.status_code, problem["code"], problem["detail"]) == (
            503, "current_authority_unknown", NOBODY_SAYS,
        )  # fmt: skip


def test_a_name_longer_than_the_contract_allows_is_refused_and_never_cut(routes) -> None:
    routes.mounted.accept("long", content("ContentManifest", "m" * 257, [effect("a")]))
    assert routes.problem(commit_path("long")) == (503, "dependency_unavailable")
    group = "g" * 250  # the receipt's name is this one and a prefix
    routes.mounted.accept(group, content("ContentManifest", "short", [effect("a")]))
    assert routes.problem(commit_path(group)) == (503, "dependency_unavailable")


def test_only_content_and_its_attachments_have_pages(routes) -> None:
    """A lineage manifest names parents that may be withheld (ADR-298 §10)."""
    for name in (LINEAGE["id"], "never"):
        path = f"/v1/engine/artifacts/{name}/content-pages"
        response = routes.get(path + "?kind=DependencyManifest&version=1")
        body = json.loads(response.content)
        assert (response.status_code, body["field_errors"][0]["code"]) == (
            422, "artifact_kind_not_served",
        )  # fmt: skip
    assert routes.records.asked == []


@pytest.mark.parametrize(
    "query",
    ["", "version=1", "kind=&version=1", "kind=ContentManifest&version=",
     "kind=ContentManifest&version=1&cursor=x", "kind=ContentManifest&version=1&limit=1",
     "kind=Content%00Manifest&version=1", "kind=ContentManifest&version=1%00",
     "kind=ContentManifest&version=" + "1" * 257, "kind=ContentManifest&kind=x&version=1"],
)  # fmt: skip
def test_malformed_parameters_are_400_before_anything_is_read(routes, query) -> None:
    path = pages_path(routes.inline).partition("?")[0]
    assert routes.problem(f"{path}?{query}") == (400, "invalid_request")
    assert routes.records.asked == []


def test_without_a_version_nothing_is_looked_for_and_never_the_latest(routes) -> None:
    for name in ("d202-content-1", "never"):
        path = f"/v1/engine/artifacts/{name}/content-pages?kind=ContentManifest"
        response = routes.get(path)
        problem = json.loads(response.content)
        assert wire_valid(problem, "Problem") == []
        assert (response.status_code, problem["code"], problem["detail"]) == (
            422, "invalid_semantics", STATE_VERSION,
        )  # fmt: skip
        assert problem["field_errors"] == [
            {"pointer": "/query/version", "code": "artifact_version_required"}
        ]
    assert routes.records.asked == []


def test_another_kind_or_version_of_the_name_is_another_artifact(routes) -> None:
    path = pages_path(routes.inline)
    assert routes.get(path).status_code == 200
    for other in (path.replace("version=1", "version=2"),
                  path.replace("ContentManifest", "PartitionContent")):  # fmt: skip
        assert routes.problem(other) == (404, "absent")


@pytest.mark.parametrize("path", ["commit", "partition"])
def test_the_other_reads_take_no_other_parameter(routes, path) -> None:
    assert routes.problem(routes.paths()[path] + "?version=1") == (400, "invalid_request")


@pytest.mark.parametrize(
    "identifier", ["plain", "partition-0", "W10", "WyJhIl0", "_-_-", "a" * 256, "a" * 300]
)
def test_a_text_that_names_no_partition_is_400_by_its_spelling(routes, identifier) -> None:
    for read in (partition_path(routes.parts[0]),):
        path = read.replace(read.rpartition("/")[2], identifier)
        assert routes.problem(path) == (400, "invalid_request")
    assert routes.records.asked == []


@pytest.mark.parametrize("identifier", ["a" * 300, "a%00b"])
def test_an_identifier_no_record_can_have_is_400_before_anything_is_read(
    routes, identifier
) -> None:
    pages = f"/v1/engine/artifacts/{identifier}/content-pages?kind=ContentManifest&version=1"
    for path in (commit_path("parts").replace("parts", identifier), pages):
        assert routes.problem(path) == (400, "invalid_request")
    assert routes.records.asked == []


def test_a_manifest_is_no_partition(routes) -> None:
    assert routes.problem(partition_path(routes.pinned)) == (404, "absent")
    assert routes.records.asked == []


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
    for said in ({"version": "2"}, {"kind": "SupportAttachment"}):  # of the same path
        found = routes.problem(pages_path(body, **said, cursor=cursor))
        assert found == (400, "invalid_request")
    assert routes.problem(commit_path("large", cursor=cursor)) == (400, "invalid_request")
    assert routes.problem(pages_path(body, cursor=cursor), "other") == (400, "invalid_request")
    assert routes.problem(pages_path(body, cursor=f"9{cursor}")) == (400, "invalid_request")
    assert routes.get(pages_path(body, cursor=cursor)).status_code == 200
    first = routes.json(commit_path("parts"))["state"]
    page = routes.json(pages_path(body))
    told = page["state"]["policy_epoch"], page["document"]["current_policy_epoch"]
    assert told == (first["policy_epoch"], first["policy_epoch"])
    routes.provider.epoch = "6"
    later = routes.json(pages_path(body))
    assert later["state"]["policy_epoch"] == later["document"]["current_policy_epoch"] == "6"
    assert routes.problem(pages_path(body, cursor=cursor)) == (410, "expired")


def test_a_cursor_of_partitions_is_of_one_commit(routes) -> None:
    """Also where another commit has the very same partitions missing and pins the same manifest."""
    parts = _parts(201, "s")
    routes.mounted.accept("one", pinning("m-same", parts), *parts)
    cursor = routes.json(commit_path("one"))["document"]["next_partition_cursor"]
    assert routes.get(commit_path("one", cursor=cursor)).status_code == 200
    routes.mounted.accept("other", pinning("m-same", parts), *parts)
    assert routes.problem(commit_path("other", cursor=cursor)) == (400, "invalid_request")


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


def test_a_grant_that_loses_its_tenant_releases_nothing(routes, monkeypatch) -> None:
    """At the same policy epoch: the shared check of the grant finds no such one for the caller."""
    current = routes.provider.current
    asked = list[None]()

    def moving(*args):
        asked.append(None)
        found = current(*args)
        return found if len(asked) % 2 else replace(found, tenant_id=None)

    monkeypatch.setattr(routes.provider, "current", moving)
    for path in routes.paths().values():
        assert routes.problem(path) == (404, "absent")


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
    spelled = [["PartitionContent", "a\x00b", "1"], ["PartitionContent", "\n" * 80, "1"]]
    encoded = [base64.urlsafe_b64encode(json.dumps(one, separators=(",", ":")).encode())
               for one in spelled]  # fmt: skip
    for wrong in (path_name(node) + "=", path_name(node)[:-1], "", "W10",
                  *(one.decode().rstrip("=") for one in encoded)):  # fmt: skip
        assert named_by(wrong) is None
    assert named_by(path_name(("PartitionContent", "a\nb", "1"))) is not None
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
        if i and u.nodes[0][0] == "AssertionVersion"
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
