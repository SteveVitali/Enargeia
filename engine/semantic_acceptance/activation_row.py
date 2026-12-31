"""The stored activation behind an eligible one: its body, its exact reference, its sidecar row and
its head agree member by member (canonical §10.2; ADR-285 §3,
ADR-286 §4).

The eligibility check judges the C202 body its owner holds. This judges that the database rows an
accepted assertion will point at state the same activation. It only reads: writing an activation is
its own owner's act.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.codec import CodecError, encode
from engine.evaluation_design import instant_of, parse_instant
from engine.schemas import C202
from engine.semantic_rules import plain

from .records import Connection, refuse, require

KIND: Final = "ActivationBinding"
_ROW: Final = (
    b"SELECT b.scope_id, a.body, a.digest, a.schema_uri, a.schema_version, b.program_kind,"
    b" b.program_id, b.program_version, p.digest, b.dependency_kind, b.dependency_id,"
    b" b.dependency_version, d.digest,"
    b" b.effect_key, b.fingerprint, b.effective_at, b.expires_at, b.outbox_id, o.scope_id,"
    b" o.tenant_id, b.program_scope, b.dependency_scope,"
    b" EXISTS (SELECT 1 FROM engine_p2.activation_head h WHERE h.scope_id = b.scope_id"
    b" AND h.activation_id = b.activation_id AND h.activation_version = b.activation_version)"
    b" FROM engine_p2.activation_binding b"
    b" JOIN engine_p2.artifact_version a ON a.scope_id = b.scope_id AND a.kind = b.artifact_kind"
    b" AND a.artifact_id = b.activation_id AND a.version = b.activation_version"
    b" JOIN engine_p2.artifact_version p ON p.scope_id = b.program_scope"
    b" AND p.kind = b.program_kind AND p.artifact_id = b.program_id"
    b" AND p.version = b.program_version"
    b" JOIN engine_p2.artifact_version d ON d.scope_id = b.dependency_scope"
    b" AND d.kind = b.dependency_kind AND d.artifact_id = b.dependency_id"
    b" AND d.version = b.dependency_version"
    b" JOIN g2_contract.outbox o ON o.outbox_id = b.outbox_id"
    b" WHERE b.activation_id = %s AND b.activation_version = %s AND b.scope_id = ANY(%s)"
)


def require_stored_activation(
    conn: Connection, binding: Mapping[str, Any], scopes: Sequence[str], tenant_id: str
) -> None:
    """Refuse unless the stored activation in one of ``scopes`` is exactly ``binding``. One stored
    elsewhere, or recorded for another tenant, is answered as absent."""
    ref = binding["artifact"]
    name = f"{ref['id']} {ref['version']}"
    row = conn.execute(_ROW, (ref["id"], ref["version"], list(scopes))).fetchone()
    if row is None:
        raise refuse("activation_unregistered", "absent", name)
    (scope, body, digest, schema_uri, schema_version, program_kind, program_id, program_version,
     program_digest, manifest_kind, manifest_id, manifest_version, manifest_digest, effect_key,
     fingerprint, effective, expires, outbox, outbox_scope, tenant, program_scope, manifest_scope,
     headed) = row  # fmt: skip
    require(tenant == tenant_id, "activation_unregistered", "absent", name)
    require(ref["kind"] == KIND and digest == ref["digest"], "activation_reference_differs",
            "conflict", name)  # fmt: skip
    require((schema_uri, schema_version) == (C202.uri, C202.version), "activation_schema_differs",
            "conflict", name)  # fmt: skip
    require(_equal(body, plain(binding)), "activation_body_differs",
            "conflict", name)  # fmt: skip
    program, manifest = binding["program_ref"], binding["dependency_manifest_ref"]
    sidecar = {
        "program_ref": (program_kind, program_id, program_version, program_digest)
        == _identity(program),
        "dependency_manifest_ref": (manifest_kind, manifest_id, manifest_version, manifest_digest)
        == _identity(manifest),
        "effect_key": effect_key == binding["effect_key"],
        "effect_fingerprint": fingerprint == binding["effect_fingerprint"],
        "effective_at": _at(effective, binding["effective_at"]),
        "expires_at": _at(expires, binding["expires_at"]),
        "outbox_ref": outbox == binding["outbox_ref"] and outbox_scope == scope,
        "scope": program_scope in scopes and manifest_scope in scopes,
    }
    for member, equal in sidecar.items():
        require(equal, "activation_sidecar_differs", "conflict", f"{name} /{member}")
    require(headed, "activation_not_head", "stale", name)


def _identity(ref: Mapping[str, Any]) -> tuple[Any, ...]:
    return ref["kind"], ref["id"], ref["version"], ref["digest"]


def _at(stored: datetime, stated: str) -> bool:
    return instant_of(stored) == parse_instant(stated)


def _equal(stored: Any, stated: Any) -> bool:
    """Equal as canonical JSON: ``1`` is not ``true``."""
    try:
        return stored is not None and encode(stored) == encode(stated)
    except CodecError:
        return False
