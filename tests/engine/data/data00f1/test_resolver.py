"""The reference resolver: complete-identity resolution across all five layers."""

from __future__ import annotations

import pytest

from engine.data.data00f1 import (
    RefError,
)
from engine.foundation.fund02 import cjson

# Per-selection: (resolved count, problem codes in order). These pin the fixture's
# actual reference content — including its dangling artifact refs and the D201F-form
# refs the accepted-C202 registry refuses by form — as recorded facts, never repaired.
EXPECTED: dict[str, tuple[int, list[str]]] = {
    "/records/207": (2, ["unresolved"]),
    "/correction_registry/2": (1, []),
    "/records/148": (30, ["unresolved"]),
    "/correction_registry/6": (3, []),
    "/correction_registry/10": (1, []),
    "/correction_registry/11": (3, []),
    "/correction_registry/12": (3, []),
    "/registry_additions/10": (0, []),
    "/correction_registry/13": (1, []),
    "/registry_additions/16": (0, []),
    "/correction_registry/15": (1, []),
    "/registry_additions/19": (0, []),
    "/correction_registry/16": (1, []),
    "/registry_additions/13": (0, []),
    "/correction_registry/14": (1, []),
    "/schema_examples/25/instance": (0, ["ref-digest", "unresolved", "unresolved"]),
    "/correction_registry/18": (1, []),
    "/records/146": (31, ["unresolved"]),
    "/correction_registry/8": (13, ["ref-conflict"] * 4 + ["ref-digest"] * 17),
    "/records/206": (3, []),
    "/records/150": (44, []),
    "/registry_additions/6": (0, []),
    "/records/149": (24, []),
    "/records/208": (2, ["ref-conflict", "ref-digest"]),
    "/registry_additions/1": (18, ["ref-conflict"]),
    "/records/153": (18, ["ref-conflict"]),
    "/records/216": (1, ["ref-digest", "ref-digest"]),
    "/records/174": (31, ["ref-digest"]),
    "/records/178": (2, ["ref-digest", "ref-digest"]),
    "/records/177": (1, ["ref-digest", "ref-digest"]),
}


def test_every_body_walk_matches_the_recorded_expectation(corpus, resolver) -> None:
    total_resolved = 0
    total_problems = 0
    for record in corpus:
        expected_resolved, expected_codes = EXPECTED[record.selector]
        report = resolver.check(record.body())
        assert len(report.resolved) == expected_resolved, record.selector
        assert sorted(p.code for p in report.problems) == expected_codes, record.selector
        assert report.passed == (not expected_codes)
        total_resolved += len(report.resolved)
        total_problems += len(report.problems)
    assert total_resolved == 236
    assert total_problems == 38


def test_a_versioned_ref_resolves_its_exact_body(resolver) -> None:
    resolved = resolver.resolve(
        {
            "kind": "CommitGroupReceipt",
            "id": "G2-receipt",
            "version": "1",
            "digest": "fca54188cc75f1f929f2562d481c31c2f3c43839841e063f4cf6aa66fe98fe6b",
        }
    )
    assert resolved.source == "correction"
    assert resolved.target.endswith("/correction_registry/6")
    assert resolved.body()["artifact"]["id"] == "G2-receipt"


def test_a_ref_with_a_different_digest_refuses(resolver) -> None:
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "CommitGroupReceipt",
                "id": "G2-receipt",
                "version": "1",
                "digest": "0" * 64,
            }
        )
    assert raised.value.code == "ref-digest"


def test_a_ref_with_a_different_identity_is_unresolved(resolver) -> None:
    for changed in (
        {"kind": "RepairPlan", "id": "G2-receipt", "version": "1"},
        {"kind": "CommitGroupReceipt", "id": "other", "version": "1"},
        {"kind": "CommitGroupReceipt", "id": "G2-receipt", "version": "2"},
    ):
        with pytest.raises(RefError) as raised:
            resolver.resolve({**changed, "digest": "0" * 64})
        assert raised.value.code == "unresolved", changed


def test_an_unknown_id_is_unresolved(resolver) -> None:
    with pytest.raises(RefError) as raised:
        resolver.resolve({"kind": "source_record", "id": "no-such-record"})
    assert raised.value.code == "unresolved"


def test_a_source_subject_ref_resolves_through_the_owner_native_relation(
    resolver,
) -> None:
    resolved = resolver.resolve({"kind": "source_record", "id": "source-record-permit-0007"})
    assert resolved.source == "native-row"
    assert resolved.body()["kind"] == "SourceRecordHandleV2"


def test_a_handle_kind_ref_uses_the_same_native_relation(resolver) -> None:
    resolved = resolver.resolve(
        {"kind": "D201.SourceRecordHandleV2", "id": "source-record-permit-0007"}
    )
    assert resolved.source == "native-row"


def test_an_owner_ref_resolves_in_the_injected_registry(resolver) -> None:
    resolved = resolver.resolve(
        {
            "contract_owner": "C201.NativeAcceptedBatchV2",
            "id": "native-batch-v2-1",
            "evidence_locator": "synthetic://native-batch-v2-1",
        }
    )
    assert resolved.source == "accepted-c202"


def test_a_scenario_addition_resolves_by_id(resolver) -> None:
    resolved = resolver.resolve({"kind": "job", "id": "fixture-job"})
    assert resolved.source == "scenario-addition"
    assert resolved.body()["state"] == "designed_unexecuted"


def test_an_e201_record_ref_resolves_by_whole_body_hash(resolver, corpus) -> None:
    record = corpus.record("/records/149")
    resolved = resolver.resolve(
        {
            "kind": "EngineReleaseManifest",
            "id": record.entry()["id"],
            "version": record.entry()["version"],
            "digest": record.body_digest,
        }
    )
    assert resolved.source == "record"
    assert resolved.target.endswith("/records/149")


def test_a_wrong_record_digest_refuses(resolver) -> None:
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "EngineReleaseManifest",
                "id": "fixture-release-1",
                "version": "1",
                "digest": "0" * 64,
            }
        )
    assert raised.value.code == "ref-digest"


def test_a_c202_ref_in_its_own_form_resolves(resolver) -> None:
    resolved = resolver.resolve(
        {
            "kind": "SemanticProgram",
            "id": "program-1",
            "version": "1",
            "schema_version": "1",
            "digest": "151b8ceabad2025190c77a810468c016ab4d4bc3cdf36660f18b208000438244",
        }
    )
    assert resolved.source == "accepted-c202"


def test_a_c202_ref_without_schema_version_conflicts(resolver) -> None:
    """The same body named in the D201F (Port_D201) form: the accepted registry
    refuses it — the ref fails to name the producer/schema completely."""
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "kind": "SemanticProgram",
                "id": "program-1",
                "version": "1",
                "digest": "151b8ceabad2025190c77a810468c016ab4d4bc3cdf36660f18b208000438244",
            }
        )
    assert raised.value.code == "ref-conflict"


def test_resolved_bodies_are_independent_copies(resolver) -> None:
    ref = {"kind": "job", "id": "fixture-job"}
    first = resolver.resolve(ref)
    first.body()["state"] = "MUTATED"
    assert resolver.resolve(ref).body()["state"] == "designed_unexecuted"


def test_the_resolver_works_without_an_injected_registry(factory, corpus) -> None:
    """Without the accepted registry, C202 refs are simply unresolved — never guessed."""
    resolver = factory.resolver()
    with pytest.raises(RefError) as raised:
        resolver.resolve(
            {
                "contract_owner": "C201.NativeAcceptedBatchV2",
                "id": "native-batch-v2-1",
                "evidence_locator": "synthetic://native-batch-v2-1",
            }
        )
    assert raised.value.code == "unresolved"
    report = resolver.check(corpus.record("/correction_registry/6").body())
    assert report.resolved


def test_a_malformed_shape_is_not_a_ref(resolver) -> None:
    with pytest.raises(RefError) as raised:
        resolver.resolve({"id": "x", "other": 1})
    assert raised.value.code == "ref-shape"


def test_resolver_walk_finds_nested_refs_with_paths(resolver, corpus) -> None:
    report = resolver.check(corpus.record("/records/150").body())
    paths = {r.path for r in report.resolved}
    assert any(p.startswith("/release_candidate/") for p in paths)


def test_resolver_indexes_are_built_from_parsed_documents(factory) -> None:
    """The resolver reads the pinned documents — never re-parses or re-loads."""
    resolver = factory.resolver()
    target = resolver.resolve({"kind": "source_record", "id": "source-record-licence-L001"})
    assert target.source == "native-row"


def test_refs_inside_bodies_are_not_treated_as_ref_nodes(resolver) -> None:
    """A {kind,id,version,digest,body:...} mapping is an envelope, not a ref."""
    report = resolver.check(
        {"outer": {"kind": "X", "id": "y", "version": "1", "digest": "0" * 64, "body": {}}}
    )
    assert report.passed
    assert not report.resolved


def test_canonical_equality_of_resolved_and_selected_bodies(resolver, corpus) -> None:
    resolved = resolver.resolve(
        {
            "kind": "ValidationReceipt",
            "id": "AB2-canonical_manifest-validated",
            "version": "1",
            "digest": corpus.record("/correction_registry/13").identity()["digest"],
        }
    )
    assert cjson.encode(resolved.body()) == cjson.encode(
        corpus.record("/correction_registry/13").body()
    )
