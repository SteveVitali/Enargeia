"""Each reference resolves only against an exact static body: E201 fixture-state references against
whole-body hashes, registry bodies under a strict typed comparison, every reported location
dereferences in the committed bytes, and the pinned unresolved set is an exact oracle. Operator
decision B33; D-DATA00F1-1, D-DATA00F1-5; ADR-031, ADR-032, ADR-033."""

from __future__ import annotations

import copy
import json
from collections import Counter
from collections.abc import Callable
from typing import Any

import pytest

from engine.codec import typed_problems
from engine.synthetic.corpus import build_corpus, factory
from engine.synthetic.corpus.factory import (
    EXPECTED_UNRESOLVED,
    FixtureCorpus,
    corpus_inventory_problems,
    load_sources,
)
from engine.synthetic.corpus.generation_inputs import prepare_generation_inputs
from engine.synthetic.corpus.references import (
    REGISTRY_ORDER,
    ReferenceResolver,
    ResolutionStatus,
    reference_occurrences,
    self_identity_pointers,
)
from engine.synthetic.corpus.sources import (
    SOURCE_DOCUMENTS,
    CorpusPointerError,
    LoadedSource,
    resolve_pointer,
)
from engine.synthetic.corpus.specs import KEY_ORDER_RELAXED
from tests.engine.synthetic.support import C202, D201, E201, Rebuild, corpus_problem_codes
from tests.support.paths import REPO_ROOT

_INNER = {
    f"{E201}#/records/216/body/delivery_ref",
    f"{E201}#/records/178/body/last_transition_ref",
    f"{E201}#/records/177/body/plan_ref",
    f"{E201}#/records/178/body/plan_ref",
}


def test_a_wrong_reference_is_reported(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][150]["body"]["component_receipts"][0]["version"] = "2"

    corpus = rebuild_corpus(E201, change)
    at = f"{E201}#/records/150/body/component_receipts/0"  # ADR-032: 178's ref is now pinned
    assert any(
        p.code == "reference" and p.detail.startswith(f"{at}: unresolved") for p in corpus.problems
    )


def test_a_conflicting_registry_body_is_reported(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        forged = copy.deepcopy(doc["correction_registry"][13])
        forged["status"] = "forged"
        doc["correction_registry"].append(forged)  # same identity, another body

    corpus = rebuild_corpus(D201, change)
    conflicts = [r for r in corpus.records[20].references if r.status is ResolutionStatus.CONFLICT]
    assert corpus.records[20].spec.selector == "/records/150"
    assert any(r.ref[1] == "AB2-canonical_manifest-validated" for r in conflicts)
    assert "reference" in corpus_problem_codes(corpus, f"{E201}#/records/150")


def test_the_pinned_unresolved_set_is_an_exact_oracle(
    journey_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    pinned = dict(factory.EXPECTED_UNRESOLVED)
    at = next(iter(pinned))
    monkeypatch.setattr(
        factory, "EXPECTED_UNRESOLVED", {k: v for k, v in pinned.items() if k != at}
    )
    assert any(
        p.detail.startswith(f"{at}: unresolved") for p in build_corpus(journey_fixture).problems
    )
    flipped = {**pinned, at: (ResolutionStatus.CONFLICT, "test")}
    monkeypatch.setattr(factory, "EXPECTED_UNRESOLVED", flipped)
    assert any("pinned conflict" in p.detail for p in build_corpus(journey_fixture).problems)
    resolved_at = f"{E201}#/records/150/body/component_receipts/0"  # ADR-032 (B33)
    monkeypatch.setattr(
        factory, "EXPECTED_UNRESOLVED", {**pinned, resolved_at: (ResolutionStatus.UNRESOLVED, "t")}
    )
    assert any(
        p.detail.startswith(f"{resolved_at}: resolved")
        for p in build_corpus(journey_fixture).problems
    )


def test_equal_digest_bodies_that_differ_are_a_conflict(rebuild_corpus: Rebuild) -> None:
    """Two registry bodies under one identity with the same fixture digest (the codec sorts members)
    but another member order are a conflict; a C202 answer is always the committed node, so the
    second body is a reordered duplicate D201 registry addition. ADR-032."""
    holder: dict[str, Any] = {}

    def change(doc: Any) -> None:
        row = copy.deepcopy(doc["registry_additions"][10])
        holder["ref"] = row["ref"]
        row["body"] = dict(reversed(list(row["body"].items())))
        doc["registry_additions"].append(row)

    corpus = rebuild_corpus(D201, change)
    resolution, body = corpus.resolver.resolve(holder["ref"], "test")
    assert resolution.status is ResolutionStatus.CONFLICT and body is None
    assert "differ" in resolution.detail


def test_typed_comparison_is_strict_both_ways() -> None:
    from engine.codec import typed_problems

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


def test_a_changed_correction_body_is_a_reference_conflict(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["correction_registry"][13]["status"] = "rejected"

    corpus = rebuild_corpus(D201, change)
    at = f"{E201}#/records/150/body/component_receipts/0"
    resolution = next(r for r in corpus.record(f"{E201}#/records/150").references if r.at == at)
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "D201.correction_registry" in resolution.detail


def test_e201_fixture_state_refs_resolve_only_against_whole_body_hashes(
    fixture_corpus: FixtureCorpus,
) -> None:
    """An E201 wrapper's inner D201 artifact identity is not a registry: E201 fixture-state
    references resolve only against whole-body hashes. Operator decision B33."""
    assert REGISTRY_ORDER == (
        "C202",
        "D201.registry_additions",
        "D201.correction_registry",
        "E201.records",
    )
    references = {r.at: r for rec in fixture_corpus.records for r in rec.references}
    for at in _INNER:
        assert references[at].status is ResolutionStatus.UNRESOLVED
        assert EXPECTED_UNRESOLVED[at][0] is ResolutionStatus.UNRESOLVED
        assert "whole_body" in EXPECTED_UNRESOLVED[at][1]
    assert len(EXPECTED_UNRESOLVED) == 28
    assert Counter(s for s, _ in EXPECTED_UNRESOLVED.values()) == {ResolutionStatus.UNRESOLVED: 28}
    state = json.loads((REPO_ROOT / E201).read_bytes())
    for index in (174, 177, 214):  # their inner artifacts name no declared registry
        inner = state["records"][index]["body"]["artifact"]
        resolution, body = fixture_corpus.resolver.resolve(inner, "test")
        assert resolution.status is ResolutionStatus.UNRESOLVED and body is None
    assert set(REGISTRY_ORDER) >= {r.registry for r in references.values() if r.resolved}


def test_every_reported_location_dereferences_in_the_committed_bytes(
    fixture_corpus: FixtureCorpus,
) -> None:
    documents = {
        path: json.loads((REPO_ROOT / path).read_bytes())
        for path in [d.path for d in SOURCE_DOCUMENTS] + [C202]
    }
    resolutions = [r for rec in fixture_corpus.records for r in rec.references]
    resolutions += prepare_generation_inputs(fixture_corpus).closure
    for resolution in resolutions:
        path, pointer = resolution.at.split("#", 1)
        ref = resolve_pointer(documents[path], pointer)
        assert (ref["kind"], ref["id"], ref["version"]) == resolution.ref[:3], resolution.at
        if not resolution.resolved:
            continue
        path, pointer = resolution.location.split("#", 1)
        _, body = fixture_corpus.resolver.resolve(ref, resolution.at)
        assert typed_problems(resolve_pointer(documents[path], pointer), body) == [], resolution
    transitive = [r.at for r in resolutions if "/registry_additions/" in r.at]
    assert transitive and all("/body/" in at for at in transitive)


@pytest.mark.parametrize(
    ("path", "selector", "ref_of"),
    [
        (D201, "/correction_registry/5", lambda row: row["artifact"]),
        (D201, "/registry_additions/10", lambda row: row["ref"]),
        (
            E201,
            "/records/149",
            lambda row: {
                "kind": row["kind"],
                "id": row["id"],
                "version": row["version"],
                "digest": row["body_sha256"],
            },
        ),
    ],
    ids=["correction", "addition", "e201-record"],
)
def test_an_indexed_body_whose_views_differ_is_a_conflict(
    journey_fixture: Any, path: str, selector: str, ref_of: Callable[[Any], Any]
) -> None:
    documents = load_sources()
    loaded = documents[path]
    plain = copy.deepcopy(loaded.plain)
    row = resolve_pointer(plain, selector)
    target = row if path == D201 and "correction" in selector else row["body"]
    target["forged"] = "FORGED-ATTEMPT"
    documents[path] = LoadedSource(loaded.document, loaded.exact, plain)
    resolution, body = ReferenceResolver(documents, journey_fixture.registry).resolve(ref_of(row))
    assert resolution.status is ResolutionStatus.CONFLICT and body is None
    assert "exact and plain views differ" in resolution.detail


def test_non_references_and_non_lists_are_reported(
    fixture_corpus: FixtureCorpus, corpus_companion: dict[str, Any]
) -> None:
    resolution, body = fixture_corpus.resolver.resolve(None)  # type: ignore[arg-type]
    assert resolution.status is ResolutionStatus.UNRESOLVED and body is None
    assert "not a reference object" in resolution.detail
    assert corpus_inventory_problems(None, fixture_corpus)  # type: ignore[arg-type]
    assert corpus_inventory_problems("selections", fixture_corpus)  # type: ignore[arg-type]
    assert corpus_inventory_problems([None], fixture_corpus)  # type: ignore[list-item]
    assert corpus_inventory_problems(corpus_companion["selections"], None)  # type: ignore[arg-type]


def test_key_order_is_relaxed_only_at_records_153_body(
    fixture_corpus: FixtureCorpus, corpus_companion: dict[str, Any]
) -> None:
    selections = corpus_companion["selections"]
    index = next(i for i, s in enumerate(selections) if s["selector"] == "/records/153")
    assert corpus_inventory_problems(selections, fixture_corpus) == []

    def reordered(pointer: str) -> list[Any]:
        changed = copy.deepcopy(selections)
        holder = resolve_pointer(changed[index], "/body" + pointer.rsplit("/", 1)[0])
        name = pointer.rsplit("/", 1)[1] if pointer else None
        node = holder[name] if name else changed[index]["body"]
        flipped = dict(reversed(list(node.items())))
        if name:
            holder[name] = flipped
        else:
            changed[index]["body"] = flipped
        return changed

    assert corpus_inventory_problems(reordered("/body"), fixture_corpus) == []
    for pointer in ("", "/body/proposal", "/body/knowledge_commit"):
        problems = corpus_inventory_problems(reordered(pointer), fixture_corpus)
        assert any("member order" in p for p in problems), pointer
    assert dict(KEY_ORDER_RELAXED) == {(E201, "/records/153"): frozenset({"/body"})}


def test_only_whole_body_records_are_indexed(rebuild_corpus: Rebuild) -> None:
    holder: dict[str, Any] = {}

    def change(document: Any) -> None:
        row = document["records"][149]
        holder["ref"] = {k: row[k] for k in ("kind", "id", "version")} | {
            "digest": row["body_sha256"]
        }
        row["digest_rule"] = "per_field"

    corpus = rebuild_corpus(E201, change)
    resolution, body = corpus.resolver.resolve(holder["ref"])
    assert resolution.status is ResolutionStatus.UNRESOLVED and body is None


def test_body_artifact_is_skipped_only_for_an_e201_wrapper() -> None:
    ref = {"kind": "K", "id": "i", "version": "1", "digest": "a" * 64}
    row = {"ref": ref, "body": {"artifact": ref}}  # a registry-addition shape: no body_sha256
    assert "/body/artifact" not in self_identity_pointers(row)
    assert [p for p, _ in reference_occurrences(row, skip=self_identity_pointers(row))] == [
        "/body/artifact"
    ]
    wrapper = {**row, "body_sha256": "b" * 64}
    assert "/body/artifact" in self_identity_pointers(wrapper)


def test_array_indices_have_no_leading_zero() -> None:
    assert resolve_pointer([1, 2], "/0") == 1 and resolve_pointer([1, 2], "/1") == 2
    for token in ("01", "00", "-1", "+1", "1.0"):
        with pytest.raises(CorpusPointerError):
            resolve_pointer([1, 2], f"/{token}")
