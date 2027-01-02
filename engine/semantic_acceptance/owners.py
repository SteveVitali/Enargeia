"""What landed owners can tell the assertion handler today (D-SEM04E-4, D-DATA02C-5;
ADR-285 §8). What nobody records stays unknown, and unknown refuses the change.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any, Final

from engine.canonical_commits import conforms
from engine.canonical_content import ContentContext, NativeRef
from engine.codec import CodecError, Json, VersionRef, encode, parse
from engine.native_acceptance import read_observation
from engine.native_handles import read_handle
from engine.normalization import covers
from engine.ontology import OntologyRegistry, Problem, check_proposal
from engine.schemas import C202
from engine.semantic_eligibility import AssertionEvidence, Replaced
from engine.semantic_rules import plain

from .envelopes import read_accepted_assertion
from .records import ASSERTION, AssertionIdentity, Connection

SOURCE_RECORD: Final = "source_record"
OBSERVATION: Final = "C201.NativeObservationV2"
UNREGISTERED: Final = "predicate_unregistered"


@dataclass(frozen=True, slots=True)
class StoredHandles:
    """``NativeReferences`` over the registered native handles. Only a source record resolves: no
    owner registers an entity, and neither an observation nor a batch is stored at a knowledge
    sequence a base snapshot could be compared with."""

    resolver: VersionRef

    def resolve(
        self, conn: Connection, refs: tuple[NativeRef, ...], *, scopes: Sequence[str],
        base_snapshot: tuple[tuple[str, int], ...], tenant_id: str,
    ) -> frozenset[NativeRef]:  # fmt: skip
        base = {scope: cut for scope, cut in base_snapshot if scope in scopes}
        found = set()
        for ref in refs:
            held = read_handle(conn, tenant_id, ref.id) if ref.kind == SOURCE_RECORD else None
            if held and held.verified and held.created_sequence <= base.get(held.scope_id, 0):
                found.add(ref)
        return frozenset(found)


@dataclass(frozen=True, slots=True)
class StoredAssertions:
    """``RecordReferences`` over the accepted assertions: a reference names one by its identity and
    its record digest, and it was accepted by the base snapshot."""

    @property
    def kinds(self) -> frozenset[str]:
        return frozenset({ASSERTION})

    def accepted(
        self, conn: Connection, refs: tuple[VersionRef, ...],
        base_snapshot: tuple[tuple[str, int], ...], tenant_id: str,
    ) -> frozenset[VersionRef]:  # fmt: skip
        base = dict(base_snapshot)
        found = set()
        for ref in refs:
            held = read_accepted_assertion(conn, tenant_id, AssertionIdentity(ref.id, ref.version))
            if held and held.ref == ref and held.sequence <= base.get(held.scope_id, 0):
                found.add(ref)
        return frozenset(found)


@dataclass(frozen=True, slots=True)
class OntologySignatures:
    """``PredicateSignatures`` over the one ontology registry."""

    registry: OntologyRegistry

    def conforms(
        self, realm: str, body: Mapping[str, Any], scope: Mapping[str, Any]
    ) -> bool | None:
        try:
            exact = parse(encode(plain(body)))
        except CodecError:
            return False
        checked = check_proposal(
            exact, partial(self.registry.resolve_predicate, realm),
            partial(self.registry.resolve_type, realm), partial(_structure, plain(body)),
        )  # fmt: skip
        if any(p.code == UNREGISTERED for p in checked.problems):
            return None
        return not checked.problems


def _structure(body: dict[str, Any], _: Json) -> list[Problem]:
    valid = conforms(body, C202, "AssertionProposalV2")
    return [] if valid else [Problem("/", "schema_invalid")]


@dataclass(frozen=True, slots=True)
class StoredEvidence:
    """``AssertionEvidence`` from the accepted observations and assertions. ``others`` answers what
    no landed owner records: the scope one assertion falls in (``placed``) and whether a registered
    evidence locator is exact (``located``). Without it both are unknown."""

    others: AssertionEvidence | None = None

    def placed(
        self, conn: Connection, body: Mapping[str, Any], scope: Mapping[str, Any],
        context: ContentContext,
    ) -> Mapping[str, Any] | None:  # fmt: skip
        return None if self.others is None else self.others.placed(conn, body, scope, context)

    def located(
        self, conn: Connection, locators: Sequence[Mapping[str, Any]], body: Mapping[str, Any],
        scope: Mapping[str, Any], context: ContentContext,
    ) -> bool | None:  # fmt: skip
        if self.others is None:
            return None
        return self.others.located(conn, locators, body, scope, context)

    def covered(
        self, conn: Connection, body: Mapping[str, Any], context: ContentContext
    ) -> bool | None:
        cited = [e["observation_ref"] for e in (*body["support"], *body["contrary"])]
        found = [_observation(conn, ref, context) for ref in cited]
        known = [o for o in found if o is not None]
        if not known or len(known) != len(found):
            return None
        return all(covers(dict(body["current_policy_binding"]), o) for o in known)

    def clock(
        self, conn: Connection, observation: Mapping[str, Any], context: ContentContext
    ) -> Mapping[str, Any] | None:
        found = _observation(conn, observation, context)
        return None if found is None else dict(found["observation_clock"])

    def replaced(
        self, conn: Connection, ref: Mapping[str, Any], body: Mapping[str, Any],
        scope: Mapping[str, Any], context: ContentContext,
    ) -> Replaced | None:  # fmt: skip
        """The accepted assertion ``ref`` names by its record digest, at the base snapshot."""
        if ref["kind"] != ASSERTION or "digest" not in ref:
            return None
        identity = AssertionIdentity(ref["id"], ref["version"])
        found = read_accepted_assertion(conn, context.tenant_id, identity)
        if found is None:
            return None
        envelope = found.envelope()
        base = dict(context.union.base_snapshot)
        if envelope["record_digest"] != ref["digest"] or found.sequence > base.get(
            found.scope_id, 0
        ):
            return None
        closed = conn.execute(
            b"SELECT 1 FROM engine_p2.assertion_closure WHERE assertion_id = %s AND version = %s",
            (identity.assertion_id, identity.version),
        ).fetchone()
        old = envelope["proposal"]
        return Replaced(old["subject"], old["predicate"], found.scope_id, closed is None)


def _observation(
    conn: Connection, ref: Mapping[str, Any], context: ContentContext
) -> dict[str, Any] | None:
    """The accepted observation, in a scope the change reads. Its identity has no version and no
    digest (C201), so a reference that states one is not to a stored fact: unknown."""
    if dict(ref) != {"kind": OBSERVATION, "id": ref["id"]}:
        return None
    found = read_observation(conn, context.tenant_id, ref["id"])
    readable = {scope for scope, _ in context.union.base_snapshot}
    return found[1] if found is not None and found[0] in readable else None
