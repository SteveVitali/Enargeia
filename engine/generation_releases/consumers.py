"""The consumer domain ``publications`` of the causal graph: which published releases rest on an
accepted assertion (D-RES04A-3; ADR-326 §5)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

from engine.canonical_commits import visible_group
from engine.causal_lineage import ASSERTION, Edge, Node

from .manifests import MANIFEST
from .record_store import Connection

DOMAIN: Final = "publications"
_RESTING: Final = (
    "SELECT r.release_id, v.assertion_id, v.version FROM engine_p2.assertion_version v"
    " JOIN engine_p2.commit_group_member k ON k.scope_id = v.scope_id"
    " AND k.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = k.group_id"
    " JOIN engine_p2.release_scope r ON r.scope_id = v.scope_id"
    " AND r.knowledge_sequence >= v.known_from"
    " JOIN engine_p2.engine_release e ON e.release_id = r.release_id"
    " JOIN j1_contract.job p ON p.job_id = e.publisher_job_id AND p.tenant_id = %(tenant)s"
    " WHERE (v.assertion_id, v.version) IN"
    " (SELECT * FROM unnest(%(ids)s::text[], %(versions)s::text[])) AND"
    + visible_group("%(tenant)s")
    + ' ORDER BY r.release_id COLLATE "C", v.assertion_id COLLATE "C", v.version COLLATE "C"'
    " LIMIT %(most)s"
).encode()  # fmt: skip


class PublishedReleases:
    """``engine.causal_lineage.ConsumerDomain``. A release rests on every assertion that was
    accepted by its cuts, also on one that was closed by then: its components hold both. Every
    published release is asked about, whether or not it is a head. Nothing else that the graph
    names is part of a release by itself: it reaches one through an assertion."""

    def dependents(
        self, conn: Connection, tenant_id: str, parents: Sequence[Node], cut: Mapping[str, int],
        most: int,
    ) -> Sequence[Edge] | None:  # fmt: skip
        named = sorted({(n[1], n[2]) for n in parents if n[0] == ASSERTION})
        if not named:
            return ()
        rows = conn.execute(_RESTING, {
            "tenant": tenant_id, "most": most + 1, "ids": [name for name, _ in named],
            "versions": [version for _, version in named],
        }).fetchall()  # fmt: skip
        if len(rows) > most:
            return None
        return [
            Edge((MANIFEST, str(release), "1"), (ASSERTION, str(name), str(version)),
                 "membership", "publication", "/scope_vector")
            for release, name, version in rows
        ]  # fmt: skip


__all__ = ["DOMAIN", "PublishedReleases"]
