"""The values of one accepted change as a reader of its content needs them, and the port to the
store that holds them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

import psycopg

from engine.canonical_commits import CommitRefusal, Disposition
from engine.canonical_content import ContentInspection
from engine.codec import VersionRef

Connection = psycopg.Connection[Any]
Doc = Mapping[str, Any]
Node = tuple[str, str, str]  # kind, ID, version
ATTACHMENT: Final = "SupportAttachment"
RECORDS_MAX: Final = 100_000  # of one change: what its validator admits at most (ContentLimits)
USES_MAX: Final = 1_000  # different uses under which the records of one change were accepted


def refuse(code: str, disposition: Disposition, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def require(holds: bool, code: str, detail: str = "") -> None:
    if not holds:
        raise refuse(code, "unavailable", detail)


@dataclass(frozen=True, slots=True)
class Under:
    """The records that one ``derive`` use lets out in one scope. ``use`` is ``None`` where the
    change states none: then nobody can say whether they may be told."""

    scope_id: str
    use: Doc | None = field(repr=False)
    nodes: tuple[Node, ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Attached:
    """One accepted attachment and the assertion it supports, which another change accepted."""

    attachment_id: str
    version: str
    assertion_id: str
    assertion_version: str


@dataclass(frozen=True, slots=True)
class Change:
    """One accepted group of the tenant with content. ``under``: every use that its content rests
    on, the change's own among them, each with its records. ``effects`` and ``attachments``: the
    records themselves, as its rows have them."""

    group_id: str
    accepted_at: datetime
    members: Mapping[str, int]
    receipt: VersionRef
    manifest: Node
    manifest_scope: str
    under: tuple[Under, ...] = field(repr=False)
    effects: frozenset[str] = field(repr=False)
    attachments: frozenset[Attached] = field(repr=False)

    @property
    def manifest_sequence(self) -> int:
        return self.members[self.manifest_scope]


@dataclass(frozen=True, slots=True)
class Stored:
    """One stored artifact. ``body`` is ``None`` when it is no longer kept beside its reference."""

    ref: VersionRef
    profile: str
    body: Doc | None = field(repr=False)


class ContentRecords(Protocol):
    """What the reader asks of the store. Each answer is one snapshot's."""

    def change(self, conn: Connection, tenant_id: str, group_id: str) -> Change | None:
        """The tenant's group, if it accepted a content manifest."""
        ...

    def accepting(self, conn: Connection, node: Node) -> str | None:
        """The ID of the group that accepted the artifact, whoever's it is."""
        ...

    def artifact(self, conn: Connection, node: Node, scopes: Sequence[str]) -> Stored | None: ...

    def inspected(
        self, conn: Connection, tenant_id: str, manifest: VersionRef
    ) -> ContentInspection | None:
        """The whole content compared again by its owner."""
        ...


__all__ = [
    "ATTACHMENT",
    "RECORDS_MAX",
    "USES_MAX",
    "Attached",
    "Change",
    "Connection",
    "ContentRecords",
    "Doc",
    "Node",
    "Stored",
    "Under",
    "refuse",
    "require",
]
