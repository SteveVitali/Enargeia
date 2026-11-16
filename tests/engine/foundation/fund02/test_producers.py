"""AC1/AC2: registered producer codecs and exact ref/body binding (altered type, version, body
or digest rejects; fixture identities keep their declared fixture codec)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.foundation.fund02 import producers
from engine.foundation.fund02.producers import (
    ENGINE_CJSON,
    FIXTURE_PYTHON_JSON_ASCII,
    PRODUCER_CODECS,
    BindingError,
    verify_fixture_identity,
    verify_logical_artifact,
    verify_native_handle,
)
from engine.foundation.fund02.profiles import digest
from engine.foundation.fund02.refs import C202ArtifactRef, NativeRef, PortNativeRef, VersionRef


def test_producer_codecs_are_registered_exactly(c202_contracts: Any, d201_fixtures: Any) -> None:
    assert list(PRODUCER_CODECS) == ["engine-cjson/1", "fixture-python-json-ascii/1"]
    with pytest.raises(TypeError):
        PRODUCER_CODECS["other/1"] = ENGINE_CJSON  # type: ignore[index]
    assert FIXTURE_PYTHON_JSON_ASCII.qualification == "fixture-only"
    assert ENGINE_CJSON.qualification == "production-design"
    declared = c202_contracts["x_digest_contract"]["fixture_codec"]
    assert FIXTURE_PYTHON_JSON_ASCII.definition == declared
    used = {(row["codec"], row["digest_subject"]) for row in d201_fixtures["registry_additions"]}
    assert used == {(FIXTURE_PYTHON_JSON_ASCII.id, "body")}


def test_every_fixture_registry_identity_verifies_under_its_declared_codec(
    d201_fixtures_stdlib: Any,
) -> None:
    rows = d201_fixtures_stdlib["registry_additions"]
    assert len(rows) == 21  # frozen corpus
    for row in rows:
        ref = VersionRef.from_json(row["ref"])
        assert verify_fixture_identity(ref, row["body"]) == ref.digest
        # The two encodings are never claimed to match.
        if isinstance(row["body"], dict):
            assert digest("logical-artifact/1", {"artifact": {}, **row["body"]}).hex != ref.digest
        altered = copy.deepcopy(row["body"])
        if isinstance(altered, dict) and altered:
            altered[sorted(altered)[0]] = "altered"
            with pytest.raises(BindingError):
                verify_fixture_identity(ref, altered)
    with pytest.raises(BindingError):
        producers.fixture_python_json_ascii_sha256({"x": float("nan")})


def _first_artifact(examples: dict[str, Any]) -> dict[str, Any]:
    return examples["attach-A"]


def test_logical_artifact_binding_and_its_negatives(examples: dict[str, Any]) -> None:
    body = _first_artifact(examples)
    ref = VersionRef.from_json(body["artifact"])
    assert verify_logical_artifact(ref, body).hex == ref.digest
    without_own = copy.deepcopy(body)
    del without_own["artifact"]["digest"]
    assert verify_logical_artifact(ref, without_own).hex == ref.digest
    altered_refs = [
        VersionRef("NativeHandlePlan", ref.id, ref.version, ref.digest),
        VersionRef(ref.kind, "attach-B", ref.version, ref.digest),
        VersionRef(ref.kind, ref.id, "2", ref.digest),
        VersionRef(ref.kind, ref.id, ref.version, "0" * 64),
    ]
    for altered in altered_refs:
        with pytest.raises(BindingError):
            verify_logical_artifact(altered, body)
    changed_body = copy.deepcopy(body)
    changed_body["accepted_at_commit"]["sequence"] = 2
    with pytest.raises(BindingError):
        verify_logical_artifact(ref, changed_body)
    disagreeing = copy.deepcopy(body)
    disagreeing["artifact"]["digest"] = "1" * 64
    with pytest.raises(BindingError):
        verify_logical_artifact(ref, disagreeing)


def test_native_handle_binding_and_its_negatives(d201_fixtures: Any) -> None:
    row = d201_fixtures["native_trace"]["validated_record_rows"][0]
    body, stored = row["body"], row["body_sha256"]
    ref = NativeRef("D201.SourceRecordHandleV2", body["id"])
    assert verify_native_handle(ref, body, stored).hex == stored
    for bad_ref in (
        NativeRef("F3.SourceRecordHandle", body["id"]),
        PortNativeRef("F3.SourceRecordHandle", body["id"]),
        NativeRef("D201.SourceRecordHandleV2", "source-record-licence-L001"),
    ):
        with pytest.raises(BindingError):
            verify_native_handle(bad_ref, body, stored)
    changed = copy.deepcopy(body)
    changed["native_key_values"] = ["0008"]
    with pytest.raises(BindingError):
        verify_native_handle(ref, changed, stored)
    with pytest.raises(BindingError):
        verify_native_handle(ref, body, "0" * 64)


def test_fixture_identity_accepts_a_c202_artifact_ref() -> None:
    body = {"program": "synthetic", "n": 1, "x": 1.5}
    hex_digest = producers.fixture_python_json_ascii_sha256(body)
    ref = C202ArtifactRef("program-1", "1", "SemanticProgram", "1", hex_digest)
    assert verify_fixture_identity(ref, body) == hex_digest
    with pytest.raises(BindingError):
        verify_fixture_identity(ref, {**body, "n": 2})
