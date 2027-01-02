"""The serving head of a publication scope, and which generation may follow it (ADR-330 §1).

A head only moves forward. A generation that lacks a scope of the served release, or has an earlier
commit of one, holds less of what was accepted than what is served, and never takes its place:
"Never overwrite newer release" (08 §5), "never restore old heads" (08 §9). A generation at the
same commits may, and it need not have the same rows: a registration in between can change one. Rows
are in place, so they are those of one of the two. They are compared before they are published, and
the other one is refused ``components_differ`` (ADR-330 §1).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from engine.canonical_commits import CommitRefusal

from .manifests import Cuts
from .record_store import Connection


@dataclass(frozen=True, slots=True)
class Head:
    """``release_id`` is ``None``, and ``revision`` 0, while the scope serves nothing."""

    release_id: str | None
    revision: int
    cuts: Cuts


_HEAD: Final = (
    "SELECT release_id, revision FROM engine_p2.release_head WHERE publication_scope = %s"
)
_CUTS: Final = (
    b"SELECT scope_id, knowledge_sequence FROM engine_p2.release_scope WHERE release_id = %s"
)


def read_head(conn: Connection, home: str, *, lock: bool = False) -> Head:
    """With ``lock`` its row is held until the transaction ends. A scope without a head has no row
    to hold: whoever writes one holds the control row of the scope."""
    row = conn.execute((_HEAD + (" FOR UPDATE" if lock else "")).encode(), (home,)).fetchone()
    if row is None:
        return Head(None, 0, ())
    cuts = conn.execute(_CUTS, (row[0],)).fetchall()
    return Head(str(row[0]), int(row[1]), tuple(sorted((str(s), int(n)) for s, n in cuts)))


def behind(vector: Cuts, head: Cuts) -> bool:
    """Whether ``vector`` lacks a scope of ``head`` or has an earlier commit of one."""
    mine = dict(vector)
    return any(mine.get(scope, -1) < sequence for scope, sequence in head)


def require_ahead(vector: Cuts, head: Head) -> None:
    if behind(vector, head.cuts):
        raise CommitRefusal("generation_superseded", "stale")


__all__ = ["Head", "behind", "read_head", "require_ahead"]
