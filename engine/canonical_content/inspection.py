"""Read-only exact content and partition inspection.

``inspect_content(conn, ref, *, tenant_id)`` answers one accepted ``ContentManifest`` of a group
that is the tenant's (every member job is the tenant's; any other group, and a manifest no group
accepted, is answered ``None``, so neither existence nor count is disclosed): its accepting group
and commit, its storage form, and the structural union re-verified now over the bodies retained in
the group's member scopes, with each partition's pinned reference, scope, ordinal, key range,
verified counts, bytes and the commit that accepted it. ``inspect_staged(conn, ref, *, scopes)``
gives the same view of a staged manifest to the trusted stager that holds ``scopes``.

Inspection never judges meaning: ``schema_valid`` and ``structural`` describe only the bodies, and
``semantic`` is always ``not_judged`` (a structural pass is never a semantic pass; only the
registered category handlers inside the canonical transaction judge meaning). A body no longer
retained, or one that fails re-verification, is reported by its refusal code, never replaced by a
later or guessed body. Reads take no lock and change nothing; run them in one ``REPEATABLE READ,
READ ONLY`` transaction. This is the internal foundation: no route serves it, and the operational
content inspection is DATA02E's (D-DATA02C-3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal

import psycopg

from engine.canonical_commits import CommitRefusal, conforms, resolve
from engine.codec import VersionRef
from engine.schemas import D202

from .documents import MANIFEST_KIND
from .union import ContentLimits, ContentUnion, assemble
from .validator import resolver

Connection = psycopg.Connection[Any]
State = Literal["accepted", "staged"]
_VISIBLE: Final = (
    " EXISTS (SELECT 1 FROM engine_p2.commit_group_member m WHERE m.group_id = c.group_id)"
    " AND NOT EXISTS (SELECT 1 FROM engine_p2.commit_group_member m"
    "  JOIN j1_contract.job j ON j.job_id = m.job_id"
    "  WHERE m.group_id = c.group_id AND j.tenant_id IS DISTINCT FROM %s)"
)


@dataclass(frozen=True, slots=True)
class PartitionInspection:
    """One verified partition and the commit that accepted it (``None``: staged)."""

    ref: VersionRef
    scope_id: str
    ordinal: int
    partition_id: str
    first_effect_key: str
    last_effect_key: str
    counts: Mapping[str, int]
    byte_count: int
    accepted_sequence: int | None


@dataclass(frozen=True, slots=True)
class ContentInspection:
    """One manifest as inspected now (module docstring)."""

    manifest: VersionRef
    scope_id: str
    state: State
    group_id: str | None
    accepted_sequence: int | None
    schema_valid: bool
    structural: str
    storage_form: str | None
    counts: Mapping[str, int] | None
    partitions: tuple[PartitionInspection, ...]
    semantic: Literal["not_judged"] = field(default="not_judged")


def inspect_content(
    conn: Connection, ref: VersionRef, *, tenant_id: str, limits: ContentLimits | None = None
) -> ContentInspection | None:
    """The tenant's accepted manifest ``ref`` (module docstring), or ``None``."""
    if ref.kind != MANIFEST_KIND:
        return None
    row = conn.execute(
        (
            "SELECT c.group_id, c.manifest_scope, c.manifest_knowledge_sequence"
            " FROM engine_p2.change_set c WHERE c.manifest_kind = %s AND c.manifest_id = %s"
            " AND c.manifest_version = %s AND" + _VISIBLE + " ORDER BY c.change_set_id LIMIT 1"
        ).encode(),
        (ref.kind, ref.id, ref.version, tenant_id),
    ).fetchone()
    if row is None:
        return None
    group_id, scope, sequence = str(row[0]), str(row[1]), int(row[2])
    scopes = [
        str(s)
        for (s,) in conn.execute(
            b"SELECT scope_id FROM engine_p2.commit_group_member WHERE group_id = %s",
            (group_id,),
        ).fetchall()
    ]
    return _inspect(conn, ref, scopes, limits or ContentLimits(), (group_id, scope, sequence))


def inspect_staged(
    conn: Connection, ref: VersionRef, *, scopes: Sequence[str], limits: ContentLimits | None = None
) -> ContentInspection | None:
    """The manifest ``ref`` staged in one of ``scopes`` (module docstring), or ``None``."""
    if ref.kind != MANIFEST_KIND:
        return None
    return _inspect(conn, ref, list(scopes), limits or ContentLimits(), None)


def _inspect(
    conn: Connection,
    ref: VersionRef,
    scopes: list[str],
    limits: ContentLimits,
    accepted: tuple[str, str, int] | None,
) -> ContentInspection | None:
    stored = resolve(conn, ref, scopes=scopes)
    if stored is None:
        return None
    group, sequence = (accepted[0], accepted[2]) if accepted else (None, None)
    state: State = "accepted" if accepted else "staged"
    if stored.body is None:
        return ContentInspection(
            ref, stored.scope_id, state, group, sequence, False, "content_unavailable", None,
            None, (),
        )  # fmt: skip
    body = dict(stored.body)
    schema_valid = conforms(body, D202, MANIFEST_KIND)
    try:
        union = assemble(body, resolver(conn, scopes), limits)
    except CommitRefusal as refusal:
        return ContentInspection(
            ref, stored.scope_id, state, group, sequence, schema_valid, refusal.code,
            body.get("storage_form") if schema_valid else None, None, (),
        )  # fmt: skip
    structural = "verified" if union.manifest == ref else "content_identity"
    return ContentInspection(
        ref, stored.scope_id, state, group, sequence, schema_valid, structural,
        union.storage_form, union.counts, _partitions(conn, union),
    )  # fmt: skip


def _partitions(conn: Connection, union: ContentUnion) -> tuple[PartitionInspection, ...]:
    views = []
    for view in union.partitions:
        row = conn.execute(
            b"SELECT knowledge_sequence FROM engine_p2.accepted_artifact WHERE scope_id = %s"
            b" AND kind = %s AND artifact_id = %s AND version = %s",
            (view.scope_id, view.ref.kind, view.ref.id, view.ref.version),
        ).fetchone()
        views.append(
            PartitionInspection(
                view.ref,
                view.scope_id,
                view.ordinal,
                view.partition_id,
                view.first_effect_key,
                view.last_effect_key,
                view.counts,
                view.byte_count,
                None if row is None else int(row[0]),
            )
        )
    return tuple(views)
