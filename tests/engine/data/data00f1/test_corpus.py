"""The produced corpus is exactly the companion's 30 records, from the pinned original bytes.

Assertions here are over frozen planning and design artifacts (the adopted packet and the
SHA-256-pinned design files), not living records.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from engine.data import data00f1
from engine.data.data00f0 import f0_registry, json_instance
from engine.data.data00f1 import (
    CORPUS_SELECTIONS,
    FIXTURE_DOCUMENTS,
    KEY_ORDER_RELAXED,
    NO_SOURCE_SCHEMA,
    UNREGISTERED,
    FixtureCorpus,
    corpus_problems,
)
from engine.data.data00f1.selections import D202_COMMIT_GROUP_RECEIPT_ALIAS, D202_EXAMPLE_METADATA
from engine.data.data00j0 import SchemaLookupError
from engine.data.data00j0.pointer import resolve_pointer, value_problems
from engine.foundation.fund02.producers import fixture_python_json_ascii_sha256

from .conftest import COMPANION, D201, D202, E201, PACKET, ROOT, decode, file_bytes

CONTRACTS = [f"docs/design/engine-phase2/{n}-contracts.json" for n in ("C201", "C202", "D201",
             "D202", "E201")]  # fmt: skip


def test_every_dictionary_entry_is_read_by_the_decode() -> None:
    packet = json.loads(COMPANION.read_bytes())
    roots, used = decode()
    assert used == set(packet["dictionary"])
    assert packet["proof"]["typed_value_equal"] is True
    assert roots["ticket"] == "DATA00F1" and len(roots["selections"]) == 30


def test_the_corpus_is_exactly_the_companion_in_order(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    assert corpus_problems(corpus, companion["selections"]) == []
    assert [s.key for s in CORPUS_SELECTIONS] == [
        (x["path"], x["selector"]) for x in companion["selections"]
    ]
    assert len(corpus) == len(CORPUS_SELECTIONS) == 30


def test_key_order_relaxation_is_exactly_the_reordered_companion_bodies(
    corpus: FixtureCorpus, companion: dict[str, Any]
) -> None:
    """Only the companion encoding reorders members: the original order is what is produced."""
    strict = {
        (x["path"], x["selector"])
        for record, x in zip(corpus.records, companion["selections"], strict=True)
        if value_problems(record.value(), x["body"])
    }
    assert strict == set(KEY_ORDER_RELAXED)


def test_every_record_is_the_whole_original_node(corpus: FixtureCorpus) -> None:
    views = {d.path: json.loads(file_bytes(d.path)) for d in FIXTURE_DOCUMENTS}
    for record in corpus.records:
        path, selector = record.selection.key
        node = resolve_pointer(views[path], selector)
        assert value_problems(record.value(), node) == []
        assert record.plain() == node and json.dumps(record.plain()) == json.dumps(node)
        if record.selection.form == "e201-record":
            assert list(record.plain()) == list(node)  # every wrapper member, in order


def test_pins_are_the_committed_bytes_and_the_planning_provenance() -> None:
    effective = json.loads(file_bytes("docs/build/planning/v09/effective-index.json"))
    files = {f["path"]: f for f in effective["files"]}
    closure = json.loads((PACKET / "closure.json").read_bytes())
    for document in FIXTURE_DOCUMENTS:
        assert hashlib.sha256(file_bytes(document.path)).hexdigest() == document.sha256
        if document.path in files:
            assert files[document.path]["original_sha256"] == document.sha256
    for selection in closure["selections"]:
        entry = files[selection["path"]]
        assert selection["sha256"] == entry["effective_file_sha256"]
        # an effective rewrite never touches a selected record
        for applied in entry["applied_selectors"]:
            assert not selection["selector"].startswith(applied["selector"])
            assert not applied["selector"].startswith(selection["selector"])


def test_identities_follow_each_registrys_declared_digest_rule(corpus: FixtureCorpus) -> None:
    rules = {
        "e201-record": "whole_body fixture-python-json-ascii/1",
        "d201-registry-addition": "declared fixture-python-json-ascii/1 over body",
        "d201-correction": "logical-artifact/1",
        "d202-schema-example": "logical-artifact/1",
    }
    state = json.loads(file_bytes(E201))
    assert state["codec"] == "sha256 sorted compact ASCII JSON of each body; imported native " \
        "self-envelope digest semantics unchanged"  # fmt: skip
    for record in corpus.records:
        assert record.digest_rule == rules[record.selection.form]
        value = record.plain()
        if record.selection.form == "e201-record":
            assert record.identity.digest == value["body_sha256"]
            assert fixture_python_json_ascii_sha256(value["body"]) == value["body_sha256"]
        elif record.selection.form == "d201-registry-addition":
            assert record.identity.to_json() == value["ref"]
        else:
            assert record.identity.to_json() == value["artifact"]


def test_every_declared_schema_validates_through_the_composed_registry(
    corpus: FixtureCorpus,
) -> None:
    registry = f0_registry()
    for record in corpus.records:
        target = record.selection.schema
        if target is None:
            assert record.schema_result is None
            continue
        entry = registry.require(target.uri, version=target.version, digest=target.digest)
        assert record.schema_result is not None and record.schema_result.valid
        assert (record.schema_result.schema_uri, record.schema_result.digest) == (
            entry.uri,
            entry.digest,
        )


def test_schema_bases_are_what_the_sources_declare() -> None:
    d202_contracts = json.loads(file_bytes("docs/design/engine-phase2/D202-contracts.json"))
    assert d202_contracts["$defs"]["CommitGroupReceipt"] == D202_COMMIT_GROUP_RECEIPT_ALIAS
    d201_fixtures = json.loads(file_bytes(D201))
    imports = d201_fixtures["imports"][1]
    assert imports["path"] == "D202-contracts.json" and "DependencyManifest" in imports["selector"]
    example = json.loads(file_bytes(D202))["schema_examples"][25]
    assert {k: v for k, v in example.items() if k != "instance"} == D202_EXAMPLE_METADATA


def test_missing_schemas_are_true_statements_about_the_sources(corpus: FixtureCorpus) -> None:
    defs = set()
    for path in CONTRACTS:
        defs |= set(json.loads(file_bytes(path)).get("$defs", {}))
    registered = {e.selector.rpartition("/")[2] for e in f0_registry()}
    for record in corpus.records:
        selection = record.selection
        kind = record.identity.kind
        if selection.no_schema == NO_SOURCE_SCHEMA:
            assert kind not in defs, kind
        elif selection.no_schema == UNREGISTERED:
            assert kind in json.loads(file_bytes(CONTRACTS[2]))["$defs"]
            assert kind not in registered
            with pytest.raises(SchemaLookupError):
                f0_registry().lookup_uri(f"urn:enargeia:phase2:D201:contracts:1#/$defs/{kind}")
    no_schema = {s.selector for s in CORPUS_SELECTIONS if s.schema is None}
    unregistered = {s.selector for s in CORPUS_SELECTIONS if s.no_schema == UNREGISTERED}
    assert unregistered == {"/correction_registry/2", "/correction_registry/18"}
    assert "/records/150" in no_schema


def test_e201_schema_refs_name_exactly_the_pinned_targets(corpus: FixtureCorpus) -> None:
    for record in corpus.records:
        if record.selection.form == "e201-record":
            target = record.selection.schema
            assert record.plain()["schema_ref"] == (None if target is None else target.uri)


def test_the_shared_corpus_cannot_be_corrupted_through_any_accessor(corpus: FixtureCorpus) -> None:
    shared = data00f1.load_corpus(realm="synthetic-fixture")
    node = shared.node(data00f1.E201_STATE, "/records/150")
    node["body"]["generation_id"] = "HACKED"
    record = shared.record(E201, "/records/150")
    record.subject()["generation_id"] = "HACKED"
    record.plain()["body"]["generation_id"] = "HACKED"
    assert not hasattr(shared, "document")
    again = data00f1.load_corpus(realm="synthetic-fixture")
    assert again.record(E201, "/records/150").plain()["body"]["generation_id"] == (
        "fixture-generation-1"
    )
    assert json_instance(again.node(data00f1.E201_STATE, "/records/150/body/generation_id")) == (
        "fixture-generation-1"
    )
    assert record._exact is not shared._parsed(data00f1.E201_STATE).select("/records/150")[0]


def test_missing_documents_are_a_source_error() -> None:
    with pytest.raises(data00f1.FixtureSourceError, match="source-missing"):
        data00f1.load_corpus_bytes({}, realm="synthetic-fixture")


def test_records_are_immutable_copies(corpus: FixtureCorpus) -> None:
    record = corpus.record(E201, "/records/150")
    value = record.value()
    value["body"]["generation_id"] = "changed"
    assert record.value()["body"]["generation_id"] == "fixture-generation-1"
    with pytest.raises(AttributeError):
        corpus._records = ()  # type: ignore[misc]
    with pytest.raises(LookupError):
        corpus.record(E201, "/records/0")
    assert record.qualification == data00f1.QUALIFICATION
    assert "no runtime eligibility" in record.qualification


def test_the_committed_corpus_is_cached_and_another_root_is_read_and_checked(
    tmp_path: Path,
) -> None:
    a = data00f1.load_corpus(realm="synthetic-fixture")
    assert a is data00f1.load_corpus(realm="synthetic-fixture")
    for document in FIXTURE_DOCUMENTS:
        (tmp_path / document.path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / document.path).write_bytes((ROOT / document.path).read_bytes())
    b = data00f1.load_corpus(realm="synthetic-fixture", root=tmp_path)
    assert b is not a and [r.value() for r in b.records] == [r.value() for r in a.records]
    (tmp_path / E201).write_bytes((ROOT / E201).read_bytes() + b" ")
    with pytest.raises(data00f1.FixtureSourceError, match="source-hash"):
        data00f1.load_corpus(realm="synthetic-fixture", root=tmp_path)
    (tmp_path / E201).unlink()
    with pytest.raises(data00f1.FixtureSourceError, match="source-path"):
        data00f1.load_corpus(realm="synthetic-fixture", root=tmp_path)


def test_the_corpus_loads_in_no_other_realm() -> None:
    for realm in ("production", "runtime", "", "synthetic_contract_fixture"):
        with pytest.raises(data00f1.FixtureRealmError):
            data00f1.load_corpus(realm=realm)
        with pytest.raises(data00f1.FixtureRealmError):
            data00f1.load_corpus_bytes({}, realm=realm)
    assert data00f1.load_corpus(realm="synthetic-fixture").pinned


def test_recorded_defect_candidates_are_observed_not_corrected(corpus: FixtureCorpus) -> None:
    """D-DATA00F1-3 (frozen sources): recorded for the operator, never edited to pass."""
    from engine.data.data00f0 import f0_validator, json_instance
    from engine.foundation.fund02.producers import verify_logical_artifact
    from engine.foundation.fund02.refs import VersionRef

    addition = corpus.record(D201, "/registry_additions/1")
    body = addition.plain()["body"]
    assert addition.identity.kind == "AssertionVersion"
    assert body["contract_type"] == "AcceptedAssertionEnvelope"
    result = f0_validator().validate(
        body,
        "urn:enargeia:phase2:D201:contracts:1#/$defs/AcceptedAssertionEnvelope",
        version="1",
        digest="716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13",
    )
    assert sorted(i.message for i in result.issues) == [
        "'acceptance_group_id' is a required property",
        "'record_digest' is a required property",
    ]
    plan = corpus.record(E201, "/records/174").subject()
    own = VersionRef.from_json(plan["artifact"])
    with pytest.raises(ValueError):
        verify_logical_artifact(own, plan)
    without = {k: v for k, v in json_instance(plan).items() if k != "artifact"}
    assert fixture_python_json_ascii_sha256(without) == own.digest
    transition = corpus.record(E201, "/records/177").subject()
    verify_logical_artifact(VersionRef.from_json(transition["artifact"]), transition)
