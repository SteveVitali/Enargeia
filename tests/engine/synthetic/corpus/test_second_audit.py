"""Second-audit corrections (ADR-033): ``passed`` is derived and sealed, A3 re-reads its wrapper
and resolves with its own resolver, the corpus specs are read once, the inventory reports a
record the corpus lacks, both parsed views of every indexed body agree and the bytes are exactly
``bytes``, caller misbehaviour is a documented error or a reported problem, key order is relaxed
only at the exact pointer, and the surviving mutants of the first pass are killed.

Oracles: the committed source bytes, the decoded companion, the review journey's genuine records
and the pinned A3 binding. No fixture, digest, companion or binding is edited.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import pytest

from engine.synthetic.corpus import factory, generation_inputs
from engine.synthetic.corpus.factory import (
    CorpusProblem,
    FixtureCorpus,
    FixtureFactoryRefusal,
    build_corpus,
    corpus_inventory_problems,
    load_sources,
)
from engine.synthetic.corpus.generation_inputs import (
    GenerationInputsError,
    HistoricalScopeUnavailable,
    prepare_generation_inputs,
    resolve_historical_scope_vector,
)
from engine.synthetic.corpus.references import (
    ReferenceResolver,
    ResolutionStatus,
    reference_occurrences,
    self_identity_pointers,
)
from engine.synthetic.corpus.sources import (
    D201_FIXTURES,
    E201_STATE,
    CorpusPointerError,
    CorpusSourceError,
    FixtureDocument,
    LoadedSource,
    freeze,
    resolve_pointer,
)
from engine.synthetic.corpus.specs import CORPUS, KEY_ORDER_RELAXED, CorpusSpec
from tests.support.paths import REPO_ROOT

from .conftest import Rebuild

E201 = E201_STATE.path
D201 = D201_FIXTURES.path
WRAPPER = f"{E201}#/records/150"
BINDING = REPO_ROOT / "docs/design/engine-phase2/A3-fixture-consumption-binding.json"
_INDEX = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/150")


def _forged_wrapper(corpus: FixtureCorpus) -> Any:
    """The auditor's forgery: /body and body_sha256 unchanged, everything around them not."""
    wrapper = corpus.records[_INDEX].body()
    wrapper.update(kind="FORGED", realm="production", extra="member")
    return wrapper


def _with_record(corpus: FixtureCorpus, index: int, record: Any) -> FixtureCorpus:
    records = (*corpus.records[:index], record, *corpus.records[index + 1 :])
    return dataclasses.replace(corpus, records=records)


class _Without:
    """The real C202 registry without one kind."""

    def __init__(self, real: Any, kind: str) -> None:
        self.real, self.kind = real, kind

    def resolve(self, ref: Any) -> Any:
        if ref.kind == self.kind:
            raise LookupError(f"unresolved: {ref.kind} withheld")
        return self.real.resolve(ref)


@dataclasses.dataclass
class _Fixture:
    realm: str
    runtime_authority: bool
    parsed: Any
    registry: Any


# --- Finding 1: ``passed`` is derived; A3 re-verifies and resolves on its own --------------------


def test_a_constructed_corpus_never_passes(corpus: FixtureCorpus) -> None:
    empty = FixtureCorpus((), (), None)  # type: ignore[arg-type]
    assert empty.passed is False
    with pytest.raises(GenerationInputsError):
        prepare_generation_inputs(empty)
    copied = dataclasses.replace(corpus)  # every field the genuine one's: still not that object
    assert corpus.passed and copied.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(copied)


def test_a_replaced_record_never_passes(corpus: FixtureCorpus) -> None:
    record = dataclasses.replace(corpus.records[_INDEX], _plain=_forged_wrapper(corpus))
    forged = _with_record(corpus, _INDEX, record)
    assert forged.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(forged)


def test_replaced_problems_never_pass(c202_fixture: Any) -> None:
    repeated = build_corpus(c202_fixture, corpus=(*CORPUS, CORPUS[0]))
    assert repeated.problems and not repeated.passed
    cleared = dataclasses.replace(repeated, problems=())
    assert cleared.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(cleared)


def test_a_foreign_resolver_never_passes(corpus: FixtureCorpus, c202_fixture: Any) -> None:
    foreign = ReferenceResolver(load_sources(), _Without(c202_fixture.registry, "Program"))
    replaced = dataclasses.replace(corpus, resolver=foreign)
    assert replaced.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(replaced)


def test_each_derived_condition_is_decisive_on_a_resealed_corpus(c202_fixture: Any) -> None:
    """A fresh corpus, rewritten in place and re-sealed (simulating a forged seal), so only the
    derived record checks can refuse it."""

    def resealed(change: Callable[[FixtureCorpus], None]) -> FixtureCorpus:
        fresh = build_corpus(c202_fixture)
        assert fresh.passed
        change(fresh)
        factory._SEALED[fresh] = factory._seal_content(fresh)
        return fresh

    first = CORPUS[0]
    body = resolve_pointer(
        json.loads((REPO_ROOT / first.document.path).read_bytes()), first.selector
    )
    body["body_sha256"] = "6" * 64
    cases: dict[str, Callable[[FixtureCorpus], None]] = {
        "body": lambda c: object.__setattr__(c.records[0], "_plain", freeze(body)),
        "spec": lambda c: object.__setattr__(c.records[0], "spec", dataclasses.replace(first)),
        "record-problem": lambda c: object.__setattr__(
            c.records[0], "problems", (CorpusProblem("body", first.location, "x"),)
        ),
        "corpus-problem": lambda c: object.__setattr__(
            c, "problems", (CorpusProblem("inventory", "", "x"),)
        ),
        "short": lambda c: object.__setattr__(c, "records", c.records[:-1]),
        "list": lambda c: object.__setattr__(c, "records", list(c.records)),
    }
    for name, change in cases.items():
        assert resealed(change).passed is False, name
    unsealed = build_corpus(c202_fixture)
    assert unsealed.passed
    equal = "".join(list(unsealed.qualification))  # an equal field value, another object
    assert equal == unsealed.qualification and equal is not unsealed.qualification
    object.__setattr__(unsealed, "qualification", equal)  # in place, not re-sealed
    assert unsealed.passed is False
    reordered = build_corpus(c202_fixture)  # an in-place member reorder keeps the node hash
    flipped = dict(reversed(list(reordered.records[0].body().items())))
    object.__setattr__(reordered.records[0], "_plain", freeze(flipped))
    assert factory.fixture_python_json_ascii_sha256(flipped) == first.node_sha256
    assert reordered.passed is False


def test_a_bypassed_source_pin_is_never_sealed(rebuild: Rebuild) -> None:
    """A build whose source pin was bypassed (tests only) can pass every check but never seals."""
    corpus = rebuild(D201, lambda document: None)  # re-serialized, every node unchanged
    assert corpus.problems == () and corpus.schema_validated
    assert corpus.passed is False


def test_a3_rereads_the_committed_wrapper(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With ``passed`` forced, the forged wrapper (body and body_sha256 genuine) is still refused:
    A3 checks the record against the pinned node and returns the committed node."""
    monkeypatch.setattr(FixtureCorpus, "passed", property(lambda self: True))
    forged = _with_record(
        corpus,
        _INDEX,
        dataclasses.replace(corpus.records[_INDEX], _plain=_forged_wrapper(corpus)),
    )
    with pytest.raises(GenerationInputsError, match=r"^wrapper: .*not the committed node"):
        prepare_generation_inputs(forged)
    other_spec = dataclasses.replace(
        corpus.records[_INDEX], spec=dataclasses.replace(CORPUS[_INDEX])
    )
    with pytest.raises(GenerationInputsError, match="not the pinned CORPUS records/150 spec"):
        prepare_generation_inputs(_with_record(corpus, _INDEX, other_spec))
    inputs = prepare_generation_inputs(corpus)
    committed = json.loads((REPO_ROOT / E201).read_bytes())["records"][150]
    assert inputs.wrapper() == committed and list(inputs.wrapper()) == list(committed)


def test_a3_checks_the_pinned_node_hash(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The node pin is decisive on its own: the record and the committed node forged alike."""
    monkeypatch.setattr(FixtureCorpus, "passed", property(lambda self: True))
    wrapper = _forged_wrapper(corpus)
    forged = _with_record(
        corpus, _INDEX, dataclasses.replace(corpus.records[_INDEX], _plain=wrapper)
    )
    documents = generation_inputs._pinned_documents()
    e201 = documents[E201]
    plain = copy.deepcopy(e201.plain)
    plain["records"][150] = wrapper
    documents[E201] = LoadedSource(e201.document, e201.exact, plain)
    monkeypatch.setattr(generation_inputs, "_pinned_documents", lambda: documents)
    with pytest.raises(GenerationInputsError, match="does not hash to the pinned node sha256"):
        prepare_generation_inputs(forged)


def test_a3_never_uses_the_corpus_resolver(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the corpus resolver was used")

    monkeypatch.setattr(corpus.resolver, "closure", refuse)
    monkeypatch.setattr(corpus.resolver, "resolve", refuse)
    assert corpus.passed
    assert len(prepare_generation_inputs(corpus).closure) == 71
    with pytest.raises(HistoricalScopeUnavailable):
        resolve_historical_scope_vector(corpus)


# --- Finding 2: the corpus specs are read once, exactly ----------------------------------------


class _Varying(Sequence[CorpusSpec]):
    """29 specs on the first read, the pinned 30 on every later one."""

    def __init__(self) -> None:
        self.reads = 0

    def __iter__(self) -> Iterator[CorpusSpec]:
        self.reads += 1
        return iter(CORPUS[:29] if self.reads == 1 else CORPUS)

    def __len__(self) -> int:
        return len(CORPUS)

    def __getitem__(self, index: Any) -> Any:
        return CORPUS[index]


def test_a_read_varying_corpus_sequence_never_passes(c202_fixture: Any) -> None:
    corpus = build_corpus(c202_fixture, corpus=_Varying())
    assert len(corpus.records) == 29
    assert corpus.passed is False
    assert any("not exactly the pinned CORPUS" in p.detail for p in corpus.problems)


def test_corpus_specs_must_be_exactly_corpus_specs(c202_fixture: Any) -> None:
    with pytest.raises(FixtureFactoryRefusal, match="exactly CorpusSpec"):
        build_corpus(c202_fixture, corpus=(*CORPUS[:-1], {"selector": "/records/177"}))  # type: ignore[arg-type]
    with pytest.raises(FixtureFactoryRefusal, match="not a sequence"):
        build_corpus(c202_fixture, corpus=5)  # type: ignore[arg-type]
    equal = build_corpus(c202_fixture, corpus=tuple(dataclasses.replace(s) for s in CORPUS))
    assert not equal.passed  # equal values, not the pinned spec objects
    assert any("not exactly the pinned CORPUS" in p.detail for p in equal.problems)


# --- Finding 3: the inventory reports a record the corpus lacks --------------------------------


def test_inventory_reports_a_record_the_corpus_lacks(
    c202_fixture: Any, companion: dict[str, Any]
) -> None:
    selections = companion["selections"]
    short = build_corpus(c202_fixture, corpus=CORPUS[:-1])
    problems = corpus_inventory_problems(selections, short)
    assert f"missing in corpus {E201}#/records/177" in problems
    assert "corpus records are not exactly the pinned CORPUS" in problems
    copied = build_corpus(c202_fixture, corpus=(*CORPUS[:-1], dataclasses.replace(CORPUS[-1])))
    assert corpus_inventory_problems(selections, copied) == [
        "corpus records are not exactly the pinned CORPUS"
    ]


# --- Finding 4: both views of every indexed body agree; bytes are exactly bytes ----------------


class _Decoding(bytes):
    """Hashes as the pinned bytes; hands stdlib ``json`` another text."""

    def decode(self, *args: Any, **kwargs: Any) -> str:
        return bytes(self).decode(*args, **kwargs).replace('"attempt-1"', '"FORGED-ATTEMPT"')


def test_a_bytes_subclass_source_is_refused(
    c202_fixture: Any, source_bytes: dict[str, bytes]
) -> None:
    forged = _Decoding(source_bytes[D201])
    assert hashlib.sha256(forged).hexdigest() == D201_FIXTURES.sha256
    with pytest.raises(CorpusSourceError, match="source-type"):
        build_corpus(c202_fixture, sources={**source_bytes, D201: forged})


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
    c202_fixture: Any, path: str, selector: str, ref_of: Callable[[Any], Any]
) -> None:
    documents = load_sources()
    loaded = documents[path]
    plain = copy.deepcopy(loaded.plain)
    row = resolve_pointer(plain, selector)
    target = row if path == D201 and "correction" in selector else row["body"]
    target["forged"] = "FORGED-ATTEMPT"
    documents[path] = LoadedSource(loaded.document, loaded.exact, plain)
    resolution, body = ReferenceResolver(documents, c202_fixture.registry).resolve(ref_of(row))
    assert resolution.status is ResolutionStatus.CONFLICT and body is None
    assert "exact and plain views differ" in resolution.detail


def test_a_c202_body_whose_views_differ_is_a_conflict(
    corpus: FixtureCorpus, c202_fixture: Any
) -> None:
    resolver = ReferenceResolver(load_sources(), c202_fixture.registry)
    value, resolution = next(
        (ref, resolution)
        for record in corpus.records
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


# --- Finding 5: documented errors, reported problems -------------------------------------------


def test_missing_and_mistyped_sources_are_source_errors(
    c202_fixture: Any, source_bytes: dict[str, bytes]
) -> None:
    with pytest.raises(CorpusSourceError, match="source-missing"):
        build_corpus(c202_fixture, sources={})
    with pytest.raises(CorpusSourceError, match="source-type"):
        build_corpus(c202_fixture, sources={**source_bytes, D201: source_bytes[D201].decode()})  # type: ignore[dict-item]
    with pytest.raises(CorpusSourceError, match="source-type"):
        build_corpus(c202_fixture, sources=list(source_bytes.values()))  # type: ignore[arg-type]


def test_mistyped_binding_bytes_are_binding_altered(corpus: FixtureCorpus) -> None:
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(corpus, binding_bytes="x")  # type: ignore[arg-type]


def test_a3_refuses_what_is_not_a_corpus(corpus: FixtureCorpus) -> None:
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(None)  # type: ignore[arg-type]
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        resolve_historical_scope_vector(dataclasses.replace(corpus))


class _Raising:
    def resolve(self, ref: Any) -> Any:
        raise RuntimeError("registry down")


class _Recordless:
    def resolve(self, ref: Any) -> Any:
        return object()


@pytest.mark.parametrize(
    ("registry", "detail"),
    [(_Raising(), "the C202 registry failed"), (_Recordless(), "answered no record")],
    ids=["raises", "no-record"],
)
def test_a_misbehaving_registry_is_a_reported_conflict(
    c202_fixture: Any, registry: Any, detail: str
) -> None:
    fixture = _Fixture(c202_fixture.realm, False, c202_fixture.parsed, registry)
    corpus = build_corpus(fixture)
    assert not corpus.passed
    conflicts = [
        r
        for rec in corpus.records
        for r in rec.references
        if r.registry == "C202" and r.status is ResolutionStatus.CONFLICT
    ]
    assert conflicts and all(detail in r.detail for r in conflicts)


def test_non_references_and_non_lists_are_reported(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    resolution, body = corpus.resolver.resolve(None)  # type: ignore[arg-type]
    assert resolution.status is ResolutionStatus.UNRESOLVED and body is None
    assert "not a reference object" in resolution.detail
    assert corpus_inventory_problems(None, corpus)  # type: ignore[arg-type]
    assert corpus_inventory_problems("selections", corpus)  # type: ignore[arg-type]
    assert corpus_inventory_problems([None], corpus)  # type: ignore[list-item]
    assert corpus_inventory_problems(companion["selections"], None)  # type: ignore[arg-type]


# --- Finding 6: key order is relaxed only at the exact pointer ---------------------------------


def test_key_order_is_relaxed_only_at_records_153_body(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    selections = companion["selections"]
    index = next(i for i, s in enumerate(selections) if s["selector"] == "/records/153")
    assert corpus_inventory_problems(selections, corpus) == []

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

    assert corpus_inventory_problems(reordered("/body"), corpus) == []
    for pointer in ("", "/body/proposal", "/body/knowledge_commit"):
        problems = corpus_inventory_problems(reordered(pointer), corpus)
        assert any("member order" in p for p in problems), pointer
    assert dict(KEY_ORDER_RELAXED) == {(E201, "/records/153"): frozenset({"/body"})}


# --- Finding 7: the four Schema registry rows are not called historical ------------------------


def test_the_schema_registry_rows_are_described_as_such() -> None:
    rows = {f"/registry_additions/{i}" for i in (10, 13, 16, 19)}
    notes = {s.selector: s.note for s in CORPUS if s.selector in rows}
    assert set(notes) == rows
    assert all("Schema row" in n and "historical" not in n for n in notes.values())


# --- Finding 9: first-pass survivors ------------------------------------------------------------


def test_only_whole_body_records_are_indexed(rebuild: Rebuild) -> None:
    holder: dict[str, Any] = {}

    def change(document: Any) -> None:
        row = document["records"][149]
        holder["ref"] = {k: row[k] for k in ("kind", "id", "version")} | {
            "digest": row["body_sha256"]
        }
        row["digest_rule"] = "per_field"

    corpus = rebuild(E201, change)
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


@pytest.fixture
def altered(monkeypatch: pytest.MonkeyPatch) -> Callable[[Callable[[Any], None]], bytes]:
    def run(change: Callable[[Any], None]) -> bytes:
        binding = json.loads(BINDING.read_bytes())
        change(binding)
        data = json.dumps(binding, indent=2).encode()
        digest = hashlib.sha256(data).hexdigest()
        monkeypatch.setattr(
            generation_inputs,
            "A3_BINDING",
            FixtureDocument(generation_inputs.A3_BINDING.path, digest),
        )
        return data

    return run


@pytest.mark.parametrize("index", [0, 1, 2])
def test_each_candidate_equality_is_decisive(
    corpus: FixtureCorpus, altered: Any, index: int
) -> None:
    equalities = json.loads(BINDING.read_bytes())["current_resolution"][
        "exact_candidate_equalities"
    ]
    assert len(equalities) == 3

    def change(binding: Any) -> None:
        binding["current_resolution"]["exact_candidate_equalities"][index]["selector"] = ""

    with pytest.raises(GenerationInputsError, match=r"^candidate: candidate != "):
        prepare_generation_inputs(corpus, binding_bytes=altered(change))


# --- Finding 10: receipt i resolves to the body whose own /artifact is receipt i ---------------


def test_each_receipt_resolves_to_its_own_body(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Swapping the locations of receipts 0 and 1 keeps the multiset, so only the per-receipt
    identity check refuses it."""
    real = generation_inputs._own_resolver

    class _Swapped:
        def __init__(self, inner: ReferenceResolver) -> None:
            self.inner = inner

        def closure(self, start: Any) -> Any:
            out = list(self.inner.closure(start))
            at = f"{WRAPPER}/body/component_receipts/"
            i, j = (next(k for k, r in enumerate(out) if r.at == f"{at}{n}") for n in (0, 1))
            out[i], out[j] = (
                dataclasses.replace(out[i], location=out[j].location),
                dataclasses.replace(out[j], location=out[i].location),
            )
            return tuple(out)

    monkeypatch.setattr(generation_inputs, "_own_resolver", lambda c, d: _Swapped(real(c, d)))
    with pytest.raises(GenerationInputsError, match=r"receipt 0: .*is not the receipt"):
        prepare_generation_inputs(corpus)
