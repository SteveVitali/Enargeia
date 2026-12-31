"""The exact stored content of one change, and whether the accepted rows are all of it (ADR-286
§4, ADR-287 §1). The act writes from it, and every later reading of a group is compared with it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.canonical_commits import ChangeProposal, read_allocation, resolve
from engine.canonical_content import ContentLimits, assemble, decode_dependencies, resolver
from engine.codec import CodecError, SubjectError, owner_digest
from engine.semantic_rules import plain

from .accepted_rows import semantic_digest
from .records import AcceptedAssertion, Connection, refuse, require

CATEGORY: Final = "assertion_effects"
ARTIFACT_PROFILE: Final = "logical-artifact/1"
_PROFILE: Final = (
    b"SELECT digest_subject FROM engine_p2.artifact_version WHERE kind = %s AND artifact_id = %s"
    b" AND version = %s"
)


@dataclass(frozen=True, slots=True)
class Proposed:
    """One proposed item and the scope that owns it."""

    scope_id: str
    body: dict[str, Any] = field(repr=False)


@dataclass(frozen=True, slots=True)
class ChangeContent:
    """The proposed assertions by effect ID, and the other categories that have content, with
    their items."""

    assertions: Mapping[str, Proposed]
    others: tuple[str, ...] = ()
    items: Mapping[str, tuple[Proposed, ...]] = field(default_factory=dict, repr=False)


def fits_digest(profile: object, body: Mapping[str, Any] | None, digest: str) -> bool:
    """Whether a stored artifact's body has its digest, as far as that can be told: one kept
    elsewhere, or registered under another digest profile, is not judged (D-DATA02D-9)."""
    if profile != ARTIFACT_PROFILE or body is None:
        return True
    try:
        return owner_digest(ARTIFACT_PROFILE, dict(body)).hex == digest
    except (CodecError, SubjectError):
        return False


def change_content(
    conn: Connection, change: ChangeProposal, limits: ContentLimits
) -> ChangeContent:
    """The content ``change`` names, exactly as stored."""
    readable, named = change.readable_scopes, change.references["proposed_content_manifest"]
    manifest = resolve(conn, named, scopes=readable)
    allocation = resolve(conn, change.references["allocation_manifest_ref"], scopes=readable)
    if manifest is None or manifest.body is None or allocation is None:
        raise refuse("content_unavailable", "unavailable", "not retained inline")
    (profile,) = conn.execute(_PROFILE, (named.kind, named.id, named.version)).fetchone() or (None,)
    require(fits_digest(profile, manifest.body, named.digest), "content_digest_differs",
            "unavailable", named.id)  # fmt: skip
    union = assemble(manifest.body, resolver(conn, readable), limits)
    owners = dict(read_allocation(conn, allocation, readable, max_partitions=limits.max_partitions,
                                  max_rows=limits.max_items))  # fmt: skip
    require(owners.keys() == {i.key for i in union.items}, "allocation_differs", "unavailable",
            allocation.ref.id)  # fmt: skip
    others = tuple(sorted({i.category for i in union.items} - {CATEGORY}))
    items = {c: tuple(Proposed(owners[i.key], plain(i.body)) for i in union.of(c)) for c in others}
    assertions = {
        i.body["effect_id"]: Proposed(owners[i.key], plain(i.body)) for i in union.of(CATEGORY)
    }
    return ChangeContent(assertions, others, items)


def change_edges(conn: Connection, change: ChangeProposal) -> list[Any]:
    """The edges of the lineage manifest ``change`` was accepted with, exactly as stored."""
    named = change.references["lineage_manifest"]
    held = resolve(conn, named, scopes=change.readable_scopes)
    if held is None or held.body is None:
        raise refuse("lineage_unavailable", "unavailable", "not retained inline")
    (profile,) = conn.execute(_PROFILE, (named.kind, named.id, named.version)).fetchone() or (None,)
    require(fits_digest(profile, held.body, named.digest), "lineage_digest_differs", "unavailable",
            named.id)  # fmt: skip
    edges: list[Any] = decode_dependencies(held.body, "lineage_malformed")["edges"]
    return edges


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
