"""The values of one accepted change as a reader of its content needs them, and the port to the
store that holds them."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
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
PLAN: Final = "RelationPlan"
RECORDS_MAX: Final = 100_000  # of one change: what its validator admits at most (ContentLimits)
USES_MAX: Final = 1_000  # different uses, each in one scope, that the content of a change rests on
ARTIFACTS_MAX: Final = 4_096  # accepted by one change, its attachments apart


def refuse(code: str, disposition: Disposition, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def require(holds: bool, code: str, detail: str = "") -> None:
    if not holds:
        raise refuse(code, "unavailable", detail)


@dataclass(frozen=True, slots=True)
class Under:
    """The records that one ``derive`` use lets out in one scope. ``use`` is ``None`` where none is
    stated: then nobody can say whether they may be told. Without ``nodes`` it is a use of the
    change itself in a scope where it attached nothing."""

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
class Partly:
    """A change of the tenant of which not everything that says who may be told could be read, or
    whose rows disagree. What was read can still say no; it can never say yes."""

    under: tuple[Under, ...] = field(repr=False)
    artifacts: tuple[tuple[str, Node], ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Change:
    """One accepted group of the tenant with content. ``under``: every use that its content rests
    on, the change's own among them, each once with its records. ``artifacts``: what else it
    accepted, with the scope and its sequence. ``effects`` and ``attachments``: the records
    themselves, as its rows have them. ``owed``: whether a publication of it is still owed."""

    group_id: str
    accepted_at: datetime
    members: Mapping[str, int]
    receipt: VersionRef
    manifest: Node
    manifest_scope: str
    under: tuple[Under, ...] = field(repr=False)
    artifacts: Mapping[Node, tuple[str, int]] = field(repr=False)
    effects: frozenset[str] = field(repr=False)
    attachments: frozenset[Attached] = field(repr=False)
    owed: bool = False

    @property
    def manifest_sequence(self) -> int:
        return self.members[self.manifest_scope]

    @property
    def plans(self) -> tuple[Node, ...]:
        """The relation plans it accepted, among its ``artifacts``."""
        return tuple(node for node in self.artifacts if node[0] == PLAN)

    @property
    def content(self) -> tuple[tuple[str, Node], ...]:
        """All of it that is no record, each in its scope; the receipt is every member's."""
        return content_of(self.artifacts, self.receipt, self.members)


def content_of(
    artifacts: Mapping[Node, tuple[str, int]], receipt: VersionRef, members: Iterable[str]
) -> tuple[tuple[str, Node], ...]:
    signed = (receipt.kind, receipt.id, receipt.version)
    return (*((scope, node) for node, (scope, _) in artifacts.items()),
            *((scope, signed) for scope in members))  # fmt: skip


@dataclass(frozen=True, slots=True)
class Stored:
    """One stored artifact. ``body`` is ``None`` when it is no longer kept beside its reference."""

    ref: VersionRef
    profile: str
    body: Doc | None = field(repr=False)


class ContentRecords(Protocol):
    """What the reader asks of the store. Each answer is one snapshot's."""

    def change(self, conn: Connection, tenant_id: str, group_id: str) -> Change | Partly | None:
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
    "ARTIFACTS_MAX",
    "ATTACHMENT",
    "PLAN",
    "RECORDS_MAX",
    "USES_MAX",
    "Attached",
    "Change",
    "Connection",
    "ContentRecords",
    "Doc",
    "Node",
    "Partly",
    "Stored",
    "Under",
    "content_of",
    "refuse",
    "require",
]
