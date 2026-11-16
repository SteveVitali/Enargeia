"""FUND02 — exact canonical codecs, typed references and accepted digest subjects.

The sole owner of the public engine codecs (D201 sections 4.2 and 4.6, D202 section 7.5):

* ``cjson``: engine-cjson/1, the exact canonical JSON byte codec (strict parse of original
  bytes, exact numbers, canonical encoding);
* ``profiles``: the fourteen registered digest subject profiles, their owner-record subject
  projections and profile-bound ``SubjectDigest`` values;
* ``refs``: exact typed references (D201 VersionRef/NativeRef/LogicalRef/ProducerVersionRef/
  KnowledgeCut, C201 Ref/Digest, C202 ArtifactRef, the C202 port NativeRef union);
* ``values``: exact decimal/currency literals carried as JSON strings;
* ``producers``: the registered producer codecs (production-design engine-cjson/1 and the
  fixture-only declared C202 codec) and exact ref/body binding checks;
* ``conformance``: the reusable oracle over the pinned D201 codec and digest vectors.

Library entry points only: nothing here reads or writes a database, mounts an API, activates a
writer, registry, handler or source, or grants admission. Later writers consume these exact
typed contracts and the landed vector tests; no second codec path is permitted. Passing the
vectors is fixture conformance, not runtime or cross-runtime qualification (D-FUND02-2).
"""

from . import cjson, conformance, producers, profiles, refs, values
from .cjson import CODEC_ID, CodecError, Json, JsonNumber, JsonValue, canonicalize, encode, parse
from .producers import (
    ENGINE_CJSON,
    FIXTURE_PYTHON_JSON_ASCII,
    PRODUCER_CODECS,
    BindingError,
    ProducerCodec,
    fixture_python_json_ascii_sha256,
    verify_fixture_identity,
    verify_logical_artifact,
    verify_native_handle,
)
from .profiles import (
    PROFILES,
    SUBJECT_BUILDERS,
    DigestMismatchError,
    DigestProfile,
    ProfileMismatchError,
    SubjectDigest,
    SubjectError,
    digest,
    owner_digest,
    preimage,
    selected_bytes_digest,
)
from .refs import (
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
from .values import LiteralError, currency_code, decimal_literal, exact_decimal

__all__ = [
    "CODEC_ID",
    "ENGINE_CJSON",
    "FIXTURE_PYTHON_JSON_ASCII",
    "PRODUCER_CODECS",
    "PROFILES",
    "SUBJECT_BUILDERS",
    "BindingError",
    "C201Digest",
    "C201Ref",
    "C202ArtifactRef",
    "CodecError",
    "DigestMismatchError",
    "DigestProfile",
    "Json",
    "JsonNumber",
    "JsonValue",
    "KnowledgeCut",
    "LiteralError",
    "NativeRef",
    "PortNativeRef",
    "PortVersionRef",
    "ProducerCodec",
    "ProfileMismatchError",
    "RefError",
    "SubjectDigest",
    "SubjectError",
    "VersionRef",
    "canonicalize",
    "cjson",
    "conformance",
    "currency_code",
    "decimal_literal",
    "digest",
    "encode",
    "exact_decimal",
    "fixture_python_json_ascii_sha256",
    "owner_digest",
    "parse",
    "parse_logical_ref",
    "parse_port_logical_ref",
    "parse_producer_version_ref",
    "preimage",
    "producers",
    "profiles",
    "refs",
    "selected_bytes_digest",
    "values",
    "verify_fixture_identity",
    "verify_logical_artifact",
    "verify_native_handle",
]
