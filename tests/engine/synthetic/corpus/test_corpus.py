"""The 30-record corpus: exact bodies from the pinned sources, equal to the decoded companion,
each record's own identity, its declared schema and its references (AC1-AC3).

Oracles: the committed source bytes (stdlib parse here), the decoded planning companion and the
codec and schema owners. No fixture, digest or expected value is edited.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import typed_problems
from engine.codec.producer_codecs import (
    BindingError,
    fixture_python_json_ascii_sha256,
    verify_logical_artifact,
)
from engine.codec.refs import VersionRef
from engine.schemas import schema_registry, schema_validator
from engine.synthetic.corpus import CORPUS, IdentityRule, corpus_inventory_problems
from engine.synthetic.corpus.factory import FixtureCorpus
from engine.synthetic.corpus.sources import SOURCE_DOCUMENTS, resolve_pointer
from engine.synthetic.corpus.specs import KEY_ORDER_RELAXED
from tests.support.paths import REPO_ROOT
from tests.support.paths import packet as packet_directory

from .conftest import decode, plain

E201 = "docs/design/engine-phase2/E201-backend-fixture-state.json"


def test_the_pinned_sources_are_the_committed_bytes() -> None:
    for document in SOURCE_DOCUMENTS:
        data = (REPO_ROOT / document.path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == document.sha256


def test_the_corpus_passes_every_static_check(corpus: FixtureCorpus) -> None:
    assert corpus.problems == ()
    assert corpus.passed and corpus.schema_validated
    assert [r.spec for r in corpus.records] == list(CORPUS)
    assert len(corpus.records) == 30  # the companion's "The30 full records"
    assert "no runtime eligibility" in corpus.qualification


def test_the_corpus_is_exactly_the_decoded_companion(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    selections = companion["selections"]
    assert companion["ticket"] == "DATA00F1"
    assert corpus_inventory_problems(selections, corpus) == []
    assert [(s["path"], s["selector"]) for s in selections] == [
        (spec.document.path, spec.selector) for spec in CORPUS
    ]
    assert [(s["current_semantic_owner"], tuple(s["consumers"])) for s in selections] == [
        (spec.semantic_owner_provenance, spec.consumers_provenance) for spec in CORPUS
    ]
    # Strictly (member order included) every body but the one whose companion encoding reorders
    # members; the committed bytes stay authoritative for order (D-REPAIR01B-2 pattern).
    strict = {
        (s["path"], s["selector"])
        for s, r in zip(selections, corpus.records, strict=True)
        if typed_problems(r.body(), s["body"])
    }
    assert strict == set(KEY_ORDER_RELAXED)


def test_every_dictionary_entry_is_read() -> None:
    roots, used = decode()
    packet = json.loads((packet_directory("DATA00F1") / "companion.json").read_bytes())
    assert used == set(packet["dictionary"])
    assert roots["old_generation_scope_boundary"].startswith("Approved A3 binding is mandatory")


def test_bodies_preserve_source_order_types_and_nulls(corpus: FixtureCorpus) -> None:
    documents: dict[str, Any] = {}
    for record in corpus.records:
        path = record.spec.document.path
        documents.setdefault(path, plain(path))
        source = resolve_pointer(documents[path], record.spec.selector)
        assert typed_problems(source, record.body()) == []
        assert fixture_python_json_ascii_sha256(source) == record.spec.node_sha256


def test_handles_are_immutable_and_return_copies(corpus: FixtureCorpus) -> None:
    record = corpus.records[0]
    body = record.body()
    body["kind"] = "changed"
    assert record.body()["kind"] == "CommitGroupReceipt"
    with pytest.raises(AttributeError):
        record.identity_digest = "x"  # type: ignore[misc]
    with pytest.raises(LookupError):
        corpus.record(f"{E201}#/records/151")


def test_each_record_identity_is_its_declared_digest(corpus: FixtureCorpus) -> None:
    rules = Counter(r.spec.identity for r in corpus.records)
    assert rules == {
        IdentityRule.WRAPPER_WHOLE_BODY: 12,
        IdentityRule.LOGICAL_ARTIFACT: 12,
        IdentityRule.REGISTRY_ADDITION: 6,
    }
    for record in corpus.records:
        body = record.body()
        declared = {
            IdentityRule.WRAPPER_WHOLE_BODY: lambda b: b["body_sha256"],
            IdentityRule.REGISTRY_ADDITION: lambda b: b["ref"]["digest"],
            IdentityRule.LOGICAL_ARTIFACT: lambda b: b["artifact"]["digest"],
        }[record.spec.identity](body)
        assert record.identity_digest == declared
        # a whole wrapper's own digest is never the hash of the wrapper itself
        assert fixture_python_json_ascii_sha256(body) != declared


def test_inner_artifacts_and_the_repair_plan_exception(corpus: FixtureCorpus) -> None:
    inner = [r for r in corpus.records if r.spec.inner_artifact]
    assert len(inner) == 6
    for record in inner:
        body = cjson.parse(json.dumps(record.body()["body"]).encode())
        verify_logical_artifact(VersionRef.from_json(body["artifact"]), body)
    plan = corpus.record(f"{E201}#/records/174").body()["body"]
    exact = cjson.parse(json.dumps(plan).encode())
    with pytest.raises(BindingError):
        verify_logical_artifact(VersionRef.from_json(exact["artifact"]), exact)
    # The digest is the fixture-codec hash of the body without its artifact member: no
    # registered codec digest subject (recorded as D-DATA00F1-3, never verified by a local rule).
    without = {k: v for k, v in plan.items() if k != "artifact"}
    assert fixture_python_json_ascii_sha256(without) == plan["artifact"]["digest"]


def test_declared_schemas_validate_through_f0(corpus: FixtureCorpus) -> None:
    assigned = [r for r in corpus.records if r.spec.schema is not None]
    assert len(assigned) == 15  # 11 schema_refs, 3 D201 artifact kinds, 1 D202 example
    for record in assigned:
        assert record.schema_result is not None and record.schema_result.valid
        assert record.schema_result.schema_uri == record.spec.schema.uri  # type: ignore[union-attr]
        if record.spec.identity is IdentityRule.WRAPPER_WHOLE_BODY:
            assert record.body()["schema_ref"] == record.spec.schema.uri  # type: ignore[union-attr]
    for record in corpus.records:
        if record.spec.schema is None:
            assert record.schema_result is None and record.spec.note
    wrappers = [r for r in corpus.records if r.spec.identity is IdentityRule.WRAPPER_WHOLE_BODY]
    assert [r.body()["schema_ref"] is None for r in wrappers].count(True) == 1  # records/150


def test_the_schema_bases_are_the_sources_declarations(corpus: FixtureCorpus) -> None:
    d201c = plain("docs/design/engine-phase2/D201-contracts.json")["$defs"]
    d202c = plain("docs/design/engine-phase2/D202-contracts.json")["$defs"]
    assert d202c["CommitGroupReceipt"] == {"$ref": "D201-contracts.json#/$defs/CommitGroupReceipt"}
    example = plain("docs/design/engine-phase2/D202-fixtures.json")["schema_examples"][25]
    assert (example["definition"], example["schema_valid"]) == ("CommitGroupReceipt", True)
    d201f = plain("docs/design/engine-phase2/D201-fixtures.json")
    examples = {e["id"]: e for e in d201f["schema_examples"]}
    for name, index, kind in (
        ("group-receipt", 6, "CommitGroupReceipt"),
        ("vector-validation", 10, "KnowledgeVectorValidation"),
        ("allocation-AB", 2, "EffectAllocationManifest"),
    ):
        assert examples[name]["definition"] == kind and examples[name]["schema_valid"] is True
        assert examples[name]["instance"] == d201f["correction_registry"][index]
    assert {"Coverage", "ValidationReceipt"}.isdisjoint(set(d201c) | set(d202c))
    assert "EffectAllocationManifest" in d201c
    with pytest.raises(LookupError):  # declared, but the schema registry holds no such schema
        schema_registry().lookup_uri(
            "urn:enargeia:phase2:D201:contracts:1#/$defs/EffectAllocationManifest"
        )
    assert {
        "path": "D202-contracts.json",
        "selector": "/$defs/ContentManifest,DependencyManifest",
        "use": "exact closed owner shapes",
    } in d201f["imports"]


def test_a_historical_registry_body_is_not_a_current_envelope(corpus: FixtureCorpus) -> None:
    body = corpus.record(
        "docs/design/engine-phase2/D201-fixtures.json#/registry_additions/1"
    ).body()
    assert body["body"]["contract_type"] == "AcceptedAssertionEnvelope"
    uri = "urn:enargeia:phase2:D201:contracts:1#/$defs/AcceptedAssertionEnvelope"
    entry = schema_registry().lookup_uri(uri)
    result = schema_validator().validate(
        body["body"], uri, version=entry.version, digest=entry.digest
    )
    assert not result.valid
    missing = {i.message for i in result.issues}
    assert missing == {
        "'acceptance_group_id' is a required property",
        "'record_digest' is a required property",
    }
    current = corpus.record(f"{E201}#/records/153").body()["body"]
    assert current["assertion_id"] == body["body"]["assertion_id"]  # same assertion, corrected


def test_every_reference_is_resolved_or_pinned(corpus: FixtureCorpus) -> None:
    from engine.synthetic.corpus.factory import EXPECTED_UNRESOLVED

    references = [r for rec in corpus.records for r in rec.references]
    assert len(references) == 193
    unresolved = {r.at: (r.status, r.detail) for r in references if not r.resolved}
    assert {at: s for at, (s, _) in unresolved.items()} == {
        at: s for at, (s, _) in EXPECTED_UNRESOLVED.items()
    }
    registries = Counter(r.registry for r in references if r.resolved)
    assert set(registries) == {
        "C202",
        "D201.registry_additions",
        "D201.correction_registry",
        "E201.records",
    }  # ADR-032 (B33): no E201 inner-artifact registry
    placeholders = [at for at, (_, d) in unresolved.items() if d.startswith("all-zero")]
    assert len(placeholders) == 3


def test_c202_references_verify_under_the_logical_subject_only(
    corpus: FixtureCorpus, c202_fixture: Any
) -> None:
    """B27 seam note: every C202 body the corpus resolves verifies through the codec's repaired
    ``verify_fixture_identity`` (full record, ``/artifact/digest`` excluded) and none under the
    whole record."""
    from engine.codec.producer_codecs import verify_fixture_identity

    c202 = [r for rec in corpus.records for r in rec.references if r.registry == "C202"]
    assert len(c202) >= 24
    artifacts = 0
    for resolution in c202:
        pointer = resolution.location.split("#", 1)[1]
        record = next(x for x in c202_fixture.registry if x.pointer == pointer)
        body = record.body()
        assert verify_fixture_identity(record.identity, body) == record.identity.digest
        if record.origin == "scenario_registry":  # the codec: a registry envelope's whole body
            assert "artifact" not in body
            continue
        artifacts += 1
        assert fixture_python_json_ascii_sha256(body) != record.identity.digest
        stripped = copy.deepcopy(body)
        stripped["artifact"]["digest"] = "0" * 64
        with pytest.raises(BindingError):
            verify_fixture_identity(record.identity, stripped)
    assert artifacts >= 24  # the 24 C202 ArtifactRefs name journey artifacts


_C202_ENVELOPE = ("id", "version", "kind", "schema_version", "digest")
_SEAM_FILES = {  # file -> committed SHA-256 (frozen design artifacts)
    "docs/design/engine-phase2/D203-execution-journey.json": (
        "87369479849f0785183b1ea5919afb1963c09ab97e13304a33ff7eefc5d35eeb"
    ),
    "docs/design/engine-phase2/E201-backend-fixture-state.json": (
        "863bd74c083ee425ef24abfbf9760d95eb54773a0e19d110e724a247e30739fe"
    ),
    "docs/design/engine-phase2/E201-journeys.json": (
        "e17fa9eb33f8879fd72d03058d1444c23f74f98b3de81cbc93d5d5ec00dc9942"
    ),
}
# C202-envelope records of those files that verify under neither subject: the E201 C6 successor
# artifacts eval-run-2, promotion-2 and activation-2 (and two copies of promotion-2). Recorded
# for the coordinator (they are not DATA00F1 corpus records and none is reached from it).
_NEITHER = {
    ("docs/design/engine-phase2/E201-backend-fixture-state.json", "/records/189/body"),
    ("docs/design/engine-phase2/E201-backend-fixture-state.json", "/records/190/body"),
    ("docs/design/engine-phase2/E201-backend-fixture-state.json", "/records/191/body"),
    (
        "docs/design/engine-phase2/E201-journeys.json",
        "/stateful_slices/2/steps/3/request/body/input",
    ),
    (
        "docs/design/engine-phase2/E201-journeys.json",
        "/stateful_schema_instance_checks/27/instance/input",
    ),
}


def _c202_records(node: Any, at: str = "") -> Any:
    if isinstance(node, dict):
        artifact = node.get("artifact")
        if isinstance(artifact, dict) and set(_C202_ENVELOPE) <= set(artifact):
            yield at, node
        for key, value in node.items():
            yield from _c202_records(value, f"{at}/{key.replace('~', '~0').replace('/', '~1')}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _c202_records(value, f"{at}/{index}")


def test_c202_records_of_the_seam_files_verify_under_the_logical_subject_not_the_whole() -> None:
    """B27 seam note, over the three named files: no C202-envelope record verifies under its
    whole body; all but the five named successors verify under the C202 logical subject."""
    from engine.codec.producer_codecs import verify_fixture_identity
    from engine.codec.refs import C202ArtifactRef

    counts: dict[str, int] = {}
    for path, sha in _SEAM_FILES.items():
        data = (REPO_ROOT / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == sha
        for at, record in _c202_records(json.loads(data)):
            artifact = record["artifact"]
            ref = C202ArtifactRef.from_json({k: artifact[k] for k in _C202_ENVELOPE})
            assert fixture_python_json_ascii_sha256(record) != ref.digest
            if (path, at) in _NEITHER:
                with pytest.raises(BindingError):
                    verify_fixture_identity(ref, record)
                continue
            assert verify_fixture_identity(ref, record) == ref.digest
            counts[path] = counts.get(path, 0) + 1
    assert sorted(counts.values()) == [20, 59, 67]


# The reason the two EffectAllocationManifest bodies carry, as the corpus records it. Pinned here
# because the text names the current schema owner: it said "f0_registry (DATA00F0 selected no
# such schema)" until the registry moved to ``engine.schemas`` (a recorded output change, ADR-090).
UNREGISTERED_REASONS = {
    "/correction_registry/2": (
        "declared type D201 EffectAllocationManifest (allocation-AB) is not registered in "
        "schema_registry (engine.schemas selects no such schema); not validated, never substituted "
        "(D-DATA00F1-2)"
    ),
    "/correction_registry/18": (
        "declared type D201 EffectAllocationManifest (native-allocation-AB) is not registered in "
        "schema_registry (engine.schemas selects no such schema); not validated, never substituted "
        "(D-DATA00F1-2)"
    ),
}


def test_an_unregistered_declared_schema_is_recorded_with_its_current_owner(
    corpus: FixtureCorpus,
) -> None:
    """The two bodies whose declared type has no registered schema are not validated, carry the
    reason naming ``schema_registry`` (the one registry) and the owed row, and every other
    unvalidated record gives another reason (D-DATA00F1-2, ADR-090)."""
    unregistered = {
        spec.selector: spec.note for spec in CORPUS if "EffectAllocationManifest" in spec.note
    }
    assert unregistered == UNREGISTERED_REASONS
    for selector in unregistered:
        record = corpus.record(f"docs/design/engine-phase2/D201-fixtures.json#{selector}")
        assert record.spec.schema is None and record.schema_result is None
    assert not any("f0_registry" in spec.note or "DATA00F0" in spec.note for spec in CORPUS)
