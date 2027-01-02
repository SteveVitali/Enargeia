"""What no release may tell of while a repair is open (canonical §13; D202 scenario R18; ADR-302).

A run holds from the moment it is requested until it is completed, or cancelled in favour of a run
that holds as much. ``StoredHolds`` reads the containment records of every open run of a tenant, in
all its scopes, and a release asks ``blocks`` of each thing it is about to tell. Nobody is told
that a repair is the reason: the asker's own word for something that is not current stands.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import Node

from .containment import Installed, installed
from .plans import digest_of
from .records import Connection

HOLDS_MAX: Final = 32  # open runs of one tenant whose records are read; more hold everything


@dataclass(frozen=True, slots=True)
class Held:
    """The containments of a tenant's open runs. ``whole``: more than can be read, so all is
    held."""

    plans: tuple[Installed, ...] = field(repr=False)
    whole: bool = False

    @property
    def nothing(self) -> bool:
        return not self.whole and not any(plan.effective for plan in self.plans)

    def blocks(self, node: Node, domain: str | None = None) -> bool:
        return self.whole or any(plan.blocks(node, domain) for plan in self.plans)

    def names(self, node: Node, scope_id: str) -> bool:
        return self.whole or any(plan.names(node, scope_id) for plan in self.plans)


def _stored(conn: Connection, tenant_id: str) -> Sequence[tuple[Any, ...]]:
    return conn.execute(
        b"SELECT r.state, r.body ->> 'state', r.body -> 'plan_ref', r.plan_kind, r.plan_id,"
        b" r.plan_version, p.body, p.digest, c.body, c.digest"
        b" FROM engine_p2.repair_run r"
        b" JOIN j1_contract.job j ON j.job_id = r.job_id AND j.root_ledger_id = r.root_ledger_id"
        b" LEFT JOIN engine_p2.artifact_version p ON p.scope_id = r.plan_scope"
        b" AND p.kind = r.plan_kind AND p.artifact_id = r.plan_id AND p.version = r.plan_version"
        b" LEFT JOIN engine_p2.artifact_version c ON c.scope_id = r.plan_scope"
        b" AND c.kind = p.body -> 'affected_scope_ref' ->> 'kind'"
        b" AND c.artifact_id = p.body -> 'affected_scope_ref' ->> 'id'"
        b" AND c.version = p.body -> 'affected_scope_ref' ->> 'version'"
        b" WHERE j.tenant_id = %s AND (r.state NOT IN ('completed', 'cancelled')"
        b" OR r.body ->> 'state' IS DISTINCT FROM r.state) LIMIT %s",
        (tenant_id, HOLDS_MAX + 1),
    ).fetchall()


def _containment(
    state: str, stated: object, ref: object, kind: str, name: str, version: str, plan: Any,
    plan_digest: object, record: Any, digest: object,
) -> Installed:  # fmt: skip
    """The containment of one open run, once its row, its plan and its record agree."""
    if state != stated:
        raise ValueError("the state of a run differs from its body")
    try:
        exact = {"kind": kind, "id": name, "version": version, "digest": plan_digest}
        sound = ref == exact == plan["artifact"] and plan_digest == digest_of(plan)
        sound = sound and digest == plan["affected_scope_ref"]["digest"] == digest_of(record)
    except (KeyError, TypeError, CommitRefusal):  # a body that no digest can be taken of, too
        sound = False
    if not sound:
        raise ValueError("a containment record differs from its reference")
    return installed(record)


@dataclass(frozen=True, slots=True)
class StoredHolds:
    """The ``ReleaseHolds`` of the release readers (``engine.normalization``), over the stored
    runs."""

    def held(self, conn: Connection, tenant_id: str) -> Held:
        """The tenant's containments at the caller's snapshot. A run counts as over only when its
        row and its body both say so. A row, plan or record that differs from what names it
        raises: nobody can say then what is held."""
        found = _stored(conn, tenant_id)
        if len(found) > HOLDS_MAX:
            return Held((), whole=True)
        plans = [_containment(*row) for row in found]
        return Held(tuple(p for p in plans if p.effective))


__all__ = ["HOLDS_MAX", "Held", "StoredHolds"]
