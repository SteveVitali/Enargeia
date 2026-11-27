"""Independent-review corrections (ADR-032): a C202 registry is never trusted from the caller,
E201 fixture-state references resolve only against whole-body hashes (operator decision B33),
A3 inputs come only from a passed corpus, every reported location dereferences, handles hold no
mutable state, floats are refused as non-exact numbers and receipt locations compare in order.

Oracles: the committed source bytes (stdlib parse here), the review journey's genuine records and
the pinned A3 binding. No fixture, digest or binding is edited.
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import typed_problems
from engine.codec.refs import C202ArtifactRef
from engine.schemas import SchemaValidator, schema_registry
from engine.synthetic.corpus import generation_inputs
from engine.synthetic.corpus.factory import EXPECTED_UNRESOLVED, FixtureCorpus, build_corpus
from engine.synthetic.corpus.generation_inputs import (
    GenerationInputsError,
    prepare_generation_inputs,
)
from engine.synthetic.corpus.references import REGISTRY_ORDER, ResolutionStatus
from engine.synthetic.corpus.sources import (
    E201_STATE,
    SOURCE_DOCUMENTS,
    resolve_pointer,
)
from tests.support.paths import REPO_ROOT

E201 = E201_STATE.path
C202 = "docs/design/engine-phase2/C202-contracts.json"
WRAPPER = f"{E201}#/records/150"


@dataclasses.dataclass
class _Fixture:
    realm: str
    runtime_authority: bool
    parsed: Any
    registry: Any


def _with(c202_fixture: Any, registry: Any) -> _Fixture:
    return _Fixture(c202_fixture.realm, False, c202_fixture.parsed, registry)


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


def _c202_conflicts(corpus: FixtureCorpus) -> list[Any]:
    return [
        r
        for rec in corpus.records
        for r in rec.references
        if r.registry == "C202" and r.status is ResolutionStatus.CONFLICT
    ]


@pytest.mark.parametrize("only_artifact_refs", [False, True], ids=["every-ref", "artifact-refs"])
def test_a_registry_answering_with_another_record_never_passes(
    c202_fixture: Any, only_artifact_refs: bool
) -> None:
    swap = _Swap(c202_fixture.registry, only_artifact_refs=only_artifact_refs)
    corpus = build_corpus(_with(c202_fixture, swap))
    assert not corpus.passed
    conflicts = _c202_conflicts(corpus)
    assert len([r for r in conflicts if r.form == "C202.ArtifactRef"]) >= 24
    assert all(
        "is not the reference" in r.detail for r in conflicts if r.form == "C202.ArtifactRef"
    )
    with pytest.raises(GenerationInputsError, match=r"^(wrapper|corpus): "):
        prepare_generation_inputs(corpus)


def test_a_genuine_record_at_another_location_is_a_conflict(c202_fixture: Any) -> None:
    records = list(c202_fixture.registry)
    pointers = {r.pointer: records[(i + 1) % len(records)].pointer for i, r in enumerate(records)}
    moved = _Edit(
        c202_fixture.registry, lambda r: dataclasses.replace(r, pointer=pointers[r.pointer])
    )
    corpus = build_corpus(_with(c202_fixture, moved))
    assert not corpus.passed
    conflicts = _c202_conflicts(corpus)
    assert len(conflicts) >= 24 and all("committed C202" in r.detail for r in conflicts)
    with pytest.raises(GenerationInputsError, match=r"^(wrapper|corpus): "):
        prepare_generation_inputs(corpus)


def test_a_reordered_record_body_is_a_conflict(c202_fixture: Any) -> None:
    """Same digest (the codec sorts members), but not the committed node with its key order."""

    def reorder(record: Any) -> Any:
        body = record.body()
        if type(body) is not dict:
            return record
        return dataclasses.replace(record, _body=dict(reversed(list(body.items()))))

    corpus = build_corpus(_with(c202_fixture, _Edit(c202_fixture.registry, reorder)))
    assert not corpus.passed
    conflicts = _c202_conflicts(corpus)
    assert len(conflicts) >= 24 and all("committed C202" in r.detail for r in conflicts)


class _Answer:
    """Answers every lookup with ``record`` (a test double for a lying registry)."""

    def __init__(self, record: Any) -> None:
        self.record = record

    def resolve(self, ref: Any) -> Any:
        return self.record


def _resolve_c202(c202_fixture: Any, record: Any, ref: Any) -> Any:
    from engine.synthetic.corpus.factory import load_sources
    from engine.synthetic.corpus.references import ReferenceResolver

    resolver = ReferenceResolver(load_sources(), _Answer(record))
    resolution, body = resolver.resolve(ref, "test")
    assert body is None or resolution.resolved
    return resolution


def test_an_identical_body_under_another_committed_identity_is_a_conflict(
    c202_fixture: Any,
) -> None:
    """Scenario-registry rows X and Y with the same body (so the same digest): X's genuine
    record placed at Y's body verifies and equals the node, but Y's committed identity is not X."""
    rows: dict[str, Any] = {}
    for record in c202_fixture.registry:
        if record.origin == "scenario_registry":
            key = json.dumps(record.body(), sort_keys=True)
            if key in rows and rows[key].identity != record.identity:
                x, y = record, rows[key]
                break
            rows[key] = record
    else:
        pytest.fail("no two scenario-registry rows share a body")
    ref = x.identity.to_json()
    assert _resolve_c202(c202_fixture, x, ref).resolved
    moved = dataclasses.replace(x, pointer=y.pointer)
    resolution = _resolve_c202(c202_fixture, moved, ref)
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "committed identity" in resolution.detail


@pytest.mark.parametrize("pointer", ["/x_review_journey", "/$defs", "/x_review_journey/x/0/body"])
def test_a_record_at_a_non_registry_location_is_a_conflict(c202_fixture: Any, pointer: str) -> None:
    record = next(iter(c202_fixture.registry))
    resolution = _resolve_c202(
        c202_fixture, dataclasses.replace(record, pointer=pointer), record.identity.to_json()
    )
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "not a C202 registry body location" in resolution.detail


def test_a_registry_ignoring_schema_version_is_refused(c202_fixture: Any) -> None:
    record = next(iter(c202_fixture.registry))
    ref = {**record.identity.to_json(), "schema_version": "2"}
    resolution = _resolve_c202(c202_fixture, record, ref)
    assert resolution.status is ResolutionStatus.CONFLICT
    assert "is not the reference" in resolution.detail
    assert _resolve_c202(c202_fixture, record, record.identity.to_json()).resolved


def test_a_registry_identity_of_another_type_is_refused(c202_fixture: Any) -> None:
    from engine.codec.refs import VersionRef

    record = next(r for r in c202_fixture.registry if r.origin == "artifact")
    i = record.identity
    forged = dataclasses.replace(record, identity=VersionRef(i.kind, i.id, i.version, i.digest))
    for ref in (i.to_json(), forged.identity.to_json()):
        resolution = _resolve_c202(c202_fixture, forged, ref)
        assert resolution.status is ResolutionStatus.CONFLICT
        assert "not a C202 ArtifactRef" in resolution.detail


def test_genuine_sem00f_records_are_the_committed_bytes(c202_fixture: Any) -> None:
    document = cjson.parse((REPO_ROOT / C202).read_bytes())
    for record in c202_fixture.registry:
        assert typed_problems(resolve_pointer(document, record.pointer), record.body()) == []


def test_a3_inputs_come_only_from_a_passed_corpus(c202_fixture: Any) -> None:
    corpus = build_corpus(c202_fixture, validator=SchemaValidator(schema_registry()))
    assert corpus.problems == () and not corpus.passed
    with pytest.raises(GenerationInputsError, match="corpus"):
        prepare_generation_inputs(corpus)


_INNER = {
    f"{E201}#/records/216/body/delivery_ref",
    f"{E201}#/records/178/body/last_transition_ref",
    f"{E201}#/records/177/body/plan_ref",
    f"{E201}#/records/178/body/plan_ref",
}


def test_e201_fixture_state_refs_resolve_only_against_whole_body_hashes(
    corpus: FixtureCorpus,
) -> None:
    """Operator decision B33: an E201 wrapper's inner D201 artifact identity is not a registry."""
    assert REGISTRY_ORDER == (
        "C202",
        "D201.registry_additions",
        "D201.correction_registry",
        "E201.records",
    )
    references = {r.at: r for rec in corpus.records for r in rec.references}
    for at in _INNER:
        assert references[at].status is ResolutionStatus.UNRESOLVED
        assert EXPECTED_UNRESOLVED[at][0] is ResolutionStatus.UNRESOLVED
        assert "whole_body" in EXPECTED_UNRESOLVED[at][1]
    assert len(EXPECTED_UNRESOLVED) == 28
    assert Counter(s for s, _ in EXPECTED_UNRESOLVED.values()) == {ResolutionStatus.UNRESOLVED: 28}
    state = json.loads((REPO_ROOT / E201).read_bytes())
    for index in (174, 177, 214):  # their inner artifacts name no declared registry
        inner = state["records"][index]["body"]["artifact"]
        resolution, body = corpus.resolver.resolve(inner, "test")
        assert resolution.status is ResolutionStatus.UNRESOLVED and body is None
    assert set(REGISTRY_ORDER) >= {r.registry for r in references.values() if r.resolved}


def test_the_a3_closure_uses_no_e201_inner_artifact(corpus: FixtureCorpus) -> None:
    closure = prepare_generation_inputs(corpus).closure
    assert len(closure) == 71 and all(r.resolved for r in closure)
    assert Counter(r.registry for r in closure) == {
        "C202": 51,
        "D201.correction_registry": 11,
        "D201.registry_additions": 9,
    }


def test_every_reported_location_dereferences_in_the_committed_bytes(
    corpus: FixtureCorpus,
) -> None:
    documents = {
        path: json.loads((REPO_ROOT / path).read_bytes())
        for path in [d.path for d in SOURCE_DOCUMENTS] + [C202]
    }
    resolutions = [r for rec in corpus.records for r in rec.references]
    resolutions += prepare_generation_inputs(corpus).closure
    for resolution in resolutions:
        path, pointer = resolution.at.split("#", 1)
        ref = resolve_pointer(documents[path], pointer)
        assert (ref["kind"], ref["id"], ref["version"]) == resolution.ref[:3], resolution.at
        if not resolution.resolved:
            continue
        path, pointer = resolution.location.split("#", 1)
        _, body = corpus.resolver.resolve(ref, resolution.at)
        assert typed_problems(resolve_pointer(documents[path], pointer), body) == [], resolution
    transitive = [r.at for r in resolutions if "/registry_additions/" in r.at]
    assert transitive and all("/body/" in at for at in transitive)


def test_no_mutable_state_is_reachable_from_the_handles(corpus: FixtureCorpus) -> None:
    record = corpus.record(WRAPPER)
    before = record.body()
    for target in (record._plain, record._plain["body"]):
        with pytest.raises(TypeError):
            target["forged"] = True
    with pytest.raises(AttributeError):
        record._plain["body"]["component_receipts"].append({})
    assert typed_problems(before, record.body()) == [] and corpus.passed
    assert type(record.body()) is dict and type(record.body()["body"]["component_receipts"]) is list
    inputs = prepare_generation_inputs(corpus)
    for target in (inputs._wrapper, inputs._fields, inputs._fields["current_candidate"]):
        with pytest.raises(TypeError):
            target["forged"] = True
    assert type(inputs.current("current_candidate")) is dict
    for bodies in corpus.resolver._index.values():
        for _, body in bodies:
            with pytest.raises(TypeError):
                body.plain["forged"] = True


def test_floats_are_refused_as_non_exact_numbers() -> None:
    """A plain ``float`` is never an exact JSON number, even when exactly representable."""
    half = cjson.parse(b"0.5")
    assert typed_problems(half, half) == []
    for expected, actual in ((half, 0.5), (0.5, half), (0.5, 0.5), (1, 1.0)):
        assert typed_problems(expected, actual), (expected, actual)


def test_receipt_locations_are_a_set_in_the_binding(corpus: FixtureCorpus) -> None:
    """Finding 12 is not applied (ADR-032, stop condition): the wrapper's receipts resolve to
    correction_registry 13, 15, 16, 14 in order, while the binding lists its receipt body
    selectors as 13, 14, 15, 16, so an in-order comparison would refuse the genuine binding. The
    order is checked by the candidate equality instead; the location check stays exact as a
    multiset (same members, same count)."""
    binding = json.loads((REPO_ROOT / generation_inputs.A3_BINDING.path).read_bytes())[
        "current_resolution"
    ]
    receipts_at = f"{WRAPPER}/body/component_receipts/"
    closure = prepare_generation_inputs(corpus).closure
    resolved = [
        r.location.rsplit("/", 1)[1]
        for r in closure
        if r.at.startswith(receipts_at) and "/" not in r.at[len(receipts_at) :]
    ]
    assert resolved == ["13", "15", "16", "14"]
    selectors = [s["selector"].rsplit("/", 1)[1] for s in binding["receipt_body_selectors"]]
    assert selectors == ["13", "14", "15", "16"]
