"""Exact typed references (native/logical/producer) against their source definitions (FUND02
AC1)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import refs
from engine.codec.refs import (
    C201Digest,
    C201Ref,
    C202ArtifactRef,
    KnowledgeCut,
    NativeRef,
    PortNativeRef,
    PortVersionRef,
    RefError,
    VersionRef,
    parse_logical_ref,
    parse_port_logical_ref,
    parse_producer_version_ref,
)

HEX = "c14cfdc16e2726a9f530468dcb44569384a500ce0e4576023a0c5b05dc769e86"


def test_constants_equal_the_source_definitions(
    d201_contracts_stdlib: Any, c201_contracts: Any, c202_contracts: Any
) -> None:
    d201_contracts = d201_contracts_stdlib
    d201 = d201_contracts["$defs"]
    assert tuple(d201["NativeRef"]["properties"]["kind"]["enum"]) == refs.D201_NATIVE_KINDS
    assert d201["Id"] == {"type": "string", "minLength": 1, "maxLength": refs.ID_MAX_LENGTH}
    assert d201["Digest"] == {"type": "string", "pattern": "^[a-f0-9]{64}$"}
    assert d201["VersionRef"]["required"] == ["kind", "id", "version", "digest"]
    assert d201["KnowledgeCut"]["required"] == ["scope_id", "sequence"]
    assert [b["$ref"] for b in d201["LogicalRef"]["oneOf"]] == [
        "#/$defs/VersionRef",
        "#/$defs/NativeRef",
    ]
    assert [b["$ref"] for b in d201["ProducerVersionRef"]["oneOf"]] == [
        "#/$defs/VersionRef",
        "#/$defs/C201Ref",
        "#/$defs/C202ArtifactRef",
    ]
    port = c202_contracts["$defs"]["Port_D201_NativeRef"]["properties"]["kind"]["enum"]
    assert tuple(port) == refs.C202_PORT_NATIVE_KINDS
    c201 = c201_contracts["$defs"]["Digest"]["properties"]
    assert tuple(c201["algorithm"]["enum"]) == refs.C201_DIGEST_ALGORITHMS
    assert tuple(c201["subject"]["enum"]) == refs.C201_DIGEST_SUBJECTS
    assert c201_contracts["$defs"]["Ref"]["required"] == ["kind", "id", "version", "digest"]
    artifact = c202_contracts["$defs"]["ArtifactRef"]
    assert artifact["required"] == ["id", "version", "kind", "schema_version", "digest"]
    for document, schema_id in (
        (d201_contracts, refs.D201_SCHEMA_ID),
        (c201_contracts, refs.C201_SCHEMA_ID),
        (c202_contracts, refs.C202_SCHEMA_ID),
    ):
        assert document["$id"] == schema_id


def test_typed_refs_round_trip_from_the_corpus(vectors: dict[str, Any]) -> None:
    effect = vectors["proposal-stable"]["payload"]
    activation = effect["activation_refs"][0]
    assert parse_producer_version_ref(activation) == C202ArtifactRef.from_json(activation)
    assert C202ArtifactRef.from_json(activation).to_json() == activation
    plan = vectors["repair-stable"]["payload"]["plan_ref"]
    assert parse_logical_ref(plan) == VersionRef.from_json(plan)
    assert VersionRef.from_json(plan).to_json() == plan
    cut = vectors["normalization-stable"]["payload"]["base_snapshot"][0]
    assert KnowledgeCut.from_json(cut) == KnowledgeCut("A", 1)
    assert KnowledgeCut.from_json(cut).to_json() == {"scope_id": "A", "sequence": 1}


def test_the_d201_and_port_native_unions_stay_distinct() -> None:
    v2 = {"kind": "D201.SourceRecordHandleV2", "id": "source-record-permit-0007"}
    assert parse_logical_ref(v2) == NativeRef("D201.SourceRecordHandleV2", v2["id"])
    with pytest.raises(RefError):
        parse_port_logical_ref(v2)
    observation = {"kind": "C201.NativeObservationV2", "id": "native-v2-1"}
    d201, port = parse_logical_ref(observation), parse_port_logical_ref(observation)
    assert type(d201) is NativeRef and type(port) is PortNativeRef
    assert d201 != port  # the same text under two schema URIs is not one value
    assert NativeRef.SCHEMA_URI != PortNativeRef.SCHEMA_URI
    assert NativeRef.SCHEMA_URI.startswith(refs.D201_SCHEMA_ID)
    assert PortNativeRef.SCHEMA_URI.startswith(refs.C202_SCHEMA_ID)


def test_producer_version_ref_discriminates_its_three_variants() -> None:
    version = {"kind": "Program", "id": "p", "version": "1", "digest": HEX}
    c201 = {
        "kind": "NativeObservationV2",
        "id": "o",
        "version": "1",
        "digest": {"algorithm": "sha256", "hex": HEX, "subject": "original_bytes"},
    }
    c202 = {"kind": "Program", "id": "p", "version": "1", "schema_version": "1", "digest": HEX}
    assert type(parse_producer_version_ref(version)) is VersionRef
    parsed = parse_producer_version_ref(c201)
    assert isinstance(parsed, C201Ref) and parsed.digest == C201Digest(
        "sha256", HEX, "original_bytes"
    )
    assert parsed.to_json() == c201
    assert type(parse_producer_version_ref(c202)) is C202ArtifactRef
    # No variant is coerced into another: hybrids match no branch.
    hybrids = [
        dict(c201, schema_version="1"),
        dict(version, digest={"algorithm": "sha256", "hex": HEX}),
        dict(c202, digest={"algorithm": "sha256", "hex": HEX, "subject": "contract"}),
        {"kind": "Program", "id": "p", "digest": HEX},
    ]
    for hybrid in hybrids:
        with pytest.raises(RefError, match="matches no branch"):
            parse_producer_version_ref(hybrid)


@pytest.mark.parametrize(
    "mutation",
    [
        {"extra": "x"},
        {"kind": ""},
        {"id": ""},
        {"id": "x" * 513},
        {"version": 1},
        {"digest": HEX.upper()},
        {"digest": HEX[:-1]},
        {"digest": HEX + "\n"},
        {"digest": None},
        {"kind": "\ud800"},
    ],
)
def test_version_ref_negatives(mutation: dict[str, Any]) -> None:
    ref = {"kind": "Program", "id": "p", "version": "1", "digest": HEX}
    with pytest.raises(RefError):
        VersionRef.from_json(ref | mutation)
    with pytest.raises(RefError):
        parse_logical_ref(ref | mutation)


def test_missing_fields_and_non_objects_reject() -> None:
    for value in ({"kind": "Program", "id": "p", "version": "1"}, ["kind"], "ref", None):
        with pytest.raises(RefError):
            VersionRef.from_json(value)
    with pytest.raises(RefError):
        NativeRef.from_json({"kind": "C201.NativeObservationV2"})
    with pytest.raises(RefError):
        NativeRef.from_json({"kind": "C201.NativeObservationV3", "id": "o"})
    assert VersionRef.from_json({"kind": "k", "id": "x" * 512, "version": "v", "digest": HEX})


def test_c201_digest_keeps_algorithm_hex_and_subject() -> None:
    good = {"algorithm": "sha256", "hex": HEX, "subject": "selected_projection"}
    assert C201Digest.from_json(good).to_json() == good
    for bad in (
        good | {"algorithm": "sha512"},
        good | {"subject": "logical_artifact"},
        good | {"hex": "z" * 64},
        {k: v for k, v in good.items() if k != "subject"},
        good | {"extra": 1},
    ):
        with pytest.raises(RefError):
            C201Digest.from_json(bad)
    # C201's own Ref has no length cap on kind/version beyond minLength (source definition).
    long_ref = {"kind": "k" * 600, "id": "i", "version": "v" * 600, "digest": good}
    assert C201Ref.from_json(long_ref).kind == "k" * 600


def test_knowledge_cut_sequence_is_an_exact_nonnegative_integer() -> None:
    assert KnowledgeCut.from_json({"scope_id": "A", "sequence": cjson.parse(b"3.0")}).sequence == 3
    assert KnowledgeCut.from_json({"scope_id": "A", "sequence": cjson.parse(b"0")}).sequence == 0
    for bad in (-1, True, "1", None, cjson.parse(b"1.5"), cjson.parse(b"-2")):
        with pytest.raises(RefError):
            KnowledgeCut.from_json({"scope_id": "A", "sequence": bad})


def test_the_port_union_reports_its_own_schema_uris() -> None:
    plan = {"kind": "RepairPlan", "id": "p", "version": "1", "digest": HEX}
    port = parse_port_logical_ref(plan)
    assert type(port) is PortVersionRef and port.SCHEMA_URI.startswith(refs.C202_SCHEMA_ID)
    d201 = parse_logical_ref(plan)
    assert type(d201) is VersionRef and d201.SCHEMA_URI.startswith(refs.D201_SCHEMA_ID)
    assert port != d201 and port.to_json() == d201.to_json() == plan


def test_c201_ref_id_length_bound_is_exact() -> None:
    """A C201 ref id of exactly ``ID_MAX_LENGTH`` (512) characters is accepted and one more is
    refused (a decisive guard: removing the length check fails this test; ADR-022)."""

    def ref(identifier: str) -> dict[str, Any]:
        return {
            "kind": "Contract",
            "id": identifier,
            "version": "1",
            "digest": {"algorithm": "sha256", "hex": "a" * 64, "subject": "contract"},
        }

    assert refs.ID_MAX_LENGTH == 512
    assert C201Ref.from_json(ref("x" * refs.ID_MAX_LENGTH)).id == "x" * refs.ID_MAX_LENGTH
    with pytest.raises(RefError, match=r"id must have 1\.\.512 characters"):
        C201Ref.from_json(ref("x" * (refs.ID_MAX_LENGTH + 1)))
