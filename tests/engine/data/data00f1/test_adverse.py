"""Changed bodies, digests, schemas, versions, refs, records and oracles are refused.

Each case mutates a fresh copy of the original views (never the committed files) and must be
refused by the named check; nothing is corrected, normalized or re-serialized to pass.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from engine.data import data00f1
from engine.data.data00f1 import (
    CORPUS_SELECTIONS,
    FIXTURE_DOCUMENTS,
    FixtureCorpus,
    FixtureFactoryError,
    SchemaTarget,
    corpus_problems,
)
from engine.data.data00f1.factory import _produce as produce

from .conftest import D201, D202, E201, file_bytes, mutated, rehash


def refused(change: Any, **kwargs: Any) -> str:
    with pytest.raises(FixtureFactoryError) as caught:
        produce(mutated(change), **kwargs)
    return "; ".join(caught.value.problems)


def test_unmutated_views_produce_the_corpus() -> None:
    assert len(produce(mutated(lambda d: None))) == 30


def test_changed_bytes_are_refused_before_parsing() -> None:
    blobs = {d.path: file_bytes(d.path) for d in FIXTURE_DOCUMENTS}
    assert len(data00f1.load_corpus_bytes(blobs, realm="synthetic-fixture")) == 30
    for document in FIXTURE_DOCUMENTS:
        changed = dict(blobs)
        changed[document.path] = blobs[document.path].replace(b"fixture", b"fixturE", 1)
        with pytest.raises(data00f1.FixtureSourceError, match="source-hash"):
            data00f1.load_corpus_bytes(changed, realm="synthetic-fixture")


def test_changed_e201_body_with_the_old_digest_is_refused() -> None:
    def change(d: dict[str, Any]) -> None:
        d[E201]["records"][150]["body"]["generation_id"] = "fixture-generation-2"

    assert "/records/150: identity" in refused(change)


def test_changed_e201_digest_is_refused() -> None:
    def change(d: dict[str, Any]) -> None:
        d[E201]["records"][207]["body_sha256"] = "0" * 64

    assert "/records/207: identity" in refused(change)


def test_rehashed_body_that_breaks_its_schema_is_refused() -> None:
    def change(d: dict[str, Any]) -> None:
        record = d[E201]["records"][207]
        del record["body"]["members"]
        rehash(record)

    problems = refused(change)
    assert "/records/207: identity VersionRef(kind='CommitGroupReceipt'" in problems
    assert "is not the pinned record (substituted)" in problems
    schema = "/records/207: schema urn:enargeia:phase2:D201:contracts:1#/$defs/CommitGroupReceipt"
    assert schema in problems


def test_a_different_self_consistent_record_is_a_substitution() -> None:
    def swap(d: dict[str, Any]) -> None:
        corrections = d[D201]["correction_registry"]
        corrections[13], corrections[14] = corrections[14], corrections[13]

    problems = refused(swap)
    for n in (13, 14):
        assert f"/correction_registry/{n}: identity" in problems
    assert problems.count("substituted") == 2


def test_wrapper_realm_rule_and_schema_ref_are_checked() -> None:
    for field, value in (
        ("realm", "production"),
        ("digest_rule", "logical"),
        ("schema_ref", "urn:enargeia:phase2:D201:contracts:1#/$defs/EngineResultManifest"),
    ):

        def change(d: dict[str, Any], field: str = field, value: Any = value) -> None:
            d[E201]["records"][149][field] = value

        assert "/records/149: identity" in refused(change), field

    def drop(d: dict[str, Any]) -> None:
        del d[E201]["records"][149]["realm"]

    assert "wrapper lacks ['realm']" in refused(drop)


def test_registry_addition_codec_subject_members_and_digest_are_checked() -> None:
    for mutate in (
        lambda a: a.update(codec="engine-cjson/1"),
        lambda a: a.update(digest_subject="item"),
        lambda a: a["body"].update(version="2"),
        lambda a: a["ref"].update(digest="0" * 64),
        lambda a: a.update(extra=True),
    ):

        def change(d: dict[str, Any], mutate: Any = mutate) -> None:
            mutate(d[D201]["registry_additions"][10])

        assert "/registry_additions/10: identity" in refused(change)


def test_owner_record_logical_digest_is_checked() -> None:
    def body(d: dict[str, Any]) -> None:
        d[D201]["correction_registry"][13]["status"] = "rejected"

    def digest(d: dict[str, Any]) -> None:
        d[D201]["correction_registry"][13]["artifact"]["digest"] = "0" * 64

    def example(d: dict[str, Any]) -> None:
        d[D202]["schema_examples"][25]["instance"]["group_id"] = "G3"

    assert "/correction_registry/13: identity" in refused(body)
    assert "/correction_registry/13: identity" in refused(digest)
    assert "/schema_examples/25/instance: identity" in refused(example)


def test_changed_example_expectation_is_refused() -> None:
    def change(d: dict[str, Any]) -> None:
        d[D202]["schema_examples"][25]["schema_valid"] = False

    assert "/schema_examples/25/instance: example metadata" in refused(change)


def test_missing_record_is_refused() -> None:
    def change(d: dict[str, Any]) -> None:
        del d[E201]["records"][208:]

    problems = refused(change)
    for n in (208, 216):
        assert f"/records/{n}: missing-node" in problems


def _with(selector: str, **changes: Any) -> tuple[data00f1.FixtureSelection, ...]:
    return tuple(
        dataclasses.replace(s, **changes) if s.selector == selector else s
        for s in CORPUS_SELECTIONS
    )


def test_wrong_schema_version_digest_or_target_is_refused() -> None:
    target = next(s.schema for s in CORPUS_SELECTIONS if s.selector == "/correction_registry/10")
    assert target is not None
    for wrong, needle in (
        (dataclasses.replace(target, version="2"), "schema: "),
        (dataclasses.replace(target, digest="0" * 64), "schema: "),
        (dataclasses.replace(target, uri=target.uri.replace("Validation", "")), "schema "),
        (dataclasses.replace(target, uri=target.uri.replace("D201", "D202")), "schema: "),
    ):
        problems = refused(lambda d: None, selections=_with("/correction_registry/10",
                           schema=wrong))  # fmt: skip
        assert f"/correction_registry/10: {needle}" in problems, wrong


def test_an_unregistered_source_schema_cannot_be_claimed() -> None:
    claim = SchemaTarget(
        "urn:enargeia:phase2:D201:contracts:1#/$defs/EffectAllocationManifest",
        "1",
        "716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13",
        "claimed",
    )
    problems = refused(lambda d: None, selections=_with("/correction_registry/2", schema=claim,
                       no_schema=None, no_schema_reason=""))  # fmt: skip
    assert "/correction_registry/2: schema: no schema registered" in problems


def test_repeated_selection_and_foreign_document_are_refused() -> None:
    selections = (*CORPUS_SELECTIONS, CORPUS_SELECTIONS[0])
    assert "a selection is repeated" in refused(lambda d: None, selections=selections)
    other = data00f1.FixtureDocument(E201, "0" * 64)
    foreign = (dataclasses.replace(CORPUS_SELECTIONS[0], document=other), *CORPUS_SELECTIONS[1:])
    assert "not a pinned parsed document" in refused(lambda d: None, selections=foreign)


def _expected(companion: dict[str, Any]) -> list[dict[str, Any]]:
    return json.loads(json.dumps(companion["selections"]))


def test_oracle_refuses_missing_extra_repeated_and_reordered(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    items = _expected(companion)
    assert corpus_problems(corpus, items[:-1])[0].startswith("missing ")
    extra = [*items, {**items[0], "selector": "/records/0"}]
    assert any(p.startswith("unexpected ") for p in corpus_problems(corpus, extra))
    assert "expected inventory repeats a record" in corpus_problems(corpus, [*items[:-1], items[0]])
    swapped = [items[1], items[0], *items[2:]]
    assert corpus_problems(corpus, swapped)[0].startswith("order differs at 0")


def test_oracle_refuses_changed_body_type_null_order_owner_and_consumers(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    for mutate, needle in (
        (lambda i: i[20]["body"]["body"].update(production=None), "/records/150"),
        (lambda i: i[20]["body"]["body"]["knowledge_vector"][0].update(sequence="2"),
         "/records/150"),
        (lambda i: i[20]["body"]["body"]["knowledge_vector"].reverse(), "/records/150"),
        (lambda i: i[20]["body"].update(body_sha256=i[20]["body"]["body_sha256"].upper()),
         "/records/150"),
        (lambda i: i[0]["body"].update(retention_until=None), "/records/207"),
        (lambda i: i[2].update(current_semantic_owner="DATA02A"), "current semantic owner"),
        (lambda i: i[2].update(consumers=["DATA08", "DATA02D"]), "consumers differ"),
    ):  # fmt: skip
        items = _expected(companion)
        mutate(items)
        assert any(needle in p for p in corpus_problems(corpus, items)), needle


def test_oracle_key_order_is_strict_except_the_relaxed_body(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    items = _expected(companion)
    wrapper = items[0]["body"]
    items[0]["body"] = dict(reversed(list(wrapper.items())))
    assert any("key order" in p for p in corpus_problems(corpus, items))


def test_the_two_views_must_agree_value_for_value() -> None:
    documents = mutated(lambda d: None)
    original = documents[E201]
    plain = json.loads(json.dumps(original.plain))
    plain["records"][148]["body"]["counts"] = {"changed": 1}  # the exact view keeps the original
    documents[E201] = data00f1.ParsedDocument(original.document, original.exact, plain)
    assert "/records/148: view-disagreement" in "; ".join(_refusal(documents))


def _refusal(documents: dict[str, data00f1.ParsedDocument]) -> tuple[str, ...]:
    with pytest.raises(FixtureFactoryError) as caught:
        produce(documents)
    return caught.value.problems


def test_pinned_identities_are_exactly_the_selections() -> None:
    from engine.data.data00f1.selections import CORPUS_IDENTITIES

    assert list(CORPUS_IDENTITIES) == [s.key for s in CORPUS_SELECTIONS]


def test_only_the_default_production_is_pinned() -> None:
    documents = mutated(lambda d: None)
    assert produce(documents, pinned=True).pinned
    assert not produce(documents, pinned=True, selections=tuple(list(CORPUS_SELECTIONS))).pinned
    from engine.data.data00f0 import SchemaValidator, f0_registry

    assert not produce(documents, pinned=True, validator=SchemaValidator(f0_registry())).pinned
