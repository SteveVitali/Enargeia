"""What two releases differ in (``arch_c05_4``; ADR-326 §4).

Both manifests are compared member by member. A scope, a component and a reference are each found
by their own name, so an added scope is one difference, however many follow it. It compares what
the releases pin, and answers no question from their rows: that needs the query compiler.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Builder, is_sealed
from engine.codec import VersionRef
from engine.execution import scoped_ref

from .manifests import Doc, same
from .reading import release_ref
from .record_store import Connection, read_record, store_record

COMPARISON: Final = "ReleaseComparison"
# What a release pins. The rest names the act that published it, and always differs.
_PINNED: Final = ("storage_mode", "compiler_ref", "generation_id")
_LISTS: Final = {"scope_vector": "scope_id", "components": "component_id"}


@dataclass(frozen=True, slots=True)
class Difference:
    """``before`` or ``after`` is ``None`` where that release does not have the member."""

    path: str
    before: Any
    after: Any


def differences(before: Doc, after: Doc) -> tuple[Difference, ...]:
    found = [Difference(f"/{m}", before[m], after[m]) for m in _PINNED]
    for member, key in _LISTS.items():
        left, right = _by(before[member], key), _by(after[member], key)
        for name in sorted({*left, *right}):
            one, other = left.get(name), right.get(name)
            if one is None or other is None:
                found.append(Difference(f"/{member}/{name}", one, other))
                continue
            found += [Difference(f"/{member}/{name}/{m}", one[m], other[m]) for m in sorted(one)]
    return tuple(d for d in found if not same(d.before, d.after))


def _by(rows: Any, key: str) -> Mapping[str, Doc]:
    return {str(row[key]): row for row in rows}


def comparison_id_of(tenant_id: str, command_id: str) -> str:
    """One command has one comparison."""
    return scoped_ref("release-comparison", tenant_id, command_id).replace(":", "-")


def record_comparison(
    conn: Connection, publisher: Builder, name: str, tenant_id: str, before: Doc, after: Doc,
    most: int, actor_ref: str, now: datetime,
) -> tuple[VersionRef, dict[str, Any]]:  # fmt: skip
    """Store the comparison, with no more than ``most`` of its rows and how many there are."""
    found = differences(before, after)
    body = {
        "tenant_id": tenant_id, "actor_ref": actor_ref,
        "before_ref": release_ref(before).to_json(), "after_ref": release_ref(after).to_json(),
        "rows": [{"path": d.path, "before": d.before, "after": d.after} for d in found[:most]],
        "total": len(found),
    }  # fmt: skip
    return store_record(conn, publisher, body, COMPARISON, name, now), body


_COMPARISONS: Final = (
    b"SELECT artifact_id, digest, body, recorded_at FROM engine_p2.artifact_version"
    b" WHERE kind = 'ReleaseComparison' AND body->>'tenant_id' = %s"
    b" AND body#>>'{after_ref,id}' = %s AND body#>>'{before_ref,id}' = ANY(%s::text[])"
    b' ORDER BY recorded_at DESC, artifact_id COLLATE "C" DESC LIMIT %s'
)


def read_comparison(conn: Connection, tenant_id: str, name: str) -> dict[str, Any] | None:
    """``None``: absent, or another tenant's."""
    body = read_record(conn, COMPARISON, name)
    return None if body is None or body["tenant_id"] != tenant_id else body


def read_comparisons(
    conn: Connection, tenant_id: str, release_id: str, with_one_of: Sequence[str], most: int
) -> tuple[tuple[str, Doc, datetime], ...]:
    """The comparisons of the release with an earlier one of ``with_one_of``, the newest first."""
    asked = (tenant_id, release_id, list(with_one_of), most)
    found = []
    for name, digest, body, at in conn.execute(_COMPARISONS, asked).fetchall():
        if not is_sealed(body, digest):
            raise CommitRefusal("release_records_differ", "unavailable", str(name))
        found.append((str(name), body, at))
    return tuple(found)


__all__ = [
    "COMPARISON",
    "Difference",
    "comparison_id_of",
    "differences",
    "read_comparison",
    "read_comparisons",
    "record_comparison",
]
