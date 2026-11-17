"""The corpus: exact count, order, kinds, digests, schema bindings and immutability."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from engine.data.data00f1 import (
    D201F,
    E201,
    F1_DOCUMENTS,
    F1_SELECTIONS,
    FixtureError,
    FixtureFactory,
    f1_fixture,
)
from engine.foundation.fund02 import cjson


def _tampered_documents(mutate) -> tuple[dict, dict]:
    """Both views of the pinned documents with ``mutate`` applied to the plain view."""
    plain = {document: json.loads(document.bytes()) for document in F1_DOCUMENTS}
    mutate(plain)
    parsed = {
        document: cjson.parse(json.dumps(value).encode()) for document, value in plain.items()
    }
    return parsed, plain


_D201 = "urn:enargeia:phase2:D201:contracts:1"
_D202 = "urn:enargeia:engine-phase2:D202:contracts:1"

# (selector, entry kind, bound schema URI or None). Bound entries the body
# validates against — the full URI is pinned so a same-named def in the other
# document can never satisfy the expectation; ``None`` = unbound.
EXPECTED: tuple[tuple[str, str, str | None], ...] = (
    ("/records/207", "record", f"{_D201}#/$defs/CommitGroupReceipt"),
    ("/correction_registry/2", "correction", None),
    ("/records/148", "record", f"{_D202}#/$defs/ContentManifest"),
    ("/correction_registry/6", "correction", f"{_D201}#/$defs/CommitGroupReceipt"),
    ("/correction_registry/10", "correction", f"{_D201}#/$defs/KnowledgeVectorValidation"),
    ("/correction_registry/11", "correction", None),
    ("/correction_registry/12", "correction", None),
    ("/registry_additions/10", "registry-addition", None),
    ("/correction_registry/13", "correction", None),
    ("/registry_additions/16", "registry-addition", None),
    ("/correction_registry/15", "correction", None),
    ("/registry_additions/19", "registry-addition", None),
    ("/correction_registry/16", "correction", None),
    ("/registry_additions/13", "registry-addition", None),
    ("/correction_registry/14", "correction", None),
    ("/schema_examples/25/instance", "schema-example", f"{_D201}#/$defs/CommitGroupReceipt"),
    ("/correction_registry/18", "correction", None),
    ("/records/146", "record", f"{_D202}#/$defs/NormalizeResult"),
    ("/correction_registry/8", "correction", f"{_D202}#/$defs/DependencyManifest"),
    ("/records/206", "record", f"{_D201}#/$defs/CommitGroupReceipt"),
    ("/records/150", "record", None),
    ("/registry_additions/6", "registry-addition", None),
    ("/records/149", "record", f"{_D201}#/$defs/EngineReleaseManifest"),
    ("/records/208", "record", f"{_D201}#/$defs/EngineResultManifest"),
    ("/registry_additions/1", "registry-addition", f"{_D201}#/$defs/AcceptedAssertionEnvelope"),
    ("/records/153", "record", f"{_D201}#/$defs/AcceptedAssertionEnvelope"),
    ("/records/216", "record", f"{_D201}#/$defs/EngineDeliveryReceipt"),
    ("/records/174", "record", f"{_D202}#/$defs/RepairPlan"),
    ("/records/178", "record", f"{_D202}#/$defs/RepairRun"),
    ("/records/177", "record", f"{_D202}#/$defs/RepairTransition"),
)


def test_the_corpus_is_the_30_selections_in_order(corpus) -> None:
    assert len(corpus) == 30
    assert [r.selector for r in corpus] == [s.selector for s in F1_SELECTIONS]
    assert [r.selector for r in corpus] == [e[0] for e in EXPECTED]


def test_entry_kinds_and_schema_bindings(corpus) -> None:
    for record, (_, kind, uri) in zip(corpus, EXPECTED, strict=False):
        assert record.kind == kind
        if uri is None:
            assert record.schema is None, record.selector
        else:
            assert record.schema is not None, record.selector
            assert record.schema.uri == uri, record.selector


def test_every_declared_digest_is_recomputed(corpus) -> None:
    """Every declared digest verifies: records/registry-additions/schema-examples
    under ``fixture-python-json-ascii/1``, correction artifact identities under
    FUND02's ``logical-artifact/1`` profile."""
    for record in corpus:
        assert record.computed_body_digest == record.body_digest, record.selector


def test_the_only_problems_are_the_one_recorded_canonical_defect(corpus) -> None:
    """Exactly two schema-validation problems: registry_additions/1's body fails its
    named D201 AcceptedAssertionEnvelope def (missing acceptance_group_id and
    record_digest). A canonical fixture defect — recorded, never silently repaired."""
    assert not corpus.passed
    assert [p.code for p in corpus.problems] == [
        "schema-validation",
        "schema-validation",
    ]
    for problem in corpus.problems:
        assert problem.selector == "/registry_additions/1"
        assert "AcceptedAssertionEnvelope" in problem.detail
    assert "'acceptance_group_id' is a required property" in corpus.problems[0].detail
    assert "'record_digest' is a required property" in corpus.problems[1].detail


def test_require_clean_carries_every_problem(corpus) -> None:
    with pytest.raises(FixtureError) as raised:
        corpus.require_clean()
    assert raised.value.code == "not-clean"
    assert raised.value.problems == corpus.problems


def test_record_wrappers_carry_their_complete_fields(corpus) -> None:
    for record in corpus:
        if record.kind != "record":
            continue
        entry = record.entry()
        for key in ("kind", "id", "version", "schema_ref", "body", "body_sha256"):
            assert key in entry
        assert entry["body_sha256"] == record.body_digest
        identity = record.identity()
        assert identity == {
            "kind": entry["kind"],
            "id": entry["id"],
            "version": entry["version"],
            "digest": entry["body_sha256"],
        }


def test_registry_addition_metadata_is_verified(corpus) -> None:
    for record in corpus:
        if record.kind != "registry-addition":
            continue
        entry = record.entry()
        assert entry["codec"] == "fixture-python-json-ascii/1"
        assert entry["digest_subject"] == "body"
        assert entry["ref"]["digest"] == record.body_digest


def test_handles_are_mutation_resistant(corpus) -> None:
    record = corpus[0]
    body = record.body()
    body["group_id"] = "MUTATED"
    entry = record.entry()
    entry["kind"] = "MUTATED"
    identity = record.identity()
    identity["id"] = "MUTATED"
    fresh = corpus[0]
    assert fresh.body()["group_id"] == "G1"
    assert fresh.entry()["kind"] == "CommitGroupReceipt"
    assert fresh.identity()["id"] == "group-G1"
    # a second call returns an equal but independent copy
    assert record.body() == fresh.body()
    assert record.body() is not fresh.body()


def test_corpus_handles_are_immutable(corpus) -> None:
    with pytest.raises(AttributeError):
        corpus.problems = ()  # type: ignore[misc]
    with pytest.raises(AttributeError):
        corpus[0].kind = "correction"  # type: ignore[misc]


def test_wrong_source_bytes_refuse(tmp_path: Path) -> None:
    for document in F1_DOCUMENTS:
        target = tmp_path / document.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((Path.cwd() / document.path).read_bytes())
    (tmp_path / E201.path).write_bytes((tmp_path / E201.path).read_bytes() + b" ")
    with pytest.raises(FixtureError) as raised:
        FixtureFactory.load(root=tmp_path)
    assert raised.value.code == "source-digest"
    assert raised.value.problems[0].code == "source-digest"


def test_missing_source_bytes_refuse(tmp_path: Path) -> None:
    with pytest.raises(FixtureError) as raised:
        FixtureFactory.load(root=tmp_path)
    assert raised.value.code == "source-digest"
    assert all(p.code == "source-missing" for p in raised.value.problems)


def test_record_lookup_and_generation(corpus) -> None:
    record = corpus.record("/records/150")
    assert record.kind == "record"
    assert corpus.generation() is record
    with pytest.raises(FixtureError) as raised:
        corpus.record("/records/999")
    assert raised.value.code == "missing-record"


def test_owner_and_consumer_metadata_is_recorded_not_interpreted(corpus) -> None:
    """Metadata is carried verbatim; nothing in it authorizes anything."""
    record = corpus.record("/records/150")
    assert record.semantic_owner == "DATA03B"
    assert record.consumers == ("DATA06D", "DATA08")


def test_f1_fixture_convenience() -> None:
    corpus = f1_fixture()
    assert len(corpus) == 30


def test_a_changed_body_is_rejected(factory) -> None:
    """A tampered document makes digest verification and/or schema checks fail."""
    parsed, plain = _tampered_documents(
        lambda docs: docs[E201]["records"][207]["body"].update(group_id="CHANGED")
    )
    tampered = FixtureFactory(factory.registry, factory.validator, parsed, plain)
    corpus = tampered.corpus()
    record = corpus.record("/records/207")
    assert any(p.code == "body-digest" for p in record.problems)


def test_source_digests_are_computed_over_the_committed_bytes() -> None:
    for document in (E201, D201F):
        digest = hashlib.sha256(document.bytes()).hexdigest()
        assert digest == document.sha256
