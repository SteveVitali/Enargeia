"""Registered producer codec identities and exact reference verification.

Two codecs are registered, and they are never interchangeable:

* ``engine-cjson/1`` (``ENGINE_CJSON``): the D201 production design codec. Its conformance
  vectors are design expectations; cross-runtime arbitrary-precision qualification is still owed
  before reliance (DEFERRALS D-FUND02-2).
* ``fixture-python-json-ascii/1`` (``FIXTURE_PYTHON_JSON_ASCII``): the declared codec of accepted
  C202/D201 synthetic fixture identities (C202 ``/x_digest_contract/fixture_codec``). Its hashes
  stay fixture identities; they are never production engine-cjson hashes and the two encodings
  are never claimed to match.

C201 producer digests keep their declared ``{algorithm, hex, subject}`` (``refs.C201Digest``);
no C201 subject codec is registered here, so they are carried exactly and never recomputed. A
checked adapter may bind its own engine-cjson record to an original ref but never
rewrites that original digest.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal, NoReturn

from . import cjson
from .cjson import JsonValue
from .profiles import (
    DigestMismatchError,
    SubjectDigest,
    digest,
    logical_artifact_subject,
    native_handle_subject,
)
from .refs import C202ArtifactRef, NativeRef, VersionRef


@dataclass(frozen=True, slots=True)
class ProducerCodec:
    id: str
    qualification: Literal["production-design", "fixture-only"]
    definition: str  # verbatim normative text
    source: str  # file#pointer of that text


ENGINE_CJSON: Final = ProducerCodec(
    id=cjson.CODEC_ID,
    qualification="production-design",
    definition="engine-cjson/1 + domain-separated SHA-256",
    source="docs/design/engine-phase2/08_data_platform.md#4.2",
)
FIXTURE_PYTHON_JSON_ASCII: Final = ProducerCodec(
    id="fixture-python-json-ascii/1",
    qualification="fixture-only",
    definition=(
        "Python stdlib json.dumps(sort_keys=True,separators=(comma,colon),ensure_ascii=True,"
        "allow_nan=False), ASCII bytes, SHA256. Fixture hashes computed under this declared "
        "codec; not a claim about future production canonical-byte implementation."
    ),
    source="docs/design/engine-phase2/C202-contracts.json#/x_digest_contract/fixture_codec",
)
PRODUCER_CODECS: Final[Mapping[str, ProducerCodec]] = MappingProxyType(
    {codec.id: codec for codec in (ENGINE_CJSON, FIXTURE_PYTHON_JSON_ASCII)}
)


class BindingError(ValueError):
    """A reference does not bind the supplied body (identity, codec or digest disagree)."""


def _reject(detail: str) -> NoReturn:
    raise BindingError(detail)


def fixture_python_json_ascii_sha256(value: object) -> str:
    """SHA-256 under the declared fixture codec, over a stdlib-``json`` decoded value.

    This reproduces accepted fixture identities only. It takes the stdlib representation (the
    one those fixtures were hashed from), not engine-cjson's exact numbers.

    Refused with ``BindingError`` (ADR-024): a non-string object key (stdlib ``json`` would
    coerce ``1`` and ``True`` to the keys ``"1"`` and ``"true"``, so two different values would
    share one hash) and nesting deeper than ``cjson.MAX_NESTING_DEPTH`` containers (checked
    iteratively before encoding, so no ``RecursionError`` escapes).
    """
    _check_fixture_view(value)
    try:
        text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                          allow_nan=False)  # fmt: skip
    except (TypeError, ValueError) as exc:
        _reject(f"value is not encodable under {FIXTURE_PYTHON_JSON_ASCII.id}: {exc}")
    except RecursionError:  # only from a caller already near the interpreter limit
        _reject(f"value is too deep to encode under {FIXTURE_PYTHON_JSON_ASCII.id} here")
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _check_fixture_view(value: object) -> None:
    """Refuse non-string keys and over-deep nesting, iteratively (see the caller)."""
    stack: list[tuple[object, int]] = [(value, 0)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, dict | list | tuple):
            if depth >= cjson.MAX_NESTING_DEPTH:
                _reject(
                    f"value is nested deeper than {cjson.MAX_NESTING_DEPTH} containers "
                    f"({FIXTURE_PYTHON_JSON_ASCII.id})"
                )
            if isinstance(item, dict):
                for key, child in item.items():
                    if not isinstance(key, str):
                        _reject(
                            f"object key {key!r} is not a string ({FIXTURE_PYTHON_JSON_ASCII.id} "
                            "would coerce it)"
                        )
                    stack.append((child, depth + 1))
            else:
                stack.extend((child, depth + 1) for child in item)


def verify_fixture_identity(ref: VersionRef | C202ArtifactRef, body: object) -> str:
    """Verify an accepted fixture identity (a D201 VersionRef or a C202 ArtifactRef): ``ref.digest``
    hashes the fixture digest subject of ``body`` under the declared fixture codec.

    The subject depends on the producer:

    * a C202 ``ArtifactRef`` and a body carrying an ``artifact`` object: the C202 logical subject
      (``/x_digest_contract/logical_subject``, "Entire immutable artifact record excluding only
      artifact.digest"), i.e. the body minus only ``/artifact/digest``. The body's own
      ``/artifact`` ``id``, ``version``, ``kind`` and ``schema_version`` must equal the ref's, and
      its own ``digest``, when present, must equal ``ref.digest``;
    * a C202 ``ArtifactRef`` and a body whose ``artifact`` member is not an object: refused;
    * otherwise (a D201 ``VersionRef``, or a C202 registry-envelope body without an ``artifact``
      member): the whole body.

    ``body`` must be the stdlib-``json`` decoded view the fixture was hashed from (Python ints
    and floats), not an engine-cjson parse: the fixture codec is defined over that view. A match
    is a fixture identity, never production evidence."""
    subject = body
    label = f"{ref.kind}/{ref.id}@{ref.version}"
    if isinstance(ref, C202ArtifactRef) and isinstance(body, Mapping) and "artifact" in body:
        artifact = body["artifact"]
        if not isinstance(artifact, Mapping):  # never the whole-body fallback (ADR-023)
            _reject(f"{label}: /artifact is not an object")
        for name in ("id", "version", "kind", "schema_version"):
            if artifact.get(name) != getattr(ref, name):
                _reject(f"{label}: /artifact/{name} {artifact.get(name)!r} != ref {name}")
        if "digest" in artifact and artifact["digest"] != ref.digest:
            _reject(f"{label}: /artifact/digest disagrees with the ref digest")
        # logical_artifact_subject's shape, over the stdlib view (its floats are not JsonValue)
        subject = {**body, "artifact": {k: v for k, v in artifact.items() if k != "digest"}}
    computed = fixture_python_json_ascii_sha256(subject)
    if computed != ref.digest:
        _reject(f"{label}: fixture digest {computed} != {ref.digest}")
    return computed


def verify_logical_artifact(ref: VersionRef, body: JsonValue) -> SubjectDigest:
    """Verify that ``ref`` binds ``body`` under logical-artifact/1.

    The body's own ``/artifact`` kind, id and version must equal the ref's, its own
    ``/artifact/digest`` (when present) must equal ``ref.digest``, and the digest of the subject
    (the body minus only ``/artifact/digest``) must equal ``ref.digest``.
    """
    subject = logical_artifact_subject(body)
    artifact = subject["artifact"]
    if not isinstance(artifact, Mapping):  # logical_artifact_subject guarantees an object
        _reject("/artifact is not an object")
    for name in ("kind", "id", "version"):
        if artifact.get(name) != getattr(ref, name):
            _reject(f"/artifact/{name} {artifact.get(name)!r} != ref {name} {getattr(ref, name)!r}")
    own = body["artifact"] if isinstance(body, Mapping) else None
    if isinstance(own, Mapping) and "digest" in own and own["digest"] != ref.digest:
        _reject("/artifact/digest disagrees with the ref digest")
    try:
        return digest("logical-artifact/1", subject).verify(ref.digest)
    except DigestMismatchError as exc:
        _reject(str(exc))


NATIVE_HANDLE_KIND: Final = "D201.SourceRecordHandleV2"


def verify_native_handle(ref: NativeRef, body: JsonValue, body_sha256: str) -> SubjectDigest:
    """Verify a D201 V2 handle body against its NativeRef and stored body hash.

    The storage body hash is the native-handle/1 digest of the entire body (no field removed).
    """
    if type(ref) is not NativeRef or ref.kind != NATIVE_HANDLE_KIND:
        _reject(f"a V2 handle is referenced by a D201 NativeRef of kind {NATIVE_HANDLE_KIND}")
    record = body if isinstance(body, Mapping) else None
    if record is None or record.get("id") != ref.id:
        _reject("handle body id disagrees with the NativeRef id")
    try:
        computed = digest("native-handle/1", native_handle_subject(record))
        return computed.verify(body_sha256)
    except DigestMismatchError as exc:
        _reject(str(exc))
