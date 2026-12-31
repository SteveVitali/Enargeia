"""Read-only views of registered V2 native handles for one tenant.

A handle is a shared (``tenant_private=false``) native identity record, but no platform scope
exists yet (D-OPS03-10), so a tenant reads exactly the handles its own registrations created: a
handle is visible when the commit group whose member cut created it is visible to the tenant
under the kernel's own rule (every member job is that tenant's; ``read_group``). Any other handle,
and every legacy F3 handle (its own contract), is absent. Another tenant's registration may attach
its own observations to the shared handle (one identity per native tuple, ADR-168 §5); the view
lists only the attachments whose registration group the reader may read, so it never shows one
tenant another tenant's observations, batches or scopes. The body is served only when its stored
body digest (``documents.handle_digest``) still verifies; otherwise the read is unavailable,
never a substitute.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import psycopg

from engine.canonical_commits import read_group

from .documents import handle_digest

Connection = psycopg.Connection[Any]


@dataclass(frozen=True, slots=True)
class Attachment:
    attachment_id: str
    observation_id: str
    batch_id: str
    scope_id: str
    sequence: int


@dataclass(frozen=True, slots=True)
class HandleView:
    """One visible handle: its exact stored body and identity, its registration group and every
    attachment the reader's tenant registered, in acceptance order."""

    source_record_id: str
    storage_id: str
    scope_id: str
    created_sequence: int
    body_sha256: str
    group_id: str
    verified: bool
    attachments: tuple[Attachment, ...]
    _body: dict[str, Any]

    def body(self) -> dict[str, Any]:
        return copy.deepcopy(self._body)


def read_handle(conn: Connection, tenant_id: str, source_record_id: str) -> HandleView | None:
    """The tenant's handle ``source_record_id``, or ``None`` (absent or not the tenant's)."""
    row = conn.execute(
        b"SELECT h.storage_id, h.scope_id, h.created_sequence, v.body, v.body_sha256"
        b" FROM engine_p2.native_handle_v2 h JOIN g2_contract.validated_record v"
        b" ON v.storage_id = h.storage_id AND v.record_type = h.record_type"
        b" AND v.object_id = h.source_record_id AND v.version_key = h.version_key"
        b" WHERE h.source_record_id = %s",
        (source_record_id,),
    ).fetchone()
    if row is None or not isinstance(row[3], dict):
        return None
    storage, scope, sequence, body, stored = row
    member = conn.execute(
        b"SELECT group_id FROM engine_p2.commit_group_member WHERE scope_id = %s"
        b" AND knowledge_sequence = %s",
        (scope, sequence),
    ).fetchone()
    if member is None or read_group(conn, tenant_id, str(member[0])) is None:
        return None
    try:
        verified = handle_digest(body) == stored
    except ValueError:
        verified = False
    return HandleView(
        source_record_id=source_record_id, storage_id=str(storage), scope_id=str(scope),
        created_sequence=int(sequence), body_sha256=str(stored), group_id=str(member[0]),
        verified=verified,
        attachments=read_attachments(conn, tenant_id, source_record_id),
        _body=body,
    )  # fmt: skip


def read_attachments(
    conn: Connection, tenant_id: str, source_record_id: str
) -> tuple[Attachment, ...]:
    """The observations the tenant's registrations attached to the native occurrence, whether its
    handle is a V2 one or a legacy one, in acceptance order."""
    rows = conn.execute(
        b"SELECT a.attachment_id, a.observation_id, a.batch_id, a.scope_id, a.accepted_sequence,"
        b" m.group_id FROM engine_p2.native_handle_attachment a"
        b" JOIN engine_p2.commit_group_member m ON m.scope_id = a.scope_id"
        b" AND m.knowledge_sequence = a.accepted_sequence WHERE a.source_record_id = %s"
        b" ORDER BY a.accepted_sequence, a.scope_id, a.attachment_id",
        (source_record_id,),
    ).fetchall()
    groups = {str(row[5]) for row in rows}
    visible = {g for g in sorted(groups) if read_group(conn, tenant_id, g) is not None}
    return tuple(Attachment(str(a), str(o), str(b), str(s), int(n))
                 for a, o, b, s, n, g in rows if str(g) in visible)  # fmt: skip


def read_subject_binding(
    conn: Connection, source_record_id: str, observation_id: str
) -> dict[str, Any] | None:
    """The registered C202 ``NativeSubjectBinding`` of the observation to exactly this handle, or
    ``None``. It names no tenant and compares nothing: read the handle first (``read_handle``),
    whose visibility covers it, require an attachment of this observation there, and compare the
    binding with both."""
    row = conn.execute(
        b"SELECT binding_body FROM engine_p2.observation_subject"
        b" WHERE source_record_id = %s AND observation_id = %s",
        (source_record_id, observation_id),
    ).fetchone()
    return None if row is None or not isinstance(row[0], dict) else row[0]
