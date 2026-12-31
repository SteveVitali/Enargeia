"""What no release may tell of while a repair is open (canonical §13; D202 scenario R18; ADR-302).

A run holds from the moment it is requested until it is completed, or cancelled in favour of a run
that holds as much. ``StoredHolds`` reads the containment records of every open run of a tenant, in
all its scopes, and a release asks ``blocks`` of each thing it is about to tell. Nobody is told
that a repair is the reason: the asker's own word for something that is not current stands.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Final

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

    def blocks(self, node: Node, domain: str | None = None) -> bool:
        return self.whole or any(plan.blocks(node, domain) for plan in self.plans)


def _stored(conn: Connection, tenant_id: str) -> Sequence[tuple[object, ...]]:
    return conn.execute(
        b"SELECT c.body, c.digest, p.body -> 'affected_scope_ref' ->> 'digest'"
        b" FROM engine_p2.repair_run r"
        b" JOIN j1_contract.job j ON j.job_id = r.job_id AND j.root_ledger_id = r.root_ledger_id"
        b" LEFT JOIN engine_p2.artifact_version p ON p.scope_id = r.plan_scope"
        b" AND p.kind = r.plan_kind AND p.artifact_id = r.plan_id AND p.version = r.plan_version"
        b" LEFT JOIN engine_p2.artifact_version c ON c.scope_id = r.plan_scope"
        b" AND c.kind = p.body -> 'affected_scope_ref' ->> 'kind'"
        b" AND c.artifact_id = p.body -> 'affected_scope_ref' ->> 'id'"
        b" AND c.version = p.body -> 'affected_scope_ref' ->> 'version'"
        b" WHERE j.tenant_id = %s AND r.state NOT IN ('completed', 'cancelled') LIMIT %s",
        (tenant_id, HOLDS_MAX + 1),
    ).fetchall()


@dataclass(frozen=True, slots=True)
class StoredHolds:
    """The ``ReleaseHolds`` of the release readers (``engine.normalization``), over the stored
    runs."""

    def held(self, conn: Connection, tenant_id: str) -> Held:
        """The tenant's containments at the caller's snapshot. A record that cannot be read
        raises: nobody can say then what it holds."""
        found = _stored(conn, tenant_id)
        if len(found) > HOLDS_MAX:
            return Held((), whole=True)
        plans = []
        for body, digest, named in found:
            if not isinstance(body, dict) or not digest == named == digest_of(body):
                raise ValueError("a containment record differs from its reference")
            plans.append(installed(body))
        return Held(tuple(p for p in plans if p.effective))


__all__ = ["HOLDS_MAX", "Held", "StoredHolds"]
