"""The approved A3 fixed binding over E201 record 150 (``arch_c04_4``)."""

from __future__ import annotations

import json

from engine.data.data00f1 import (
    A3_EXCLUDED,
    A3_FIELDS,
    A3_METADATA,
    A3_OPERATION,
    E201,
    F1_DOCUMENTS,
    FixtureFactory,
    a3_binding,
)
from engine.foundation.fund02 import cjson


def test_the_binding_is_exactly_the_four_consumed_fields(corpus, resolver) -> None:
    binding = a3_binding(corpus, resolver)
    assert binding.passed, binding.problems
    consumed = binding.consumed()
    assert set(consumed) == {
        "generation_id",
        "release_candidate",
        "knowledge_vector",
        "component_receipts",
    }
    assert len(A3_FIELDS) == 4
    assert all(p.startswith("/body/") for p in A3_FIELDS)


def test_the_binding_binds_the_approved_operation_and_values(corpus, resolver) -> None:
    assert A3_OPERATION == "arch_c04_4"
    binding = a3_binding(corpus, resolver)
    assert binding.generation_id == "fixture-generation-1"
    assert json.loads(cjson.encode(binding.knowledge_vector())) == [
        {"scope_id": "A", "sequence": 2},
        {"scope_id": "B", "sequence": 2},
    ]
    assert [r["id"] for r in binding.component_receipts()] == [
        "AB2-canonical_manifest-validated",
        "AB2-key_index-validated",
        "AB2-lineage_index-validated",
        "AB2-pg_serving-validated",
    ]


def test_the_complete_wrapper_and_whole_body_digest_are_verified(corpus, resolver) -> None:
    """a3_binding refuses a wrapper whose digest_rule or whole-body digest changed."""
    binding = a3_binding(corpus, resolver)
    entry = binding.record.entry()
    assert entry["digest_rule"] == "whole_body"
    assert binding.record.computed_body_digest == binding.record.body_digest
    assert binding.record.body_digest == entry["body_sha256"]
    assert binding.record.schema is None  # the generation body stays unbound


def test_scope_vector_is_preserved_but_outside_the_closure(corpus, resolver) -> None:
    """Historical fixture-scope material stays verbatim on the record and is never
    part of the positive A3 execution-reference closure."""
    entry = corpus.generation().entry()
    assert "scope_vector" in entry["body"]
    assert A3_EXCLUDED == ("/body/scope_vector",)
    binding = a3_binding(corpus, resolver)
    assert "scope_vector" not in binding.consumed()


def test_metadata_is_never_part_of_the_binding(corpus, resolver) -> None:
    """state_after_validate/required_components_complete are documentary, not proof."""
    body = corpus.generation().body()
    for name in A3_METADATA:
        assert name in body
    binding = a3_binding(corpus, resolver)
    for name in A3_METADATA:
        assert name not in binding.consumed()


def test_every_consumed_field_reference_resolves(corpus, resolver) -> None:
    """Every current reference reachable from the four consumed fields resolves
    exactly (owner, body, schema, version, digest)."""
    binding = a3_binding(corpus, resolver)
    assert binding.passed
    # and the full record body resolves with no problems at all
    report = resolver.check(corpus.generation().body())
    assert report.passed
    assert len(report.resolved) == 44


def test_a3_to_a4_identity_continuity(corpus, resolver) -> None:
    """The release candidate is exactly E201 record 149's body (and, by construction,
    the journey release manifest and D202 schema example 13's instance)."""
    binding = a3_binding(corpus, resolver)
    candidate = cjson.encode(binding.release_candidate())
    assert candidate == cjson.encode(corpus.record("/records/149").body())


def test_a_different_valid_looking_candidate_does_not_publish(factory, resolver) -> None:
    """A substituted candidate or changed current controls must not bind on stale
    A3 evidence: a tampered generation body fails wrapper or digest checks."""
    plain = {document: json.loads(document.bytes()) for document in (E201,)}
    tampered_body = dict(plain[E201]["records"][150]["body"])
    tampered_body["release_candidate"] = dict(tampered_body["release_candidate"])
    tampered_body["release_candidate"]["release_id"] = "fixture-release-2"
    plain[E201]["records"][150]["body"] = tampered_body
    parsed = {E201: cjson.parse(json.dumps(plain[E201]).encode())}
    parsed.update({d: factory.document(d) for d in F1_DOCUMENTS if d is not E201})
    plain.update({d: json.loads(d.bytes()) for d in F1_DOCUMENTS if d is not E201})
    tampered = FixtureFactory(factory.registry, factory.validator, parsed, plain)
    binding = a3_binding(tampered.corpus(), factory.resolver())
    assert not binding.passed
    assert any(p.code == "a3-digest" for p in binding.problems)


def test_a_missing_consumed_field_fails(factory, resolver) -> None:
    plain = {document: json.loads(document.bytes()) for document in (E201,)}
    del plain[E201]["records"][150]["body"]["knowledge_vector"]
    parsed = {E201: cjson.parse(json.dumps(plain[E201]).encode())}
    parsed.update({d: factory.document(d) for d in F1_DOCUMENTS if d is not E201})
    plain.update({d: json.loads(d.bytes()) for d in F1_DOCUMENTS if d is not E201})
    tampered = FixtureFactory(factory.registry, factory.validator, parsed, plain)
    binding = a3_binding(tampered.corpus(), resolver)
    assert not binding.passed
    assert any(p.code == "a3-field" for p in binding.problems)


def test_binding_accessors_are_independent_copies(corpus, resolver) -> None:
    binding = a3_binding(corpus, resolver)
    binding.release_candidate()["release_id"] = "MUTATED"
    assert a3_binding(corpus, resolver).release_candidate()["release_id"] == "fixture-release-1"


def test_historical_fixture_scope_body_is_never_invented(corpus) -> None:
    """The historical fixture-scope scope_vector stays documentary; no substitute
    body is fabricated for it anywhere in the corpus."""
    scope = corpus.generation().body()["scope_vector"]
    assert b"fixture-scope" in cjson.encode(scope)
    # and no record claims to hold that historical fixture-scope body
    for record in corpus:
        assert b"fixture-scope" not in cjson.encode(record.identity())
