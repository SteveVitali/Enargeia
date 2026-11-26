"""The registered digest subject profiles and their owner-record projections (FUND02 AC1).

Owner records come from the same pinned accepted fixture corpus (schema examples, traces and
registry rows); each projection must reproduce the digest the corpus records for that record.
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import digests as profiles
from engine.codec.canonical_json import JsonNumber
from engine.codec.digests import (
    PROFILES,
    SUBJECT_BUILDERS,
    DigestMismatchError,
    ProfileMismatchError,
    SubjectDigest,
    SubjectError,
    digest,
    owner_digest,
)


def subject_error(call: Any, *args: Any, **kwargs: Any) -> str:
    with pytest.raises(SubjectError) as info:
        call(*args, **kwargs)
    return info.value.code


# --- the registry is the source -------------------------------------------------------------


def test_registry_equals_x_digest_profiles(d201_contracts: Any) -> None:
    source = d201_contracts["x-digest-profiles"]
    assert list(PROFILES) == [entry["id"] for entry in source]
    for entry in source:
        registered = PROFILES[entry["id"]]
        assert registered.payload == entry["payload"]
        if entry["prefix"] is None:
            assert registered.prefix is None and registered.encoding is None
            continue
        # The contract writes the LF as the two characters backslash-n (ADR-007).
        assert entry["prefix"] == "enargeia/" + entry["id"] + "\\n"
        assert registered.prefix == entry["prefix"][:-2].encode("ascii") + b"\n"
        assert registered.encoding == "engine-cjson/1"
    first = source[0]
    assert (first["algorithm"], first["encoding"]) == ("sha256", "engine-cjson/1")


def test_every_vector_preimage_starts_with_an_actual_lf_prefix(vectors: dict[str, Any]) -> None:
    for case in vectors.values():
        expected = bytes.fromhex(case["expected_preimage_hex"])
        assert expected.startswith(f"enargeia/{case['profile']}\n".encode())
        assert b"\\n" not in expected[: len(case["profile"]) + 12]


def test_registry_is_closed_and_immutable() -> None:
    with pytest.raises(TypeError):
        PROFILES["custom/1"] = PROFILES["query-ast/1"]  # type: ignore[index]
    with pytest.raises(TypeError):
        SUBJECT_BUILDERS["custom/1"] = profiles.query_ast_subject  # type: ignore[index]
    assert subject_error(digest, "logical-artifact/2", {}) == "unregistered_profile"
    assert subject_error(owner_digest, "nope/1", {}) == "unregistered_profile"
    assert subject_error(owner_digest, "query-effect/1", {}) == "needs_direct_call"
    assert subject_error(profiles.preimage, "selected-bytes/1", {}) == "raw_bytes_profile"


# --- profile-bound digests -------------------------------------------------------------------


def test_the_same_payload_under_two_profiles_is_two_different_digests() -> None:
    payload = {"effect_key": "k", "plan_ref": "p", "root_budget_id": "r"}
    a = digest("repair-effect/1", payload)
    b = digest("query-ast/1", payload)
    assert a.hex != b.hex
    plain = hashlib.sha256(cjson.encode(payload)).hexdigest()
    assert plain not in {a.hex, b.hex}  # never a scalar alias of the bare codec hash
    with pytest.raises(ProfileMismatchError):
        a.same_subject(b)
    assert a.same_subject(SubjectDigest("repair-effect/1", a.hex))
    assert a != SubjectDigest("query-ast/1", a.hex)
    with pytest.raises(DigestMismatchError):
        a.verify(b.hex)
    assert a.verify(a.hex) is a


# --- owner-record projections reproduce the corpus digests -----------------------------------


@pytest.mark.parametrize(
    "example",
    [
        "two-scope-proposal",
        "refenced-same-effect",
        "missing-B-participant",
        "native-registration-command",
    ],
)
def test_canonical_change_hashes_exactly_the_effect(examples: dict[str, Any], example: str) -> None:
    proposal = examples[example]
    assert owner_digest("canonical-change/2", proposal).hex == proposal["fingerprint"]
    refreshed = copy.deepcopy(proposal)
    refreshed["attempt"] = {"anything": "a new fence, job and current policy"}
    refreshed["fingerprint"] = "0" * 64
    assert owner_digest("canonical-change/2", refreshed).hex == proposal["fingerprint"]


def test_canonical_change_matches_the_vector_and_group_receipt(
    examples: dict[str, Any], vectors: dict[str, Any]
) -> None:
    effect = profiles.canonical_change_subject(examples["two-scope-proposal"])
    assert effect == vectors["proposal-stable"]["payload"]
    assert (
        examples["group-receipt"]["effect_fingerprint"] == digest("canonical-change/2", effect).hex
    )


def test_canonical_change_rejects_wrong_owner_type_or_version(examples: dict[str, Any]) -> None:
    proposal = examples["two-scope-proposal"]
    for field, value in (("contract_type", "ChangeAttempt"), ("contract_version", "1")):
        changed = dict(proposal, **{field: value})
        assert subject_error(owner_digest, "canonical-change/2", changed) == "wrong_owner_type"
    no_effect = {k: v for k, v in proposal.items() if k != "effect"}
    assert subject_error(owner_digest, "canonical-change/2", no_effect) == "missing_field"


@pytest.mark.parametrize("example", ["accepted-envelope-0", "accepted-envelope-1"])
def test_accepted_envelope_semantic_then_record(examples: dict[str, Any], example: str) -> None:
    envelope = examples[example]
    assert (
        owner_digest("accepted-assertion-semantic/1", envelope).hex == envelope["semantic_digest"]
    )
    assert owner_digest("accepted-assertion-record/1", envelope).hex == envelope["record_digest"]


def test_accepted_envelope_matches_the_vectors(
    examples: dict[str, Any], vectors: dict[str, Any]
) -> None:
    envelope = examples["accepted-envelope-0"]
    semantic = profiles.accepted_assertion_semantic_subject(envelope)
    assert semantic == vectors["accepted-semantic"]["payload"]
    record = profiles.accepted_assertion_record_subject(envelope)
    assert record == vectors["accepted-record"]["payload"]
    assert (
        "record_digest" not in record and record["semantic_digest"] == envelope["semantic_digest"]
    )


def test_accepted_envelope_negatives(examples: dict[str, Any]) -> None:
    envelope = examples["accepted-envelope-0"]
    stale = dict(envelope, semantic_digest="0" * 64)
    assert subject_error(owner_digest, "accepted-assertion-record/1", stale) == (
        "stale_dependent_digest"
    )
    changed = copy.deepcopy(envelope)
    changed["proposal"]["produced_at"] = "2026-11-12T12:15:00Z"
    assert owner_digest("accepted-assertion-semantic/1", changed).hex != envelope["semantic_digest"]
    assert subject_error(owner_digest, "accepted-assertion-record/1", changed) == (
        "stale_dependent_digest"
    )
    retyped = dict(envelope, contract_type="AssertionProposalV2")
    assert subject_error(owner_digest, "accepted-assertion-semantic/1", retyped) == (
        "wrong_owner_type"
    )
    # The record subject keeps the knowledge cut / group / retention: changing them changes it.
    moved = dict(envelope, acceptance_group_id="G9")
    assert owner_digest("accepted-assertion-record/1", moved).hex != envelope["record_digest"]
    assert owner_digest("accepted-assertion-semantic/1", moved).hex == envelope["semantic_digest"]


def test_release_manifest_effect_and_record(
    examples: dict[str, Any], vectors: dict[str, Any]
) -> None:
    release = examples["two-scope-release"]
    assert owner_digest("release-manifest/2", release).hex == release["manifest_digest"]
    assert owner_digest("release-effect/2", release).hex == release["fingerprint"]
    assert (
        owner_digest("release-record/1", release).hex
        == vectors["release-record"]["expected_sha256"]
    )
    assert profiles.release_manifest_subject(release) == vectors["release-manifest"]["payload"]
    assert profiles.release_effect_subject(release) == vectors["release-effect"]["payload"]
    refenced = copy.deepcopy(release)
    refenced["publish_attempt"]["participants"][0]["fence"] = 2
    assert owner_digest("release-effect/2", refenced).hex == release["fingerprint"]
    assert (
        owner_digest("release-record/1", refenced).hex
        != vectors["release-record"]["expected_sha256"]
    )


def test_release_negatives(examples: dict[str, Any]) -> None:
    release = examples["two-scope-release"]
    for profile_id in ("release-effect/2", "release-record/1"):
        stale = dict(release, manifest_digest="f" * 64)
        assert subject_error(owner_digest, profile_id, stale) == "stale_dependent_digest"
    wrong = dict(release, fingerprint="f" * 64)
    assert subject_error(owner_digest, "release-record/1", wrong) == "stale_dependent_digest"
    retyped = dict(release, contract_type="EngineResultManifest")
    assert subject_error(owner_digest, "release-manifest/2", retyped) == "wrong_owner_type"
    partial = {k: v for k, v in release.items() if k != "compiler_ref"}
    assert subject_error(owner_digest, "release-manifest/2", partial) == "missing_field"
    no_attempt = {k: v for k, v in release.items() if k != "publish_attempt"}
    assert subject_error(owner_digest, "release-record/1", no_attempt) == "missing_field"


def test_query_effect_binds_trusted_principal_and_excludes_only_idempotency_key(
    examples: dict[str, Any], vectors: dict[str, Any]
) -> None:
    request = examples["population-query"]
    assert "idempotency_key" in request

    def fingerprint(req: Any, principal: str = "scenario-writer", tenant: Any = None) -> str:
        subject = profiles.query_effect_subject(
            principal_id=principal, tenant_id=tenant, request=req
        )
        return digest("query-effect/1", subject).hex

    expected = vectors["query-effect"]["expected_sha256"]
    assert fingerprint(request) == expected
    assert fingerprint(dict(request, idempotency_key="another-key")) == expected
    assert (
        fingerprint(dict(request, purpose="different permitted purpose"))
        == vectors["query-same-key-changed-purpose"]["expected_sha256"]
    )
    assert fingerprint(request, principal="someone-else") != expected
    assert fingerprint(request, tenant="tenant-1") != expected
    for bad in ({"principal_id": ""}, {"principal_id": "p", "tenant_id": ""}):
        args = {"principal_id": "p", "tenant_id": None, "request": request} | bad
        assert subject_error(profiles.query_effect_subject, **args) == "missing_field"
    retyped = dict(request, contract_type="QueryResult")
    assert subject_error(
        profiles.query_effect_subject, principal_id="p", tenant_id=None, request=retyped
    ) == ("wrong_owner_type")


def _normalize_request(d201_fixtures: Any, vectors: dict[str, Any]) -> dict[str, Any]:
    top = {k: v for k, v in vectors["normalization-stable"]["payload"].items()}
    top["execution_request"] = d201_fixtures["two_scope_trace"]["execution_request"]
    top.update(
        job_id="normalize-job",
        fence=1,
        cancellation_scope_id="cancel-AB",
        cancellation_generation=1,
        request_fingerprint="0" * 64,
    )
    return top


def test_normalize_effect_projection(d201_fixtures: Any, vectors: dict[str, Any]) -> None:
    request = _normalize_request(d201_fixtures, vectors)
    expected = vectors["normalization-stable"]["expected_sha256"]
    assert owner_digest("normalize-effect/1", request).hex == expected
    retry = copy.deepcopy(request)
    retry.update(job_id="normalize-job-2", fence=2, cancellation_generation=7)
    retry["execution_request"]["inference_at"] = "2026-11-12T13:00:00Z"
    retry["execution_request"]["current_control_generation"] = 99
    retry["execution_request"]["current_policy_binding"] = {"refreshed": True}
    assert owner_digest("normalize-effect/1", retry).hex == expected
    for field in sorted(request["execution_request"]):
        if field in {"inference_at", "current_control_generation", "current_policy_binding"}:
            continue
        changed = copy.deepcopy(request)
        changed["execution_request"][field] = "changed"
        assert owner_digest("normalize-effect/1", changed).hex != expected, field
    replacements = {"base_snapshot": [{"scope_id": "A", "sequence": 2}]}
    for field in ("run_id", "base_snapshot", "expected_heads", "limits", "root_budget_id"):
        changed = copy.deepcopy(request)
        changed[field] = replacements.get(field, "changed")
        assert owner_digest("normalize-effect/1", changed).hex != expected, field
        missing = {k: v for k, v in request.items() if k != field}
        assert subject_error(owner_digest, "normalize-effect/1", missing) == "missing_field"


def test_repair_effect_projection(vectors: dict[str, Any]) -> None:
    payload = vectors["repair-stable"]["payload"]
    run = dict(payload, job_id="repair-job", fence=1, state="running", transitions=[])
    expected = vectors["repair-stable"]["expected_sha256"]
    assert owner_digest("repair-effect/1", run).hex == expected
    refenced = dict(run, job_id="repair-job-2", fence=2, state="retrying")
    assert (
        owner_digest("repair-effect/1", refenced).hex == vectors["repair-retry"]["expected_sha256"]
    )
    replanned = copy.deepcopy(run)
    replanned["plan_ref"]["digest"] = "a" * 64
    assert owner_digest("repair-effect/1", replanned).hex != expected
    assert subject_error(owner_digest, "repair-effect/1", {"effect_key": "k"}) == "missing_field"


def test_native_handle_hashes_the_entire_body(d201_fixtures: Any, examples: dict[str, Any]) -> None:
    rows = d201_fixtures["native_trace"]["validated_record_rows"]
    assert len(rows) == 2
    for row in rows:
        assert row["record_type"] == "D201.SourceRecordHandleV2"
        assert owner_digest("native-handle/1", row["body"]).hex == row["body_sha256"]
    handle = examples["new-native-handle-0"]
    assert handle == rows[0]["body"]
    for field in handle:
        if field == "kind":
            continue
        trimmed = {k: v for k, v in handle.items() if k != field}
        assert owner_digest("native-handle/1", trimmed).hex != rows[0]["body_sha256"], field
    other = dict(handle, kind="F3.SourceRecordHandle")
    assert subject_error(owner_digest, "native-handle/1", other) == "wrong_owner_type"


def _artifacts(value: Any, path: str = "") -> list[tuple[str, Any]]:
    found = []
    if isinstance(value, dict):
        if isinstance(value.get("artifact"), dict) and "digest" in value["artifact"]:
            found.append((path, value))
        for key, child in value.items():
            found.extend(_artifacts(child, f"{path}/{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_artifacts(child, f"{path}/{index}"))
    return found


def test_every_logical_artifact_in_the_corpus_verifies(d201_fixtures: Any) -> None:
    found = _artifacts(d201_fixtures)
    assert len(found) >= 40  # frozen corpus: schema examples, registry, traces
    for path, body in found:
        assert owner_digest("logical-artifact/1", body).hex == body["artifact"]["digest"], path


def test_logical_artifact_removes_only_its_own_digest(d201_fixtures: Any) -> None:
    _, body = _artifacts(d201_fixtures)[0]
    subject = profiles.logical_artifact_subject(body)
    assert "digest" not in subject["artifact"]
    assert {k: v for k, v in subject.items() if k != "artifact"} == {
        k: v for k, v in body.items() if k != "artifact"
    }
    assert body["artifact"]["digest"]  # the input is not mutated
    nested = dict(body, dependency={"digest": "keep"}, digest="keep")
    nested_subject = profiles.logical_artifact_subject(nested)
    assert nested_subject["dependency"] == {"digest": "keep"} and nested_subject["digest"] == "keep"
    assert subject_error(profiles.logical_artifact_subject, {"kind": "x"}) == "missing_field"
    assert subject_error(profiles.logical_artifact_subject, {"artifact": "x"}) == "not_an_object"
    assert subject_error(profiles.logical_artifact_subject, ["artifact"]) == "not_an_object"


def _good_vector() -> list[dict[str, Any]]:
    """A fresh valid knowledge vector (no test shares a mutable one)."""
    return [{"scope_id": "A", "sequence": 2}, {"scope_id": "B", "sequence": 0}]


def test_knowledge_vector_is_verified_never_repaired() -> None:
    good = _good_vector()
    assert digest("knowledge-vector/1", profiles.knowledge_vector_subject(good)).hex
    assert owner_digest("knowledge-vector/1", good) == digest("knowledge-vector/1", good)
    assert profiles.knowledge_vector_subject([{"scope_id": "A", "sequence": cjson.parse(b"2.0")}])
    # Lexicographic by Unicode scalar value, not UTF-16 code units.
    fresh = [{"scope_id": "\U0001f600", "sequence": 1}, {"scope_id": "", "sequence": 1}]
    ordered = profiles.canonical_knowledge_vector(fresh)
    assert [cut["scope_id"] for cut in ordered] == ["", "\U0001f600"]
    assert subject_error(profiles.canonical_knowledge_vector, [good[0], good[0]]) == (
        "duplicate_scope"
    )


@pytest.mark.parametrize(
    ("vector", "code"),
    [
        pytest.param([_good_vector()[1], _good_vector()[0]], "unsorted_vector", id="unsorted"),
        pytest.param(
            [_good_vector()[0], dict(_good_vector()[0], sequence=3)],
            "duplicate_scope",
            id="duplicate-scope",
        ),
        pytest.param([{"scope_id": "A", "sequence": -1}], "invalid_knowledge_cut", id="negative"),
        pytest.param([{"scope_id": "A", "sequence": True}], "invalid_knowledge_cut", id="bool"),
        pytest.param([{"scope_id": "A", "sequence": "1"}], "invalid_knowledge_cut", id="string"),
        pytest.param(
            [{"scope_id": "A", "sequence": cjson.parse(b"1.5")}],
            "invalid_knowledge_cut",
            id="fraction",
        ),
        pytest.param(
            [{"scope_id": "A", "sequence": cjson.parse(b"-1")}],
            "invalid_knowledge_cut",
            id="exact-negative",
        ),
        pytest.param([{"scope_id": "", "sequence": 1}], "invalid_knowledge_cut", id="empty-scope"),
        pytest.param(
            [{"scope_id": "A" * 513, "sequence": 1}], "invalid_knowledge_cut", id="long-scope"
        ),
        pytest.param(
            [{"scope_id": "A", "sequence": 1, "extra": 0}],
            "invalid_knowledge_cut",
            id="extra-member",
        ),
        pytest.param({"scope_id": "A", "sequence": 1}, "not_an_array", id="not-an-array"),
    ],
)
def test_an_invalid_knowledge_vector_is_refused_not_repaired(vector: Any, code: str) -> None:
    """An invalid vector is refused with its code; the subject never repairs it."""
    assert subject_error(profiles.knowledge_vector_subject, vector) == code, vector


def test_query_ast_hashes_the_normalized_ast_as_given(examples: dict[str, Any]) -> None:
    ast = examples["population-query"]["ast"]
    assert owner_digest("query-ast/1", ast) == digest("query-ast/1", ast)
    assert subject_error(owner_digest, "query-ast/1", ["not", "an", "object"]) == "not_an_object"


def test_selected_bytes_is_plain_sha256_of_parts_in_listed_order() -> None:
    parts = [b'{"a":1}', b"\x00\xff", b""]
    combined = profiles.selected_bytes_digest(parts)
    assert combined == SubjectDigest(
        "selected-bytes/1", hashlib.sha256(b"".join(parts)).hexdigest()
    )
    assert profiles.selected_bytes_digest(list(reversed(parts))) != combined
    assert profiles.part_sha256(parts[0]) == hashlib.sha256(parts[0]).hexdigest()
    assert subject_error(profiles.selected_bytes_digest, b"abc") == "not_a_part_list"
    assert subject_error(profiles.selected_bytes_digest, ["text"]) == "not_bytes"


# --- review fixes: canonical order of embedded lists, required effect fields, bounds ---------


def test_effect_requires_every_canonical_change_effect_field(
    examples: dict[str, Any], d201_contracts_stdlib: Any
) -> None:
    required = d201_contracts_stdlib["$defs"]["CanonicalChangeEffect"]["required"]
    assert list(profiles.CANONICAL_CHANGE_EFFECT_FIELDS) == required
    proposal = examples["two-scope-proposal"]
    for field in required:
        changed = copy.deepcopy(proposal)
        del changed["effect"][field]
        assert subject_error(owner_digest, "canonical-change/2", changed) == "missing_field", field


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("owning_scope_ids", ["B", "A"], "unsorted_vector"),
        ("owning_scope_ids", ["A", "A"], "duplicate_scope"),
        ("read_scope_ids", ["B", "A"], "unsorted_vector"),
        ("input_vector", "reversed", "unsorted_vector"),
        ("input_vector", [], "invalid_vector_length"),
    ],
)
def test_effect_scope_sets_and_vector_are_verified_never_repaired(
    examples: dict[str, Any], field: str, value: Any, code: str
) -> None:
    changed = copy.deepcopy(examples["two-scope-proposal"])
    current = changed["effect"][field]
    changed["effect"][field] = list(reversed(current)) if value == "reversed" else value
    assert subject_error(owner_digest, "canonical-change/2", changed) == code


@pytest.mark.parametrize(
    ("field", "codes"),
    [
        ("scope_vector", ("unsorted_vector", "duplicate_scope")),
        ("components", ("unsorted_list", "duplicate_entry")),
    ],
)
def test_release_lists_keep_their_canonical_order(
    examples: dict[str, Any], field: str, codes: tuple[str, str]
) -> None:
    release = copy.deepcopy(examples["two-scope-release"])
    assert len(release[field]) >= 2
    release[field] = list(reversed(release[field]))
    assert subject_error(owner_digest, "release-manifest/2", release) == codes[0]
    duplicated = copy.deepcopy(examples["two-scope-release"])
    duplicated[field] = [duplicated[field][0], duplicated[field][0]]
    assert subject_error(owner_digest, "release-manifest/2", duplicated) == codes[1]


def test_normalize_base_snapshot_is_a_canonical_vector(
    d201_fixtures: Any, vectors: dict[str, Any]
) -> None:
    request = _normalize_request(d201_fixtures, vectors)
    request["base_snapshot"] = list(reversed(request["base_snapshot"]))
    assert subject_error(owner_digest, "normalize-effect/1", request) == "unsorted_vector"


def test_knowledge_vector_length_bounds(d201_contracts_stdlib: Any) -> None:
    source = d201_contracts_stdlib["$defs"]["KnowledgeVector"]
    assert (source["minItems"], source["maxItems"]) == (1, profiles.KNOWLEDGE_VECTOR_MAX)
    full = [{"scope_id": f"s{i:03d}", "sequence": 0} for i in range(256)]
    assert profiles.knowledge_vector_subject(full) is full
    over = [*full, {"scope_id": "s999", "sequence": 0}]
    for vector in ([], over):
        assert subject_error(profiles.knowledge_vector_subject, vector) == "invalid_vector_length"


def test_huge_sequence_tokens_reject_without_building_the_integer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    huge = cjson.parse(b"1e100000000")
    assert isinstance(huge, JsonNumber)

    def forbidden(self: JsonNumber) -> Any:
        raise AssertionError("the bound must reject before any integer conversion")

    # Proves the guard runs first without risking a hang if it were removed.
    monkeypatch.setattr(JsonNumber, "as_decimal", forbidden)
    vector = [{"scope_id": "A", "sequence": huge}]
    assert subject_error(profiles.knowledge_vector_subject, vector) == "invalid_knowledge_cut"
    monkeypatch.undo()
    big = [{"scope_id": "A", "sequence": 2**63}]
    assert subject_error(profiles.knowledge_vector_subject, big) == "invalid_knowledge_cut"
    edge = [{"scope_id": "A", "sequence": 2**63 - 1}]
    assert profiles.knowledge_vector_subject(edge) is edge
    near = [{"scope_id": "A", "sequence": cjson.parse(b"9.223372036854775807e18")}]
    assert profiles.knowledge_vector_subject(near) is near


def test_subject_digest_values_are_validated() -> None:
    with pytest.raises(SubjectError):
        SubjectDigest("not/registered", "0" * 64)
    for bad in ("0" * 63, "A" * 64, "0" * 64 + "\n", 12):
        with pytest.raises(SubjectError):
            SubjectDigest("query-ast/1", bad)  # type: ignore[arg-type]
