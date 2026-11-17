"""Exact typed-reference resolution: closed reference forms, precedence, verification, conflicts."""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from engine.data import data00f1
from engine.data.data00f1 import FixtureCorpus, FixtureResolver, ResolutionError, reference_kind
from engine.semantics import sem00f

from .conftest import D201, E201, exact, file_bytes


@pytest.fixture(scope="module")
def resolver(corpus: FixtureCorpus, fixture: sem00f.PopulatedFixture) -> FixtureResolver:
    return corpus.resolver(fixture.registry)


def test_reference_forms_are_closed() -> None:
    ref = {"kind": "K", "id": "i", "version": "1", "digest": "a" * 64}
    assert reference_kind(ref) == "versioned"
    assert reference_kind(ref | {"schema_version": "1"}) == "versioned"
    native = {"contract_owner": "C201.NativeAcceptedBatchV2", "id": "x", "evidence_locator": "y"}
    assert reference_kind(native) == "native"
    for unsupported in (ref | {"extra": 1}, {k: v for k, v in ref.items() if k != "kind"} | {
            "algorithm": "sha256"}, native | {"version": "1"}, {"contract_owner": "x"},
            ref | {"digest": {"algorithm": "sha256", "hex": "a"}}):  # fmt: skip
        assert reference_kind(unsupported) == "unsupported", unsupported
    component = {"component_id": "c", "kind": "k", "digest": "a" * 64, "snapshot_id": "s"}
    assert reference_kind(component) is None
    assert reference_kind([ref]) is None and reference_kind("x") is None


def test_references_are_found_in_order_without_descending_into_one() -> None:
    ref = {"kind": "K", "id": "i", "version": "1", "digest": "a" * 64}
    tree = exact({"a": [ref, {"b": ref}], "c": {"component_id": "x", "kind": "k",
                  "digest": "b" * 64, "schema_ref": ref}})  # fmt: skip
    assert [at for at, _ in data00f1.references(tree)] == ["/a/0", "/a/1/b", "/c/schema_ref"]


def test_resolution_follows_the_declared_order(resolver: FixtureResolver) -> None:
    d201 = json.loads(file_bytes(D201))
    state = json.loads(file_bytes(E201))
    mapping = state["records"][150]["body"]["release_candidate"]["scope_vector"][0]["mapping_refs"]
    c202 = resolver.resolve(exact(mapping[0]))
    assert c202.source == "C202" and c202.location.startswith("docs/design/engine-phase2/C202")
    # E201 /records/66 has the same kind/id/version under a different digest: not a substitute
    assert state["records"][66]["id"] == mapping[0]["id"]
    addition = resolver.resolve(exact(d201["registry_additions"][8]["ref"]))
    assert addition.source == "D201/registry_additions"
    assert addition.location == f"{D201}/registry_additions/8/body"
    correction = resolver.resolve(exact(d201["correction_registry"][10]["artifact"]))
    assert correction.location == f"{D201}/correction_registry/10"
    wrapper = state["records"][174]
    record = resolver.resolve(exact({k: wrapper[k] for k in ("kind", "id", "version")} | {
        "digest": wrapper["body_sha256"]}))  # fmt: skip
    assert record.source == "E201/records" and record.location.endswith("/records/174/body")
    assert record.body() == exact(wrapper["body"])


def test_kind_id_only_and_wrong_digest_never_substitute(resolver: FixtureResolver) -> None:
    for wrong in (
        {"kind": "RepairPlan", "id": "repair-plan-control", "version": "1", "digest": "0" * 64},
        {"kind": "RepairPlan", "id": "repair-plan-control", "version": "2",
         "digest": "b3b9a8f95a0180c82e08da4fde2894f4389e7f2dbd2844d4734fbbb4090b5457"},
        {"kind": "SemanticMappingProfile", "id": "permit-profile-1", "version": "1",
         "digest": "0" * 64},
    ):  # fmt: skip
        with pytest.raises(ResolutionError, match="missing"):
            resolver.resolve(exact(wrong))
    with pytest.raises(ResolutionError, match="unsupported"):
        resolver.resolve(exact({"kind": "x", "id": "y", "version": "1", "digest": "0" * 64,
                                "extra": 1}))  # fmt: skip


@dataclasses.dataclass
class _Record:
    identity: Any
    pointer: str
    value: Any

    def body(self) -> Any:
        return self.value


class _Registry:
    def __init__(self, records: list[_Record], answer: _Record | None = None) -> None:
        self.records = tuple(records)
        self.answer = answer

    def resolve_json(self, value: Any) -> _Record:
        if self.answer is None:
            raise LookupError("unresolved")
        return self.answer


def test_native_ambiguity_and_c202_identity_drift_are_conflicts(corpus: FixtureCorpus) -> None:
    identity = dataclasses.make_dataclass("I", ["kind", "id", "version", "digest"])
    twin = identity("C201.NativeAcceptedBatchV2", "n", "1", "a" * 64)
    registry = _Registry([_Record(twin, "/a", {}), _Record(twin, "/b", {})])
    resolver = corpus.resolver(registry)
    native = {"contract_owner": "C201.NativeAcceptedBatchV2", "id": "n", "evidence_locator": "x"}
    with pytest.raises(ResolutionError, match="conflict"):
        resolver.resolve(exact(native))
    drift = _Registry([], _Record(identity("K", "i", "1", "b" * 64), "/c", {}))
    resolver = corpus.resolver(drift)
    with pytest.raises(ResolutionError, match="conflict"):
        resolver.resolve(exact({"kind": "K", "id": "i", "version": "1", "digest": "a" * 64}))


def test_closure_lists_every_failure(resolver: FixtureResolver) -> None:
    a = {"kind": "A", "id": "a", "version": "1", "digest": "0" * 64}
    roots = [("/x", exact([a, a | {"kind": "B"}]))]
    with pytest.raises(data00f1.ClosureError) as caught:
        resolver.closure(roots)
    assert [at for at, _ in caught.value.failures] == ["/x/0", "/x/1"]


def test_every_registry_verifies_the_body_it_returns(fixture: sem00f.PopulatedFixture) -> None:
    from .conftest import mutated

    def change(d: dict[str, Any]) -> None:
        d[D201]["correction_registry"][13]["status"] = "rejected"
        d[D201]["registry_additions"][8]["body"] = {"changed": True}
        d[E201]["records"][174]["body"]["cause"] = "changed"
        d[E201]["records"][177]["digest_rule"] = "logical"

    documents = mutated(change)
    resolver = FixtureResolver(documents[D201], documents[E201], fixture.registry)
    d201 = json.loads(file_bytes(D201))
    state = json.loads(file_bytes(E201))
    wrappers = [state["records"][n] for n in (174, 177)]
    for reference in (
        d201["correction_registry"][13]["artifact"],
        d201["registry_additions"][8]["ref"],
        *({k: w[k] for k in ("kind", "id", "version")} | {"digest": w["body_sha256"]}
          for w in wrappers),
    ):  # fmt: skip
        with pytest.raises(ResolutionError, match="conflict"):
            resolver.resolve(exact(reference))


def test_closure_is_transitive_and_verifies_deep_bodies(
    corpus: FixtureCorpus, fixture: sem00f.PopulatedFixture
) -> None:
    from .conftest import mutated

    d201 = json.loads(file_bytes(D201))
    root = [("/x", exact(d201["correction_registry"][21]["artifact"]))]
    closure = corpus.resolver(fixture.registry).closure(root)
    locations = {r.location for _, r in closure}
    first = f"{D201}/correction_registry/21"
    assert first in locations
    deeper = {loc for at, r in closure if not at.startswith("/x") for loc in [r.location]}
    assert deeper, "nothing was reached through a resolved body"
    assert any(r.source == "C202" for _, r in closure)

    target = next(r.location for at, r in closure if not at.startswith("/x") and r.source
                  == "D201/correction_registry")  # fmt: skip
    n = int(target.rsplit("/", 1)[1])

    def change(d: dict[str, Any]) -> None:
        d[D201]["correction_registry"][n]["complete"] = "changed"

    documents = mutated(change)
    resolver = FixtureResolver(documents[D201], documents[E201], fixture.registry)
    with pytest.raises(data00f1.ClosureError) as caught:
        resolver.closure(root)
    assert any(err.code == "conflict" for _, err in caught.value.failures)


def test_c202_form_refs_resolve_only_in_c202(resolver: FixtureResolver) -> None:
    d201 = json.loads(file_bytes(D201))
    state = json.loads(file_bytes(E201))
    wrapper = state["records"][174]
    for ref in (
        d201["registry_additions"][5]["ref"],
        {k: wrapper[k] for k in ("kind", "id", "version")} | {"digest": wrapper["body_sha256"]},
    ):
        assert resolver.resolve(exact(ref)).source != "C202"
        with pytest.raises(ResolutionError, match="missing"):
            resolver.resolve(exact(ref | {"schema_version": "1"}))


def test_locations_name_the_returned_body(resolver: FixtureResolver) -> None:
    d201 = json.loads(file_bytes(D201))
    for n in (5, 8):
        found = resolver.resolve(exact(d201["registry_additions"][n]["ref"]))
        assert found.location == f"{D201}/registry_additions/{n}/body"
        assert found.body() == exact(d201["registry_additions"][n]["body"])


def test_registry_additions_must_declare_the_fixture_codec(
    fixture: sem00f.PopulatedFixture,
) -> None:
    from .conftest import mutated

    d201 = json.loads(file_bytes(D201))
    for field, value in (("codec", "engine-cjson/1"), ("digest_subject", "item")):

        def change(d: dict[str, Any], field: str = field, value: str = value) -> None:
            d[D201]["registry_additions"][8][field] = value

        documents = mutated(change)
        resolver = FixtureResolver(documents[D201], documents[E201], fixture.registry)
        with pytest.raises(ResolutionError, match="undeclared codec"):
            resolver.resolve(exact(d201["registry_additions"][8]["ref"]))
