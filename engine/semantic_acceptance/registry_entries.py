"""The entries of the registry that the projection of a body asks for by name (ADR-321 §2).

A concept revision, a unit and a registered source record may be added after a body was accepted.
Until then the index says that the entry is not registered, and afterwards it could hold more. So
the answer is an input of the row beside the body: a projection may be told which entries were
absent, and then it gives the same row whatever has been registered since.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from .records import Connection

CONCEPT: Final = "concept_revision"
UNIT: Final = "unit_definition"
RECORD: Final = "source_subject"
PREDICATE: Final = "predicate_revision"
# What a row says of an entry that the registry did not have.
ABSENT: Final[Mapping[str, str]] = {
    CONCEPT: "the concept revision is not registered",
    UNIT: "the unit is not registered",
    RECORD: "the link's target record is not registered",
}


@dataclass(frozen=True, slots=True, order=True)
class RegistryEntry:
    """``version`` is empty for a table that has one row for each ID."""

    table: str
    entry_id: str
    version: str = ""


def entry_asked(columns: Mapping[str, Any]) -> RegistryEntry | None:
    """The entry that ``columns`` of the index refer to."""
    if columns.get("concept_id") is not None:
        return RegistryEntry(CONCEPT, str(columns["concept_id"]), str(columns["concept_version"]))
    if columns.get("unit_id") is not None:
        return RegistryEntry(UNIT, str(columns["unit_id"]))
    return None


_FOUND: Final[Mapping[str, bytes]] = {
    CONCEPT: b"SELECT r.concept_id, r.version, r.definition_digest"
             b" FROM engine_p2.concept_revision r"
             b" JOIN unnest(%s::text[], %s::text[]) w(id, version)"
             b" ON r.concept_id = w.id AND r.version = w.version",
    PREDICATE: b"SELECT r.predicate_id, r.version, r.definition_digest"
               b" FROM engine_p2.predicate_revision r"
               b" JOIN unnest(%s::text[], %s::text[]) w(id, version)"
               b" ON r.predicate_id = w.id AND r.version = w.version",
    UNIT: b"SELECT r.unit_id, w.version, r.definition_digest FROM engine_p2.unit_definition r"
          b" JOIN unnest(%s::text[], %s::text[]) w(id, version) ON r.unit_id = w.id",
    RECORD: b"SELECT r.source_record_id, w.version, NULL FROM engine_p2.source_subject r"
            b" JOIN unnest(%s::text[], %s::text[]) w(id, version) ON r.source_record_id = w.id",
}  # fmt: skip


def registered(
    conn: Connection, entries: Iterable[RegistryEntry]
) -> dict[RegistryEntry, str | None]:
    """Each of ``entries`` that the registry has now, with the digest of its definition (a source
    record has none)."""
    asked: dict[str, list[RegistryEntry]] = {}
    for entry in sorted(set(entries)):
        asked.setdefault(entry.table, []).append(entry)
    found: dict[RegistryEntry, str | None] = {}
    for table, some in asked.items():
        names = [e.entry_id for e in some], [e.version for e in some]
        for name, version, digest in conn.execute(_FOUND[table], names).fetchall():
            entry = RegistryEntry(table, str(name), str(version))
            found[entry] = None if digest is None else str(digest)
    return found


__all__ = ["ABSENT", "CONCEPT", "PREDICATE", "RECORD", "UNIT", "RegistryEntry", "entry_asked",
           "registered"]  # fmt: skip
