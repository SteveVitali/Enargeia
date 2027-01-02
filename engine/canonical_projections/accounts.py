"""What a generation rests on beside the accepted bodies, and its numbers (ADR-321 §§2-3).

The account is a record of its own beside the manifest. It pins each entry of the registry that the
projections asked for: the digest of its definition, or that it was not registered. It also holds
the policy epoch that each scope of the vector had when the build began (D201 ``ReleaseScope``,
``policy_epoch_at_build``), the rows of each component and the coverage. No answer tells the
account or its digest: these are small numbers and known names, and whoever has a digest over them
can try them all.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.semantic_acceptance import PREDICATE, RECORD, RegistryEntry, registered

from .components import Content
from .coverage import Coverage
from .record_store import is_sealed
from .stored import Connection, Row, Vector

ACCOUNT_KIND: Final = "GenerationAccount"
# Each entry asked for, with the digest of its definition, or ``None``: it was not registered.
Registry = Mapping[RegistryEntry, str | None]
_ACCOUNT: Final = (
    b"SELECT digest, body FROM engine_p2.artifact_version"
    b" WHERE kind = 'GenerationAccount' AND artifact_id = %s AND version = '1'"
)
_EPOCHS: Final = (
    b"SELECT scope_id, policy_epoch FROM g2_contract.control_scope WHERE scope_id = ANY(%s::text[])"
)


def registry_of(conn: Connection, rows: Iterable[Row]) -> Registry:
    """What the registry has now of everything that the projections of ``rows`` ask for. A source
    record that is registered is left out: the row itself holds its type."""
    asked = {RegistryEntry(PREDICATE, *row.predicate) for row in rows}
    asked |= {row.asked for row in rows if row.asked is not None}
    found = registered(conn, asked)
    return {e: found.get(e) for e in asked if not (e.table == RECORD and e in found)}


def pinned_absent(registry: Registry) -> frozenset[RegistryEntry]:
    return frozenset(entry for entry, digest in registry.items() if digest is None)


def stored_epochs(conn: Connection, vector: Vector) -> dict[str, int]:
    """The policy epoch that each scope of the vector has now."""
    scopes = [scope for scope, _ in vector]
    found = {str(s): int(n) for s, n in conn.execute(_EPOCHS, (scopes,)).fetchall()}
    if set(found) != set(scopes):
        raise CommitRefusal("control_unavailable", "unavailable")
    return found


def account_body(
    generation: VersionRef, registry: Registry, found: Mapping[str, Content], coverage: Coverage,
    epochs: Mapping[str, int],
) -> dict[str, Any]:  # fmt: skip
    return {
        "generation_ref": generation.to_json(),
        "registry": [
            {"table": e.table, "id": e.entry_id, "version": e.version, "digest": digest}
            for e, digest in sorted(registry.items())
        ],
        "policy_epochs": dict(sorted(epochs.items())),
        "rows": {kind: content.rows for kind, content in sorted(found.items())},
        "counts": coverage.counts,
        "coverage": coverage.to_json(),
    }


def _account(conn: Connection, generation: VersionRef) -> dict[str, Any]:
    """Refused: an account that is gone, altered or another's."""
    row = conn.execute(_ACCOUNT, (generation.id,)).fetchone()
    digest: str = "" if row is None else row[0]
    body: Any = {} if row is None else row[1]
    if not is_sealed(body, digest) or body.get("generation_ref") != generation.to_json():
        raise CommitRefusal("generation_records_differ", "unavailable", generation.id)
    return dict(body)


def held_registry(conn: Connection, generation: VersionRef) -> Registry:
    """What the generation pins."""
    return _pinned(_account(conn, generation))


def _pinned(account: Mapping[str, Any]) -> Registry:
    entries = account["registry"]
    return {RegistryEntry(e["table"], e["id"], e["version"]): e["digest"] for e in entries}


def rests_on(conn: Connection, generation: VersionRef, registry: Registry) -> bool:
    """Whether a build that finds ``registry`` may find this generation again: it pins just that,
    and it states the epochs of its build. One that does not state them stays as it is, and the same
    work gives another revision that does."""
    found = _account(conn, generation)
    return _pinned(found) == registry and isinstance(found.get("policy_epochs"), Mapping)


def epochs_at_build(conn: Connection, generation: VersionRef) -> dict[str, int]:
    """The policy epoch of each scope of the vector when the build of the generation began.
    Refused: one that was built before this was kept. It is built again at the same commits."""
    found = _account(conn, generation).get("policy_epochs")
    if not isinstance(found, Mapping):
        raise CommitRefusal("build_epoch_unstated", "unavailable", generation.id)
    return {str(scope): int(epoch) for scope, epoch in found.items()}


__all__ = [
    "ACCOUNT_KIND",
    "Registry",
    "account_body",
    "epochs_at_build",
    "held_registry",
    "pinned_absent",
    "registry_of",
    "rests_on",
    "stored_epochs",
]
