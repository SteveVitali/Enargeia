"""How a predicate's assertions are reconciled (09 §4.3).

``PRESERVE`` is the default: every asserted value is kept and none is chosen. A ``ScopedAuthority``
is ``authoritative_scoped``: for one exact predicate, one kind of subject and one exact valid
extent, the named sources answer, with the evidence for that. No contract has a member for either
name (C202, D202, E201), and the predicate registry states none, so who states one is the port
``PolicyOwner``. Not connected, the default holds. Voting and weighting are not delivered.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Protocol

from engine.codec import VersionRef

from .records import RETRYABLE, Connection, Cut, Question

PRESERVE: Final = "preserve_assertions"
AUTHORITATIVE: Final = "authoritative_scoped"


@dataclass(frozen=True, slots=True)
class ScopedAuthority:
    """The sources that answer for ``predicate`` of a ``subject_type`` over ``valid_extent``."""

    ref: VersionRef
    predicate: tuple[str, str]
    subject_type: str
    valid_extent: Mapping[str, Any]
    resources: frozenset[str]
    evidence: tuple[VersionRef, ...]
    known: tuple[str, int]


class PolicyOwner(Protocol):
    def policy(
        self, conn: Connection, tenant_id: str, question: Question, cut: Cut | None
    ) -> ScopedAuthority | str | None:
        """``PRESERVE``, or the authority for the question, by ``cut`` or, without one, the latest
        that the snapshot of ``conn`` holds; ``None``: unknown."""
        ...


def stated_policy(
    owner: PolicyOwner | None,
    conn: Connection,
    tenant_id: str,
    question: Question,
    cut: Cut | None,
) -> ScopedAuthority | str | None:
    """The default without an owner. ``None``: a connected owner did not say, or named a strategy
    this package does not have, so no strategy is known to be the right one. Without a cut,
    what it states is known; with one, only in a scope that the cut names."""
    if owner is None:
        return PRESERVE
    try:
        found = owner.policy(conn, tenant_id, question, cut)
        if found == PRESERVE and type(found) is str:
            return PRESERVE
        exact = (
            type(found) is ScopedAuthority
            and type(found.ref) is VersionRef
            and type(found.resources) is frozenset
            and type(found.evidence) is tuple
            and all(type(e) is VersionRef for e in found.evidence)
            and bool(found.resources and found.evidence)
            and (cut is None or found.known[1] <= cut.get(found.known[0], -1))
        )
    except RETRYABLE:
        raise
    except Exception:
        return None
    return found if exact else None


__all__ = [
    "AUTHORITATIVE",
    "PRESERVE",
    "PolicyOwner",
    "ScopedAuthority",
    "stated_policy",
]
