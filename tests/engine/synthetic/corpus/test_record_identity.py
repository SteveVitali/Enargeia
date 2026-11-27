"""Each record's own identity is checked on its own: a changed wrapper body or digest, a re-derived
node pin, a changed inner artifact, a non-whole-body digest rule, an undeclared fixture codec and a
substituted realm are each refused. ADR-031."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.synthetic.corpus import CORPUS
from tests.engine.synthetic.support import D201, E201, Rebuild, corpus_problem_codes


def test_a_changed_wrapper_body_is_named_by_pin_and_identity(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][149]["body"]["storage_mode"] = "object_store"

    corpus = rebuild_corpus(E201, change)
    where = f"{E201}#/records/149"
    assert corpus_problem_codes(corpus, where) >= {"body", "identity"}
    details = [p.detail for p in corpus.problems if p.record == where]
    assert any("node sha256" in d for d in details)
    assert any("fixture digest" in d for d in details)


def test_a_changed_wrapper_digest_is_refused(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][150]["body_sha256"] = "1" * 64

    corpus = rebuild_corpus(E201, change)
    assert "identity" in corpus_problem_codes(corpus, f"{E201}#/records/150")


def test_identity_is_checked_even_when_the_node_pin_is_rewritten(
    rebuild_corpus: Rebuild, monkeypatch: pytest.MonkeyPatch, corpus_source_bytes: dict[str, bytes]
) -> None:
    """The identity rule is decisive on its own: with the node pin also re-derived for the
    changed body, a wrong digest is still refused by the codec."""
    import json

    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256

    document = json.loads(corpus_source_bytes[D201])
    document["correction_registry"][10]["result"] = "rejected"
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/correction_registry/10")
    pinned = dataclasses.replace(
        CORPUS[index],
        node_sha256=fixture_python_json_ascii_sha256(document["correction_registry"][10]),
    )
    specs = (*CORPUS[:index], pinned, *CORPUS[index + 1 :])

    def change(doc: Any) -> None:
        doc["correction_registry"][10]["result"] = "rejected"

    corpus = rebuild_corpus(D201, change, corpus=specs)
    codes = {p.code for p in corpus.problems if p.record == f"{D201}#/correction_registry/10"}
    assert "identity" in codes and "body" not in codes


def test_an_inner_artifact_is_verified_on_its_own(
    rebuild_corpus: Rebuild, corpus_source_bytes: dict[str, bytes]
) -> None:
    """With the wrapper digest and node pin re-derived, a changed inner /artifact digest is still
    refused by logical-artifact/1."""
    import json

    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256 as fixture

    def change(doc: Any) -> None:
        record = doc["records"][207]
        record["body"]["artifact"]["digest"] = "4" * 64
        record["body_sha256"] = fixture(record["body"])

    document = json.loads(corpus_source_bytes[E201])
    change(document)
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/207")
    spec = dataclasses.replace(CORPUS[index], node_sha256=fixture(document["records"][207]))
    corpus = rebuild_corpus(E201, change, corpus=(*CORPUS[:index], spec, *CORPUS[index + 1 :]))
    details = [p.detail for p in corpus.problems if p.record == f"{E201}#/records/207"]
    assert [d for d in details if d.startswith("e201-whole-body")] and not any(
        "node" in d for d in details
    )


def test_a_non_whole_body_digest_rule_is_refused(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][146]["digest_rule"] = "logical"

    corpus = rebuild_corpus(E201, change)
    assert any("digest_rule 'logical'" in p.detail for p in corpus.problems)


def test_a_registry_addition_must_declare_the_fixture_codec(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["registry_additions"][6]["codec"] = "engine-cjson/1"

    corpus = rebuild_corpus(D201, change)
    assert any("declared fixture codec" in p.detail for p in corpus.problems)


def test_a_substituted_wrapper_realm_is_reported(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][208]["realm"] = "production"

    corpus = rebuild_corpus(E201, change)
    assert any("realm 'production'" in p.detail for p in corpus.problems)
