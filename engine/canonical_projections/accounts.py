"""What a generation rests on beside the accepted bodies, and its numbers (ADR-321 §§2-3).

The account is a record of its own beside the manifest. It pins each entry of the registry that the
projections asked for: the digest of its definition, or that it was not registered. It also holds
the rows of each component and the coverage. No answer tells the account or its digest: these are
small numbers and known names, and whoever has a digest over them can try them all.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import CodecError, VersionRef, owner_digest
from engine.semantic_acceptance import PREDICATE, RECORD, RegistryEntry, registered

from .components import Content
from .coverage import Coverage
from .stored import Connection, Row

ACCOUNT_KIND: Final = "GenerationAccount"
# Each entry asked for, with the digest of its definition, or ``None``: it was not registered.
Registry = Mapping[RegistryEntry, str | None]
_ACCOUNT: Final = (
    b"SELECT digest, body FROM engine_p2.artifact_version"
    b" WHERE kind = 'GenerationAccount' AND artifact_id = %s AND version = '1'"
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


def account_body(
    generation: VersionRef, registry: Registry, found: Mapping[str, Content], coverage: Coverage
) -> dict[str, Any]:
    return {
        "generation_ref": generation.to_json(),
        "registry": [
            {"table": e.table, "id": e.entry_id, "version": e.version, "digest": digest}
            for e, digest in sorted(registry.items())
        ],
        "rows": {kind: content.rows for kind, content in sorted(found.items())},
        "counts": coverage.counts,
        "coverage": coverage.to_json(),
    }


def held_registry(conn: Connection, generation: VersionRef) -> Registry:
    """What the generation pins. Refused: an account that is gone, altered or another's."""
    row = conn.execute(_ACCOUNT, (generation.id,)).fetchone()
    digest: str = "" if row is None else row[0]
    body: Any = {} if row is None else row[1]
    try:
        same = owner_digest("logical-artifact/1", body).hex == digest
        if same and body["generation_ref"] == generation.to_json():
            return {
                RegistryEntry(e["table"], e["id"], e["version"]): e["digest"]
                for e in body["registry"]
            }
    except (CodecError, KeyError, TypeError):
        pass
    raise CommitRefusal("generation_records_differ", "unavailable", generation.id)


__all__ = [
    "ACCOUNT_KIND",
    "Registry",
    "account_body",
    "held_registry",
    "pinned_absent",
    "registry_of",
]
