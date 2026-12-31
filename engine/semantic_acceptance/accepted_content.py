"""The exact stored content of one change, and whether the accepted rows are all of it (ADR-286
§4). The act writes from it, and every later reading of a group is compared with it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.canonical_commits import ChangeProposal, read_allocation, resolve
from engine.canonical_content import ContentLimits, assemble, resolver
from engine.semantic_rules import plain

from .accepted_rows import semantic_digest
from .records import AcceptedAssertion, Connection, refuse, require

CATEGORY: Final = "assertion_effects"


@dataclass(frozen=True, slots=True)
class Proposed:
    """One proposed assertion and the scope that owns it."""

    scope_id: str
    body: dict[str, Any] = field(repr=False)


@dataclass(frozen=True, slots=True)
class ChangeContent:
    """The proposed assertions by effect ID, and the other categories that have content."""

    assertions: Mapping[str, Proposed]
    others: tuple[str, ...] = ()


def change_content(
    conn: Connection, change: ChangeProposal, limits: ContentLimits
) -> ChangeContent:
    """The content ``change`` names, exactly as stored."""
    readable = change.readable_scopes
    manifest = resolve(conn, change.references["proposed_content_manifest"], scopes=readable)
    allocation = resolve(conn, change.references["allocation_manifest_ref"], scopes=readable)
    if manifest is None or manifest.body is None or allocation is None:
        raise refuse("content_unavailable", "unavailable", "not retained inline")
    union = assemble(manifest.body, resolver(conn, readable), limits)
    owners = dict(read_allocation(conn, allocation, readable, max_partitions=limits.max_partitions,
                                  max_rows=limits.max_items))  # fmt: skip
    others = {i.category for i in union.items} - {CATEGORY}
    assertions = {
        i.body["effect_id"]: Proposed(owners[i.key], plain(i.body)) for i in union.of(CATEGORY)
    }
    return ChangeContent(assertions, tuple(sorted(others)))


def require_complete(
    found: tuple[AcceptedAssertion, ...], content: ChangeContent, cuts: Mapping[str, int],
    group_id: str,
) -> None:  # fmt: skip
    """Refuse unless ``found`` is every assertion of the change once, at its owning scope's
    commit and with the content's own body."""
    proposed = content.assertions
    whole = len(found) == len(proposed) == len({a.effect_id for a in found}) and all(
        (one := proposed.get(a.effect_id)) is not None
        and (a.scope_id, a.sequence) == (one.scope_id, cuts.get(one.scope_id))
        and a.envelope()["semantic_digest"] == semantic_digest(a.identity, one.body)
        for a in found
    )
    require(whole, "accepted_rows_differ", "unavailable", group_id)
