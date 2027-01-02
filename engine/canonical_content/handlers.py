"""The registered content-category semantic handlers: the only way a content item is judged.

Structural validity never substitutes for semantic validation (D202 x-semantic-rules/30,
oracle rule 5). Every category present in a change's union must have exactly one registered
``ContentHandler`` (assertion effects, membership and relation plans, closures, publication
reset obligations, support attachments): a category with items and no handler refuses the whole
change (``semantic_handler_missing``), and nothing in this package judges meaning in its place.

A handler judges all items of its category with the complete union in view (cross-references
resolve across the full generation), inside the canonical transaction, on the caller's
connection; it raises ``CommitRefusal`` for anything it cannot accept and returns a
``Judgement``: the registered owning scope of every item it was given (ownership is registered
and checked, never inferred from a subject name, canonical §11.4) and any canonical head changes
its category owns. Its result must be exact: exactly its items' keys, each owned by an owning
scope of the change (``semantic_handler_result``).

The registry is immutable and holds one current revision per category (installing a second
handler for a category is refused). Nothing is registered in the shipped runtime: the semantic
owners (SEM04E assertion eligibility, the resolution and repair owners) register theirs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Protocol

import psycopg

from engine.canonical_commits import ChangeProposal, CommitRefusal, HeadChange
from engine.codec import VersionRef

from .categories import CATEGORIES
from .union import ContentItem, ContentUnion

Connection = psycopg.Connection[Any]


@dataclass(frozen=True, slots=True)
class ContentContext:
    """What a handler judges in: the decoded proposal, the complete verified union, the acting
    tenant and the transaction clock."""

    proposal: ChangeProposal
    union: ContentUnion
    tenant_id: str
    now: datetime


@dataclass(frozen=True, slots=True)
class Judgement:
    """A handler's answer: each item's registered owning scope and its category's head changes."""

    owners: Mapping[str, str]
    head_changes: tuple[HeadChange, ...] = field(default=())


class ContentHandler(Protocol):
    @property
    def category(self) -> str: ...
    @property
    def handler(self) -> VersionRef: ...

    def judge(
        self, conn: Connection, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        """Judge every item of the category (raise ``CommitRefusal``)."""
        ...


class ContentHandlers:
    """The immutable registry of content-category handlers (module docstring)."""

    __slots__ = ("_installed",)

    def __init__(self, installed: Mapping[str, ContentHandler] | None = None) -> None:
        self._installed: Mapping[str, ContentHandler] = MappingProxyType(dict(installed or {}))

    def with_handler(self, handler: ContentHandler) -> ContentHandlers:
        """A new registry with ``handler`` installed for its category."""
        category = handler.category
        if category not in CATEGORIES:
            raise ValueError(f"not a D202 content category: {category!r}")
        if type(handler.handler) is not VersionRef:
            raise TypeError("a content handler names its exact VersionRef")
        if category in self._installed:
            raise ValueError(f"category {category} already has a current handler")
        return ContentHandlers({**self._installed, category: handler})

    @property
    def categories(self) -> tuple[str, ...]:
        return tuple(c for c in CATEGORIES if c in self._installed)

    def require(self, category: str) -> ContentHandler:
        found = self._installed.get(category)
        if found is None:
            raise CommitRefusal(
                "semantic_handler_missing", "unavailable", f"no registered {category} handler"
            )
        return found


NO_HANDLERS = ContentHandlers()


def judge_union(
    conn: Connection, context: ContentContext, handlers: ContentHandlers
) -> tuple[dict[str, str], tuple[HeadChange, ...]]:
    """Every item's registered owner and every head change, by the registered handlers (a
    category with items and no handler refuses before any handler runs)."""
    present = [c for c in CATEGORIES if context.union.of(c)]
    chosen = [(c, handlers.require(c)) for c in present]
    owning = set(context.proposal.owning_scopes)
    owners: dict[str, str] = {}
    heads: list[HeadChange] = []
    for category, handler in chosen:
        items = context.union.of(category)
        judgement = handler.judge(conn, context, items)
        if type(judgement) is not Judgement:
            raise _result(category, "not a Judgement")
        given = dict(judgement.owners)
        if set(given) != {i.key for i in items}:
            raise _result(category, "not exactly its items' keys")
        if any(type(v) is not str or v not in owning for v in given.values()):
            raise _result(category, "an owner is not an owning scope")
        if type(judgement.head_changes) is not tuple or any(
            type(h) is not HeadChange for h in judgement.head_changes
        ):
            raise _result(category, "head changes are not exact HeadChange values")
        owners.update(given)
        heads += judgement.head_changes
    return owners, tuple(heads)


def _result(category: str, detail: str) -> CommitRefusal:
    return CommitRefusal("semantic_handler_result", "unavailable", f"{category}: {detail}")
