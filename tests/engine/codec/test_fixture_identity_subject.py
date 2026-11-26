"""The C202 fixture-identity subject: a C202 artifact record is verified as its full record under
its own envelope, and its digest covers the record without ``/artifact/digest`` (the C202 logical
subject); registry envelopes, D201 identities and bodies without an ``artifact`` member keep the
whole-body subject.

Oracles come from the pinned C202/D201 sources (``conftest``); no fixture or digest is edited.
See ADR-022, ADR-023, ADR-024 (E1-04-001).
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from engine.codec.producer_codecs import (
    BindingError,
    fixture_python_json_ascii_sha256,
    verify_fixture_identity,
)
from engine.codec.refs import C202ArtifactRef, VersionRef

_HEX64 = re.compile(r"[0-9a-f]{64}")
_ENVELOPE = ("id", "version", "kind", "schema_version", "digest")
_MEMBERS = ("id", "version", "kind", "schema_version")
JOURNEY_ARTIFACTS = 66  # the frozen C202 journey
# The digest-carrying records that are not their envelope's fixture identity under the C202
# logical subject (E1-04-001): the four schema-check instances carry the all-zero
# ``synthetic_fixture`` placeholder digest, and correction instance 6 (R1-no-self-activation,
# ``expected_valid: false``) is a designed negative that keeps the journey binding's digest.
NOT_IDENTITIES = {
    "/schema_instance_checks/2/instance",
    "/schema_instance_checks/3/instance",
    "/schema_instance_checks/7/instance",
    "/schema_instance_checks/8/instance",
    "/x_review_correction_instances/6/instance",
}


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _digest_carrying_records(node: Any, path: str = "") -> Iterator[tuple[str, dict[str, Any]]]:
    """Every object in the document whose ``/artifact/digest`` is a 64-hex string (an
    independent walk; it does not use the SEM00F or codec record selection)."""
    if isinstance(node, dict):
        artifact = node.get("artifact")
        own = artifact.get("digest") if isinstance(artifact, dict) else None
        if isinstance(own, str) and _HEX64.fullmatch(own):
            yield path, node
        for key, value in node.items():
            yield from _digest_carrying_records(value, f"{path}/{_escape(key)}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _digest_carrying_records(value, f"{path}/{index}")


def _own_ref(record: dict[str, Any]) -> C202ArtifactRef:
    return C202ArtifactRef.from_json({name: record["artifact"][name] for name in _ENVELOPE})


def _journey_record(c202_contracts: Any, index: int = 0) -> dict[str, Any]:
    return copy.deepcopy(c202_contracts["x_review_journey"]["artifacts"][index]["instance"])


# --- C202 artifact records verify under the C202 logical subject ----------------------------


def test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope(
    c202_contracts: Any,
) -> None:
    """Each of the journey's artifact records verifies as the full record under its own
    envelope, and the full record's own hash is not its digest (the subject excludes it)."""
    artifacts = c202_contracts["x_review_journey"]["artifacts"]
    assert len(artifacts) == JOURNEY_ARTIFACTS
    for row in artifacts:
        record = row["instance"]
        ref = _own_ref(record)
        assert verify_fixture_identity(ref, record) == ref.digest
        # The whole record (own digest included) is not the subject: the old behaviour.
        assert fixture_python_json_ascii_sha256(record) != ref.digest


def test_the_digest_carrying_records_split_into_identities_and_the_five_named(
    c202_contracts: Any,
) -> None:
    """Every digest-carrying record of the C202 document is a journey artifact that verifies,
    or one of the five named non-identities, which are refused."""
    found = dict(_digest_carrying_records(c202_contracts))
    journey = {p for p in found if p.startswith("/x_review_journey/artifacts/")}
    assert len(journey) == JOURNEY_ARTIFACTS
    assert set(found) >= NOT_IDENTITIES
    assert set(found) == journey | NOT_IDENTITIES  # 71: nothing else carries one
    for path, record in found.items():
        if path in NOT_IDENTITIES:
            with pytest.raises(BindingError):
                verify_fixture_identity(_own_ref(record), record)
        else:
            verify_fixture_identity(_own_ref(record), record)
    placeholders = {p for p in NOT_IDENTITIES if found[p]["artifact"]["digest"] == "0" * 64}
    assert placeholders == NOT_IDENTITIES - {"/x_review_correction_instances/6/instance"}
    correction = c202_contracts["x_review_correction_instances"][6]
    assert (correction["schema_def"], correction["expected_valid"]) == ("ActivationBinding", False)


# Each alteration yields (ref, body, match) cases that must be refused for one journey record:
# ``match`` is the pointer the refusal must name, or None when any BindingError will do.
Alteration = Callable[
    [dict[str, Any], C202ArtifactRef], Iterator[tuple[C202ArtifactRef, Any, str | None]]
]


def _a_body_member(
    record: dict[str, Any], ref: C202ArtifactRef
) -> Iterator[tuple[C202ArtifactRef, Any, str | None]]:
    for key in [k for k in record if k != "artifact"]:
        changed = copy.deepcopy(record)
        changed[key] = {"altered": changed[key]}
        yield ref, changed, None


def _a_body_envelope_member(
    record: dict[str, Any], ref: C202ArtifactRef
) -> Iterator[tuple[C202ArtifactRef, Any, str | None]]:
    for name in _MEMBERS:  # the body's envelope member alone changed (the ref names the original)
        changed = copy.deepcopy(record)
        changed["artifact"][name] = f"{changed['artifact'][name]}-x"
        yield ref, changed, f"/artifact/{name}"


def _a_ref_envelope_member(
    record: dict[str, Any], ref: C202ArtifactRef
) -> Iterator[tuple[C202ArtifactRef, Any, str | None]]:
    for name in _MEMBERS:  # the ref alone changed
        yield C202ArtifactRef(**{**ref.to_json(), name: f"{getattr(ref, name)}-x"}), record, None


def _the_body_own_digest(
    record: dict[str, Any], ref: C202ArtifactRef
) -> Iterator[tuple[C202ArtifactRef, Any, str | None]]:
    changed = copy.deepcopy(record)
    changed["artifact"]["digest"] = "1" * 64
    yield ref, changed, "/artifact/digest"


def _the_ref_digest(
    record: dict[str, Any], ref: C202ArtifactRef
) -> Iterator[tuple[C202ArtifactRef, Any, str | None]]:
    yield C202ArtifactRef(**{**ref.to_json(), "digest": "1" * 64}), record, None


@pytest.mark.parametrize(
    "alter",
    [
        pytest.param(_a_body_member, id="body-member"),
        pytest.param(_a_body_envelope_member, id="body-envelope-member"),
        pytest.param(_a_ref_envelope_member, id="ref-envelope-member"),
        pytest.param(_the_body_own_digest, id="body-own-digest"),
        pytest.param(_the_ref_digest, id="ref-digest"),
    ],
)
def test_any_altered_field_envelope_member_or_own_digest_is_refused(
    c202_contracts: Any, alter: Alteration
) -> None:
    """For every journey record, the alteration is refused, naming the altered member where the
    body's envelope or own digest changed; the unaltered record verifies."""
    for index in range(len(c202_contracts["x_review_journey"]["artifacts"])):
        record = _journey_record(c202_contracts, index)
        ref = _own_ref(record)
        verify_fixture_identity(ref, record)
        for altered_ref, body, match in alter(record, ref):
            with pytest.raises(BindingError, match=match):
                verify_fixture_identity(altered_ref, body)


def test_c202_artifact_identity_is_decisive(c202_contracts: Any) -> None:
    """A real journey record's subject excludes only ``/artifact/digest``, and no other member
    is excluded (replaces the tautological self-hash test)."""
    record = _journey_record(c202_contracts)
    ref = _own_ref(record)
    without_digest = copy.deepcopy(record)
    del without_digest["artifact"]["digest"]
    assert fixture_python_json_ascii_sha256(without_digest) == ref.digest
    assert verify_fixture_identity(ref, without_digest) == ref.digest  # SEM00F's pre-stripped form
    assert verify_fixture_identity(ref, record) == ref.digest
    without_member = copy.deepcopy(record)
    del without_member[next(k for k in record if k != "artifact")]
    with pytest.raises(BindingError):
        verify_fixture_identity(ref, without_member)
    no_envelope = {k: v for k, v in record.items() if k != "artifact"}
    with pytest.raises(BindingError):  # whole-body subject: a different hash
        verify_fixture_identity(ref, no_envelope)


@pytest.mark.parametrize("name", _MEMBERS)
def test_a_body_missing_an_envelope_member_is_refused(c202_contracts: Any, name: str) -> None:
    """A body without one envelope member is refused even when its C202 subject re-hashes to
    the ref's digest, so only the member check stands (ADR-024, finding 6; the P6 mutant)."""
    record = _journey_record(c202_contracts)
    envelope = {key: record["artifact"][key] for key in _MEMBERS}
    del record["artifact"][name]
    del record["artifact"]["digest"]
    rehashed = fixture_python_json_ascii_sha256(record)
    record["artifact"]["digest"] = rehashed
    ref = C202ArtifactRef(**envelope, digest=rehashed)
    with pytest.raises(BindingError, match=f"/artifact/{name}"):
        verify_fixture_identity(ref, record)


@pytest.mark.parametrize(
    "artifact",
    [
        pytest.param(None, id="null"),
        pytest.param(["id"], id="array"),
        pytest.param("id", id="string"),
        pytest.param(1, id="number"),
    ],
)
def test_a_non_object_artifact_member_is_refused_not_hashed_whole(
    c202_contracts: Any, artifact: object
) -> None:
    """A C202 body whose ``artifact`` member is not an object is refused; it never falls back
    to the whole-body subject (ADR-023, finding 3)."""
    record = _journey_record(c202_contracts)
    envelope = record["artifact"]
    body = {**record, "artifact": artifact}
    # A ref whose digest is the whole-body hash: the old fallback accepted exactly this.
    ref = C202ArtifactRef(
        id=envelope["id"],
        version=envelope["version"],
        kind=envelope["kind"],
        schema_version=envelope["schema_version"],
        digest=fixture_python_json_ascii_sha256(body),
    )
    with pytest.raises(BindingError, match="/artifact is not an object"):
        verify_fixture_identity(ref, body)


# --- the whole-body subject where there is no C202 artifact member -------------------------


def test_a_body_without_an_artifact_member_keeps_the_whole_body_subject() -> None:
    """A C202 ref over a body with no ``artifact`` member verifies against the whole body."""
    body = {"kind": "RegistryEnvelope", "entries": [1, 2]}
    ref = C202ArtifactRef(
        "e", "1", "RegistryEnvelope", "1.0.0", fixture_python_json_ascii_sha256(body)
    )
    assert verify_fixture_identity(ref, body) == ref.digest


def test_registry_envelopes_and_d201_identities_keep_the_whole_body_subject(
    c202_contracts: Any, d201_fixtures_stdlib: Any
) -> None:
    """The C202 scenario-registry envelopes and the D201 registry additions verify under the
    whole-body subject. The SEM00F journey's own check is in the review-journey tests."""
    registry = c202_contracts["x_review_journey"]["scenario_registry"]
    for record in registry:
        assert "artifact" not in record["body"]  # whole-body subject applies
        ref = C202ArtifactRef.from_json({name: record[name] for name in _ENVELOPE})
        assert verify_fixture_identity(ref, record["body"]) == ref.digest
    rows = d201_fixtures_stdlib["registry_additions"]
    assert len(rows) == 21
    for row in rows:
        ref = VersionRef.from_json(row["ref"])
        assert verify_fixture_identity(ref, row["body"]) == ref.digest


def test_a_d201_version_ref_keeps_the_whole_body_subject(c202_contracts: Any) -> None:
    """A D201 VersionRef over a C202 record is checked against the whole record, never the C202
    logical subject."""
    record = _journey_record(c202_contracts)
    whole = fixture_python_json_ascii_sha256(record)
    artifact = record["artifact"]
    ref = VersionRef(artifact["kind"], artifact["id"], artifact["version"], artifact["digest"])
    with pytest.raises(BindingError):
        verify_fixture_identity(ref, record)
    assert verify_fixture_identity(VersionRef(ref.kind, ref.id, ref.version, whole), record)
