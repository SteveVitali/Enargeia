"""The ``support_attachments`` content: an accepted assertion was observed again (09 §4.3, §7.4;
D202 x_required_semantic_checks/13; ADR-289 §3).

A ``SupportAttachment`` says that a later accepted observation supports the same accepted
assertion. It changes nothing about the assertion, what supported it at an earlier cut, or any
conclusion: a changed meaning is a new assertion, which this handler refuses to hide in an
attachment. ``SupportHandler`` accepts one only when

* it names, by its record digest, one accepted assertion of the tenant that is not closed, that was
  accepted by the change's base, whose own scope the change owns and whose own observations were
  not corrected since;
* each observation is an accepted C201 V2 observation the change may read, of the same native
  occurrence as the assertion's subject, not corrected since, covered by the change's current
  ``derive`` use, and of a capture that neither the assertion nor an attachment to it cites yet:
  one capture is one observation of support, whatever its observations are called; and
* each observation states the same assertion again. ``repeats`` shows that for an observation
  whose record says exactly what the cited one says under the same native contract: a program reads
  nothing else (09 §4.5), so it would answer the same. For any other observation nobody landed can
  say it, and ``Restatements`` is the port for who can. Not connected, it is unknown and refused.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

from engine.canonical_content import (
    ContentContext,
    ContentItem,
    Judgement,
    NativeRef,
    NativeReferences,
)
from engine.codec import VersionRef
from engine.evaluation_design import instant_of, parse_instant
from engine.native_acceptance import read_corrections, read_observation
from engine.native_handles import read_attachments
from engine.normalization import covers
from engine.semantic_acceptance import AcceptedAssertion, AssertionIdentity, read_accepted_assertion
from engine.semantic_rules import plain

from .dependence import capture_of
from .records import ASSERTION, OBSERVATION, Connection, Doc, refuse, require

CATEGORY: Final = "support_attachments"
_SOURCE_RECORD: Final = "source_record"
# The members of an observation that say what the record states and under which contract. The rest
# says when, where and by which run it was captured, and is that of the new observation.
_STATED: Final = (
    "resource_ref", "resource_epoch", "namespace", "native_key_fields", "native_key_values",
    "key_status", "grain", "fields", "profile_ref", "parser_ref", "projection_ref",
    "source_clocks", "anomaly_refs", "native_preservation_profile_ref",
    "canonical_semantics_status",
)  # fmt: skip


class Restatements(Protocol):
    def restates(
        self, conn: Connection, tenant_id: str, assertion: Doc, observation: Doc
    ) -> bool | None:
        """Whether the program of ``assertion`` (a D201 envelope), under the assertion's own
        activation, says exactly the same of ``observation``; ``None``: unknown."""
        ...


@dataclass(frozen=True, slots=True)
class SupportReferences:
    """``NativeReferences`` for a change with support attachments. An observation resolves once a
    registration of the tenant attached it to a native handle at a commit of the base snapshot:
    that is the only knowledge sequence anybody records for one. Every other reference is
    ``others``' to resolve."""

    resolver: VersionRef
    others: NativeReferences

    def resolve(
        self, conn: Connection, refs: tuple[NativeRef, ...], *, scopes: Sequence[str],
        base_snapshot: tuple[tuple[str, int], ...], tenant_id: str,
    ) -> frozenset[NativeRef]:  # fmt: skip
        base = {scope: cut for scope, cut in base_snapshot if scope in scopes}
        observed = [r.id for r in refs if r.kind == OBSERVATION]
        rest = tuple(r for r in refs if r.kind != OBSERVATION)
        found = frozenset[NativeRef]()
        if rest:
            found = self.others.resolve(
                conn, rest, scopes=scopes, base_snapshot=base_snapshot, tenant_id=tenant_id
            )
        rows = conn.execute(
            b"SELECT DISTINCT source_record_id FROM engine_p2.native_handle_attachment"
            b" WHERE observation_id = ANY(%s) ORDER BY 1",
            (observed,),
        ).fetchall()
        known = {
            a.observation_id
            for (record,) in rows
            for a in read_attachments(conn, tenant_id, str(record))
            if a.sequence <= base.get(a.scope_id, 0)
        }
        return found | {NativeRef(OBSERVATION, name) for name in observed if name in known}


@dataclass(frozen=True, slots=True)
class SupportHandler:
    """The ``ContentHandler`` of support attachments (module docstring)."""

    handler: VersionRef
    restatements: Restatements | None = None

    @property
    def category(self) -> str:
        return CATEGORY

    def judge(
        self, conn: Connection, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        owners, taken = {}, dict[VersionRef, set[str]]()
        for item in items:
            assertion = self._assertion(conn, context, item.body)
            if assertion.ref not in taken:
                taken[assertion.ref] = _cited(conn, context.tenant_id, assertion)
            cited = taken[assertion.ref]
            self._observations(conn, context, item.body, assertion, cited)
            owners[item.key] = assertion.scope_id
        return Judgement(owners)

    def _assertion(self, conn: Connection, context: ContentContext, body: Doc) -> AcceptedAssertion:
        lineage = context.union.dependency_manifest.to_json()
        require(plain(body["dependency_manifest_ref"]) == lineage, "attachment_dependency",
                "invalid", "not the change's dependency manifest")  # fmt: skip
        produced = parse_instant(body["produced_at"])
        require(produced <= instant_of(context.now), "attachment_not_produced", "invalid")
        found = attached_assertion(conn, context.tenant_id, body)
        proposal = found.envelope()["proposal"]
        require(proposal["operation"] != "retract", "attachment_to_retraction", "invalid")
        require(not is_closed(conn, found), "assertion_closed", "stale")
        base = dict(context.union.base_snapshot)
        require(found.sequence <= base.get(found.scope_id, 0), "assertion_not_in_base", "stale")
        require(found.scope_id in context.proposal.owning_scopes, "attachment_scope", "invalid",
                "the change does not own the assertion's scope")  # fmt: skip
        own = sorted({e["observation_ref"]["id"] for e in proposal["support"]})
        require(not read_corrections(conn, context.tenant_id, own), "assertion_evidence_corrected",
                "stale")  # fmt: skip
        return found

    def _observations(
        self, conn: Connection, context: ContentContext, body: Doc, assertion: AcceptedAssertion,
        cited: set[str],
    ) -> None:  # fmt: skip
        envelope, tenant = assertion.envelope(), context.tenant_id
        refs = [plain(r) for r in body["observation_refs"]]
        exact = all(r == {"kind": OBSERVATION, "id": r["id"]} for r in refs)
        require(exact, "attachment_observation_kind", "unavailable", "not a V2 observation")
        names = [r["id"] for r in refs]
        subject = envelope["proposal"]["subject"]
        require(subject["kind"] == _SOURCE_RECORD, "subject_binding_unknown", "unavailable",
                "nobody binds an observation to an entity")  # fmt: skip
        ofthis = {a.observation_id for a in read_attachments(conn, tenant, subject["id"])}
        require(set(names) <= ofthis, "observation_of_another_record", "invalid")
        require(not read_corrections(conn, tenant, names), "observation_corrected", "stale")
        uses = _derive_uses(context, assertion.scope_id)
        readable = set(context.proposal.readable_scopes)
        for name in names:
            stored = read_observation(conn, tenant, name)
            if stored is None or stored[0] not in readable:
                raise refuse("observation_unavailable", "unavailable")
            capture = capture_of(stored[1])
            require(capture not in cited, "observation_already_cited", "conflict", name)
            cited.add(capture)
            require(any(covers(use, stored[1]) for use in uses), "observation_not_covered",
                    "forbidden")  # fmt: skip
            self._restated(conn, tenant, envelope, stored[1])

    def _restated(self, conn: Connection, tenant_id: str, envelope: Doc, observation: Doc) -> None:
        if repeats(conn, tenant_id, envelope["proposal"], observation):
            return
        answer: object = None
        if self.restatements is not None:
            answer = self.restatements.restates(conn, tenant_id, envelope, observation)
        require(type(answer) is bool, "restatement_unknown", "unavailable")
        require(answer is True, "meaning_not_restated", "invalid",
                "another meaning is a new assertion")  # fmt: skip


def attached_assertion(conn: Connection, tenant_id: str, body: Doc) -> AcceptedAssertion:
    """The accepted assertion an attachment names, by exactly its record digest."""
    ref = plain(body["assertion_ref"])
    found = None
    if ref["kind"] == ASSERTION and "digest" in ref:
        found = read_accepted_assertion(
            conn, tenant_id, AssertionIdentity(ref["id"], ref["version"])
        )
    if found is None or found.ref.to_json() != ref:
        raise refuse("attachment_assertion", "invalid", "not an accepted assertion")
    return found


def is_closed(conn: Connection, assertion: AcceptedAssertion) -> bool:
    name = assertion.identity
    query = b"SELECT 1 FROM engine_p2.assertion_closure WHERE assertion_id = %s AND version = %s"
    return conn.execute(query, (name.assertion_id, name.version)).fetchone() is not None


def repeats(conn: Connection, tenant_id: str, proposal: Doc, observation: Doc) -> bool:
    """Whether the one observation that ``proposal`` was made from states exactly what
    ``observation`` states. A join or a model may have read more than that one."""
    locators = (*proposal["support"], *proposal["contrary"], *proposal["observation_clocks"])
    used = {locator["observation_ref"]["id"] for locator in locators}
    alone = proposal["approved_join_ref"] is None and proposal["rule_model_ref"] is None
    if not alone or len(used) != 1:
        return False
    first = read_observation(conn, tenant_id, used.pop())
    return first is not None and all(
        plain(first[1][member]) == plain(observation[member]) for member in _STATED
    )


def _cited(conn: Connection, tenant_id: str, assertion: AcceptedAssertion) -> set[str]:
    """Every capture the assertion or an attachment to it cites already. Refused when one of their
    observations cannot be read: nobody could say then what is cited twice."""
    proposal, identity = assertion.envelope()["proposal"], assertion.identity
    own = {e["observation_ref"]["id"] for e in (*proposal["support"], *proposal["contrary"])}
    rows = conn.execute(
        b"SELECT o.observation_id FROM engine_p2.support_attachment a"
        b" JOIN engine_p2.support_observation o USING (scope_id, attachment_id, version)"
        b" WHERE a.assertion_id = %s AND a.assertion_version = %s",
        (identity.assertion_id, identity.version),
    ).fetchall()
    captures = set()
    for name in sorted(own | {str(row[0]) for row in rows}):
        stored = read_observation(conn, tenant_id, name)
        if stored is None:
            raise refuse("observation_unavailable", "unavailable", "one that is cited already")
        captures.add(capture_of(stored[1]))
    return captures


def _derive_uses(context: ContentContext, scope_id: str) -> list[Mapping[str, Any]]:
    """The ``derive`` uses the kernel judged current for the scope's participant."""
    return [
        dict(plain(binding))
        for participant in context.proposal.participants
        if participant.scope_id == scope_id
        for binding in participant.bindings
        if binding["gate_act"] == "derive"
    ]


__all__ = [
    "CATEGORY",
    "Restatements",
    "SupportHandler",
    "SupportReferences",
    "attached_assertion",
    "is_closed",
    "repeats",
]
