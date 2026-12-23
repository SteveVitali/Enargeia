"""The native-contract decoders accept exactly their pinned C201 definitions.

The member tuples and every enum are re-derived from the pinned C201 and E201 contracts; each
accepted or refused document is also judged by the one schema validator over an extended registry
(an independent oracle), and the decoder agrees with it. The three selected C201 review
correction instances keep their declared validity: native preservation is accepted and a
canonical predicate preload is refused (AC2). AC-AUTH: every body interpreted here is one of these
exact definitions. ADR-150 §2.
"""

from __future__ import annotations

import copy
import json
import re
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.native_contracts import (
    CAPABILITY_MEMBERS,
    CAPABILITY_NAMES,
    CAPABILITY_STATUSES,
    DRIFT_CLASSES,
    FIELD_MEMBERS,
    KEY_ROLES,
    KEY_SEMANTICS,
    NATIVE_SCHEMA_MEMBERS,
    PLATFORMS,
    PRESERVATION_MEMBERS,
    PROBE_CLASSES,
    STREAM_CONTRACT_MEMBERS,
    TEST_VERDICTS,
    USE_EVALUATION_REF_MEMBERS,
    ContractShapeError,
    capability_problems,
    decode_native_schema,
    decode_preservation_profile,
    decode_stream_contract,
)
from engine.workbench.native_contracts.owner import (
    CASE_MEMBERS,
    CONNECTOR_MEMBERS,
    MANIFEST_MEMBERS,
    PROBE_MEMBERS,
)
from tests.engine.native_contracts.support import (
    c201_defs,
    c201_document,
    e201_defs,
    enum,
    members,
    oracle_valid,
)
from tests.support.native_contracts import ContractWorld, contract_world, schema_field

C201_URI = re.compile(r"urn:enargeia:phase2:c201:candidate:1#/\$defs/(\w+)")


def test_the_member_sets_and_enums_are_the_pinned_contracts() -> None:
    c201, e201 = c201_defs(), e201_defs()
    assert members(c201, "StreamContract") == STREAM_CONTRACT_MEMBERS
    assert members(c201, "Capability") == CAPABILITY_MEMBERS
    assert members(c201, "NativeSchemaRevision") == NATIVE_SCHEMA_MEMBERS
    assert members(c201, "NativeSchemaField") == FIELD_MEMBERS
    assert members(c201, "NativePreservationProfile") == PRESERVATION_MEMBERS
    assert members(c201, "UseEvaluationRef") == USE_EVALUATION_REF_MEMBERS
    assert enum(c201, "Capability", "name") == CAPABILITY_NAMES
    assert enum(c201, "Capability", "status") == CAPABILITY_STATUSES
    assert enum(c201, "NativeSchemaRevision", "drift_class") == DRIFT_CLASSES
    assert enum(c201, "NativeSchemaField", "key_role") == KEY_ROLES
    assert enum(c201, "NativePreservationProfile", "key_semantics") == KEY_SEMANTICS
    assert members(e201, "ConnectorDraft") == CONNECTOR_MEMBERS
    assert members(e201, "CapabilityProbeDraft") == PROBE_MEMBERS
    assert members(e201, "ConnectorTestManifest") == MANIFEST_MEMBERS
    case = e201["ConnectorTestManifest"]["properties"]["cases"]["items"]
    assert tuple(case["properties"]) == CASE_MEMBERS
    assert tuple(case["properties"]["expected_verdict"]["enum"]) == TEST_VERDICTS
    assert tuple(e201["ConnectorDraft"]["properties"]["platform"]["enum"]) == PLATFORMS
    assert tuple(e201["CapabilityProbeDraft"]["properties"]["probe_class"]["enum"]) == PROBE_CLASSES
    # The E201 drafts claim C201 capabilities by the candidate URI, not a local copy.
    claims = e201["ConnectorDraft"]["properties"]["claimed_capabilities"]["items"]["$ref"]
    assert claims == "urn:enargeia:phase2:c201:candidate:1#/$defs/Capability"


def _mutations(base: dict[str, Any], extra: dict[str, Any]) -> list[Any]:
    cases: list[Any] = [pytest.param(base, id="valid")]

    def mutate(label: str, change: Any) -> None:
        body = copy.deepcopy(base)
        change(body)
        cases.append(pytest.param(body, id=label))

    for name in list(base):
        mutate(f"missing-{name}", lambda b, n=name: b.pop(n))
    mutate("extra", lambda b: b.update(extra=1))
    for label, change in extra.items():
        mutate(label, change)
    return cases


def _stream() -> dict[str, Any]:
    return contract_world(datetime(2030, 1, 1, tzinfo=UTC)).stream_contract()


def _stream_cases() -> list[Any]:
    def capability(change: Any) -> Any:
        return lambda b: change(b["capabilities"][0])

    return _mutations(
        _stream(),
        {
            "namespace-empty": lambda b: b.update(native_namespace=""),
            "namespace-too-long": lambda b: b.update(native_namespace="n" * 513),
            "epoch-number": lambda b: b.update(source_epoch=1),
            "digest-upper": lambda b: b["schema_ref"]["digest"].update(hex="A" * 64),
            "digest-subject": lambda b: b["parser_ref"]["digest"].update(subject="other"),
            "capability-name": capability(lambda c: c.update(name="crawl")),
            "capability-status": capability(lambda c: c.update(status="active")),
            "capability-api-null": capability(lambda c: c.update(api_version=None)),
            "capability-api-empty": capability(lambda c: c.update(api_version="")),
            "capability-extra": capability(lambda c: c.update(extra=True)),
            "capability-expires-number": capability(lambda c: c.update(expires_at=3)),
            "evidence-kind": capability(lambda c: c["evidence_refs"][0].update(kind="guess")),
            "policy-owner": lambda b: b["policy_evaluation"].update(contract_owner="F2"),
            "policy-extra": lambda b: b["policy_evaluation"].update(version="1"),
            "keys-number": lambda b: b.update(key_selectors=[1]),
            "claims-empty-text": lambda b: b.update(allowed_claims=[""]),
            "services-object": lambda b: b.update(service_refs={}),
        },
    )


@pytest.mark.parametrize("document", _stream_cases())
def test_the_stream_decoder_agrees_with_the_oracle(document: dict[str, Any]) -> None:
    """A ``StreamContract`` is accepted exactly when the one validator accepts it."""
    expected = oracle_valid(document, "StreamContract")
    try:
        decode_stream_contract(document)
    except ContractShapeError as error:
        assert not expected and error.problems
    else:
        assert expected


def _schema_cases() -> list[Any]:
    base = {
        "envelope": _stream()["envelope"],
        "ref": {
            "kind": "native_schema_revision",
            "id": "client",
            "version": "1",
            "digest": {"algorithm": "sha256", "hex": "a" * 64, "subject": "schema"},
        },
        "stream_id": "acquisition-stream-1",
        "source_epoch": "e1",
        "declared_schema_refs": [],
        "observation_refs": [],
        "fields": [schema_field("PERMIT_NUM", key_role="candidate")],
        "drift_class": "unknown",
        "affected_contract_refs": [],
    }

    def field(change: Any) -> Any:
        return lambda b: change(b["fields"][0])

    return _mutations(
        base,
        {
            "drift": lambda b: b.update(drift_class="minor"),
            "field-extra": field(lambda f: f.update(meaning="permit")),
            "field-missing": field(lambda f: f.pop("missingness_states")),
            "field-key-role": field(lambda f: f.update(key_role="primary")),
            "field-required-number": field(lambda f: f.update(required_for_contract=1)),
            "field-units-text": field(lambda f: f.update(units_claim="metres")),
            "field-declared-empty": field(lambda f: f.update(declared_type="")),
            "field-observed-null": field(lambda f: f.update(observed_types=None)),
            "stream-empty": lambda b: b.update(stream_id=""),
        },
    )


@pytest.mark.parametrize("document", _schema_cases())
def test_the_native_schema_decoder_agrees_with_the_oracle(document: dict[str, Any]) -> None:
    """A ``NativeSchemaRevision`` is accepted exactly when the one validator accepts it."""
    expected = oracle_valid(document, "NativeSchemaRevision")
    try:
        decode_native_schema(document)
    except ContractShapeError as error:
        assert not expected and error.problems
    else:
        assert expected


def _correction(selector_id: str) -> dict[str, Any]:
    found = next(c for c in c201_document()["x_review_correction_instances"]
                 if c["id"] == selector_id)  # fmt: skip
    assert found["schema_def"] == "NativePreservationProfile"
    return found


@pytest.mark.parametrize(
    "identifier",
    ["R2-native-preservation", "R2-no-canonical-preload", "R2-native-preservation-v2"],
)
def test_the_preservation_corrections_keep_their_declared_validity(identifier: str) -> None:
    """The selected review correction instances: native preservation without canonical
    predicates is accepted; a canonical predicate preload is refused (AC2)."""
    case = _correction(identifier)
    assert (
        oracle_valid(case["instance"], "NativePreservationProfile") is case["expected_schema_valid"]
    )
    if case["expected_schema_valid"]:
        assert decode_preservation_profile(case["instance"]) == case["instance"]
    else:
        with pytest.raises(ContractShapeError) as raised:
            decode_preservation_profile(case["instance"])
        assert ("/canonical_predicates", "canonical_semantics_refused") in {
            (p.pointer, p.code) for p in raised.value.problems
        }


@pytest.mark.parametrize(
    ("member", "value"),
    [
        pytest.param("identity_resolution_allowed", True, id="identity-resolution"),
        pytest.param("semantic_code_coercion_allowed", True, id="semantic-coercion"),
        pytest.param("purpose", "canonical_mapping", id="purpose"),
        pytest.param("preserve_literal_type_state_precision", False, id="literal-precision"),
        pytest.param("preserve_source_locator_and_clocks", False, id="locator-and-clocks"),
        pytest.param("schema_version", "2", id="schema-version"),
    ],
)
def test_a_preservation_profile_never_allows_semantics(member: str, value: Any) -> None:
    """Each preservation ``const`` is enforced (both by the decoder and the oracle)."""
    instance = copy.deepcopy(_correction("R2-native-preservation")["instance"])
    instance[member] = value
    assert not oracle_valid(instance, "NativePreservationProfile")
    with pytest.raises(ContractShapeError):
        decode_preservation_profile(instance)


def test_capability_claims_are_read_by_the_c201_definition(
    contracts_world: ContractWorld,
) -> None:
    claim = contracts_world.capability()
    assert capability_problems([claim], "/c") == ()
    assert oracle_valid(claim, "Capability")
    bad = {**claim, "status": "enabled"}
    assert not oracle_valid(bad, "Capability")
    assert [(p.pointer, p.code) for p in capability_problems([bad], "/c")] == [
        ("/c/0/status", "enum_value")
    ]
    assert [p.code for p in capability_problems([claim, claim], "/c", 1)] == ["max_items"]


# The C201 definitions the closed readers interpret: decoded here, or by the one C201 base reader
# of the source catalog (``Envelope``, ``Ref``, ``Digest``, ``EvidenceRef``, ``Id``, ``Time``).
DECODED_HERE = {"StreamContract", "Capability", "UseEvaluationRef", "NativeSchemaRevision",
                "NativeSchemaField", "NativePreservationProfile"}  # fmt: skip
DECODED_BY_THE_C201_READER = {"Envelope", "Ref", "Digest", "EvidenceRef", "Id", "Time"}


def _local_refs(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        target = node.get("$ref")
        if isinstance(target, str) and target.startswith("#/$defs/"):
            found.add(target.removeprefix("#/$defs/"))
        for value in node.values():
            found |= _local_refs(value)
    elif isinstance(node, list):
        for value in node:
            found |= _local_refs(value)
    return found


def test_the_materialized_closure_of_every_interpreted_body_is_complete() -> None:
    """AC-AUTH: the transitive ``$ref`` closure of every C201 definition these decoders
    interpret is exactly the definitions decoded here or by the one C201 base reader (nothing is
    summarized or left unread), and the E201 drafts reach C201 only through ``Capability``."""
    defs = c201_defs()
    closure: set[str] = set()
    frontier = list(DECODED_HERE)
    while frontier:
        name = frontier.pop()
        if name in closure:
            continue
        closure.add(name)
        frontier += sorted(_local_refs(defs[name]))
    assert closure == DECODED_HERE | DECODED_BY_THE_C201_READER
    external: set[str] = set()
    for draft in ("ConnectorDraft", "CapabilityProbeDraft", "ConnectorTestManifest"):
        text = json.dumps(e201_defs()[draft])
        external |= {m for m in C201_URI.findall(text)}
    assert external == {"Capability"}


def test_the_closure_check_reports_a_seeded_unread_definition() -> None:
    """Seeded control: a definition outside the decoded set is reported by the walk."""
    seeded = {"$ref": "#/$defs/NativeObservationV2", "items": [{"$ref": "#/$defs/Clock"}]}
    assert _local_refs(seeded) == {"NativeObservationV2", "Clock"}
