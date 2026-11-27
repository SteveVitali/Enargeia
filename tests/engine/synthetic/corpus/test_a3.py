"""The approved A3 fixed binding (AC4): the exact records/150 wrapper and whole-body digest, the
four fixed current fields with a completely resolved transitive current closure, the historical
scope_vector unavailable, and the factory-layer negatives A3-WRAPPER-DIGEST,
A3-BINDING-ALTERED, A3-CURRENT-CLOSURE and A3-HISTORICAL-UNAVAILABLE. The generation adapter owns
the validator-boundary negatives (D-DATA00F1-4)."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Callable
from typing import Any

import pytest

from engine.codec import typed_problems
from engine.synthetic.corpus import generation_inputs
from engine.synthetic.corpus.factory import FixtureCorpus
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
from engine.synthetic.corpus.sources import E201_STATE, FixtureDocument
from tests.support.paths import REPO_ROOT

from .conftest import PACKET, Rebuild

WRAPPER = f"{E201_STATE.path}#/records/150"
BINDING = REPO_ROOT / "docs/design/engine-phase2/A3-fixture-consumption-binding.json"


def _binding() -> Any:
    return json.loads(BINDING.read_bytes())


@pytest.fixture
def altered(monkeypatch: pytest.MonkeyPatch) -> Callable[[Callable[[Any], None]], bytes]:
    """Binding bytes after ``change``, with the binding pin bypassed in this test only."""

    def run(change: Callable[[Any], None]) -> bytes:
        binding = _binding()
        change(binding)
        data = json.dumps(binding, indent=2).encode()
        monkeypatch.setattr(
            generation_inputs,
            "A3_BINDING",
            FixtureDocument(generation_inputs.A3_BINDING.path, hashlib.sha256(data).hexdigest()),
        )
        return data

    return run


def test_the_design_binding_is_the_packet_binding_and_names_the_committed_bytes() -> None:
    packet = json.loads((PACKET / "A3-fixture-consumption-binding.json").read_bytes())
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


def test_prepared_inputs_are_the_exact_wrapper_fields_and_closure(corpus: FixtureCorpus) -> None:
    inputs = prepare_generation_inputs(corpus)
    wrapper = corpus.record(WRAPPER).body()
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


def test_the_current_closure_resolves_completely_and_transitively(corpus: FixtureCorpus) -> None:
    closure = prepare_generation_inputs(corpus).closure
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


def test_the_historical_scope_vector_is_unavailable(corpus: FixtureCorpus) -> None:
    with pytest.raises(HistoricalScopeUnavailable) as caught:
        resolve_historical_scope_vector(corpus)
    missing = _binding()["historical_field"]["missing_body"]
    assert caught.value.missing == missing
    # Why: following the old manifest's references reaches exactly that missing body, which no
    # registry holds (no current AB body substitutes for it).
    old = corpus.record(WRAPPER).body()["body"]["scope_vector"]
    closure = corpus.resolver.closure(list(reference_occurrences(old)))
    unresolved = {r.ref for r in closure if not r.resolved}
    assert (missing["kind"], missing["id"], missing["version"], missing["digest"]) in unresolved


def test_a_body_under_the_missing_identity_would_be_refused_not_used(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Holding:
        def resolve(self, ref: Any, at: str = "") -> tuple[Resolution, Any]:
            key = (ref["kind"], ref["id"], ref["version"], ref["digest"])
            return Resolution(at, key, "VersionRef", ResolutionStatus.RESOLVED, "X", "x#/y"), {}

    # ADR-033: A3 resolves with its own resolver, so the holding one is injected there.
    monkeypatch.setattr(generation_inputs, "_own_resolver", lambda corpus, documents: Holding())
    with pytest.raises(GenerationInputsError, match="historical-substitution"):
        resolve_historical_scope_vector(corpus)


def test_wrapper_digest_is_checked_before_mapping(corpus: FixtureCorpus, altered: Any) -> None:
    data = altered(lambda b: b["target"].__setitem__("body_sha256", "2" * 64))
    with pytest.raises(GenerationInputsError, match="wrapper-digest"):
        prepare_generation_inputs(corpus, binding_bytes=data)


def test_a_changed_wrapper_never_prepares(rebuild: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][150]["body"]["knowledge_vector"][1]["sequence"] = 3

    corpus = rebuild(E201_STATE.path, change)
    with pytest.raises(GenerationInputsError, match="wrapper"):
        prepare_generation_inputs(corpus)


def test_a_wrapper_record_passing_corpus_checks_is_still_digest_checked(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A handle whose body changed but which carries no corpus problem never prepares. ADR-033:
    such a corpus is unsealed (refused as ``corpus``), and with ``passed`` forced it is refused by
    the committed-node check (``wrapper``) before the digest; the digest check's own decisiveness
    is test_wrapper_digest_is_checked_before_mapping."""
    index = next(i for i, r in enumerate(corpus.records) if r.location == WRAPPER)
    body = corpus.records[index].body()
    body["body"]["generation_id"] = "fixture-generation-2"
    own = corpus.records[index].body()
    own["body_sha256"] = "5" * 64  # the record's own digest field, its body unchanged
    for changed in (body, own):
        forged = dataclasses.replace(corpus.records[index], _plain=changed)
        records = (*corpus.records[:index], forged, *corpus.records[index + 1 :])
        replaced = dataclasses.replace(corpus, records=records)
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
def test_an_altered_binding_is_refused(corpus: FixtureCorpus, altered: Any, change: Any) -> None:
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(corpus, binding_bytes=altered(change))


def test_caller_binding_bytes_are_refused_by_the_pin(corpus: FixtureCorpus) -> None:
    packet = (
        PACKET / "A3-fixture-consumption-binding.json"
    ).read_bytes()  # equal JSON, other bytes
    for data in (packet, BINDING.read_bytes() + b" "):
        with pytest.raises(GenerationInputsError, match="binding-altered"):
            prepare_generation_inputs(corpus, binding_bytes=data)
    assert prepare_generation_inputs(corpus, binding_bytes=BINDING.read_bytes()).closure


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
    corpus: FixtureCorpus, altered: Any, change: Any
) -> None:
    data = altered(lambda b: change(b["current_resolution"]))
    with pytest.raises(GenerationInputsError, match="candidate"):
        prepare_generation_inputs(corpus, binding_bytes=data)


def test_a_binding_without_its_current_resolution_is_refused(
    corpus: FixtureCorpus, altered: Any
) -> None:
    data = altered(lambda b: b["current_resolution"].pop("candidate"))
    with pytest.raises(GenerationInputsError, match="binding-altered"):
        prepare_generation_inputs(corpus, binding_bytes=data)


def test_receipt_and_proof_locations_are_checked(corpus: FixtureCorpus, altered: Any) -> None:
    def receipts(b: Any) -> None:
        b["current_resolution"]["receipt_body_selectors"][0]["selector"] = "/correction_registry/12"

    with pytest.raises(GenerationInputsError, match="receipts resolve"):
        prepare_generation_inputs(corpus, binding_bytes=altered(receipts))

    def proof(b: Any) -> None:
        b["current_resolution"]["causal_proof"]["selector"] = "/correction_registry/9"

    with pytest.raises(GenerationInputsError, match="causal vector proof"):
        prepare_generation_inputs(corpus, binding_bytes=altered(proof))


class _Without:
    """The real C202 registry without one identity (a missing current body)."""

    def __init__(self, real: Any, kind: str) -> None:
        self.real, self.kind = real, kind

    def resolve(self, ref: Any) -> Any:
        if ref.kind == self.kind:
            raise LookupError(f"unresolved: {ref.kind} withheld")
        return self.real.resolve(ref)


def test_a_missing_current_body_fails_preparation(
    corpus: FixtureCorpus, c202_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from engine.synthetic.corpus.factory import load_sources

    kinds = {r.ref[0] for r in prepare_generation_inputs(corpus).closure if r.registry == "C202"}
    assert kinds
    resolver = ReferenceResolver(load_sources(), _Without(c202_fixture.registry, sorted(kinds)[0]))
    # ADR-033: a corpus with a replaced resolver is unsealed; A3's own resolver is replaced here.
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(dataclasses.replace(corpus, resolver=resolver))
    monkeypatch.setattr(generation_inputs, "_own_resolver", lambda corpus, documents: resolver)
    with pytest.raises(GenerationInputsError, match="current-closure"):
        prepare_generation_inputs(corpus)


def test_a_missing_current_field_fails_preparation(
    corpus: FixtureCorpus, altered: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fields = (
        *generation_inputs.CONSUMED_FIELDS[:3],
        ("complete_required_validation_receipts", "/body/receipts"),
    )
    monkeypatch.setattr(generation_inputs, "CONSUMED_FIELDS", fields)
    data = altered(lambda b: b["consumed_fields"].__setitem__(*fields[3]))
    with pytest.raises(GenerationInputsError, match="missing current field"):
        prepare_generation_inputs(corpus, binding_bytes=data)


def test_a_record_with_problems_never_prepares(corpus: FixtureCorpus) -> None:
    from engine.synthetic.corpus.factory import CorpusProblem

    index = next(i for i, r in enumerate(corpus.records) if r.location == WRAPPER)
    bad = dataclasses.replace(
        corpus.records[index], problems=(CorpusProblem("body", WRAPPER, "x"),)
    )
    records = (*corpus.records[:index], bad, *corpus.records[index + 1 :])
    with pytest.raises(GenerationInputsError, match="wrapper"):
        prepare_generation_inputs(dataclasses.replace(corpus, records=records))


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
