"""Read-only snapshots of accepted commit groups for one tenant.

A group is the tenant's when every one of its member jobs is that tenant's job; any other group
(another tenant's, or shared across tenants) is answered as absent, so neither its existence nor
its count is disclosed (shared records need the platform scope, D-OPS03-10). Reads take no lock
and change nothing; run them in one ``REPEATABLE READ, READ ONLY`` transaction for a consistent
snapshot.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.codec import VersionRef

from . import artifacts
from .frontier import Cut

Connection = psycopg.Connection[Any]


def visible_group(tenant: str) -> str:
    """The SQL condition that ``engine_p2.commit_group g`` is the tenant's (module docstring), for
    a query over accepted rows. ``tenant``: the placeholder of the tenant's ID."""
    return (
        " EXISTS (SELECT 1 FROM engine_p2.commit_group_member m WHERE m.group_id = g.group_id)"
        " AND NOT EXISTS (SELECT 1 FROM engine_p2.commit_group_member m"
        "  JOIN j1_contract.job j ON j.job_id = m.job_id"
        f"  WHERE m.group_id = g.group_id AND j.tenant_id IS DISTINCT FROM {tenant})"
    )


_GROUP: Final = (
    "SELECT g.group_id, g.accepted_at, v.body, v.digest FROM engine_p2.commit_group g"
    " JOIN engine_p2.artifact_version v ON v.scope_id = g.receipt_scope"
    " AND v.kind = g.receipt_kind AND v.artifact_id = g.receipt_id"
    " AND v.version = g.receipt_version WHERE" + visible_group("%s")
)


@dataclass(frozen=True, slots=True)
class GroupView:
    """One accepted group: its receipt, members, member outboxes and recorded outcomes."""

    group_id: str
    accepted_at: datetime
    receipt: Mapping[str, Any] = field(repr=False)
    receipt_ref: VersionRef
    members: tuple[Cut, ...]
    outboxes: tuple[tuple[str, str], ...]
    outcomes: tuple[tuple[str, Mapping[str, Any], datetime], ...] = field(repr=False)


def _view(conn: Connection, row: tuple[Any, ...]) -> GroupView:
    group_id, accepted_at, body, _ = row
    members = tuple(
        (str(s), int(n))
        for s, n in conn.execute(
            b"SELECT scope_id, knowledge_sequence FROM engine_p2.commit_group_member"
            b' WHERE group_id = %s ORDER BY scope_id COLLATE "C"',
            (group_id,),
        ).fetchall()
    )
    outboxes = tuple(
        (str(o), str(state))
        for o, state in conn.execute(
            b"SELECT o.outbox_id, o.state FROM engine_p2.commit_group_member m"
            b" JOIN g2_contract.outbox o ON o.outbox_id = m.outbox_id WHERE m.group_id = %s"
            b' ORDER BY m.scope_id COLLATE "C"',
            (group_id,),
        ).fetchall()
    )
    outcomes = tuple(
        (str(o), ref, at)
        for o, ref, at in conn.execute(
            b"SELECT x.outcome_id, x.outcome_ref, x.recorded_at"
            b" FROM engine_p2.operation_effect_outcome x JOIN engine_p2.commit_group g"
            b" ON g.root_ledger_id = x.root_ledger_id AND g.operation_kind = x.operation_kind"
            b" AND g.effect_key = x.effect_key WHERE g.group_id = %s"
            b' ORDER BY x.recorded_at, x.outcome_id COLLATE "C"',
            (group_id,),
        ).fetchall()
    )
    return GroupView(
        group_id, accepted_at, body, artifacts.ref_of(body), members, outboxes, outcomes
    )


def read_group(conn: Connection, tenant_id: str, group_id: str) -> GroupView | None:
    """The tenant's group, or ``None`` (absent, another tenant's or shared)."""
    row = conn.execute((_GROUP + " AND g.group_id = %s").encode(), (tenant_id, group_id)).fetchone()
    return None if row is None else _view(conn, row)


def list_groups(
    conn: Connection,
    tenant_id: str,
    *,
    scope_id: str | None = None,
    after: str | None = None,
    limit: int = 50,
) -> tuple[list[GroupView], bool]:
    """The tenant's groups in acceptance order (group ID breaks ties), after the group ``after``
    (``None``: from the start), optionally only those with a member in ``scope_id``; and whether
    more follow."""
    query = _GROUP
    params: list[object] = [tenant_id]
    if scope_id is not None:
        query += (
            " AND EXISTS (SELECT 1 FROM engine_p2.commit_group_member s"
            " WHERE s.group_id = g.group_id AND s.scope_id = %s)"
        )
        params.append(scope_id)
    if after is not None:
        query += (
            ' AND (g.accepted_at, g.group_id COLLATE "C") > (SELECT c.accepted_at,'
            ' c.group_id COLLATE "C" FROM engine_p2.commit_group c WHERE c.group_id = %s)'
        )
        params.append(after)
    query += ' ORDER BY g.accepted_at, g.group_id COLLATE "C" LIMIT %s'
    params.append(limit + 1)
    rows = conn.execute(query.encode(), params).fetchall()
    return [_view(conn, row) for row in rows[:limit]], len(rows) > limit


def group_history(view: GroupView) -> tuple[tuple[str, Mapping[str, Any], datetime], ...]:
    """The group's immutable history: its recorded effect outcomes in recording order."""
    return view.outcomes


def group_dependencies(conn: Connection, view: GroupView) -> list[Any] | None:
    """The lineage edges of the group's accepted lineage manifest (``edges`` of the exact stored
    body), or ``None`` when that body is not retained here as a stored body with edges. The effect
    resolves only in the group's member scopes and its lineage only in the effect's own owning
    and read scopes (the scopes its acceptance checked), never in any other scope."""
    members = [scope for scope, _ in view.members]
    effect = artifacts.resolve(
        conn, VersionRef.from_json(view.receipt["effect_ref"]), scopes=members
    )
    if effect is None or not isinstance(effect.body, dict):
        return None
    declared = effect.body.get("owning_scope_ids", []), effect.body.get("read_scope_ids", [])
    readable = sorted({str(s) for listed in declared if isinstance(listed, list) for s in listed})
    lineage = artifacts.resolve(
        conn, VersionRef.from_json(effect.body["lineage_manifest"]), scopes=readable
    )
    if lineage is None or lineage.body is None:
        return None
    edges = lineage.body.get("edges")
    return list(edges) if isinstance(edges, list) else None
