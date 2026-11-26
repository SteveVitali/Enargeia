"""The engine's sole canonical codec: exact JSON, digests, typed references, pointers and pins.

The one owner of the public engine codecs (D201 sections 4.2 and 4.6, D202 section 7.5):

* ``canonical_json``: engine-cjson/1, the exact canonical JSON byte codec (strict parse of original
  bytes, exact numbers, canonical encoding);
* ``digests``: the fourteen registered digest subject profiles, their owner-record subject
  projections and profile-bound ``SubjectDigest`` values;
* ``refs``: exact typed references (D201 VersionRef/NativeRef/LogicalRef/ProducerVersionRef/
  KnowledgeCut, C201 Ref/Digest, C202 ArtifactRef, the C202 port NativeRef union);
* ``literals``: exact decimal/currency literals carried as JSON strings;
* ``producer_codecs``: the registered producer codecs (production-design engine-cjson/1 and the
  fixture-only declared C202 codec) and exact ref/body binding checks;
* ``json_pointer``: RFC 6901 pointers and the typed comparison of two views of a JSON value;
* ``pinned``: pinned JSON documents (SHA-256 of the exact bytes, then the strict parse);
* ``conformance``: the reusable oracle over the pinned D201 codec and digest vectors, and the
  owner of the D201 contracts pin.

Every public name below has this package as its one import path; the modules are internal.
``engine.codec.conformance`` is the one module imported by name, as the vector oracle.

Library entry points only: nothing here opens a file, reads or writes a database, mounts an API,
activates a writer, registry, handler or source, or grants admission. Later writers consume these
exact typed contracts and the landed vector tests; no second codec path is permitted. Passing the
vectors is fixture conformance, not runtime or cross-runtime qualification (D-FUND02-2).
"""

from .canonical_json import (
    CODEC_ID,
    MAX_NESTING_DEPTH,
    MAX_NUMERIC_TOKEN,
    CodecError,
    Json,
    JsonNumber,
    JsonValue,
    canonicalize,
    encode,
    parse,
)
from .conformance import D201_CONTRACTS_PATH, D201_CONTRACTS_SHA256
from .digests import (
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
from .json_pointer import (
    PointerError,
    escape,
    resolve_pointer,
    typed_problems,
    unescape,
    value_problems,
)
from .literals import LiteralError, currency_code, decimal_literal, exact_decimal
from .pinned import (
    PinnedJson,
    PinnedSourceError,
    load_pinned_json,
    load_pinned_views,
    require_pinned_bytes,
    sha256_problems,
)
from .producer_codecs import (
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
from .refs import (
    C201_SCHEMA_ID,
    C202_PORT_NATIVE_KINDS,
    C202_SCHEMA_ID,
    D201_SCHEMA_ID,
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

__all__ = [
    "C201_SCHEMA_ID",
    "C202_PORT_NATIVE_KINDS",
    "C202_SCHEMA_ID",
    "CODEC_ID",
    "D201_CONTRACTS_PATH",
    "D201_CONTRACTS_SHA256",
    "D201_SCHEMA_ID",
    "ENGINE_CJSON",
    "FIXTURE_PYTHON_JSON_ASCII",
    "MAX_NESTING_DEPTH",
    "MAX_NUMERIC_TOKEN",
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
    "PinnedJson",
    "PinnedSourceError",
    "PointerError",
    "PortNativeRef",
    "PortVersionRef",
    "ProducerCodec",
    "ProfileMismatchError",
    "RefError",
    "SubjectDigest",
    "SubjectError",
    "VersionRef",
    "canonicalize",
    "currency_code",
    "decimal_literal",
    "digest",
    "encode",
    "escape",
    "exact_decimal",
    "fixture_python_json_ascii_sha256",
    "load_pinned_json",
    "load_pinned_views",
    "owner_digest",
    "parse",
    "parse_logical_ref",
    "parse_port_logical_ref",
    "parse_producer_version_ref",
    "preimage",
    "require_pinned_bytes",
    "resolve_pointer",
    "selected_bytes_digest",
    "sha256_problems",
    "typed_problems",
    "unescape",
    "value_problems",
    "verify_fixture_identity",
    "verify_logical_artifact",
    "verify_native_handle",
]
