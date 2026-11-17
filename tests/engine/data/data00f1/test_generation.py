"""The approved A3 binding: complete record150 wrapper, fixed current fields, resolved closure,
historical unavailability, and the static legs of the A3 negative obligations.

The executed legs here are the static fixture-preparation legs. The trusted-adapter validation,
no-ready-transition/receipt/outbox and A4 TX-P legs are DATA03B/A4/DATA08/PROOF04's
(D-DATA00F1-1).
"""

from __future__ import annotations

import copy
import dataclasses
import json
from typing import Any

import pytest

from engine.data import data00f1
from engine.data.data00f0 import AdapterRefusal, json_instance
from engine.data.data00f1 import (
    GENERATION_BINDING,
    FixtureCorpus,
    GenerationBindingError,
    GenerationPreparationError,
    HistoricalUnavailable,
    generation_problems,
    historical_problems,
    historical_resolution,
    prepare_generation,
)
from engine.data.data00f1.factory import _TOKEN
from engine.data.data00f1.factory import _produce as produce
from engine.foundation.fund02.producers import fixture_python_json_ascii_sha256
from engine.semantics import sem00f

from .conftest import D201, E201, PACKET, exact, file_bytes, mutated, rehash

BINDING = "docs/design/engine-phase2/A3-fixture-consumption-binding.json"
BINDING_SHA256 = "f7d8407c22505ef3eaf0909d37d6c5abfdd0e3c43c5fa06cf9be55d15d4a04e2"


@pytest.fixture(scope="module")
def binding() -> dict[str, Any]:
    import hashlib

    data = file_bytes(BINDING)
    assert hashlib.sha256(data).hexdigest() == BINDING_SHA256
    value = json.loads(data)
    assert json.loads((PACKET / "A3-fixture-consumption-binding.json").read_bytes()) == value
    return value


@pytest.fixture(scope="module")
def prepared(corpus: FixtureCorpus, fixture: sem00f.PopulatedFixture) -> data00f1.GenerationInput:
    return prepare_generation(corpus, fixture, operation="arch_c04_4")


def test_the_fixed_binding_is_the_approved_binding(binding: dict[str, Any]) -> None:
    b = GENERATION_BINDING
    target = binding["target"]
    assert (b.document.path, b.selector, b.kind, b.id, b.version, b.schema_ref, b.digest_rule,
            b.body_sha256, b.operation) == (target["path"], target["selector"], target["kind"],
            target["id"], target["version"], target["schema_ref"], target["digest_rule"],
            target["body_sha256"], target["operation"])  # fmt: skip
    assert dict(b.consumed_fields) == binding["consumed_fields"]
    assert list(dict(b.consumed_fields)) == list(binding["consumed_fields"])
    historical = binding["historical_field"]
    assert b.historical_field == historical["selector"]
    assert b.missing_body.to_json() == historical["missing_body"]
    assert [s for _, s in b.historical_references] == historical["four_reference_selectors"]
    assert historical["no_substitution"] is True
    candidate = binding["current_resolution"]["candidate"]
    assert b.manifest_digest == candidate["manifest_digest"]
    assert b.generation_id == candidate["generation_id"]
    assert [{"scope_id": s, "sequence": n} for s, n in b.vector] == candidate["vector"]
    assert [r.to_json() for r in b.component_receipts] == candidate["component_receipts"]
    resolution = binding["current_resolution"]
    assert [{"path": d.path, "selector": s} for d, s in b.candidate_equalities] == resolution[
        "exact_candidate_equalities"
    ]
    assert {"path": b.causal_proof[0].path, "selector": b.causal_proof[1]} == resolution[
        "causal_proof"
    ]
    assert [{"path": d.path, "selector": s} for d, s in b.receipt_bodies] == resolution[
        "receipt_body_selectors"
    ]
    sources = {f["path"]: f["sha256"] for f in binding["source_files"]}
    effective = {f["path"]: f for f in json.loads(
        file_bytes("docs/build/planning/v09/effective-index.json"))["files"]}  # fmt: skip
    # the binding lists E201 state by its documentary "effective" hash; the pin is the original
    state = effective[E201]
    assert sources[E201] == state["effective_file_sha256"] != data00f1.E201_STATE.sha256
    assert state["original_sha256"] == data00f1.E201_STATE.sha256
    assert sources[D201] == data00f1.D201_FIXTURES.sha256
    assert sources["docs/design/engine-phase2/E201-journeys.json"] == data00f1.E201_JOURNEYS.sha256


def test_the_complete_wrapper_and_whole_body_digest_are_preserved(
    prepared: data00f1.GenerationInput, corpus: FixtureCorpus
) -> None:
    original = json.loads(file_bytes(E201))["records"][150]
    wrapper = json.loads(json.dumps(json_instance(prepared.wrapper())))
    assert wrapper == original and list(wrapper) == list(original)
    assert list(wrapper["body"]) == list(original["body"])
    assert prepared.wrapper_digest == GENERATION_BINDING.body_sha256 == original["body_sha256"]
    assert fixture_python_json_ascii_sha256(original["body"]) == prepared.wrapper_digest
    # the historical field and the oracle metadata stay, unchanged and unconsulted
    assert wrapper["body"]["scope_vector"] == original["body"]["scope_vector"]
    assert wrapper["body"]["state_after_validate"] == "ready"
    assert wrapper["body"]["required_components_complete"] is True
    consumed = prepared.consumed()
    assert list(consumed) == [name for name, _ in GENERATION_BINDING.consumed_fields]
    assert json_instance(consumed["current_candidate"]) == original["body"]["release_candidate"]
    assert "scope_vector" not in json.dumps(list(consumed))
    assert prepared.qualification.startswith("static A3 fixture preparation only")
    assert "not A3 success" in prepared.qualification


def test_every_current_reference_resolves_exactly(
    prepared: data00f1.GenerationInput, corpus: FixtureCorpus, fixture: sem00f.PopulatedFixture
) -> None:
    original = json.loads(file_bytes(E201))["records"][150]["body"]
    roots = [(f"/records/150{p}", exact(original[p.split("/")[2]])) for _, p in
             GENERATION_BINDING.consumed_fields]  # fmt: skip
    walked = {
        json.dumps(json_instance(ref), sort_keys=True)
        for _, root in roots
        for _, ref in data00f1.references(root)
    }
    resolved = {json.dumps(json_instance(r.reference), sort_keys=True) for _, r in prepared.closure}
    assert walked <= resolved  # every directly reachable reference, plus transitive ones
    assert {r.source for _, r in prepared.closure} == {
        "C202",
        "D201/registry_additions",
        "D201/correction_registry",
    }
    resolver = corpus.resolver(fixture.registry)
    for _, found in prepared.closure:
        again = resolver.resolve(found.reference)
        assert (again.source, again.location) == (found.source, found.location)
    receipts = {r.location for _, r in prepared.closure if "ValidationReceipt" in json.dumps(
        json_instance(r.reference))}  # fmt: skip
    assert receipts == {f"{D201}/correction_registry/{n}" for n in (13, 14, 15, 16)}


def test_the_operation_and_binding_are_fixed(
    corpus: FixtureCorpus, fixture: sem00f.PopulatedFixture
) -> None:
    """A3-BINDING-ALTERED: no selector, phase or scope is caller-supplied."""
    for operation in ("arch_c04_5", "arch_c04_4 ", "e201_maintenance_plan_create", ""):
        with pytest.raises(GenerationBindingError):
            prepare_generation(corpus, fixture, operation=operation)
    b = GENERATION_BINDING
    altered = (
        dataclasses.replace(b, consumed_fields=(*b.consumed_fields[:1],
            ("current_candidate", "/body/scope_vector"), *b.consumed_fields[2:])),
        dataclasses.replace(b, selector="/records/149"),
        dataclasses.replace(b, consumed_fields=b.consumed_fields[:3]),
        dataclasses.replace(b, body_sha256="0" * 64),
        dataclasses.replace(b, historical_field="/body/release_candidate"),
    )  # fmt: skip
    for wrong in altered:
        with pytest.raises(GenerationBindingError, match="caller-supplied or altered"):
            prepare_generation(corpus, fixture, operation="arch_c04_4", binding=wrong)
    assert prepare_generation(corpus, fixture, operation="arch_c04_4", binding=b).binding is b


def test_the_c202_fixture_must_be_synthetic_and_authority_free(corpus: FixtureCorpus) -> None:
    real = sem00f.load_fixture(realm=sem00f.REALM)
    for changes in ({"realm": "production"}, {"runtime_authority": True}):
        fake = dataclasses.replace(real, **changes)
        with pytest.raises(AdapterRefusal):
            prepare_generation(corpus, fake, operation="arch_c04_4")
        with pytest.raises(AdapterRefusal):
            historical_resolution(corpus, fake, selector="/body/scope_vector")


def test_historical_scope_vector_stays_unavailable(
    corpus: FixtureCorpus, fixture: sem00f.PopulatedFixture
) -> None:
    """A3-HISTORICAL-UNAVAILABLE: the missing fixture-content/1 body is never substituted."""
    with pytest.raises(HistoricalUnavailable) as caught:
        historical_resolution(corpus, fixture, selector="/body/scope_vector")
    assert caught.value.missing == GENERATION_BINDING.missing_body
    assert caught.value.references == tuple(
        f"{D201}{s}" for _, s in GENERATION_BINDING.historical_references
    )
    resolver = corpus.resolver(fixture.registry)
    with pytest.raises(data00f1.ResolutionError, match="missing"):
        resolver.resolve(exact(GENERATION_BINDING.missing_body.to_json()))
    # the current A2/B2 content manifest (record 148) is a different identity, never a substitute
    current = corpus.record(E201, "/records/148").identity
    assert current.id != GENERATION_BINDING.missing_body.id
    for selector in ("/body/release_candidate", "/body/scope_vector/components", ""):
        with pytest.raises(GenerationBindingError):
            historical_resolution(corpus, fixture, selector=selector)


def test_historical_resolution_fails_closed_if_a_body_claims_the_identity(
    fixture: sem00f.PopulatedFixture,
) -> None:
    """A source carrying a body under the missing identity is never returned silently."""

    def add(d: dict[str, Any]) -> None:
        d[D201]["registry_additions"].append({
            "ref": GENERATION_BINDING.missing_body.to_json(),
            "body": {"kind": "canonical_manifest", "vector": [{"scope_id": "A", "sequence": 2}]},
            "codec": "fixture-python-json-ascii/1", "digest_subject": "body"})  # fmt: skip

    claimed = produce(mutated(add))
    assert not claimed.pinned
    with pytest.raises(GenerationBindingError, match="pinned corpus"):
        historical_resolution(claimed, fixture, selector="/body/scope_vector")
    problems = historical_problems(claimed, fixture.registry)
    assert problems and all("conflict" in p for p in problems)


def _problems(corpus: FixtureCorpus, fixture: Any, change: Any) -> list[str]:
    wrapper = json.loads(file_bytes(E201))["records"][150]
    change(wrapper["body"])
    rehash(wrapper)
    problems, _, _ = generation_problems(exact(wrapper), corpus, fixture.registry)
    return problems


def test_unchanged_wrapper_has_no_problems(corpus: FixtureCorpus, fixture: Any) -> None:
    assert _problems(corpus, fixture, lambda body: None) == []


def test_wrapper_digest_is_checked_before_mapping(corpus: FixtureCorpus, fixture: Any) -> None:
    """A3-WRAPPER-DIGEST."""
    wrapper = json.loads(file_bytes(E201))["records"][150]
    wrapper["body"]["publish_after"] = "now"  # old digest kept
    problems, _, _ = generation_problems(exact(wrapper), corpus, fixture.registry)
    assert any(p.startswith("wrapper digest:") for p in problems)

    # a corpus whose record150 is a consistent but different wrapper (the factory refuses to
    # produce one; the preparation does not trust the corpus either)
    wrapper = json.loads(file_bytes(E201))["records"][150]
    wrapper["body"]["publish_after"] = "now"
    rehash(wrapper)
    records = [
        dataclasses.replace(r, _exact=exact(wrapper), _plain=wrapper)
        if r.selection.selector == "/records/150" else r
        for r in corpus.records
    ]  # fmt: skip
    changed = FixtureCorpus(records, corpus._documents, pinned=True, _token=_TOKEN)
    with pytest.raises(GenerationPreparationError, match="not the pinned whole-body digest"):
        prepare_generation(changed, fixture, operation="arch_c04_4")
    for field in ("kind", "id", "version", "schema_ref", "digest_rule"):
        wrapper = json.loads(file_bytes(E201))["records"][150]
        wrapper[field] = "x"
        problems, _, _ = generation_problems(exact(wrapper), corpus, fixture.registry)
        assert any(p.startswith(f"wrapper /{field}") for p in problems), field


def test_old_scope_offered_as_current_is_refused(corpus: FixtureCorpus, fixture: Any) -> None:
    """A3-OLD-SCOPE-AS-CURRENT (static leg): the fixture-scope:1 manifest never passes as A2/B2."""

    def offer(body: dict[str, Any]) -> None:
        body["release_candidate"] = body["scope_vector"]

    problems = _problems(corpus, fixture, offer)
    text = "; ".join(problems)
    for needle in (
        "candidate != docs/design/engine-phase2/E201-backend-fixture-state.json/records/149/body",
        "candidate manifest_digest",
        "candidate scope-vector projection",
        "candidate component receipts",
        "causal proof is not the candidate's vector_validation_ref",
    ):
        assert needle in text, needle


def test_missing_or_mismatched_current_fields_are_refused(
    corpus: FixtureCorpus, fixture: Any
) -> None:
    """A3-CURRENT-CLOSURE, A3-VECTOR-GENERATION, A3-COMPONENT-RECEIPT (static legs)."""

    def receipt_digest(body: dict[str, Any]) -> None:
        body["component_receipts"][1]["digest"] = "0" * 64

    def candidate_receipt(body: dict[str, Any]) -> None:
        body["release_candidate"]["components"][0]["validation_receipt"]["digest"] = "0" * 64

    def unsupported(body: dict[str, Any]) -> None:
        body["release_candidate"]["compiler_ref"]["extra"] = "x"

    def native(body: dict[str, Any]) -> None:
        body["release_candidate"]["scope_vector"][0]["native_acceptance_refs"][0]["id"] = "nope"

    cases = (
        (lambda b: b.pop("component_receipts"), "consumed complete_required_validation_receipts"),
        (lambda b: b.pop("generation_id"), "consumed generation_identity"),
        (receipt_digest, "current closure /records/150/body/component_receipts/1: missing"),
        (candidate_receipt, "current closure /records/150/body/release_candidate/components/0"),
        (unsupported, "unsupported"),
        (native, "no native C201.NativeAcceptedBatchV2 body"),
        (lambda b: b.update(generation_id="fixture-generation-2"), "generation_id"),
        (lambda b: b["knowledge_vector"][1].update(sequence=1), "knowledge_vector != pinned"),
        (lambda b: b["knowledge_vector"].reverse(), "knowledge_vector != pinned"),
        (lambda b: b["component_receipts"].pop(), "component_receipts != pinned"),
        (lambda b: b["component_receipts"].reverse(), "component_receipts != pinned"),
        (lambda b: b["release_candidate"].update(manifest_digest="0" * 64), "manifest_digest"),
    )
    for change, needle in cases:
        problems = _problems(corpus, fixture, change)
        assert any(needle in p for p in problems), (needle, problems)


def test_retained_ready_metadata_does_not_rescue_a_missing_receipt(
    corpus: FixtureCorpus, fixture: Any
) -> None:
    def change(body: dict[str, Any]) -> None:
        body["component_receipts"].pop(2)
        body["release_candidate"]["components"].pop(2)
        assert body["state_after_validate"] == "ready"
        assert body["required_components_complete"] is True

    assert _problems(corpus, fixture, change)


def test_a_non_binding_body_in_the_closure_is_a_conflict(fixture: Any) -> None:
    def change(d: dict[str, Any]) -> None:
        d[D201]["registry_additions"][5]["body"]["changed"] = True  # OntologyModule, not selected

    changed = produce(mutated(change))
    with pytest.raises(GenerationBindingError, match="pinned corpus"):
        prepare_generation(changed, fixture, operation="arch_c04_4")
    problems = _problems(changed, fixture, lambda body: None)
    assert any("registry_additions/5: " in p and "conflict" in p for p in problems)


def test_a_changed_equality_source_is_refused(fixture: Any) -> None:
    def change(d: dict[str, Any]) -> None:
        node = d[D201]["schema_examples"][13]["instance"]
        node["storage_mode"] = "files"

    changed = produce(mutated(change))
    problems = _problems(changed, fixture, lambda body: None)
    assert any("schema_examples/13/instance" in p for p in problems)


def test_prepared_input_is_immutable_and_copies(prepared: data00f1.GenerationInput) -> None:
    consumed = prepared.consumed()
    consumed["generation_identity"] = "x"
    copy.deepcopy(prepared.wrapper())["body"].clear()
    assert prepared.consumed()["generation_identity"] == "fixture-generation-1"
    with pytest.raises(dataclasses.FrozenInstanceError):
        prepared.wrapper_digest = "0" * 64  # type: ignore[misc]
    for name in ("ready", "approval", "receipt", "publish", "outbox", "authority"):
        assert not any(name in field.name for field in dataclasses.fields(prepared))


def test_historical_resolution_refuses_a_resolved_missing_body(corpus: FixtureCorpus) -> None:
    """Even a registry that returned the missing identity is refused, never used."""
    real = sem00f.load_fixture(realm=sem00f.REALM)
    missing = GENERATION_BINDING.missing_body

    class Claiming:
        records = real.registry.records

        def resolve_json(self, value: Any) -> Any:
            if value == exact(missing.to_json()):
                return _Claimed(missing)
            return real.registry.resolve_json(value)

    fake = dataclasses.replace(real, registry=Claiming())
    with pytest.raises(GenerationPreparationError, match="the historical closure resolved"):
        historical_resolution(corpus, fake, selector="/body/scope_vector")


@dataclasses.dataclass
class _Claimed:
    identity: Any
    pointer: str = "/claimed"

    def body(self) -> Any:
        return {}


def test_consistent_drift_of_every_equality_source_still_fails_the_pinned_binding(
    corpus: FixtureCorpus, fixture: Any
) -> None:
    """The binding's own values decide, not agreement among (possibly drifted) sources."""
    drift = "fixture-generation-9"

    def change(d: dict[str, Any]) -> None:
        for document, selector in GENERATION_BINDING.candidate_equalities:
            node: Any = d[document.path]
            for token in selector.strip("/").split("/"):
                node = node[int(token)] if isinstance(node, list) else node[token]
            node["generation_id"] = drift

    drifted = FixtureCorpus(corpus.records, mutated(change), pinned=False, _token=_TOKEN)

    def wrapper_change(body: dict[str, Any]) -> None:
        body["generation_id"] = drift
        body["release_candidate"]["generation_id"] = drift

    problems = _problems(drifted, fixture, wrapper_change)
    assert problems == [f"generation_id {drift!r} != fixture-generation-1"]


def _drifted(corpus: FixtureCorpus, change: Any) -> FixtureCorpus:
    return FixtureCorpus(corpus.records, mutated(change), pinned=False, _token=_TOKEN)


def _relabelled(corpus: FixtureCorpus, n: int, change: Any) -> tuple[FixtureCorpus, str]:
    """A drifted corpus whose D201 /correction_registry/n changed and is re-digested
    consistently (logical-artifact/1), and the new digest."""
    from engine.foundation.fund02.profiles import digest, logical_artifact_subject

    state: dict[str, str] = {}

    def relabel(d: dict[str, Any]) -> None:
        item = d[D201]["correction_registry"][n]
        change(item)
        state["digest"] = digest("logical-artifact/1", logical_artifact_subject(exact(item))).hex
        item["artifact"]["digest"] = state["digest"]

    drifted = _drifted(corpus, relabel)
    return drifted, state["digest"]


def test_receipts_must_agree_with_their_components(corpus: FixtureCorpus, fixture: Any) -> None:
    for n, component, change, needle in (
        (13, 0, lambda i: i.update(snapshot_id="AB1-canonical_manifest"), "snapshot_id"),
        (15, 1, lambda i: i["vector"][0].update(sequence=1), "vector"),
    ):
        drifted, new = _relabelled(corpus, n, change)

        def point(body: dict[str, Any], component: int = component, new: str = new) -> None:
            body["component_receipts"][component]["digest"] = new
            body["release_candidate"]["components"][component]["validation_receipt"]["digest"] = new

        problems = _problems(drifted, fixture, point)
        assert f"component {component}: receipt {needle} != the component's" in problems, problems
        assert not any("current closure" in p for p in problems)

    def moved(d: dict[str, Any]) -> None:
        corrections = d[D201]["correction_registry"]
        corrections.append(corrections[13])
        corrections[13] = corrections[0]

    assert any(
        "component 0: receipt resolved at" in p and "correction_registry/25, not a binding" in p
        for p in _problems(_drifted(corpus, moved), fixture, lambda body: None)
    )

    def digest_of(body: dict[str, Any]) -> None:
        body["release_candidate"]["components"][1]["digest"] = "0" * 64

    assert "component 1: receipt component_digest != the component's" in _problems(
        corpus, fixture, digest_of
    )


def test_static_identity_agreements_each_decide(corpus: FixtureCorpus, fixture: Any) -> None:
    for change, needle in (
        (lambda b: b["release_candidate"].update(contract_type="EngineResultManifest"),
         "candidate: contract_type is not EngineReleaseManifest"),
        (lambda b: b["release_candidate"].update(generation_id="fixture-generation-2"),
         "candidate generation_id disagrees with the wrapper generation_id"),
    ):  # fmt: skip
        assert needle in _problems(corpus, fixture, change)

    def proof(d: dict[str, Any]) -> None:
        d[D201]["correction_registry"][10]["vector"].reverse()

    assert any(
        p.startswith("causal proof vector != knowledge_vector")
        for p in _problems(_drifted(corpus, proof), fixture, lambda body: None)
    )


def test_unversioned_references_are_authority_inputs_only(
    prepared: data00f1.GenerationInput, corpus: FixtureCorpus, fixture: Any
) -> None:
    scope = "/records/150/body/release_candidate/publish_attempt/"
    assert len(prepared.policy_version_refs) == 16
    assert all(at.startswith(scope) for at in prepared.policy_version_refs)
    assert {at.rsplit("/", 2)[-2] if at[-1].isdigit() else at.rsplit("/", 1)[-1]
            for at in prepared.policy_version_refs} == {
        "resource_versions", "field_policy_versions", "input_lineage_refs", "decision_versions",
        "retention_ref"}  # fmt: skip

    def outside(body: dict[str, Any]) -> None:
        body["release_candidate"]["components"][0]["owner_ref"] = {"id": "x", "version": "1"}

    assert any(p.startswith("unversioned reference outside the authority scope")
               for p in _problems(corpus, fixture, outside))  # fmt: skip


def test_the_historical_walk_must_end_exactly_at_the_missing_body(
    corpus: FixtureCorpus, fixture: Any
) -> None:
    assert historical_problems(corpus, fixture.registry) == []

    def other(d: dict[str, Any]) -> None:
        d[D201]["registry_additions"][9]["body"]["canonical_manifest"]["id"] = "fixture-content-x"

    problems = historical_problems(_drifted(corpus, other), fixture.registry)
    assert (
        f"{D201}/registry_additions/9/body/canonical_manifest: "
        "the missing body is not reported here" in problems
    )

    wrapper = corpus.record(E201, "/records/150").plain()
    wrapper["body"]["scope_vector"]["extra_ref"] = GENERATION_BINDING.missing_body.to_json()
    records = [
        dataclasses.replace(r, _exact=exact(wrapper), _plain=wrapper)
        if r.selection.selector == "/records/150" else r
        for r in corpus.records
    ]  # fmt: skip
    extra = FixtureCorpus(records, corpus._documents, pinned=True, _token=_TOKEN)
    assert any(
        p.startswith("/records/150/body/scope_vector/extra_ref: missing")
        for p in historical_problems(extra, fixture.registry)
    )


def test_an_unpinned_or_constructed_corpus_is_refused(fixture: Any) -> None:
    unpinned = produce(mutated(lambda d: None))
    assert not unpinned.pinned
    with pytest.raises(GenerationBindingError, match="pinned corpus"):
        prepare_generation(unpinned, fixture, operation="arch_c04_4")
    with pytest.raises(TypeError):
        FixtureCorpus(unpinned.records, {}, pinned=True)


def test_a_different_missing_body_at_an_expected_reference_is_refused(
    corpus: FixtureCorpus, fixture: Any
) -> None:
    """Re-digest the chain wrapper -> /registry_additions/11 -> /9 so the walk reaches /9 and
    reports a *different* missing identity at an expected location."""
    old_snapshot = json.loads(file_bytes(D201))["registry_additions"][9]["ref"]["digest"]
    old_receipt = json.loads(file_bytes(D201))["registry_additions"][11]["ref"]["digest"]
    digests: dict[str, str] = {}

    def chain(d: dict[str, Any]) -> None:
        additions = d[D201]["registry_additions"]
        additions[9]["body"]["canonical_manifest"]["digest"] = "e" * 64
        digests["snapshot"] = fixture_python_json_ascii_sha256(additions[9]["body"])
        additions[9]["ref"]["digest"] = digests["snapshot"]
        text = json.dumps(additions[11]["body"]).replace(old_snapshot, digests["snapshot"])
        additions[11]["body"] = json.loads(text)
        digests["receipt"] = fixture_python_json_ascii_sha256(additions[11]["body"])
        additions[11]["ref"]["digest"] = digests["receipt"]

    documents = mutated(chain)
    wrapper = corpus.record(E201, "/records/150").plain()
    text = json.dumps(wrapper["body"]).replace(old_receipt, digests["receipt"])
    wrapper["body"] = json.loads(text)
    records = [
        dataclasses.replace(r, _exact=exact(wrapper), _plain=wrapper)
        if r.selection.selector == "/records/150" else r
        for r in corpus.records
    ]  # fmt: skip
    drifted = FixtureCorpus(records, documents, pinned=False, _token=_TOKEN)
    problems = historical_problems(drifted, fixture.registry)
    assert (
        f"{D201}/registry_additions/9/body/canonical_manifest: not the binding's missing body "
        "reference" in problems
    ), problems


def test_receipt_agreement_edge_cases_are_reported(corpus: FixtureCorpus, fixture: Any) -> None:
    def non_object(body: dict[str, Any]) -> None:
        body["release_candidate"]["components"][2] = 3

    assert "component 2: not a JSON object" in _problems(corpus, fixture, non_object)

    def unknown_receipt(body: dict[str, Any]) -> None:
        body["release_candidate"]["components"][3]["validation_receipt"] = {"id": "x"}

    assert "component 3: its receipt is not in the resolved closure" in _problems(
        corpus, fixture, unknown_receipt
    )

    def extra(body: dict[str, Any]) -> None:
        body["release_candidate"]["components"].append(body["release_candidate"]["components"][0])

    assert "5 components for 4 binding receipts" in _problems(corpus, fixture, extra)


def test_unversioned_refs_inside_resolved_bodies_are_refused(
    corpus: FixtureCorpus, fixture: Any
) -> None:
    old = json.loads(file_bytes(D201))["registry_additions"][5]["ref"]["digest"]
    state: dict[str, str] = {}

    def add(d: dict[str, Any]) -> None:
        item = d[D201]["registry_additions"][5]
        item["body"] = {"wrapped": item["body"], "owner": {"id": "x", "version": "1"}}
        state["new"] = fixture_python_json_ascii_sha256(item["body"])
        item["ref"]["digest"] = state["new"]

    drifted = _drifted(corpus, add)

    def point(body: dict[str, Any]) -> None:
        for cut in body["release_candidate"]["scope_vector"]:
            for ref in cut["ontology_refs"]:
                if ref["digest"] == old:
                    ref["digest"] = state["new"]

    problems = _problems(drifted, fixture, point)
    assert f"unversioned reference in a resolved body: {D201}/registry_additions/5/body/owner" in (
        problems
    ), problems
