"""The content union's cross-item references, resolved across the whole generation before any
handler judges an item (D202 x_required_semantic_checks/15, canonical §11.4: "Duplicate key,
missing partition, unknown closure or count mismatch rejects the whole generation"; ADR-193 §1).

The references the content owner resolves are the D201 ``LogicalRef`` members the D202 content
items define (``REFERENCE_MEMBERS``):

* a closure (``closure_refs``): the item itself, the exact reference to the record it closes;
* a support attachment (``support_attachments``): its ``assertion_ref`` and ``observation_refs``;
* an identity plan (``membership_plans``): its ``support_refs``, ``contrary_refs`` and
  ``supersedes_decision_refs``;
* a relationship plan (``relation_plans``): its ``evidence_refs``.

A ``LogicalRef`` is a ``VersionRef`` or a ``NativeRef``. A ``VersionRef`` resolves when it is the
exact ``artifact`` identity of a plan or attachment in the union itself, or an artifact accepted in
the change's base snapshot: stored with exactly its digest in a readable scope and bound there
(``engine_p2.accepted_artifact``) at a sequence at or below the base snapshot's cut for that scope
(``accepted_in_base``: never a kind/id match, a staged body, a later commit or another scope). A
``NativeRef`` (an F1/F2/F3/C201/D201 native identity) resolves only through the explicit
``NativeReferences`` seam its owner installs; with none installed, any native reference refuses
the whole change as ``reference_resolver_unavailable`` (unavailable, D-DATA02C-5), never handed to
a semantic handler silently.

A ``VersionRef`` of a kind that is no artifact, such as an accepted assertion, resolves only
through the ``RecordReferences`` seam of the record's owner, for exactly the kinds the seam names
(ADR-289 §4). Without it such a reference is looked for among the artifacts and found nowhere.

An unresolved closure is ``closure_unknown``; any other unresolved reference is
``reference_unresolved`` (both invalid: the whole generation is refused). More references than the
admitted bound defer the change (``content_deferred_oversize``), before any is resolved.

Resolution is structural: it proves the referent exists where the generation may read it, never
that the reference is semantically apt (the registered handlers judge that, and the assertion
handler owns its own support and contrary locators, D202 check 0).

Every other reference member of the content belongs to its category's registered handler and is
not resolved here (ADR-194 §4): the assertion effect's ``replaces`` and
``observation_clocks[].observation_ref``, a relation plan's embedded ``effect``,
``publication_reset_obligations`` and the plans' ``impact_manifest_ref``,
``lineage_manifest_ref`` and ``policy_ref``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

import psycopg

from engine.codec import VersionRef

from .documents import refuse
from .union import ContentLimits, ContentUnion

Connection = psycopg.Connection[Any]
# Each content category and the members of its items that hold LogicalRefs: ("", False) is the
# item itself; a True flag marks a list of references.
REFERENCE_MEMBERS: Final[Mapping[str, tuple[tuple[str, bool], ...]]] = {
    "closure_refs": (("", False),),
    "support_attachments": (("assertion_ref", False), ("observation_refs", True)),
    "membership_plans": (
        ("support_refs", True),
        ("contrary_refs", True),
        ("supersedes_decision_refs", True),
    ),
    "relation_plans": (("evidence_refs", True),),
}
_VERSIONED: Final = ("membership_plans", "relation_plans", "support_attachments")


@dataclass(frozen=True, slots=True)
class NativeRef:
    """A D201 ``NativeRef``: an exact native identity (kind and id)."""

    kind: str
    id: str


@dataclass(frozen=True, slots=True)
class Reference:
    """One cross-item reference: where it is listed and what it names."""

    category: str
    item_key: str
    member: str
    target: VersionRef | NativeRef


class NativeReferences(Protocol):
    """The native-reference owner's seam: which of ``refs`` resolve for the change (its exact
    native records admitted and visible in the change's readable scopes at its base snapshot)."""

    @property
    def resolver(self) -> VersionRef: ...

    def resolve(
        self,
        conn: Connection,
        refs: tuple[NativeRef, ...],
        *,
        scopes: Sequence[str],
        base_snapshot: tuple[tuple[str, int], ...],
        tenant_id: str,
    ) -> frozenset[NativeRef]:
        """The resolved subset of ``refs``."""
        ...


class RecordReferences(Protocol):
    """The seam of the owner of versioned records that are no artifacts: which of ``refs``, each of
    one of ``kinds``, were accepted at the change's base snapshot with exactly their digest."""

    @property
    def kinds(self) -> frozenset[str]: ...

    def accepted(
        self, conn: Connection, refs: tuple[VersionRef, ...],
        base_snapshot: tuple[tuple[str, int], ...], tenant_id: str,
    ) -> frozenset[VersionRef]:  # fmt: skip
        """The accepted subset of ``refs``."""
        ...


AcceptedInBase = Callable[[tuple[VersionRef, ...]], frozenset[VersionRef]]
NativeResolve = Callable[[tuple[NativeRef, ...]], frozenset[NativeRef]]


def references(union: ContentUnion) -> tuple[Reference, ...]:
    """Every cross-item reference of ``union`` (module docstring), in item order."""
    found: list[Reference] = []
    for item in union.items:
        for member, listed in REFERENCE_MEMBERS.get(item.category, ()):
            value: Any = item.body if not member else item.body[member]
            for target in value if listed else (value,):
                found.append(Reference(item.category, item.key, member, _target(target)))
    return tuple(found)


def _target(value: Mapping[str, Any]) -> VersionRef | NativeRef:
    if "digest" in value:  # schema-valid: a VersionRef, else a NativeRef
        return VersionRef.from_json(dict(value))
    return NativeRef(str(value["kind"]), str(value["id"]))


def require_references(
    union: ContentUnion,
    accepted: AcceptedInBase,
    native: NativeResolve | None,
    limits: ContentLimits,
) -> None:
    """Refuse unless every cross-item reference of ``union`` resolves (module docstring)."""
    listed = references(union)
    if len(listed) > limits.max_references:
        raise refuse(
            "content_deferred_oversize", "more references than the admitted bound", "unavailable"
        )
    in_union = {
        VersionRef.from_json(dict(item.body["artifact"]))
        for item in union.items
        if item.category in _VERSIONED
    }
    versioned = tuple(
        dict.fromkeys(
            r.target
            for r in listed
            if isinstance(r.target, VersionRef) and r.target not in in_union
        )
    )
    natives = tuple(dict.fromkeys(r.target for r in listed if isinstance(r.target, NativeRef)))
    if natives and native is None:
        raise refuse(
            "reference_resolver_unavailable", "no native reference resolver is installed",
            "unavailable",
        )  # fmt: skip
    resolved: set[VersionRef | NativeRef] = set(in_union)
    if versioned:
        resolved |= accepted(versioned)
    if natives and native is not None:
        answer = native(natives)
        if type(answer) is not frozenset or not answer <= set(natives):
            raise refuse(
                "reference_resolver_result", "not a subset of the native references asked",
                "unavailable",
            )  # fmt: skip
        resolved |= answer
    for reference in listed:
        if reference.target in resolved:
            continue
        if reference.category == "closure_refs":
            raise refuse("closure_unknown", f"closure {reference.item_key} resolves nowhere")
        raise refuse(
            "reference_unresolved",
            f"{reference.category} {reference.item_key} {reference.member} resolves nowhere",
        )


def accepted_in_base(
    conn: Connection, scopes: Sequence[str], base_snapshot: tuple[tuple[str, int], ...]
) -> AcceptedInBase:
    """The kernel-backed ``AcceptedInBase`` of a change (module docstring): one query for all
    references, exact identity and digest, a readable scope, accepted at or below the cut."""
    cuts = {scope: sequence for scope, sequence in base_snapshot if scope in set(scopes)}

    def found(refs: tuple[VersionRef, ...]) -> frozenset[VersionRef]:
        rows = conn.execute(
            b"SELECT a.kind, a.artifact_id, a.version, a.digest, a.scope_id,"
            b" aa.knowledge_sequence FROM engine_p2.accepted_artifact aa"
            b" JOIN engine_p2.artifact_version a USING (scope_id, kind, artifact_id, version)"
            b" WHERE aa.scope_id = ANY(%s) AND (aa.kind, aa.artifact_id, aa.version) IN"
            b" (SELECT * FROM unnest(%s::text[], %s::text[], %s::text[]))",
            (
                list(cuts), [r.kind for r in refs], [r.id for r in refs],
                [r.version for r in refs],
            ),
        ).fetchall()  # fmt: skip
        wanted = set(refs)
        return frozenset(
            ref
            for kind, artifact_id, version, digest, scope, sequence in rows
            if (ref := VersionRef(kind, artifact_id, version, digest)) in wanted
            and int(sequence) <= cuts[scope]
        )

    return found


def with_records(
    conn: Connection, artifacts: AcceptedInBase, records: RecordReferences | None,
    base_snapshot: tuple[tuple[str, int], ...], tenant_id: str,
) -> AcceptedInBase:  # fmt: skip
    """``artifacts``, with the references of the record owner's kinds answered by that owner."""
    if records is None:
        return artifacts
    kinds = records.kinds

    def found(refs: tuple[VersionRef, ...]) -> frozenset[VersionRef]:
        theirs = tuple(r for r in refs if r.kind in kinds)
        others = tuple(r for r in refs if r.kind not in kinds)
        answer: object = frozenset()
        if theirs:
            answer = records.accepted(conn, theirs, base_snapshot, tenant_id)
        if type(answer) is not frozenset or not answer <= set(theirs):
            raise refuse(
                "reference_resolver_result", "not a subset of the record references asked",
                "unavailable",
            )  # fmt: skip
        return answer | (artifacts(others) if others else frozenset())

    return found
