"""REPAIR01B (E1-04): the C202 fixture-identity subject, the codec bounds, the AST sole-owner
guard and two decisive guards (C201Ref id length, native-handle ref type).

Oracles come from the pinned C202/D201 sources (``conftest``); no fixture or digest is edited.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from engine.foundation.fund02 import cjson, conformance
from engine.foundation.fund02.cjson import (
    MAX_NESTING_DEPTH,
    MAX_NUMERIC_TOKEN,
    CodecError,
    JsonNumber,
)
from engine.foundation.fund02.producers import (
    BindingError,
    fixture_python_json_ascii_sha256,
    verify_fixture_identity,
    verify_native_handle,
)
from engine.foundation.fund02.profiles import digest
from engine.foundation.fund02.refs import (
    ID_MAX_LENGTH,
    C201Ref,
    C202ArtifactRef,
    NativeRef,
    PortNativeRef,
    RefError,
    VersionRef,
)
from engine.semantics import sem00f
from tests.support.codec_guard import DUMPS_DIGEST_ALLOWLIST, codec_violations, needs_digest_review
from tests.support.paths import REPO_ROOT

_HEX64 = re.compile(r"[0-9a-f]{64}")
_ENVELOPE = ("id", "version", "kind", "schema_version", "digest")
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
    independent walk; it does not use the SEM00F or FUND02 record selection)."""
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


# --- AC1: verify_fixture_identity under the C202 logical subject ---------------------------


def test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope(
    c202_contracts: Any,
) -> None:
    artifacts = c202_contracts["x_review_journey"]["artifacts"]
    assert len(artifacts) == 66  # frozen C202 journey
    for row in artifacts:
        record = row["instance"]
        ref = _own_ref(record)
        assert verify_fixture_identity(ref, record) == ref.digest
        # The whole record (own digest included) is not the subject: the old behaviour.
        assert fixture_python_json_ascii_sha256(record) != ref.digest


def test_the_digest_carrying_records_split_into_identities_and_the_five_named(
    c202_contracts: Any,
) -> None:
    found = dict(_digest_carrying_records(c202_contracts))
    journey = {p for p in found if p.startswith("/x_review_journey/artifacts/")}
    assert len(journey) == 66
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


def _journey_record(c202_contracts: Any, index: int = 0) -> dict[str, Any]:
    return copy.deepcopy(c202_contracts["x_review_journey"]["artifacts"][index]["instance"])


def test_any_altered_field_envelope_member_or_own_digest_is_refused(c202_contracts: Any) -> None:
    for index in range(len(c202_contracts["x_review_journey"]["artifacts"])):
        record = _journey_record(c202_contracts, index)
        ref = _own_ref(record)
        verify_fixture_identity(ref, record)
        for key in [k for k in record if k != "artifact"]:
            changed = copy.deepcopy(record)
            changed[key] = {"altered": changed[key]}
            with pytest.raises(BindingError):
                verify_fixture_identity(ref, changed)
        for name in ("id", "version", "kind", "schema_version"):
            # the body's envelope member alone changed (the ref still names the original)
            changed = copy.deepcopy(record)
            changed["artifact"][name] = f"{changed['artifact'][name]}-x"
            with pytest.raises(BindingError, match=f"/artifact/{name}"):
                verify_fixture_identity(ref, changed)
            # the ref alone changed
            other = C202ArtifactRef(**{**ref.to_json(), name: f"{getattr(ref, name)}-x"})
            with pytest.raises(BindingError):
                verify_fixture_identity(other, record)
        changed = copy.deepcopy(record)
        changed["artifact"]["digest"] = "1" * 64
        with pytest.raises(BindingError, match="/artifact/digest"):
            verify_fixture_identity(ref, changed)
        with pytest.raises(BindingError):
            verify_fixture_identity(
                C202ArtifactRef(**{**ref.to_json(), "digest": "1" * 64}), record
            )


def test_c202_artifact_identity_is_decisive(c202_contracts: Any) -> None:
    """Replaces the tautological self-hash test: a real journey record, its subject excludes
    only ``/artifact/digest``, and no other member is excluded."""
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


def test_registry_envelopes_d201_identities_and_the_sem00f_journey_still_verify(
    c202_contracts: Any, d201_fixtures_stdlib: Any
) -> None:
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
    problems, _ = sem00f.journey_problems(copy.deepcopy(c202_contracts["x_review_journey"]))
    assert problems == []


def test_a_d201_version_ref_keeps_the_whole_body_subject(c202_contracts: Any) -> None:
    record = _journey_record(c202_contracts)
    whole = fixture_python_json_ascii_sha256(record)
    artifact = record["artifact"]
    ref = VersionRef(artifact["kind"], artifact["id"], artifact["version"], artifact["digest"])
    with pytest.raises(BindingError):
        verify_fixture_identity(ref, record)
    assert verify_fixture_identity(VersionRef(ref.kind, ref.id, ref.version, whole), record)


# --- AC2: the numeric token bound is closed under canonicalization ------------------------


def _sweep_tokens() -> Iterator[str]:
    for length in (4094, 4095, 4096):
        for sign in ("", "-"):
            room = length - len(sign)
            yield sign + "1" + "0" * (room - 2) + "1"  # the audit shape
            yield sign + "9" * room
            yield sign + "1" + "0" * (room - 1)  # trailing zeros
            yield sign + "0." + "0" * (room - 3) + "1"  # leading zeros
            yield sign + "0." + "1" * (room - 2)
            yield sign + "1." + "2" * (room - 3) + "3"
            yield sign + "1" * (room - 5) + "e+123"
            yield sign + "1" * (room - 6) + "E-4096"
            yield sign + "1." + "0" * (room - 6) + "1e99"
            yield sign + "0" * 1 + "." + "0" * (room - 4) + "e5"


def test_the_audit_token_is_refused_on_encode_not_emitted_unparseable() -> None:
    token = "1" + "0" * 4094 + "1"
    assert len(token) == MAX_NUMERIC_TOKEN
    parsed = cjson.parse(f"[{token}]".encode())
    assert parsed == [JsonNumber(False, "1" + "0" * 4094 + "1", 4095)]
    with pytest.raises(CodecError) as info:
        cjson.encode(parsed)
    assert info.value.code == "reject_numeric_token_limit"
    with pytest.raises(CodecError) as info:
        cjson.canonicalize(f"[{token}]".encode())
    assert info.value.code == "reject_numeric_token_limit"


def test_canonicalize_is_idempotent_wherever_it_succeeds_at_the_token_bound() -> None:
    refused = accepted = 0
    for token in _sweep_tokens():
        assert len(token) in (4094, 4095, 4096), token[:12]
        data = f"[{token}]".encode()
        try:
            once = cjson.canonicalize(data)
        except CodecError as exc:
            assert exc.code == "reject_numeric_token_limit"
            refused += 1
            continue
        accepted += 1
        assert cjson.canonicalize(once) == once
        assert len(once) - 2 <= MAX_NUMERIC_TOKEN
    assert refused and accepted  # the sweep crosses the bound in both directions


@pytest.mark.parametrize("length", [MAX_NUMERIC_TOKEN, MAX_NUMERIC_TOKEN + 1])
def test_encode_refuses_exactly_the_canonical_tokens_longer_than_the_bound(length: int) -> None:
    digits = "1" * (length - 3)  # "1.<digits-1>e0" has len(digits) + 3 characters
    number = JsonNumber(False, digits, 0)
    assert len(number.canonical()) == length
    if length <= MAX_NUMERIC_TOKEN:
        assert cjson.parse(cjson.encode([number])) == [number]
    else:
        for value in (number, number.as_decimal(), int("1" * (length - 2))):
            with pytest.raises(CodecError, match="reject_numeric_token_limit"):
                cjson.encode([value])


def test_codec_vectors_still_pass(d201_contracts: Any) -> None:
    assert isinstance(d201_contracts, dict)
    assert conformance.codec_vector_problems(d201_contracts["x-codec-vectors"]) == []


# --- AC2: one declared, stack-independent nesting bound -----------------------------------


def _nested(depth: int, leaf: Any = None) -> Any:
    value: Any = leaf
    for level in range(depth):
        value = [value] if level % 2 else {"k": value}
    return value


def _call_at_depth(frames: int, function: Callable[[], Any]) -> Any:
    if frames <= 0:
        return function()
    return _call_at_depth(frames - 1, function)


@pytest.mark.parametrize("frames", [0, 450, 600])
def test_a_value_at_the_bound_parses_encodes_and_digests_from_deep_callers(frames: int) -> None:
    value = _nested(MAX_NESTING_DEPTH, JsonNumber(False, "1", 0))
    data = json.dumps(_nested(MAX_NESTING_DEPTH, 1), separators=(",", ":")).encode()
    assert _call_at_depth(frames, lambda: cjson.parse(data)) == value
    encoded = _call_at_depth(frames, lambda: cjson.encode(value))
    assert encoded == cjson.canonicalize(data)
    subject = {"artifact": {}, "v": _nested(MAX_NESTING_DEPTH - 1, 1)}  # itself at the bound
    assert _call_at_depth(frames, lambda: digest("logical-artifact/1", subject)).hex


@pytest.mark.parametrize("frames", [0, 450, 600])
def test_one_level_more_is_refused_by_both_with_reject_nesting_depth(frames: int) -> None:
    for too_deep in (
        _nested(MAX_NESTING_DEPTH + 1),
        _nested(MAX_NESTING_DEPTH, []),
        _nested(MAX_NESTING_DEPTH, {}),
    ):
        data = json.dumps(too_deep).encode()
        with pytest.raises(CodecError) as info:
            _call_at_depth(frames, lambda d=data: cjson.parse(d))  # type: ignore[misc]
        assert info.value.code == "reject_nesting_depth"
        with pytest.raises(CodecError) as info:
            _call_at_depth(frames, lambda v=too_deep: cjson.encode(v))  # type: ignore[misc]
        assert info.value.code == "reject_nesting_depth"
    assert cjson.parse(b"[" * MAX_NESTING_DEPTH + b"]" * MAX_NESTING_DEPTH)
    assert cjson.parse(b'["' + b"[" * 500 + b'"]') == ["[" * 500]  # brackets in strings


def test_no_recursion_error_escapes_and_none_is_mapped() -> None:
    deep = 20_000
    with pytest.raises(CodecError, match="reject_nesting_depth"):
        cjson.parse(b"[" * deep + b"]" * deep)
    cyclic: list[Any] = []
    cyclic.append(cyclic)
    with pytest.raises(CodecError, match="reject_nesting_depth"):
        cjson.encode(cyclic)
    assert "RecursionError" not in Path(cjson.__file__).read_text(encoding="utf-8")


def _depth(value: Any) -> int:
    best, stack = 0, [(value, 0)]
    while stack:
        node, level = stack.pop()
        if isinstance(node, dict | list):
            level += 1
            best = max(best, level)
            stack.extend(
                (child, level) for child in (node.values() if isinstance(node, dict) else node)
            )
    return best


def test_the_bound_covers_every_committed_document_a_landed_consumer_parses() -> None:
    from engine.data.data00f0.sources import D202
    from engine.data.data00j0 import J0_DOCUMENTS

    paths = {
        conformance.D201_CONTRACTS_PATH,
        conformance.D201_FIXTURES_PATH,
        sem00f.C202_SOURCE.path,
        D202.path,
        *(document.path for document in J0_DOCUMENTS),
    }
    for path in sorted(paths):
        data = (REPO_ROOT / path).read_bytes()
        assert _depth(cjson.parse(data)) <= MAX_NESTING_DEPTH // 4, path  # wide headroom


# --- AC3: the AST sole-owner guard ---------------------------------------------------------

EVADING_SHAPES = {
    "split prefix": (
        'from engine.foundation.fund02 import cjson\nPREFIX = "enargeia/" + "canonical-change/2"'
    ),
    "split prefix through a name": (
        "from engine.foundation.fund02 import cjson\n"
        'D = "enargeia/"\nPREFIX = (D + "release-manifest/2\\n").encode()'
    ),
    "computed prefix": 'def prefix(p):\n    return f"enargeia/{p}\\n".encode()',
    "aliased imports": (
        "import hashlib as h\nimport json as j\n"
        "def d(x):\n    return h.sha256(j.dumps(x, sort_keys=True).encode()).hexdigest()"
    ),
    "from-imported aliases": (
        "from hashlib import sha256 as s\nfrom json import dumps as dd\n"
        "def d(x):\n    return s(dd(x, separators=(',', ':'), sort_keys=1).encode())"
    ),
    "wrapped dumps": (
        "import functools, hashlib, json\ncanonical = functools.partial(json.dumps, sort_keys=True)"
    ),
    "profile id through a variable": (
        "# fund02 import\nname, version = 'release-manifest', 2\nKIND = f'{name}/{version}'"
    ),
    "profile id through a join": 'KIND = "/".join(["logical-artifact", "1"])',
    "codec name split": 'CODEC = "engine-" + "cjson/1"',
    "profile registry key formatted": 'KEY = "x-{}-profiles".format("digest")',
}


@pytest.mark.parametrize("shape", sorted(EVADING_SHAPES))
def test_the_ast_guard_flags_shapes_that_evade_a_substring_check(shape: str) -> None:
    assert codec_violations(EVADING_SHAPES[shape], "engine/x/second_codec.py"), shape


def test_the_ast_guard_still_allows_real_consumers() -> None:
    consumers = [
        "from engine.foundation.fund02 import owner_digest\n"
        'owner_digest("repair-effect/1", record)',
        "from engine.foundation import fund02\nKIND = 'release-manifest/2'",
        "import hashlib\nhashlib.sha256(original_bytes).hexdigest()",
        "import json\njson.dumps(record)",  # an unsorted rendering without hashing
        'URN = "urn:enargeia:schema:F2:1.0.0"',
    ]
    for source in consumers:
        assert codec_violations(source, "engine/x/consumer.py") == [], source
    # Amended by ADR-024 (second audit, finding 4): these two were allowed consumers; any sorted
    # dumps (it can be hashed in another module) and a hash module with any dumps now flag.
    now_reviewed = [
        "import json\njson.dumps(record, sort_keys=True)",
        "import hashlib, json\njson.dumps(x, sort_keys=False)\nhashlib.sha256(b'')",
    ]
    for source in now_reviewed:
        assert codec_violations(source, "engine/x/consumer.py"), source


def test_the_dumps_allowlist_is_exact_and_not_stale() -> None:
    # ADR-024 adds the four modules the widened rule catches (amended from the two of ADR-022).
    assert sorted(DUMPS_DIGEST_ALLOWLIST) == [
        "engine/foundation/amend01/installer.py",
        "engine/foundation/fund01_2/definition.py",
        "engine/foundation/fund01_2/installer.py",
        "engine/foundation/fund01_2/manifest.py",
        "engine/foundation/fund02_1/artifacts.py",
        "engine/foundation/fund02_1/installer.py",
    ]
    import ast

    for relative in DUMPS_DIGEST_ALLOWLIST:
        text = (REPO_ROOT / relative).read_text(encoding="utf-8")
        assert needs_digest_review(ast.parse(text)), relative  # still needs its entry
        assert codec_violations(text, relative) == []
        assert codec_violations(text, "engine/x/copy.py"), relative  # only by its entry


# --- AC3: decisive guards (characterization; proven by removing the check) ----------------


def test_c201_ref_id_length_bound_is_exact() -> None:
    def ref(identifier: str) -> dict[str, Any]:
        return {
            "kind": "Contract",
            "id": identifier,
            "version": "1",
            "digest": {"algorithm": "sha256", "hex": "a" * 64, "subject": "contract"},
        }

    assert ID_MAX_LENGTH == 512
    assert C201Ref.from_json(ref("x" * ID_MAX_LENGTH)).id == "x" * ID_MAX_LENGTH
    with pytest.raises(RefError, match=r"id must have 1\.\.512 characters"):
        C201Ref.from_json(ref("x" * (ID_MAX_LENGTH + 1)))


def test_native_handle_type_guard_is_decisive(d201_fixtures: Any) -> None:
    row = d201_fixtures["native_trace"]["validated_record_rows"][0]
    body, stored = row["body"], row["body_sha256"]
    assert verify_native_handle(NativeRef("D201.SourceRecordHandleV2", body["id"]), body, stored)
    # Right kind and id, wrong ref type: only the ``type(ref) is not NativeRef`` guard refuses it.
    port = PortNativeRef("D201.SourceRecordHandleV2", body["id"])
    with pytest.raises(BindingError):
        verify_native_handle(port, body, stored)
    other = VersionRef("D201.SourceRecordHandleV2", body["id"], "1", stored)
    with pytest.raises(BindingError):
        verify_native_handle(other, body, stored)  # type: ignore[arg-type]
    with pytest.raises(BindingError):  # the kind check
        verify_native_handle(NativeRef("F3.SourceRecordHandle", body["id"]), body, stored)
