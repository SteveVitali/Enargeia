"""The exact content of each component that is built, as digests over its stored rows (ADR-318 §2).

A component is part of one snapshot: the accepted assertions at one vector under one projection
version. Its digest is over one canonical line for each of its rows, in one order, so the same rows
give the same digest whoever reads them and whenever. Nothing is copied: the rows stay where the
act and the rebuild wrote them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.causal_lineage import Edge, edges_checksum
from engine.codec import encode, selected_bytes_digest
from engine.semantic_acceptance import HELD

from .kinds import CANONICAL, KEYS, LINEAGE, SERVING
from .stored import Beat, Row


@dataclass(frozen=True, slots=True)
class Content:
    """What a component holds: its digest and the number of its rows."""

    digest: str
    rows: int


def contents(
    rows: Sequence[Row], edges: Sequence[Edge], beat: Beat = lambda: None
) -> dict[str, Content]:
    """Every built component of the snapshot that ``rows`` and their ``edges`` are."""
    found = {CANONICAL: _content(_canonical(row) for row in rows)}
    beat()
    found[KEYS] = _content(line for row in rows for line in _keys(row))
    beat()
    # the digest that ``IndexCoverage`` proves a reverse index with (09 §7.1)
    found[LINEAGE] = Content(edges_checksum(edges), len(edges))
    beat()
    found[SERVING] = _content(_serving(row) for row in rows)
    beat()
    return found


def _content(lines: Iterable[list[Any]]) -> Content:
    parts = sorted(encode(line) + b"\n" for line in lines)
    return Content(selected_bytes_digest(parts).hex, len(parts))


def _name(row: Row) -> list[Any]:
    at = row.accepted
    return [at.identity.assertion_id, at.identity.version, at.scope_id, at.known_from]


def _canonical(row: Row) -> list[Any]:
    """The accepted version and its closure by the cut."""
    return [*_name(row), row.digest, row.known_to, row.cause]


def _serving(row: Row) -> list[Any]:
    """What the index rows say. The receipt is over every value they hold."""
    return [*_name(row), row.state, row.columns["projection_receipt_ref"]]


_IDENTIFIER: Final = ("issuer", "namespace", "program", "epoch", "literal")


def _keys(row: Row) -> Iterable[list[Any]]:
    """Each key by which the assertion is found. One whose value is not held has the key of its
    subject alone; the serving rows say so."""
    held: Mapping[str, Any] = row.columns
    subject = row.body["subject"]
    keys = [["subject", subject["kind"], subject["id"]]]
    if row.state == HELD:
        if held["object_id"] is not None:
            keys.append(["object", held["object_id"]])
        if held["target_record_id"] is not None:
            keys.append(["source_link", held["target_record_id"]])
        if held["concept_id"] is not None:
            keys.append(["concept", held["concept_id"], held["concept_version"]])
        if held["identifier_id"] is not None:
            keys.append(["identifier", *(held[f"identifier_{m}"] for m in _IDENTIFIER)])
    return [[key, *row.predicate, *_name(row)] for key in keys]


__all__ = ["Content", "contents"]
