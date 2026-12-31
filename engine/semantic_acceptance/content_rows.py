"""The rows of a content category other than the assertions, written by the one act (ADR-289 §4).

The act accepts a whole change or nothing, so whoever owns such rows writes them inside it, in the
same phase of the same transaction as the assertions, and never in an act of its own."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from engine.canonical_commits import ChangeProposal

from .accepted_content import Proposed
from .records import Connection


class ContentRows(Protocol):
    """The one owner of the rows of ``category``. Each method raises ``CommitRefusal``."""

    @property
    def category(self) -> str: ...

    def activations(
        self, conn: Connection, items: Sequence[Mapping[str, Any]], tenant_id: str
    ) -> Sequence[Mapping[str, Any]]:
        """The activation each item rests on, which the change must cite and which must be
        current like that of an assertion."""
        ...

    def write(
        self, conn: Connection, item: Mapping[str, Any], commit: tuple[str, int],
        change: ChangeProposal,
    ) -> None:  # fmt: skip
        """Write the rows of ``item``, whose body the change accepted, at its scope's commit."""
        ...

    def require_written(
        self, conn: Connection, items: Sequence[Proposed], commits: Mapping[str, int],
        tenant_id: str,
    ) -> None:  # fmt: skip
        """Refuse unless the stored rows are exactly those of ``items``. It is asked after the
        rows are written, and again when the change is replayed."""
        ...
