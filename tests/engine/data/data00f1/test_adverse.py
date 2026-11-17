"""Adverse cases: every rejection class and the static-fixture boundary."""

from __future__ import annotations

import json

import pytest

from engine.data.data00f1 import (
    D201F,
    E201,
    F1_DOCUMENTS,
    FixtureError,
    FixtureFactory,
    FixtureResolver,
    RefError,
    a3_binding,
)
from engine.foundation.fund02 import cjson


def _tampered(factory, mutate) -> tuple[dict, dict]:
    plain = {document: json.loads(document.bytes()) for document in F1_DOCUMENTS}
    mutate(plain)
    parsed = {
        document: cjson.parse(json.dumps(value).encode()) for document, value in plain.items()
    }
    return parsed, plain


def test_a_changed_record_body_is_rejected(factory) -> None:
    parsed, plain = _tampered(
        factory, lambda docs: docs[E201]["records"][207]["body"].update(group_id="X")
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    assert any(p.code == "body-digest" for p in corpus.problems)


def test_a_changed_declared_digest_is_rejected(factory) -> None:
    parsed, plain = _tampered(
        factory,
        lambda docs: docs[E201]["records"][207].update(body_sha256="0" * 64),
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    assert any(p.code == "body-digest" for p in corpus.problems)


def test_a_wrong_schema_ref_is_rejected(factory) -> None:
    parsed, plain = _tampered(
        factory,
        lambda docs: docs[E201]["records"][207].update(
            schema_ref="urn:enargeia:phase2:D201:contracts:1#/$defs/Digest"
        ),
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    record = corpus.record("/records/207")
    assert record.schema is not None
    assert record.schema.fragment == "/$defs/Digest"
    assert any(p.code == "schema-validation" for p in record.problems)


def test_an_unknown_schema_ref_is_rejected(factory) -> None:
    parsed, plain = _tampered(
        factory,
        lambda docs: docs[E201]["records"][207].update(
            schema_ref="urn:enargeia:phase2:D201:contracts:1#/$defs/NoSuchDef"
        ),
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    assert any(p.code == "schema-unbound" for p in corpus.problems)


def test_a_wrong_versioned_ref_is_rejected(resolver) -> None:
    """Complete identity only: a ref differing in any field fails, never coerced."""
    good = {
        "kind": "ValidationReceipt",
        "id": "AB2-key_index-validated",
        "version": "1",
        "digest": "f1f2" + "0" * 60,
    }
    for change in ({"kind": "Coverage"}, {"version": "2"}):
        with pytest.raises(RefError) as raised:
            resolver.resolve({**good, **change})
        assert raised.value.code in {"unresolved", "ref-digest"}


def test_a_missing_selection_refuses(corpus) -> None:
    with pytest.raises(FixtureError):
        corpus.record("/correction_registry/99")


def test_the_selection_oracle_is_exactly_ordered(corpus) -> None:
    """A reordered oracle cannot satisfy the companion check: order is part of the
    contract, proven by the per-position assertions in test_companion."""
    selectors = [r.selector for r in corpus]
    assert selectors[:4] == [
        "/records/207",
        "/correction_registry/2",
        "/records/148",
        "/correction_registry/6",
    ]
    assert len(set(selectors)) == 30  # no duplicate selection


def test_a_substituted_scope_record_is_not_the_corpus(factory) -> None:
    """Substituting a different entry under a selector leaves the companion oracle
    unequal — test_companion proves the corpus is exactly the packet's bodies."""
    parsed, plain = _tampered(
        factory,
        lambda docs: docs[E201]["records"].__setitem__(207, docs[E201]["records"][206]),
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    record = corpus.record("/records/207")
    # the substitute was stored verbatim — and its own digest stays self-consistent,
    # so nothing was coerced; equality with the packet (the real oracle) is what
    # proves substitution, and that check lives in test_companion.
    assert record.body_digest == record.computed_body_digest
    assert record.entry()["id"] != "group-G1"


def test_the_scope_vector_is_not_a_current_input(corpus, resolver) -> None:
    """Historical fixture-scope material is not reachable as a current body: the
    scope_vector stays documentary and nothing resolves under a fixture-scope id."""
    scope = corpus.generation().body()["scope_vector"]
    assert scope["scope_vector"][0]["scope_id"] == "fixture-scope"
    # the historical release manifest carries its own (stale) manifest digest: a ref
    # naming the current release under that digest refuses — stale evidence is never
    # a current body.
    assert scope["release_id"] == "fixture-release-1"
    historical = scope["manifest_digest"]
    assert historical != corpus.record("/records/149").body_digest
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "EngineReleaseManifest",
                "id": "fixture-release-1",
                "version": "1",
                "digest": historical,
            }
        )
    assert raised.value.code == "ref-digest"


def test_metadata_does_not_substitute_for_validation(corpus, resolver) -> None:
    """``required_components_complete``/``state_after_validate`` are ignored by the
    binding; the components must resolve as real bodies instead."""
    a3_binding(corpus, resolver)
    body = corpus.generation().body()
    assert body["state_after_validate"] == "ready"
    assert body["required_components_complete"] is True
    # the binding still resolved each component receipt as a real body
    resolved = {r.target for r in resolver.check(body["component_receipts"]).resolved}
    assert all("correction_registry" in t for t in resolved)


def test_static_success_is_not_a_semantic_or_runtime_claim(corpus) -> None:
    """The corpus exposes bodies, schemas and digests only: nothing in the handles
    claims eligibility, runtime authority or semantic validity."""
    record = corpus.generation()
    entry = record.entry()
    for field in ("realm", "available_after", "retention_until", "digest_rule"):
        assert field in entry  # recorded verbatim
    assert entry["realm"] == "synthetic_contract_fixture"


def test_ambiguous_identity_is_a_failure_not_a_choice(factory, resolver) -> None:
    """Two bodies claiming one identity cannot both be 'the' target: resolution is
    exact, and a differing digest on the same (kind, id, version) refuses."""
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "ValidationReceipt",
                "id": "AB2-key_index-validated",
                "version": "1",
                "digest": "0" * 64,
            }
        )
    assert raised.value.code == "ref-digest"


def test_a_changed_correction_body_is_rejected(factory) -> None:
    """Every correction artifact.digest verifies under FUND02 logical-artifact/1:
    mutating any other field of the entry changes the subject and fails."""
    parsed, plain = _tampered(
        factory,
        lambda docs: docs[D201F]["correction_registry"][6].update(tampered=True),
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    record = corpus.record("/correction_registry/6")
    assert any(p.code == "body-digest" for p in record.problems)


def test_a_changed_correction_declared_digest_is_rejected(factory) -> None:
    parsed, plain = _tampered(
        factory,
        lambda docs: docs[D201F]["correction_registry"][6]["artifact"].update(digest="0" * 64),
    )
    corpus = FixtureFactory(factory.registry, factory.validator, parsed, plain).corpus()
    record = corpus.record("/correction_registry/6")
    assert any(p.code == "body-digest" for p in record.problems)


def test_a_conflicting_second_layer_claim_refuses(factory) -> None:
    """Every layer is consulted: an identity that matches a correction while a
    record claims the same (kind, id, version) under a different digest is a
    conflict, never a first-hit win."""
    parsed, _ = _tampered(
        factory,
        lambda docs: docs[E201]["records"].append(
            {
                "kind": "CommitGroupReceipt",
                "id": "G2-receipt",
                "version": "1",
                "schema_ref": None,
                "body": {"forged": True},
                "body_sha256": "0" * 64,
            }
        ),
    )
    resolver = FixtureResolver(parsed)
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "CommitGroupReceipt",
                "id": "G2-receipt",
                "version": "1",
                "digest": "fca54188cc75f1f929f2562d481c31c2f3c43839841e063f4cf6aa66fe98fe6b",
            }
        )
    assert raised.value.code == "ref-conflict"


def test_two_layers_claiming_one_identity_with_different_bodies_is_ambiguous(
    factory,
) -> None:
    """Same (kind, id, version) and digest in two layers but different bodies:
    ambiguous, never silently resolved at the earlier layer."""
    parsed, _ = _tampered(
        factory,
        lambda docs: docs[D201F]["correction_registry"].append(
            {
                "artifact": dict(docs[D201F]["registry_additions"][6]["ref"]),
                "different": "body",
            }
        ),
    )
    resolver = FixtureResolver(parsed)
    ref = dict(parsed[D201F]["registry_additions"][6]["ref"])
    with pytest.raises(RefError) as raised:
        resolver.resolve(ref)
    assert raised.value.code == "ref-ambiguous"


def test_a_scenario_addition_cannot_be_borrowed_by_another_kind(resolver) -> None:
    """fixture-job is claimed as kind 'job' (E201 record 139): a {kind, id} ref
    naming another kind refuses instead of resolving the job body."""
    with pytest.raises(RefError) as raised:
        resolver.resolve({"kind": "CommitGroupReceipt", "id": "fixture-job"})
    assert raised.value.code == "ref-conflict"
    assert resolver.resolve({"kind": "job", "id": "fixture-job"}).source == ("scenario-addition")


def test_the_missing_historical_body_is_never_fabricated(resolver) -> None:
    """fixture-content/1 is genuinely absent: the ref is unresolved, never
    substituted or invented."""
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "ContentManifest",
                "id": "fixture-content",
                "version": "1",
                "digest": "765b0b2f597ac24e1fb235994cecab9d1502a90287011d3a3c7a296da3d07a59",
            }
        )
    assert raised.value.code == "unresolved"


def test_a3_closure_check_is_mandatory(corpus) -> None:
    """Missing/conflicting current bodies fail preparation: the consumed-field
    resolution is never optional, so a3_binding requires the resolver."""
    with pytest.raises(TypeError):
        a3_binding(corpus)  # type: ignore[call-arg]
