"""Generation inputs come only from the approved fixed A3 binding and a passed corpus: the exact
records/150 wrapper under its whole-body digest, the four fixed current fields with a completely
resolved transitive current closure (resolved with the module's own resolver over the pinned bytes,
never the corpus's), and the historical scope vector unavailable. The factory-layer negatives
A3-WRAPPER-DIGEST, A3-BINDING-ALTERED, A3-CURRENT-CLOSURE and A3-HISTORICAL-UNAVAILABLE are here;
the validator-boundary negatives are the generation adapter's (D-DATA00F1-4). ADR-031, ADR-032,
ADR-033, ADR-034."""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
from collections import Counter
from typing import Any

import pytest

from engine.codec import typed_problems
from engine.schemas import SchemaValidator, schema_registry
from engine.synthetic.corpus import generation_inputs
from engine.synthetic.corpus.factory import FixtureCorpus, build_corpus
from engine.synthetic.corpus.generation_inputs import (
    GenerationInputsError,
    HistoricalScopeUnavailable,
    prepare_generation_inputs,
    resolve_historical_scope_vector,
)
from engine.synthetic.corpus.references import (
    ReferenceResolver,
    Resolution,
    ResolutionStatus,
    reference_occurrences,
)
from engine.synthetic.corpus.sources import (
    E201_STATE,
    FixtureDocument,
    LoadedSource,
    freeze,
)
from engine.synthetic.corpus.specs import CORPUS
from tests.engine.synthetic.support import (
    BINDING,
    CORPUS_PACKET,
    E201,
    WRAPPER,
    WRAPPER_INDEX,
    Rebuild,
    corpus_with_record,
    forged_wrapper,
)
from tests.support.paths import REPO_ROOT


def _binding() -> Any:
    return json.loads(BINDING.read_bytes())


class _Without:
    """The real C202 registry without one identity (a missing current body)."""

    def __init__(self, real: Any, kind: str) -> None:
        self.real, self.kind = real, kind

    def resolve(self, ref: Any) -> Any:
        if ref.kind == self.kind:
            raise LookupError(f"unresolved: {ref.kind} withheld")
        return self.real.resolve(ref)


_INDEX = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/150")


def _reordered(node: dict[str, Any], pointer: str) -> dict[str, Any]:
    changed = copy.deepcopy(node)
    if pointer:
        changed[pointer] = dict(reversed(list(changed[pointer].items())))
        return changed
    return dict(reversed(list(changed.items())))


def test_the_design_binding_is_the_packet_binding_and_names_the_committed_bytes() -> None:
    packet = json.loads((CORPUS_PACKET / "A3-fixture-consumption-binding.json").read_bytes())
    assert typed_problems(packet, _binding()) == []
    # The binding names E201 by its O203 effective hash: the committed bytes with only the seven
    # documentary import paths made repository-relative (effective-index.json), re-serialized.
    index = json.loads((REPO_ROOT / "docs/build/planning/v09/effective-index.json").read_bytes())
    files = (
        index["files"]
        if isinstance(index, dict) and "files" in index
        else next(v for v in index.values() if isinstance(v, list))
    )
    entry = next(e for e in files if e["path"] == E201_STATE.path)
    assert entry["original_sha256"] == E201_STATE.sha256
    document = json.loads((REPO_ROOT / E201_STATE.path).read_bytes())
    for applied in entry["applied_selectors"]:
        assert not applied["selector"].startswith("/records")
        tokens = applied["selector"].split("/")[1:]
        node = document
        for token in tokens[:-1]:
            node = node[int(token)] if isinstance(node, list) else node[token]
        key: Any = int(tokens[-1]) if isinstance(node, list) else tokens[-1]
        assert node[key] == applied["old"]
        node[key] = applied["new"]
    effective = hashlib.sha256((json.dumps(document, indent=2) + "\n").encode()).hexdigest()
    source = next(s for s in _binding()["source_files"] if s["path"] == E201_STATE.path)
    assert effective == source["sha256"] == entry["effective_file_sha256"]


def test_prepared_inputs_are_the_exact_wrapper_fields_and_closure(
    fixture_corpus: FixtureCorpus,
) -> None:
    inputs = prepare_generation_inputs(fixture_corpus)
    wrapper = fixture_corpus.record(WRAPPER).body()
    assert typed_problems(wrapper, inputs.wrapper()) == []  # the entire original wrapper
    assert inputs.wrapper_digest == wrapper["body_sha256"] == _binding()["target"]["body_sha256"]
    body = wrapper["body"]
    for name, selector in generation_inputs.CONSUMED_FIELDS:
        assert typed_problems(body[selector.split("/")[-1]], inputs.current(name)) == []
    assert inputs.current("generation_identity") == "fixture-generation-1"
    assert inputs.current("required_accepted_vector") == [
        {"scope_id": "A", "sequence": 2},
        {"scope_id": "B", "sequence": 2},
    ]
    # historical fixture-scope:1 material is preserved in the wrapper, never a current field
    assert (
        inputs.wrapper()["body"]["scope_vector"]["scope_vector"][0]["scope_id"] == "fixture-scope"
    )
    with pytest.raises(KeyError):
        inputs.current("scope_vector")
    # oracle metadata stays in the wrapper only; nothing here claims validation
    assert (body["state_after_validate"], body["required_components_complete"]) == ("ready", True)
    assert "not a validation" in inputs.qualification


def test_the_current_closure_resolves_completely_and_transitively(
    fixture_corpus: FixtureCorpus,
) -> None:
    closure = prepare_generation_inputs(fixture_corpus).closure
    assert closure and all(r.resolved for r in closure)
    direct = [r for r in closure if r.at.startswith(WRAPPER)]
    assert direct and not any(r.at.startswith(f"{WRAPPER}/body/scope_vector") for r in direct)
    assert len(direct) < len(closure)  # references of resolved bodies were followed
    binding = _binding()["current_resolution"]
    receipts = [r for r in direct if r.at.startswith(f"{WRAPPER}/body/component_receipts/")]
    assert [r.ref[1] for r in receipts] == [
        x["id"] for x in binding["candidate"]["component_receipts"]
    ]
    assert {r.location for r in receipts} == {
        f"{s['path']}#{s['selector']}" for s in binding["receipt_body_selectors"]
    }
    d201 = json.loads((REPO_ROOT / "docs/design/engine-phase2/D201-fixtures.json").read_bytes())
    for r in receipts:  # each receipt resolves to the body carrying exactly its identity
        row = d201["correction_registry"][int(r.location.rsplit("/", 1)[1])]
        assert tuple(row["artifact"].values()) == r.ref
    proof = binding["causal_proof"]
    assert any(r.location == f"{proof['path']}#{proof['selector']}" for r in closure)


def test_the_historical_scope_vector_is_unavailable(fixture_corpus: FixtureCorpus) -> None:
    with pytest.raises(HistoricalScopeUnavailable) as caught:
        resolve_historical_scope_vector(fixture_corpus)
    missing = _binding()["historical_field"]["missing_body"]
    assert caught.value.missing == missing
    # Why: following the old manifest's references reaches exactly that missing body, which no
    # registry holds (no current AB body substitutes for it).
    old = fixture_corpus.record(WRAPPER).body()["body"]["scope_vector"]
    closure = fixture_corpus.resolver.closure(list(reference_occurrences(old)))
    unresolved = {r.ref for r in closure if not r.resolved}
    assert (missing["kind"], missing["id"], missing["version"], missing["digest"]) in unresolved


def test_a_body_under_the_missing_identity_would_be_refused_not_used(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Holding:
        def resolve(self, ref: Any, at: str = "") -> tuple[Resolution, Any]:
            key = (ref["kind"], ref["id"], ref["version"], ref["digest"])
            return Resolution(at, key, "VersionRef", ResolutionStatus.RESOLVED, "X", "x#/y"), {}

    # ADR-033: A3 resolves with its own resolver, so the holding one is injected there.
    monkeypatch.setattr(
        generation_inputs, "_own_resolver", lambda fixture_corpus, documents: Holding()
    )
    with pytest.raises(GenerationInputsError, match="historical-substitution"):
        resolve_historical_scope_vector(fixture_corpus)


def test_wrapper_digest_is_checked_before_mapping(
    fixture_corpus: FixtureCorpus, altered_binding: Any
) -> None:
    data = altered_binding(lambda b: b["target"].__setitem__("body_sha256", "2" * 64))
    with pytest.raises(GenerationInputsError, match="wrapper-digest"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=data)


def test_a_changed_wrapper_never_prepares(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][150]["body"]["knowledge_vector"][1]["sequence"] = 3

    corpus = rebuild_corpus(E201_STATE.path, change)
    with pytest.raises(GenerationInputsError, match="wrapper"):
        prepare_generation_inputs(corpus)


def test_a_wrapper_record_passing_corpus_checks_is_still_digest_checked(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A handle whose body changed but which carries no corpus problem never prepares. ADR-033:
    such a corpus is unsealed (refused as ``corpus``), and with ``passed`` forced it is refused by
    the committed-node check (``wrapper``) before the digest; the digest check's own decisiveness
    is test_wrapper_digest_is_checked_before_mapping."""
    index = next(i for i, r in enumerate(fixture_corpus.records) if r.location == WRAPPER)
    body = fixture_corpus.records[index].body()
    body["body"]["generation_id"] = "fixture-generation-2"
    own = fixture_corpus.records[index].body()
    own["body_sha256"] = "5" * 64  # the record's own digest field, its body unchanged
    for changed in (body, own):
        forged = dataclasses.replace(fixture_corpus.records[index], _plain=changed)
        records = (*fixture_corpus.records[:index], forged, *fixture_corpus.records[index + 1 :])
        replaced = dataclasses.replace(fixture_corpus, records=records)
        with pytest.raises(GenerationInputsError, match=r"^corpus"):
            prepare_generation_inputs(replaced)
        with monkeypatch.context() as patch:
            patch.setattr(FixtureCorpus, "passed", property(lambda self: True))
            with pytest.raises(GenerationInputsError, match=r"^wrapper: .*not the committed node"):
                prepare_generation_inputs(replaced)


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b["target"].__setitem__("selector", "/records/149"),
        lambda b: b["target"].__setitem__("operation", "arch_c04_5"),
        lambda b: b["consumed_fields"].__setitem__("current_candidate", "/body/scope_vector"),
        lambda b: b["consumed_fields"].pop("complete_required_validation_receipts"),
        lambda b: b["historical_field"].__setitem__("no_substitution", False),
        lambda b: b["historical_field"].__setitem__("selector", "/body/release_candidate"),
        lambda b: b.pop("target"),
    ],
    ids=[
        "record",
        "operation",
        "historical-as-current",
        "downgraded",
        "substitution",
        "historical-selector",
        "shape",
    ],
)
def test_an_altered_binding_is_refused(
    fixture_corpus: FixtureCorpus, altered_binding: Any, change: Any
) -> None:
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=altered_binding(change))


def test_caller_binding_bytes_are_refused_by_the_pin(fixture_corpus: FixtureCorpus) -> None:
    packet = (
        CORPUS_PACKET / "A3-fixture-consumption-binding.json"
    ).read_bytes()  # equal JSON, other bytes
    for data in (packet, BINDING.read_bytes() + b" "):
        with pytest.raises(GenerationInputsError, match="binding-altered"):
            prepare_generation_inputs(fixture_corpus, binding_bytes=data)
    assert prepare_generation_inputs(fixture_corpus, binding_bytes=BINDING.read_bytes()).closure


def test_a_binding_that_cannot_be_read_is_refused_as_an_altered_one(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The consumer may import five names, and the source error is none of them (ADR-327)."""
    gone = FixtureDocument("docs/none.json", generation_inputs.A3_BINDING.sha256)
    monkeypatch.setattr(generation_inputs, "A3_BINDING", gone)
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(fixture_corpus)


@pytest.mark.parametrize(
    "change",
    [
        lambda c: c["candidate"].__setitem__("generation_id", "fixture-generation-2"),
        lambda c: c["candidate"].__setitem__("manifest_digest", "3" * 64),
        lambda c: c["candidate"]["vector"].reverse(),
        lambda c: c["candidate"]["component_receipts"].pop(),
        lambda c: c["exact_candidate_equalities"][0].__setitem__("selector", "/records/148/body"),
        lambda c: c["exact_candidate_equalities"][0].__setitem__("path", "docs/x.json"),
        lambda c: c["exact_candidate_equalities"][0].__setitem__("selector", "/records/9999"),
    ],
    ids=[
        "generation",
        "manifest",
        "vector-order",
        "receipt-missing",
        "equality",
        "unpinned",
        "no-node",
    ],
)
def test_candidate_identity_mismatch_rejects(
    fixture_corpus: FixtureCorpus, altered_binding: Any, change: Any
) -> None:
    data = altered_binding(lambda b: change(b["current_resolution"]))
    with pytest.raises(GenerationInputsError, match="candidate"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=data)


def test_a_binding_without_its_current_resolution_is_refused(
    fixture_corpus: FixtureCorpus, altered_binding: Any
) -> None:
    data = altered_binding(lambda b: b["current_resolution"].pop("candidate"))
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=data)


def test_receipt_and_proof_locations_are_checked(
    fixture_corpus: FixtureCorpus, altered_binding: Any
) -> None:
    def receipts(b: Any) -> None:
        b["current_resolution"]["receipt_body_selectors"][0]["selector"] = "/correction_registry/12"

    with pytest.raises(GenerationInputsError, match="receipts resolve"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=altered_binding(receipts))

    def proof(b: Any) -> None:
        b["current_resolution"]["causal_proof"]["selector"] = "/correction_registry/9"

    with pytest.raises(GenerationInputsError, match="causal vector proof"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=altered_binding(proof))


def test_a_missing_current_body_fails_preparation(
    fixture_corpus: FixtureCorpus, journey_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from engine.synthetic.corpus.factory import load_sources

    kinds = {
        r.ref[0] for r in prepare_generation_inputs(fixture_corpus).closure if r.registry == "C202"
    }
    assert kinds
    resolver = ReferenceResolver(
        load_sources(), _Without(journey_fixture.registry, sorted(kinds)[0])
    )
    # ADR-033: a corpus with a replaced resolver is unsealed; A3's own resolver is replaced here.
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(dataclasses.replace(fixture_corpus, resolver=resolver))
    monkeypatch.setattr(
        generation_inputs, "_own_resolver", lambda fixture_corpus, documents: resolver
    )
    with pytest.raises(GenerationInputsError, match="current-closure"):
        prepare_generation_inputs(fixture_corpus)


def test_a_missing_current_field_fails_preparation(
    fixture_corpus: FixtureCorpus, altered_binding: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fields = (
        *generation_inputs.CONSUMED_FIELDS[:3],
        ("complete_required_validation_receipts", "/body/receipts"),
    )
    monkeypatch.setattr(generation_inputs, "CONSUMED_FIELDS", fields)
    data = altered_binding(lambda b: b["consumed_fields"].__setitem__(*fields[3]))
    with pytest.raises(GenerationInputsError, match="missing current field"):
        prepare_generation_inputs(fixture_corpus, binding_bytes=data)


def test_a_record_with_problems_never_prepares(fixture_corpus: FixtureCorpus) -> None:
    from engine.synthetic.corpus.factory import CorpusProblem

    index = next(i for i, r in enumerate(fixture_corpus.records) if r.location == WRAPPER)
    bad = dataclasses.replace(
        fixture_corpus.records[index], problems=(CorpusProblem("body", WRAPPER, "x"),)
    )
    records = (*fixture_corpus.records[:index], bad, *fixture_corpus.records[index + 1 :])
    with pytest.raises(GenerationInputsError, match="wrapper"):
        prepare_generation_inputs(dataclasses.replace(fixture_corpus, records=records))


def test_no_api_takes_a_selector_or_scope() -> None:
    import inspect

    assert list(inspect.signature(prepare_generation_inputs).parameters) == [
        "corpus",
        "binding_bytes",
    ]
    assert list(inspect.signature(resolve_historical_scope_vector).parameters) == [
        "corpus",
        "binding_bytes",
    ]


def test_generation_inputs_come_only_from_a_passed_corpus(journey_fixture: Any) -> None:
    corpus = build_corpus(journey_fixture, validator=SchemaValidator(schema_registry()))
    assert corpus.problems == () and not corpus.passed
    with pytest.raises(GenerationInputsError, match="corpus"):
        prepare_generation_inputs(corpus)


def test_the_current_closure_uses_no_e201_inner_artifact(fixture_corpus: FixtureCorpus) -> None:
    closure = prepare_generation_inputs(fixture_corpus).closure
    assert len(closure) == 71 and all(r.resolved for r in closure)
    assert Counter(r.registry for r in closure) == {
        "C202": 51,
        "D201.correction_registry": 11,
        "D201.registry_additions": 9,
    }


def test_receipt_locations_are_a_set_in_the_binding(fixture_corpus: FixtureCorpus) -> None:
    """The binding's receipt locations compare as a multiset (same members, same count), not in
    order: the wrapper's receipts resolve to correction_registry 13, 15, 16, 14 in order while the
    binding lists 13, 14, 15, 16, so an in-order comparison would refuse the genuine binding; the
    order is checked by the candidate equality instead. ADR-032 (finding 12 not applied, stop
    condition)."""
    binding = json.loads((REPO_ROOT / generation_inputs.A3_BINDING.path).read_bytes())[
        "current_resolution"
    ]
    receipts_at = f"{WRAPPER}/body/component_receipts/"
    closure = prepare_generation_inputs(fixture_corpus).closure
    resolved = [
        r.location.rsplit("/", 1)[1]
        for r in closure
        if r.at.startswith(receipts_at) and "/" not in r.at[len(receipts_at) :]
    ]
    assert resolved == ["13", "15", "16", "14"]
    selectors = [s["selector"].rsplit("/", 1)[1] for s in binding["receipt_body_selectors"]]
    assert selectors == ["13", "14", "15", "16"]


def test_preparation_rereads_the_committed_wrapper(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With ``passed`` forced, a forged wrapper (body and body_sha256 genuine) is still refused:
    preparation checks the record against the pinned node and returns the committed node. ADR-033.
    """
    monkeypatch.setattr(FixtureCorpus, "passed", property(lambda self: True))
    forged = corpus_with_record(
        fixture_corpus,
        WRAPPER_INDEX,
        dataclasses.replace(
            fixture_corpus.records[WRAPPER_INDEX], _plain=forged_wrapper(fixture_corpus)
        ),
    )
    with pytest.raises(GenerationInputsError, match=r"^wrapper: .*not the committed node"):
        prepare_generation_inputs(forged)
    other_spec = dataclasses.replace(
        fixture_corpus.records[WRAPPER_INDEX], spec=dataclasses.replace(CORPUS[WRAPPER_INDEX])
    )
    with pytest.raises(GenerationInputsError, match="not the pinned CORPUS records/150 spec"):
        prepare_generation_inputs(corpus_with_record(fixture_corpus, WRAPPER_INDEX, other_spec))
    inputs = prepare_generation_inputs(fixture_corpus)
    committed = json.loads((REPO_ROOT / E201).read_bytes())["records"][150]
    assert inputs.wrapper() == committed and list(inputs.wrapper()) == list(committed)


def test_preparation_checks_the_pinned_node_hash(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The node pin is decisive on its own: the record and the committed node forged alike are
    refused. ADR-033."""
    monkeypatch.setattr(FixtureCorpus, "passed", property(lambda self: True))
    wrapper = forged_wrapper(fixture_corpus)
    forged = corpus_with_record(
        fixture_corpus,
        WRAPPER_INDEX,
        dataclasses.replace(fixture_corpus.records[WRAPPER_INDEX], _plain=wrapper),
    )
    documents = generation_inputs._pinned_documents()
    e201 = documents[E201]
    plain = copy.deepcopy(e201.plain)
    plain["records"][150] = wrapper
    documents[E201] = LoadedSource(e201.document, e201.exact, plain)
    monkeypatch.setattr(generation_inputs, "_pinned_documents", lambda: documents)
    with pytest.raises(GenerationInputsError, match="does not hash to the pinned node sha256"):
        prepare_generation_inputs(forged)


def test_preparation_never_uses_the_corpus_resolver(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the corpus resolver was used")

    monkeypatch.setattr(fixture_corpus.resolver, "closure", refuse)
    monkeypatch.setattr(fixture_corpus.resolver, "resolve", refuse)
    assert fixture_corpus.passed
    assert len(prepare_generation_inputs(fixture_corpus).closure) == 71
    with pytest.raises(HistoricalScopeUnavailable):
        resolve_historical_scope_vector(fixture_corpus)


def test_mistyped_binding_bytes_are_binding_altered(fixture_corpus: FixtureCorpus) -> None:
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(fixture_corpus, binding_bytes="x")  # type: ignore[arg-type]


def test_preparation_refuses_what_is_not_a_corpus(fixture_corpus: FixtureCorpus) -> None:
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(None)  # type: ignore[arg-type]
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        resolve_historical_scope_vector(dataclasses.replace(fixture_corpus))


@pytest.mark.parametrize(
    "index",
    [
        pytest.param(0, id="first-equality"),
        pytest.param(1, id="second-equality"),
        pytest.param(2, id="third-equality"),
    ],
)
def test_each_candidate_equality_is_decisive(
    fixture_corpus: FixtureCorpus, altered_binding: Any, index: int
) -> None:
    equalities = json.loads(BINDING.read_bytes())["current_resolution"][
        "exact_candidate_equalities"
    ]
    assert len(equalities) == 3

    def change(binding: Any) -> None:
        binding["current_resolution"]["exact_candidate_equalities"][index]["selector"] = ""

    with pytest.raises(GenerationInputsError, match=r"^candidate: candidate != "):
        prepare_generation_inputs(fixture_corpus, binding_bytes=altered_binding(change))


def test_each_receipt_resolves_to_its_own_body(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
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
        prepare_generation_inputs(fixture_corpus)


@pytest.mark.parametrize("pointer", ["", "body"], ids=["wrapper", "wrapper-body"])
def test_preparation_refuses_a_member_reordered_wrapper(
    fixture_corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch, pointer: str
) -> None:
    """With ``passed`` forced, a records/150 record whose members are reordered (same node hash,
    same values) is not the committed node. ADR-034."""
    monkeypatch.setattr(FixtureCorpus, "passed", property(lambda self: True))
    record = fixture_corpus.records[_INDEX]
    reordered = _reordered(record.body(), pointer)
    original = record.body()
    assert reordered == original  # the same values: only member order differs
    assert list(reordered.get(pointer, reordered)) != list(original.get(pointer, original))
    replaced = dataclasses.replace(record, _plain=freeze(reordered))
    records = (*fixture_corpus.records[:_INDEX], replaced, *fixture_corpus.records[_INDEX + 1 :])
    forged = dataclasses.replace(fixture_corpus, records=records)
    with pytest.raises(GenerationInputsError, match=r"^wrapper: .*not the committed node"):
        prepare_generation_inputs(forged)
    assert prepare_generation_inputs(fixture_corpus).wrapper() == record.body()
