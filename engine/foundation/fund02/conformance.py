"""Reusable conformance checks over the exact D201 codec and digest vectors.

The vectors live in the accepted design sources, pinned by SHA-256 here; they are read, never
copied or edited. ``codec_vector_problems`` runs the six positive and five negative engine-cjson
cases of ``D201-contracts.json /x-codec-vectors``; ``digest_vector_problems`` runs the fourteen
``D201-fixtures.json /digest_vectors``. Both return a list of problems (empty = conformant), so
any later writer or second runtime can run the same oracle before relying on the codec. Passing
them is fixture conformance, not production, runtime or cross-runtime qualification.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from typing import Final

from . import cjson
from .cjson import CodecError, Json
from .profiles import PROFILES, SubjectError, logical_artifact_subject, preimage

D201_CONTRACTS_PATH: Final = "docs/design/engine-phase2/D201-contracts.json"
D201_CONTRACTS_SHA256: Final = "716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13"
D201_FIXTURES_PATH: Final = "docs/design/engine-phase2/D201-fixtures.json"
D201_FIXTURES_SHA256: Final = "9b7791cd6f1c7b0578692509e2c7238af73389bf275950419ae63c1772f57523"

# The one input the source gives as a recipe rather than literal text (negative case
# "numeric-token-bound"): "JSON array containing one number consisting of 4097 decimal digits".
NUMERIC_TOKEN_BOUND_RECIPE: Final = (
    "JSON array containing one number consisting of 4097 decimal digits"
)


def load_source(data: bytes, expected_sha256: str, name: str) -> Json:
    """Parse a pinned source with engine-cjson/1 after checking its exact bytes."""
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected_sha256:
        raise ValueError(f"{name}: sha256 {actual} != pinned {expected_sha256}")
    return cjson.parse(data)


def _mapping(value: Json, what: str) -> Mapping[str, Json]:
    if not isinstance(value, dict):
        raise ValueError(f"{what} is not an object")
    return value


def _text(value: Json, what: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{what} is not a string")
    return value


def negative_input(case: Mapping[str, Json]) -> bytes:
    """The exact input bytes of one negative codec case."""
    if "input_json_text" in case:
        text = case["input_json_text"]
        return _text(text, "input_json_text").encode("utf-8")
    if "input_utf8_hex" in case:
        hex_text = case["input_utf8_hex"]
        return bytes.fromhex(_text(hex_text, "input_utf8_hex"))
    if case.get("input_recipe") == NUMERIC_TOKEN_BOUND_RECIPE:
        return b"[" + b"1" * 4097 + b"]"
    raise ValueError(f"negative case {case.get('id')!r} has no recognised input")


def codec_vector_problems(x_codec_vectors: Json) -> list[str]:
    """Problems running ``/x-codec-vectors`` (positive canonical bytes/hash, negative rejects)."""
    vectors = _mapping(x_codec_vectors, "x-codec-vectors")
    problems: list[str] = []
    if vectors.get("codec") != cjson.CODEC_ID or vectors.get("digest") != "sha256":
        problems.append("x-codec-vectors does not name engine-cjson/1 + sha256")
    positive = vectors.get("positive")
    negative = vectors.get("negative")
    if not isinstance(positive, list) or not isinstance(negative, list):
        raise ValueError("x-codec-vectors needs positive and negative arrays")
    for raw in positive:
        case = _mapping(raw, "positive case")
        name = case.get("id")
        text = _text(case["input_json_text"], "input_json_text")
        try:
            value = cjson.parse(text.encode("utf-8"))
            pointer = case.get("own_digest_pointer")
            if pointer is not None:
                if pointer != "/artifact/digest":
                    problems.append(f"{name}: unregistered own-digest pointer {pointer!r}")
                    continue
                out = cjson.encode(logical_artifact_subject(value))
            else:
                out = cjson.encode(value)
        except (CodecError, SubjectError) as exc:
            problems.append(f"{name}: rejected a positive case: {exc}")
            continue
        if out != str(case["expected_preimage_utf8"]).encode("utf-8"):
            problems.append(f"{name}: canonical bytes differ from expected_preimage_utf8")
        if out.hex() != case["expected_preimage_hex"]:
            problems.append(f"{name}: canonical bytes differ from expected_preimage_hex")
        if hashlib.sha256(out).hexdigest() != case["expected_sha256"]:
            problems.append(f"{name}: sha256 differs from expected_sha256")
    for raw in negative:
        case = _mapping(raw, "negative case")
        name = case.get("id")
        try:
            cjson.parse(negative_input(case))
        except CodecError as exc:
            if exc.code != case["expected"]:
                problems.append(f"{name}: rejected as {exc.code}, expected {case['expected']}")
        else:
            problems.append(f"{name}: accepted, expected {case['expected']}")
    return problems


def digest_vector_problems(digest_vectors: Json) -> list[str]:
    """Problems running ``/digest_vectors`` (exact preimage bytes, hex and SHA-256 per profile)."""
    if not isinstance(digest_vectors, list):
        return ["digest_vectors is not an array"]
    problems: list[str] = []
    for raw in digest_vectors:
        case = _mapping(raw, "digest vector")
        name = case.get("id")
        profile_id = case.get("profile")
        if not isinstance(profile_id, str) or profile_id not in PROFILES:
            problems.append(f"{name}: unregistered profile {profile_id!r}")
            continue
        try:
            out = preimage(profile_id, case["payload"])
        except (CodecError, SubjectError) as exc:
            problems.append(f"{name}: payload rejected: {exc}")
            continue
        if out != str(case["expected_preimage_utf8"]).encode("utf-8"):
            problems.append(f"{name}: preimage differs from expected_preimage_utf8")
        if out.hex() != case["expected_preimage_hex"]:
            problems.append(f"{name}: preimage differs from expected_preimage_hex")
        if hashlib.sha256(out).hexdigest() != case["expected_sha256"]:
            problems.append(f"{name}: sha256 differs from expected_sha256")
    return problems


def relation_problems(digest_vectors: Sequence[Json]) -> list[str]:
    """Problems with the declared ``expected_relation`` between vectors ("equal X"/"different
    X"): equal relations must share the expected hash, different ones must not."""
    by_id = {
        str(case["id"]): case for case in (_mapping(raw, "digest vector") for raw in digest_vectors)
    }
    problems: list[str] = []
    for name, case in by_id.items():
        relation = case.get("expected_relation")
        if relation is None:
            continue
        relation = _text(relation, "expected_relation")
        verb, _, rest = relation.partition(" ")
        other = by_id.get(rest.split(";")[0].split(" ")[0])
        if other is None or verb not in ("equal", "different"):
            problems.append(f"{name}: unrecognised relation {relation!r}")
            continue
        same = other["expected_sha256"] == case["expected_sha256"]
        if same != (verb == "equal"):
            problems.append(f"{name}: relation {relation!r} does not hold")
    return problems
