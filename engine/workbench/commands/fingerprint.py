"""The HTTP command fingerprint ``http-command/1`` (E201 ``x-http-command-identity``).

The fingerprint is SHA-256 of UTF-8 ``enargeia/http-command/1\\n`` followed by the canonical
JSON encoding of the sole codec (``engine.codec.encode``) of
``{principal_id, tenant_id, realm, method, operation_id, path_parameters, if_match, input_body}``.
``path_parameters`` are sorted by name; ``input_body`` is the complete submitted body as the codec
parsed it from its original bytes (exact numbers, every member). The ``Idempotency-Key``, session
and CSRF credentials, transport clocks and lookup fields are outside it; nothing else is excluded.

The server always computes it from the authenticated principal and the resolved scope; a
client-computed value never chooses the subject or authority, it only names the command a lookup
asks about. Owner effect fingerprints keep their own producer profiles.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Final

from engine.codec import Json, encode

from .wire import PathParameter

PROFILE: Final = "http-command/1"
PREFIX: Final = b"enargeia/http-command/1\n"


def command_preimage(
    *,
    principal_id: str,
    tenant_id: str | None,
    realm: str,
    method: str,
    operation_id: str,
    path_parameters: Sequence[PathParameter],
    if_match: str,
    input_body: Json,
) -> bytes:
    """The exact ``http-command/1`` preimage bytes."""
    ordered = sorted(path_parameters, key=lambda parameter: parameter.name)
    subject: dict[str, Json] = {
        "principal_id": principal_id,
        "tenant_id": tenant_id,
        "realm": realm,
        "method": method.upper(),
        "operation_id": operation_id,
        "path_parameters": [{"name": p.name, "value": p.value} for p in ordered],
        "if_match": if_match,
        "input_body": input_body,
    }
    return PREFIX + encode(subject)


def command_fingerprint(
    *,
    principal_id: str,
    tenant_id: str | None,
    realm: str,
    method: str,
    operation_id: str,
    path_parameters: Sequence[PathParameter],
    if_match: str,
    input_body: Json,
) -> str:
    """SHA-256 (lowercase hex) of the ``http-command/1`` preimage of this command."""
    preimage = command_preimage(
        principal_id=principal_id,
        tenant_id=tenant_id,
        realm=realm,
        method=method,
        operation_id=operation_id,
        path_parameters=path_parameters,
        if_match=if_match,
        input_body=input_body,
    )
    return hashlib.sha256(preimage).hexdigest()


def schema_digest(binding: Json) -> str:
    """SHA-256 (lowercase hex) of the sole codec's canonical bytes of an operation's pinned HTTP
    binding (route, schemas, configuration): the ``capability_schema_digest`` admissions bind."""
    return hashlib.sha256(encode(binding)).hexdigest()
