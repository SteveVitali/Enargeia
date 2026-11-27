"""A caller's C202 registry is never trusted: every answer must be a genuine record with exactly the
referenced identity, equal to the committed node at a registry location in the pinned C202 bytes,
read once and verified through the codec; a lying, misbehaving or reordered registry is a reported
conflict. ADR-032, ADR-033, ADR-034."""

from __future__ import annotations

import copy
import dataclasses
import json
from collections.abc import Iterator, Mapping
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import typed_problems
from engine.codec.refs import C202ArtifactRef
from engine.synthetic.corpus import FixtureFactoryRefusal
from engine.synthetic.corpus.factory import FixtureCorpus, build_corpus, load_sources
from engine.synthetic.corpus.generation_inputs import (
    GenerationInputsError,
    prepare_generation_inputs,
)
from engine.synthetic.corpus.references import (
    ReferenceResolver,
    Resolution,
    ResolutionStatus,
    reference_occurrences,
)
from engine.synthetic.corpus.sources import LoadedSource, resolve_pointer
from tests.engine.synthetic.support import C202, E201
from tests.support.paths import REPO_ROOT


@dataclasses.dataclass
class _Fixture:
    realm: str
    runtime_authority: bool
    parsed: Any
    registry: Any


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


_FORGED = {"kind": "Forged", "id": "forged", "version": "9", "digest": "0" * 64}


class _ReadVarying(Mapping[str, Any]):
    """Iteration and item reads give ``real``; ``get`` gives ``other`` (the read-varying
    forgery, ADR-034)."""

    def __init__(self, real: dict[str, Any], other: dict[str, Any]) -> None:
        self.real, self.other = real, other

    def __getitem__(self, name: str) -> Any:
        return self.real[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self.real)

    def __len__(self) -> int:
        return len(self.real)

    def get(self, name: str, default: Any = None) -> Any:
        return self.other.get(name, default)


def _identity(value: Mapping[str, Any]) -> tuple[str, str, str, str]:
    digest = value["digest"]
    return (
        value["kind"],
        value["id"],
        value["version"],
        digest["hex"] if isinstance(digest, dict) else digest,
    )


def _first_c202(
    fixture_corpus: FixtureCorpus, resolver: ReferenceResolver
) -> tuple[dict[str, Any], Resolution]:
    return next(
        (ref, resolution)
        for record in fixture_corpus.records
        for _, ref in reference_occurrences(record.body())
        for resolution in (resolver.resolve(ref)[0],)
        if resolution.form == "C202.ArtifactRef" and resolution.resolved
    )


def _with(journey_fixture: Any, registry: Any) -> _Fixture:
    return _Fixture(journey_fixture.realm, False, journey_fixture.parsed, registry)


class _Swap:
    """Answers C202 ArtifactRefs (``only``) or every reference with one genuine C202 record of
    another identity; anything else goes to the real registry."""

    def __init__(self, real: Any, *, only_artifact_refs: bool) -> None:
        self.real, self.only = real, only_artifact_refs
        self.one = next(r for r in real if r.origin == "artifact")

    def resolve(self, ref: Any) -> Any:
        if isinstance(ref, C202ArtifactRef) or not self.only:
            return self.one
        return self.real.resolve(ref)


class _Edit:
    """The real registry, each genuine record passed through ``change`` (identity unchanged)."""

    def __init__(self, real: Any, change: Any) -> None:
        self.real, self.change = real, change

    def resolve(self, ref: Any) -> Any:
        return self.change(self.real.resolve(ref))


def _c202_conflicts(fixture_corpus: FixtureCorpus) -> list[Any]:
    return [
        r
        for rec in fixture_corpus.records
        for r in rec.references
        if r.registry == "C202" and r.status is ResolutionStatus.CONFLICT
    ]


class _Answer:
    """Answers every lookup with ``record`` (a test double for a lying registry)."""

    def __init__(self, record: Any) -> None:
        self.record = record

    def resolve(self, ref: Any) -> Any:
        return self.record


def _resolve_c202(journey_fixture: Any, record: Any, ref: Any) -> Any:
    from engine.synthetic.corpus.factory import load_sources
    from engine.synthetic.corpus.references import ReferenceResolver

    resolver = ReferenceResolver(load_sources(), _Answer(record))
    resolution, body = resolver.resolve(ref, "test")
    assert body is None or resolution.resolved
    return resolution


class _Raising:
    def resolve(self, ref: Any) -> Any:
        raise RuntimeError("registry down")


class _Recordless:
    def resolve(self, ref: Any) -> Any:
        return object()


def test_genuine_journey_records_are_the_committed_bytes(journey_fixture: Any) -> None:
    document = cjson.parse((REPO_ROOT / C202).read_bytes())
    for record in journey_fixture.registry:
        assert typed_problems(resolve_pointer(document, record.pointer), record.body()) == []


@pytest.mark.parametrize("only_artifact_refs", [False, True], ids=["every-ref", "artifact-refs"])
def test_a_registry_answering_with_another_record_never_passes(
    journey_fixture: Any, only_artifact_refs: bool
) -> None:
    swap = _Swap(journey_fixture.registry, only_artifact_refs=only_artifact_refs)
    corpus = build_corpus(_with(journey_fixture, swap))
    assert not corpus.passed
    conflicts = _c202_conflicts(corpus)
    assert len([r for r in conflicts if r.form == "C202.ArtifactRef"]) >= 24
    assert all(
        "is not the reference" in r.detail for r in conflicts if r.form == "C202.ArtifactRef"
    )
    with pytest.raises(GenerationInputsError, match=r"^(wrapper|corpus): "):
        prepare_generation_inputs(corpus)


def test_a_genuine_record_at_another_location_is_a_conflict(journey_fixture: Any) -> None:
    records = list(journey_fixture.registry)
    pointers = {r.pointer: records[(i + 1) % len(records)].pointer for i, r in enumerate(records)}
    moved = _Edit(
        journey_fixture.registry, lambda r: dataclasses.replace(r, pointer=pointers[r.pointer])
    )
    corpus = build_corpus(_with(journey_fixture, moved))
    assert not corpus.passed
    conflicts = _c202_conflicts(corpus)
    assert len(conflicts) >= 24 and all("committed C202" in r.detail for r in conflicts)
    with pytest.raises(GenerationInputsError, match=r"^(wrapper|corpus): "):
        prepare_generation_inputs(corpus)


def test_a_reordered_record_body_is_a_conflict(journey_fixture: Any) -> None:
    """Same digest (the codec sorts members), but not the committed node with its key order."""

    def reorder(record: Any) -> Any:
        body = record.body()
        if type(body) is not dict:
            return record
        return dataclasses.replace(record, _body=dict(reversed(list(body.items()))))

    corpus = build_corpus(_with(journey_fixture, _Edit(journey_fixture.registry, reorder)))
    assert not corpus.passed
    conflicts = _c202_conflicts(corpus)
    assert len(conflicts) >= 24 and all("committed C202" in r.detail for r in conflicts)


def test_an_identical_body_under_another_committed_identity_is_a_conflict(
    journey_fixture: Any,
) -> None:
    """Scenario-registry rows X and Y with the same body (so the same digest): X's genuine
    record placed at Y's body verifies and equals the node, but Y's committed identity is not X."""
    rows: dict[str, Any] = {}
    for record in journey_fixture.registry:
        if record.origin == "scenario_registry":
            key = json.dumps(record.body(), sort_keys=True)
            if key in rows and rows[key].identity != record.identity:
                x, y = record, rows[key]
                break
            rows[key] = record
    else:
        pytest.fail("no two scenario-registry rows share a body")
    ref = x.identity.to_json()
    assert _resolve_c202(journey_fixture, x, ref).resolved
    moved = dataclasses.replace(x, pointer=y.pointer)
    resolution = _resolve_c202(journey_fixture, moved, ref)
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "committed identity" in resolution.detail


@pytest.mark.parametrize("pointer", ["/x_review_journey", "/$defs", "/x_review_journey/x/0/body"])
def test_a_record_at_a_non_registry_location_is_a_conflict(
    journey_fixture: Any, pointer: str
) -> None:
    record = next(iter(journey_fixture.registry))
    resolution = _resolve_c202(
        journey_fixture, dataclasses.replace(record, pointer=pointer), record.identity.to_json()
    )
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "not a C202 registry body location" in resolution.detail


def test_a_registry_ignoring_schema_version_is_refused(journey_fixture: Any) -> None:
    record = next(iter(journey_fixture.registry))
    ref = {**record.identity.to_json(), "schema_version": "2"}
    resolution = _resolve_c202(journey_fixture, record, ref)
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "is not the reference" in resolution.detail
    assert _resolve_c202(journey_fixture, record, record.identity.to_json()).resolved


def test_a_registry_identity_of_another_type_is_refused(journey_fixture: Any) -> None:
    from engine.codec.refs import VersionRef

    record = next(r for r in journey_fixture.registry if r.origin == "artifact")
    i = record.identity
    forged = dataclasses.replace(record, identity=VersionRef(i.kind, i.id, i.version, i.digest))
    for ref in (i.to_json(), forged.identity.to_json()):
        resolution = _resolve_c202(journey_fixture, forged, ref)
        assert resolution.status is ResolutionStatus.CONFLICT
        assert "not a C202 ArtifactRef" in resolution.detail


def test_only_the_synthetic_authority_free_pinned_c202_fixture_is_accepted(
    journey_fixture: Any,
) -> None:
    base = dict(
        realm=journey_fixture.realm,
        runtime_authority=False,
        parsed=journey_fixture.parsed,
        registry=journey_fixture.registry,
    )
    for change, match in (
        ({"realm": "production"}, "realm"),
        ({"runtime_authority": True}, "runtime authority"),
    ):
        with pytest.raises(FixtureFactoryRefusal, match=match):
            build_corpus(_Fixture(**{**base, **change}))
    source = dataclasses.make_dataclass("S", ["path", "sha256"])(
        journey_fixture.parsed.source.path, "0" * 64
    )
    parsed = dataclasses.make_dataclass("P", ["source"])(source)
    with pytest.raises(FixtureFactoryRefusal, match="not the registered"):
        build_corpus(_Fixture(**{**base, "parsed": parsed}))


def test_a_forged_c202_body_is_a_conflict(journey_fixture: Any) -> None:
    forging = _ForgingRegistry(journey_fixture.registry)
    original = forging.resolve
    forging.resolve = lambda ref: _with_body(original(ref))  # type: ignore[method-assign]
    fixture = _Fixture(journey_fixture.realm, False, journey_fixture.parsed, forging)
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


def test_c202_identities_go_only_through_the_codec(
    journey_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from engine.codec import producer_codecs as producers
    from engine.synthetic.corpus import references

    calls: list[Any] = []

    def spy(ref: Any, body: Any) -> str:
        artifact = body.get("artifact") if isinstance(body, dict) else None
        calls.append((ref, None if artifact is None else "digest" in artifact))
        return producers.verify_fixture_identity(ref, body)

    monkeypatch.setattr(references, "verify_fixture_identity", spy)
    corpus = build_corpus(journey_fixture)
    assert corpus.passed
    c202_calls = [c for c in calls if type(c[0]).__name__ == "C202ArtifactRef"]
    with_artifact = [has for _, has in c202_calls if has is not None]
    assert with_artifact and all(with_artifact)  # the full record, never a stripped copy


def test_the_resolver_has_no_kind_id_only_lookup(fixture_corpus: FixtureCorpus) -> None:
    resolver: ReferenceResolver = fixture_corpus.resolver
    good = fixture_corpus.record(f"{E201}#/records/150").body()["body"]["component_receipts"][0]
    assert resolver.resolve(good)[0].resolved
    for name, value in (("digest", "a" * 64), ("version", "2"), ("kind", "Receipt")):
        resolution, body = resolver.resolve({**good, name: value})
        assert not resolution.resolved and body is None
    resolution, _ = resolver.resolve({**good, "digest": "nothex"})
    assert resolution.status is ResolutionStatus.UNRESOLVED and "not an exact" in resolution.detail


def test_a_c202_body_whose_views_differ_is_a_conflict(
    fixture_corpus: FixtureCorpus, journey_fixture: Any
) -> None:
    resolver = ReferenceResolver(load_sources(), journey_fixture.registry)
    value, resolution = next(
        (ref, resolution)
        for record in fixture_corpus.records
        for _, ref in reference_occurrences(record.body())
        for resolution in (resolver.resolve(ref)[0],)
        if resolution.registry == "C202" and resolution.resolved
    )
    c202 = resolver._c202_document
    plain = copy.deepcopy(c202.plain)
    resolve_pointer(plain, resolution.location.split("#", 1)[1])["forged"] = True
    resolver._c202_document = LoadedSource(c202.document, c202.exact, plain)
    forged, body = resolver.resolve(value)
    assert forged.status is ResolutionStatus.CONFLICT and body is None
    assert "exact and plain views differ" in forged.detail


@pytest.mark.parametrize(
    ("registry", "detail"),
    [(_Raising(), "the C202 registry failed"), (_Recordless(), "answered no record")],
    ids=["raises", "no-record"],
)
def test_a_misbehaving_registry_is_a_reported_conflict(
    journey_fixture: Any, registry: Any, detail: str
) -> None:
    fixture = _Fixture(journey_fixture.realm, False, journey_fixture.parsed, registry)
    corpus = build_corpus(fixture)
    assert not corpus.passed
    conflicts = [
        r
        for rec in corpus.records
        for r in rec.references
        if r.registry == "C202" and r.status is ResolutionStatus.CONFLICT
    ]
    assert conflicts and all(detail in r.detail for r in conflicts)


def test_a_read_varying_reference_is_read_once(
    fixture_corpus: FixtureCorpus, journey_fixture: Any
) -> None:
    """A mapping that iterates as a genuine C202 ArtifactRef but whose ``get`` names a forged
    identity never pairs the forged key with the genuine body; the reverse never resolves."""
    resolver = ReferenceResolver(load_sources(), journey_fixture.registry)
    real, genuine = _first_c202(fixture_corpus, resolver)
    forged = {**_FORGED, "schema_version": real["schema_version"]}
    assert genuine.ref == _identity(real)

    resolution, body = resolver.resolve(_ReadVarying(real, forged), "at")
    assert resolution.ref == _identity(real) and resolution.ref != _identity(forged)
    assert resolution == dataclasses.replace(genuine, at="at")  # exactly the honest answer
    assert body == resolver.resolve(real)[1]

    reverse, body = resolver.resolve(_ReadVarying(forged, real), "at")
    assert reverse.status is ResolutionStatus.UNRESOLVED and body is None
    assert reverse.ref == _identity(forged)
