"""Adverse cases (AC3): changed body/digest, wrong schema/ref, missing record, reordered oracle,
substituted scope, a forged C202 body and a caller validator. Each check is shown decisive: the
case is built so that only that check can report it (a source pin is bypassed in the test only
where a per-record check must be reached)."""

from __future__ import annotations

import copy
import dataclasses
from typing import Any

import pytest

from engine.data.data00f0 import SchemaValidator, f0_registry
from engine.data.data00f1 import (
    CORPUS,
    FixtureFactoryRefusal,
    FixtureSourceError,
    ResolutionStatus,
    build_corpus,
    factory,
    inventory_problems,
)
from engine.data.data00f1.corpus import SchemaAssignment
from engine.data.data00f1.factory import FixtureCorpus
from engine.data.data00f1.resolution import ReferenceResolver
from engine.data.data00f1.sources import D201_FIXTURES, E201_STATE

from .conftest import Rebuild

E201 = E201_STATE.path
D201 = D201_FIXTURES.path


def _codes(corpus: FixtureCorpus, location: str | None = None) -> set[str]:
    return {p.code for p in corpus.problems if location is None or p.record == location}


def test_a_changed_source_byte_refuses_the_build(
    c202_fixture: Any, source_bytes: dict[str, bytes]
) -> None:
    changed = {
        **source_bytes,
        E201: source_bytes[E201].replace(b'"fixture-generation-1"', b'"fixture-generation-2"', 1),
    }
    with pytest.raises(FixtureSourceError, match="source-hash"):
        build_corpus(c202_fixture, sources=changed)


def test_a_reserialized_but_equal_source_is_refused(
    c202_fixture: Any, source_bytes: dict[str, bytes]
) -> None:
    changed = {**source_bytes, D201: source_bytes[D201] + b"\n"}
    with pytest.raises(FixtureSourceError, match="source-hash"):
        build_corpus(c202_fixture, sources=changed)


def test_a_changed_wrapper_body_is_named_by_pin_and_identity(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][149]["body"]["storage_mode"] = "object_store"

    corpus = rebuild(E201, change)
    where = f"{E201}#/records/149"
    assert _codes(corpus, where) >= {"body", "identity"}
    details = [p.detail for p in corpus.problems if p.record == where]
    assert any("node sha256" in d for d in details)
    assert any("fixture digest" in d for d in details)


def test_a_changed_wrapper_digest_is_refused(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][150]["body_sha256"] = "1" * 64

    corpus = rebuild(E201, change)
    assert "identity" in _codes(corpus, f"{E201}#/records/150")


def test_identity_is_checked_even_when_the_node_pin_is_rewritten(
    rebuild: Rebuild, monkeypatch: pytest.MonkeyPatch, source_bytes: dict[str, bytes]
) -> None:
    """The identity rule is decisive on its own: with the node pin also re-derived for the
    changed body, a wrong digest is still refused by FUND02."""
    import json

    from engine.foundation.fund02.producers import fixture_python_json_ascii_sha256

    document = json.loads(source_bytes[D201])
    document["correction_registry"][10]["result"] = "rejected"
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/correction_registry/10")
    pinned = dataclasses.replace(
        CORPUS[index],
        node_sha256=fixture_python_json_ascii_sha256(document["correction_registry"][10]),
    )
    specs = (*CORPUS[:index], pinned, *CORPUS[index + 1 :])

    def change(doc: Any) -> None:
        doc["correction_registry"][10]["result"] = "rejected"

    corpus = rebuild(D201, change, corpus=specs)
    codes = {p.code for p in corpus.problems if p.record == f"{D201}#/correction_registry/10"}
    assert "identity" in codes and "body" not in codes


def test_a_missing_fixture_record_is_reported_not_fabricated(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        del doc["correction_registry"][16:]

    corpus = rebuild(D201, change)
    missing = {p.record for p in corpus.problems if p.detail.startswith("missing fixture record")}
    assert missing == {f"{D201}#/correction_registry/16", f"{D201}#/correction_registry/18"}
    assert corpus.record(f"{D201}#/correction_registry/16").body() is None


def test_a_wrong_schema_is_reported(c202_fixture: Any) -> None:
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/149")
    wrong = dataclasses.replace(
        CORPUS[index],
        schema=SchemaAssignment(
            "urn:enargeia:phase2:D201:contracts:1#/$defs/EngineResultManifest", "/body", "test"
        ),
    )
    corpus = build_corpus(c202_fixture, corpus=(*CORPUS[:index], wrong, *CORPUS[index + 1 :]))
    assert "schema" in _codes(corpus, f"{E201}#/records/149")
    assert any(p.code == "inventory" and p.record == "" for p in corpus.problems)


def test_an_unregistered_schema_is_reported_never_substituted(c202_fixture: Any) -> None:
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/correction_registry/2")
    target = "urn:enargeia:phase2:D201:contracts:1#/$defs/EffectAllocationManifest"
    wrong = dataclasses.replace(CORPUS[index], schema=SchemaAssignment(target, "", "test"))
    corpus = build_corpus(c202_fixture, corpus=(*CORPUS[:index], wrong, *CORPUS[index + 1 :]))
    details = [p.detail for p in corpus.problems if p.code == "schema"]
    assert details and all(target in d for d in details)
    wrong_doc = dataclasses.replace(
        CORPUS[index], schema=SchemaAssignment("urn:x:1#/$defs/A", "", "t")
    )
    corpus = build_corpus(c202_fixture, corpus=(*CORPUS[:index], wrong_doc, *CORPUS[index + 1 :]))
    assert any("no registered document" in p.detail for p in corpus.problems)


def test_a_body_that_fails_its_schema_is_reported(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][177]["body"]["unexpected_member"] = True

    corpus = rebuild(E201, change)
    details = [p.detail for p in corpus.problems if p.code == "schema"]
    assert any("RepairTransition" in d and "unexpected_member" in d for d in details)


def test_a_wrong_reference_is_reported(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][178]["body"]["last_transition_ref"]["version"] = "2"

    corpus = rebuild(E201, change)
    at = f"{E201}#/records/178/body/last_transition_ref"
    assert any(
        p.code == "reference" and p.detail.startswith(f"{at}: unresolved") for p in corpus.problems
    )


def test_a_conflicting_registry_body_is_reported(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        forged = copy.deepcopy(doc["correction_registry"][13])
        forged["status"] = "forged"
        doc["correction_registry"].append(forged)  # same identity, another body

    corpus = rebuild(D201, change)
    conflicts = [r for r in corpus.records[20].references if r.status is ResolutionStatus.CONFLICT]
    assert corpus.records[20].spec.selector == "/records/150"
    assert any(r.ref[1] == "AB2-canonical_manifest-validated" for r in conflicts)
    assert "reference" in _codes(corpus, f"{E201}#/records/150")


def test_the_pinned_unresolved_set_is_an_exact_oracle(
    c202_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    pinned = dict(factory.EXPECTED_UNRESOLVED)
    at = next(iter(pinned))
    monkeypatch.setattr(
        factory, "EXPECTED_UNRESOLVED", {k: v for k, v in pinned.items() if k != at}
    )
    assert any(
        p.detail.startswith(f"{at}: unresolved") for p in build_corpus(c202_fixture).problems
    )
    flipped = {**pinned, at: (ResolutionStatus.CONFLICT, "test")}
    monkeypatch.setattr(factory, "EXPECTED_UNRESOLVED", flipped)
    assert any("pinned conflict" in p.detail for p in build_corpus(c202_fixture).problems)
    resolved_at = f"{E201}#/records/178/body/last_transition_ref"
    monkeypatch.setattr(
        factory, "EXPECTED_UNRESOLVED", {**pinned, resolved_at: (ResolutionStatus.UNRESOLVED, "t")}
    )
    assert any(
        p.detail.startswith(f"{resolved_at}: resolved") for p in build_corpus(c202_fixture).problems
    )


def test_the_expected_inventory_is_exact(corpus: FixtureCorpus, companion: dict[str, Any]) -> None:
    selections = companion["selections"]
    assert inventory_problems(selections, corpus) == []
    reordered = [selections[1], selections[0], *selections[2:]]
    assert any(p.startswith("order differs at 0") for p in inventory_problems(reordered, corpus))
    assert "missing docs/design/engine-phase2/E201-backend-fixture-state.json#/records/177" in (
        inventory_problems(selections[:-1], corpus)
    )
    extra = [*selections, {**selections[0], "selector": "/records/151"}]
    assert f"unexpected {E201}#/records/151" in inventory_problems(extra, corpus)
    assert "expected selections repeat a record" in inventory_problems(
        [*selections, selections[0]], corpus
    )
    changed = copy.deepcopy(selections)
    changed[20]["body"]["body"]["required_components_complete"] = False
    assert any("/records/150" in p for p in inventory_problems(changed, corpus))
    typed = copy.deepcopy(selections)
    typed[0]["body"]["body"]["members"][0]["fence"] = True  # bool is not the int 1
    assert any("/records/207" in p for p in inventory_problems(typed, corpus))
    nulls = copy.deepcopy(selections)
    nulls[20]["body"]["schema_ref"] = "none"
    assert any("/records/150" in p for p in inventory_problems(nulls, corpus))
    order = copy.deepcopy(selections)
    order[0]["body"] = dict(reversed(list(order[0]["body"].items())))
    assert any("member order" in p for p in inventory_problems(order, corpus))


def test_a_substituted_location_is_reported(c202_fixture: Any) -> None:
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/150")
    substituted = dataclasses.replace(CORPUS[index], selector="/records/151")
    corpus = build_corpus(c202_fixture, corpus=(*CORPUS[:index], substituted, *CORPUS[index + 1 :]))
    assert "body" in _codes(corpus, f"{E201}#/records/151")
    repeated = build_corpus(c202_fixture, corpus=(*CORPUS, CORPUS[0]))
    assert any(p.detail == "record repeated" for p in repeated.problems)


def test_a_substituted_wrapper_realm_is_reported(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][208]["realm"] = "production"

    corpus = rebuild(E201, change)
    assert any("realm 'production'" in p.detail for p in corpus.problems)


def test_a_non_whole_body_digest_rule_is_refused(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][146]["digest_rule"] = "logical"

    corpus = rebuild(E201, change)
    assert any("digest_rule 'logical'" in p.detail for p in corpus.problems)


def test_a_registry_addition_must_declare_the_fixture_codec(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["registry_additions"][6]["codec"] = "engine-cjson/1"

    corpus = rebuild(D201, change)
    assert any("declared fixture codec" in p.detail for p in corpus.problems)


@dataclasses.dataclass
class _Fixture:
    realm: str
    runtime_authority: bool
    parsed: Any
    registry: Any


def test_only_the_synthetic_authority_free_pinned_c202_fixture_is_accepted(
    c202_fixture: Any,
) -> None:
    base = dict(
        realm=c202_fixture.realm,
        runtime_authority=False,
        parsed=c202_fixture.parsed,
        registry=c202_fixture.registry,
    )
    for change, match in (
        ({"realm": "production"}, "realm"),
        ({"runtime_authority": True}, "runtime authority"),
    ):
        with pytest.raises(FixtureFactoryRefusal, match=match):
            build_corpus(_Fixture(**{**base, **change}))
    source = dataclasses.make_dataclass("S", ["path", "sha256"])(
        c202_fixture.parsed.source.path, "0" * 64
    )
    parsed = dataclasses.make_dataclass("P", ["source"])(source)
    with pytest.raises(FixtureFactoryRefusal, match="not the registered"):
        build_corpus(_Fixture(**{**base, "parsed": parsed}))


class _ForgingRegistry:
    """Returns the real record with one body member changed (identity unchanged)."""

    def __init__(self, real: Any) -> None:
        self.real = real

    def resolve(self, ref: Any) -> Any:
        record = self.real.resolve(ref)
        body = record.body()
        if isinstance(body, dict) and "artifact" in body:
            body = {**body, "forged": True}
        return dataclasses.make_dataclass("R", ["identity", "pointer", "_b"])(
            record.identity, record.pointer, body
        )


def _with_body(record: Any) -> Any:
    record.body = lambda: copy.deepcopy(record._b)
    return record


def test_a_forged_c202_body_is_a_conflict(c202_fixture: Any) -> None:
    forging = _ForgingRegistry(c202_fixture.registry)
    original = forging.resolve
    forging.resolve = lambda ref: _with_body(original(ref))  # type: ignore[method-assign]
    fixture = _Fixture(c202_fixture.realm, False, c202_fixture.parsed, forging)
    corpus = build_corpus(fixture)
    conflicts = [
        r
        for rec in corpus.records
        for r in rec.references
        if r.status is ResolutionStatus.CONFLICT and r.registry == "C202"
    ]
    assert conflicts and all("C202 logical subject" in r.detail for r in conflicts)
    assert {r.form for r in conflicts} == {"C202.ArtifactRef", "VersionRef"}  # both ref forms
    assert not corpus.passed


def test_c202_identities_go_only_through_fund02(
    c202_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from engine.data.data00f1 import resolution
    from engine.foundation.fund02 import producers

    calls: list[Any] = []

    def spy(ref: Any, body: Any) -> str:
        artifact = body.get("artifact") if isinstance(body, dict) else None
        calls.append((ref, None if artifact is None else "digest" in artifact))
        return producers.verify_fixture_identity(ref, body)

    monkeypatch.setattr(resolution, "verify_fixture_identity", spy)
    corpus = build_corpus(c202_fixture)
    assert corpus.passed
    c202_calls = [c for c in calls if type(c[0]).__name__ == "C202ArtifactRef"]
    with_artifact = [has for _, has in c202_calls if has is not None]
    assert with_artifact and all(with_artifact)  # the full record, never a stripped copy


def test_a_caller_validator_never_passes(c202_fixture: Any) -> None:
    corpus = build_corpus(c202_fixture, validator=SchemaValidator(f0_registry()))
    assert corpus.problems == () and corpus.f0_validated is False and corpus.passed is False


def test_the_resolver_has_no_kind_id_only_lookup(corpus: FixtureCorpus) -> None:
    resolver: ReferenceResolver = corpus.resolver
    good = corpus.record(f"{E201}#/records/150").body()["body"]["component_receipts"][0]
    assert resolver.resolve(good)[0].resolved
    for name, value in (("digest", "a" * 64), ("version", "2"), ("kind", "Receipt")):
        resolution, body = resolver.resolve({**good, name: value})
        assert not resolution.resolved and body is None
    resolution, _ = resolver.resolve({**good, "digest": "nothex"})
    assert resolution.status is ResolutionStatus.UNRESOLVED and "not an exact" in resolution.detail


def test_views_that_disagree_are_reported(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][208]["body"]["parts"] = 1.0  # stdlib float vs the exact number

    corpus = rebuild(E201, change)
    assert any("exact and plain views differ" in p.detail for p in corpus.problems)


def test_an_inner_artifact_is_verified_on_its_own(
    rebuild: Rebuild, source_bytes: dict[str, bytes]
) -> None:
    """With the wrapper digest and node pin re-derived, a changed inner /artifact digest is still
    refused by logical-artifact/1."""
    import json

    from engine.foundation.fund02.producers import fixture_python_json_ascii_sha256 as fixture

    def change(doc: Any) -> None:
        record = doc["records"][207]
        record["body"]["artifact"]["digest"] = "4" * 64
        record["body_sha256"] = fixture(record["body"])

    document = json.loads(source_bytes[E201])
    change(document)
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/207")
    spec = dataclasses.replace(CORPUS[index], node_sha256=fixture(document["records"][207]))
    corpus = rebuild(E201, change, corpus=(*CORPUS[:index], spec, *CORPUS[index + 1 :]))
    details = [p.detail for p in corpus.problems if p.record == f"{E201}#/records/207"]
    assert [d for d in details if d.startswith("e201-whole-body")] and not any(
        "node" in d for d in details
    )


class _Reordering:
    """A C202 registry that also answers for one D201 registry addition, with its body's members
    in another order (same fixture digest, which sorts members)."""

    def __init__(self, real: Any, row: Any) -> None:
        self.real, self.row = real, row

    def resolve(self, ref: Any) -> Any:
        from engine.foundation.fund02.refs import C202ArtifactRef

        if (ref.kind, ref.id, ref.version, ref.digest) != tuple(self.row["ref"].values()):
            return self.real.resolve(ref)
        identity = C202ArtifactRef(ref.id, ref.version, ref.kind, "1", ref.digest)
        body = dict(reversed(list(self.row["body"].items())))
        record = dataclasses.make_dataclass("R", ["identity", "pointer", "_b"])(
            identity, "/x", body
        )
        return _with_body(record)


def test_equal_digest_bodies_that_differ_are_a_conflict(
    c202_fixture: Any, source_bytes: dict[str, bytes]
) -> None:
    import json

    from engine.data.data00f1.factory import load_sources

    row = json.loads(source_bytes[D201])["registry_additions"][10]
    resolver = ReferenceResolver(load_sources(), _Reordering(c202_fixture.registry, row))
    resolution, body = resolver.resolve(row["ref"], "test")
    assert resolution.status is ResolutionStatus.CONFLICT and body is None
    assert "differ" in resolution.detail


def test_typed_comparison_is_strict_both_ways() -> None:
    from engine.data.data00f1.sources import typed_problems

    for expected, actual in (
        (True, 1),
        (1, True),
        (None, "null"),
        ("1", 1),
        (0, False),
        (1, 1.0),
        (True, 1.0),
    ):
        assert typed_problems(expected, actual), (expected, actual)
    assert typed_problems({"a": [1, None, True]}, {"a": [1, None, True]}) == []


def test_a_changed_correction_body_is_a_reference_conflict(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["correction_registry"][13]["status"] = "rejected"

    corpus = rebuild(D201, change)
    at = f"{E201}#/records/150/body/component_receipts/0"
    resolution = next(r for r in corpus.record(f"{E201}#/records/150").references if r.at == at)
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "D201.correction_registry" in resolution.detail


def test_a_schema_document_at_another_digest_is_refused(
    c202_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Validation names the pinned document version and digest; an entry at any other identity
    is refused by the registry (never validated against a substitute)."""
    documents = tuple(
        dataclasses.replace(d, sha256="0" * 64) if d.uri.endswith(":D201:contracts:1") else d
        for d in factory.F0_DOCUMENTS
    )
    monkeypatch.setattr(factory, "F0_DOCUMENTS", documents)
    corpus = build_corpus(c202_fixture)
    failed = {p.record for p in corpus.problems if p.code == "schema"}
    d201_assigned = {
        r.location
        for r in corpus.records
        if r.spec.schema is not None and ":D201:" in r.spec.schema.uri
    }
    assert failed == d201_assigned and len(failed) == 9
