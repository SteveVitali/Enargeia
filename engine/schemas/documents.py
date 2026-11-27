"""Pinned original schema documents: exact bytes, identity (URI, version, digest) and exact parse.

A ``SchemaDocument`` is one committed design file that holds JSON Schema definitions, with the
original identity its own source declares:

* ``uri``: the document's ``$id`` (C201, C202, D201, D202). The F2 contract file carries no
  ``$id``; its URI ``urn:enargeia:schema:F2:1.0.0`` and schema root ``/design_schema`` are the ones
  the D201 ``x-imports`` entry, the J1 ``schema_catalog`` rows and the use-policy records already
  bind to that file.
* ``version``: the version token the identity carries (the last ``:`` segment of the URI; for
  F2 also its ``contract_version`` ``F2/1.0.0``). Checked against the bytes at load.
* ``sha256``: SHA-256 of the committed file bytes, the ``artifact_sha256`` convention of the J1
  and D201 schema catalogs. Nothing is re-serialized before hashing. The D201 contracts pin is
  the codec's (``engine.codec.D201_CONTRACTS_SHA256``, with its path), never repeated here. The
  D202 pin equals the planning ``effective-index.json`` ``original_sha256`` (``changed: false``)
  and the DATA00F0 ``closure.json`` provenance; a test checks both.

``SCHEMA_DOCUMENTS`` is every registered document: C201, C202, D201, F2, then D202. The pinned
loader of the sole codec checks the bytes and parses them (``load_pinned_views``: strict
canonical parse, exact numbers). The registry also keeps the stdlib view of the same bytes and
requires every *selected* body to agree with it value-for-value (``value_problems``), so no
registered body carries a number a plain ``json`` consumer would round. (Unselected parts of a
file, e.g. F2 examples with fractional numbers, are not registered and not checked.)

The files are read from the repository checkout (``engine.checkout.repository_root()``): this is
a checkout-only capability, and an installed wheel without the checkout fails to read them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import (
    C201_SCHEMA_ID,
    C202_SCHEMA_ID,
    D201_CONTRACTS_PATH,
    D201_CONTRACTS_SHA256,
    D201_SCHEMA_ID,
    CodecError,
    Json,
    PinnedSourceError,
    PointerError,
    load_pinned_views,
    resolve_pointer,
)


class SchemaSourceError(ValueError):
    """A source file, hash, parse, identity or selection is not the pinned original."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class SchemaDocument:
    """One pinned original schema document and the identity its source declares."""

    path: str  # repository-relative path of the committed file
    uri: str  # original document URI (no fragment)
    version: str  # original version token carried by the identity
    sha256: str  # SHA-256 of the committed bytes
    root: str = ""  # RFC 6901 pointer of the schema document inside the file

    def __post_init__(self) -> None:
        if not self.path or self.path.startswith("/") or ".." in self.path.split("/"):
            raise SchemaSourceError("document-path", f"{self.path!r} is not repository-relative")
        if not self.uri or "#" in self.uri:
            raise SchemaSourceError("document-uri", f"{self.uri!r} is not a fragmentless URI")
        if not self.version or not self.uri.endswith(f":{self.version}"):
            raise SchemaSourceError(
                "document-version", f"{self.uri} does not carry version {self.version!r}"
            )
        if len(self.sha256) != 64 or self.sha256.strip("0123456789abcdef"):
            raise SchemaSourceError("document-digest", f"{self.sha256!r} is not a SHA-256 hex")
        if self.root and not self.root.startswith("/"):
            raise SchemaSourceError("document-root", f"{self.root!r} is not a JSON pointer")


C201: Final = SchemaDocument(
    path="docs/design/engine-phase2/C201-contracts.json",
    uri=C201_SCHEMA_ID,
    version="1",
    sha256="c5579c0f53999666e7b9c273d8069a3a77f95d54ce975646817a22e93c1cca57",
)
C202: Final = SchemaDocument(
    path="docs/design/engine-phase2/C202-contracts.json",
    uri=C202_SCHEMA_ID,
    version="1",
    sha256="b6b6855f8fa77ab0a749b6a83e480680a294fe337c96be763352dbbc6aa89786",
)
D201: Final = SchemaDocument(
    path=D201_CONTRACTS_PATH,
    uri=D201_SCHEMA_ID,
    version="1",
    sha256=D201_CONTRACTS_SHA256,
)
F2: Final = SchemaDocument(
    path="docs/design/F2_artifacts/P01_contract.json",
    uri="urn:enargeia:schema:F2:1.0.0",
    version="1.0.0",
    sha256="03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891",
    root="/design_schema",
)
D202: Final = SchemaDocument(
    path="docs/design/engine-phase2/D202-contracts.json",
    uri="urn:enargeia:engine-phase2:D202:contracts:1",
    version="1",
    sha256="7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae",
)
# Every registered document, in registration order of first use.
SCHEMA_DOCUMENTS: Final = (C201, C202, D201, F2, D202)

# The only nested-root schema documents and the exact URI each one is registered under, by
# (repository path, schema root). A nested root has no ``$id`` of its own, so its version suffix
# alone cannot prove its identity (E1-07-001); another nested-root document needs an ADR first.
NESTED_ROOT_URIS: Final = MappingProxyType({(F2.path, F2.root): F2.uri})


def nested_root_problems(document: SchemaDocument) -> list[str]:
    """A nested-root document must be declared above, under exactly its declared URI."""
    if not document.root:
        return []
    declared = NESTED_ROOT_URIS.get((document.path, document.root))
    if declared is None:
        return [f"{document.path}{document.root}: undeclared nested schema root (needs an ADR)"]
    if document.uri != declared:
        return [
            f"{document.path}{document.root}: URI {document.uri} is not the declared {declared}"
        ]
    return []


@dataclass(frozen=True, slots=True)
class LoadedDocument:
    """Both views of one pinned document (never handed out; entries copy from them)."""

    document: SchemaDocument
    exact: Json
    plain: Any  # the stdlib ``json`` view of the same bytes


def read_document(document: SchemaDocument, root: Path | None = None) -> bytes:
    """The committed bytes of ``document`` (``load_document`` checks their hash), under ``root``
    (default: the repository checkout). A missing checkout is a ``source-path`` refusal too."""
    try:
        data = ((repository_root() if root is None else root) / document.path).read_bytes()
    except OSError as exc:
        raise SchemaSourceError("source-path", f"{document.path}: {exc}") from exc
    return data


def load_document(document: SchemaDocument, data: bytes) -> LoadedDocument:
    """Hash, strictly parse and identity-check ``data`` as the original ``document``.

    The original bytes must hash to the pinned digest before any parse (no re-serialization
    first); the codec's pinned loader does both."""
    try:
        views = load_pinned_views(data, document.sha256, document.path)
    except PinnedSourceError as exc:
        raise SchemaSourceError("source-hash", str(exc)) from None
    except CodecError as exc:
        raise SchemaSourceError("source-parse", f"{document.path}: {exc}") from exc
    identity = identity_problems(document, views.exact)
    if identity:
        raise SchemaSourceError("source-identity", "; ".join(identity))
    return LoadedDocument(document, views.exact, views.plain)


def identity_problems(document: SchemaDocument, exact: Json) -> list[str]:
    """Differences between the declared identity and what the original bytes say about it."""
    if not isinstance(exact, dict):
        return [f"{document.path}: the file is not a JSON object"]
    try:
        schema_root = resolve_pointer(exact, document.root)
    except PointerError as exc:
        return [f"{document.path}: schema root {exc}"]
    if not isinstance(schema_root, dict) or "$defs" not in schema_root:
        return [f"{document.path}{document.root}: not a schema document with $defs"]
    if document.root == "":
        if exact.get("$id") != document.uri:
            return [f"{document.path}: $id {exact.get('$id')!r} != {document.uri}"]
        return []
    # A nested schema root (F2 /design_schema) has no $id of its own; its URI and version are
    # the file's declared contract version, which must name exactly this version.
    problems: list[str] = []
    if "$id" in schema_root:
        problems.append(f"{document.path}{document.root}: unexpected nested $id")
    declared = exact.get("contract_version")
    if not isinstance(declared, str) or declared.rpartition("/")[2] != document.version:
        problems.append(
            f"{document.path}: contract_version {declared!r} is not version {document.version}"
        )
    return problems
