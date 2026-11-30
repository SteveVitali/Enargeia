"""RB7 reset and readmission: retired scopes, new scope definitions and the explicit loss record.

G5 §3: when adequate ceilings, dedup or current-intent evidence cannot survive, "do not reuse the
old order scope: retire it, readmit a new scope/baseline"; the RB7 row adds "do not restore old data
for service. Retire old scope/credentials; establish new source/use and account ownership/provider
entitlement decisions from current authorized evidence and a new baseline, with explicit
history/replay loss" (ADR-116).

* A **retired** scope has immutable retirement evidence: a ``G5.WitnessEnvelope`` document of the
  blocked head RB7 fences it to (``retirement_document_id``: deployment, scope and fence nonce).
  ``retired_sql`` / ``scope_retired`` are the one spelling of "retired". A retired scope is never
  released, never mutated again, and excluded from the inventory, the coverage manifest and the
  intent frontier; its ID is never readmitted.
* ``ScopeDefinition`` is one new scope's definition: its policy epoch, control basis, review time,
  semantic barrier and the current F1/F6/G3 decisions it cites. At the fixture layer these are
  operator request inputs (ADR-116 §2): the controller infers none of them, and it checks every
  cited decision against the installed registries (``citation_problems``).
* ``readmission_manifest`` is an RB7 deployment's coverage manifest: the new incarnation's complete
  scope inventory plus the retired incarnation and scopes, the new definitions and the explicit
  loss of the old history and replay (``HISTORY_LOSS``). It is the deployment head's snapshot, so
  its digest is fingerprinted into the deployment mutation and named by every new head.
  ``readmission_record`` reads what a completed RB7 recorded.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.codec import JsonValue, encode
from engine.execution import scoped_ref

from .refusals import ControlRefusal
from .values import aware as _aware
from .values import count as _count
from .values import text as _text
from .witness import DEPLOYMENT_SCOPE, format_time

Connection = psycopg.Connection[Any]

RETIRED_KIND: Final = "retired-scope"
READMISSION_KIND: Final = "readmission"
HISTORY_LOSS: Final = ("history", "replay")  # what an RB7 reset never carries over
# The mirror of a head that does not exist yet (an admitted scope before its first write): no
# snapshot. Its digest is that of no bytes; its nonce is ``witness.ABSENT_HEAD``.
ABSENT_SNAPSHOT: Final = hashlib.sha256(b"").hexdigest()
# The registries a new scope's decisions may cite: F1/F6 validated records, G3 documents.
_CITED: Final = (
    "SELECT 1 FROM g2_contract.validated_record WHERE storage_id = %s"
    " AND (starts_with(record_type, 'F1.') OR starts_with(record_type, 'F6.'))"
    " UNION ALL SELECT 1 FROM j1_contract.document WHERE document_id = %s"
    " AND starts_with(record_type, 'G3.')"
)


def retirement_document_id(deployment_id: str, scope_id: str, nonce: str) -> str:
    """The retirement evidence of ``scope_id``: its blocked head with ``nonce``."""
    return scoped_ref(RETIRED_KIND, deployment_id, scope_id, nonce)


def retired_sql(scope: str = "%s") -> str:
    """The one spelling of "this scope is retired" as an SQL predicate over one fixed SQL
    expression (a placeholder or a column reference; never caller text)."""
    return (
        "EXISTS (SELECT 1 FROM j1_contract.document r"
        " WHERE r.record_type = 'G5.WitnessEnvelope'"
        f" AND starts_with(r.document_id, '{RETIRED_KIND}:')"
        f" AND r.body->>'phase' = 'blocked' AND r.body->>'scope_id' = {scope})"
    )


def scope_retired(conn: Connection, scope_id: str) -> bool:
    row = conn.execute(f"SELECT {retired_sql()}".encode(), (scope_id,)).fetchone()
    return row is None or row[0] is not False  # unreadable: treated as retired (fail closed)


@dataclass(frozen=True, slots=True)
class ScopeDefinition:
    """One readmitted scope's new baseline (module docstring; never inferred)."""

    scope_id: str
    policy_epoch: int
    control_basis_ref: str
    review_at: datetime
    barrier_installed: bool
    decision_refs: tuple[str, ...]

    def __post_init__(self) -> None:
        _text("scope_id", self.scope_id)
        if self.scope_id.startswith("@"):
            raise ControlRefusal("invalid_scope", "scope identifiers never start with @")
        _count("policy_epoch", self.policy_epoch)
        _text("control_basis_ref", self.control_basis_ref)
        _aware("review_at", self.review_at)
        if type(self.barrier_installed) is not bool:
            raise ControlRefusal("invalid_witness", "barrier_installed must be a boolean")
        refs = self.decision_refs
        if type(refs) is not tuple or not refs or list(refs) != sorted(set(refs)):
            raise ControlRefusal(
                "invalid_witness", "decision_refs are sorted, unique and not empty"
            )
        for ref in refs:
            _text("decision_ref", ref)

    def to_json(self) -> dict[str, Any]:
        return {
            "scope_id": self.scope_id,
            "policy_epoch": self.policy_epoch,
            "control_basis_ref": self.control_basis_ref,
            "review_at": format_time(self.review_at),
            "barrier_installed": self.barrier_installed,
            "decision_refs": [*self.decision_refs],
        }


def citation_problems(conn: Connection, definition: ScopeDefinition) -> list[str]:
    """The decisions ``definition`` cites that no installed registry holds (empty: all do)."""
    return [
        ref
        for ref in definition.decision_refs
        if conn.execute(_CITED.encode(), (ref, ref)).fetchone() is None
    ]


def readmission_manifest(
    deployment_id: str,
    incarnation: str,
    scope_ids: tuple[str, ...],
    *,
    old_incarnation: str,
    retired: tuple[str, ...],
    definitions: tuple[ScopeDefinition, ...],
) -> bytes:
    """An RB7 deployment's coverage manifest (module docstring; engine codec bytes)."""
    body: JsonValue = {
        "deployment_id": deployment_id,
        "incarnation": incarnation,
        "scope_ids": [*scope_ids],
        "readmission": {
            "old_incarnation": old_incarnation,
            "retired_scope_ids": [*retired],
            "lost": [*HISTORY_LOSS],
            "definitions": [d.to_json() for d in definitions],
        },
    }
    return encode(body)


@dataclass(frozen=True, slots=True)
class Readmission:
    """What a completed RB7 recorded: the retired incarnation and scopes, the readmitted scopes,
    the manifest digest every new head names and the explicit loss."""

    deployment_id: str
    old_incarnation: str
    new_incarnation: str
    retired: tuple[str, ...]
    admitted: tuple[str, ...]
    manifest_digest: str
    evidence_id: str
    lost: tuple[str, ...] = HISTORY_LOSS


def readmission_record(conn: Connection, deployment_id: str) -> Readmission | None:
    """The RB7 that readmitted the deployment's active incarnation, or ``None``."""
    row = conn.execute(
        b"SELECT i.active_incarnation, d.document_id, d.body->>'snapshot_digest',"
        b" (SELECT c.body->>'old_incarnation' FROM j1_contract.document c"
        b"  WHERE c.record_type = 'G5.ControlMutation' AND c.body->>'scope_id' = %s"
        b"  AND c.body->>'operation' = 'recover_incarnation'"
        b"  AND c.body->>'fingerprint' = d.body->>'request_fingerprint')"
        b" FROM j1_contract.recovery_incarnation i JOIN j1_contract.document d"
        b" ON d.record_type = 'G5.WitnessEnvelope' AND d.body->>'scope_id' = %s"
        b" AND d.body->>'deployment_id' = i.deployment_id"
        b" AND d.body->>'incarnation' = i.active_incarnation AND d.body->>'phase' = 'ready'"
        b" AND starts_with(d.document_id, 'readmission:')"
        b" WHERE i.deployment_id = %s",
        (DEPLOYMENT_SCOPE, DEPLOYMENT_SCOPE, deployment_id),
    ).fetchone()
    if row is None or row[3] is None:
        return None
    new, evidence, digest, old = row
    retired = conn.execute(
        (
            "SELECT s FROM (SELECT DISTINCT r.body->>'scope_id' AS s FROM j1_contract.document r"
            " WHERE r.record_type = 'G5.WitnessEnvelope'"
            f" AND starts_with(r.document_id, '{RETIRED_KIND}:') AND r.body->>'phase' = 'blocked'"
            " AND r.body->>'deployment_id' = %s AND r.body->>'incarnation' = %s) x"
            ' ORDER BY s COLLATE "C"'
        ).encode(),
        (deployment_id, old),
    ).fetchall()
    admitted = conn.execute(
        (
            "SELECT m.scope_id FROM j1_contract.control_mirror m WHERE m.deployment_id = %s"
            f" AND m.incarnation = %s AND NOT {retired_sql('m.scope_id')}"
            ' ORDER BY m.scope_id COLLATE "C"'
        ).encode(),
        (deployment_id, new),
    ).fetchall()
    return Readmission(
        deployment_id, old, new, tuple(r[0] for r in retired), tuple(r[0] for r in admitted),
        digest, evidence,
    )  # fmt: skip


__all__ = [
    "ABSENT_SNAPSHOT",
    "HISTORY_LOSS",
    "READMISSION_KIND",
    "RETIRED_KIND",
    "Readmission",
    "ScopeDefinition",
    "citation_problems",
    "readmission_manifest",
    "readmission_record",
    "retired_sql",
    "retirement_document_id",
    "scope_retired",
]
