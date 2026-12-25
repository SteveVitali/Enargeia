"""The exact-reference checks the proposal owners share.

``Resolver`` resolves what a proposal cites, never by ID alone and never to a newer or other
version: a ``SemanticRule`` or ``TransformRule`` through the one rule registry
(``engine.semantic_rules.SemanticRules.resolve``) with the body kind its slot needs
(``vocabulary.RULE_SLOTS``), a profile version through ``engine.semantic_knowledge``, an evidence
view through the profile owner's ``EvidenceSource``, and every other artifact through the
``ProposalReferences`` seam. An expression's citations (``engine.semantic_rules.value_citations``:
bounded, structurally parsed selectors, no derived native-subject handle) are judged by the slot
the rule owner assigns them. Unknown authority is ``unavailable``; a missing seam refuses (503)
rather than resolving nothing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from engine.semantic_knowledge import EvidenceSource, KnowledgeRefusal, SourceProfiles
from engine.semantic_rules import (
    RuleRefusal,
    SemanticRules,
    plain,
    same,
    value_citations,
)

from .records import ProposalReferences, ProposalRefusal, RefusalKind, Version
from .vocabulary import PROFILE_KIND, RULE_KIND, RULE_SLOTS, TRANSFORM_KIND, VIEW_KIND

# The Scope members that are lists (an inner scope lists a subset) and the single ones (equal).
_SCOPE_LISTS = ("family_ids", "source_refs", "jurisdictions", "representation_versions")
_SCOPE_SINGLE = ("task_kind", "relation_class", "consequence_class", "population_ref")


def scope_problems(
    inner: Mapping[str, Any], outer: Mapping[str, Any], pointer: str
) -> list[tuple[str, str]]:
    """Where ``inner`` (a C202 ``Scope``) reaches beyond ``outer``: each listed member a subset,
    each single member equal (``scope_beyond``)."""
    problems = []
    for name in _SCOPE_LISTS:
        if not all(any(plain(i) == plain(o) for o in outer[name]) for i in inner[name]):
            problems.append(("scope_beyond", f"{pointer}/{name}"))
    for name in _SCOPE_SINGLE:
        if plain(inner[name]) != plain(outer[name]):
            problems.append(("scope_beyond", f"{pointer}/{name}"))
    return problems


def repeated(values: Sequence[Any], pointer: str, code: str) -> None:
    seen: list[Any] = []
    for i, value in enumerate(values):
        if any(plain(value) == plain(s) for s in seen):
            raise ProposalRefusal("invalid", code, f"{pointer}/{i}")
        seen.append(value)


class Resolver:
    def __init__(
        self,
        rules: SemanticRules,
        profiles: SourceProfiles,
        evidence: EvidenceSource,
        references: ProposalReferences | None,
    ) -> None:
        self.rules = rules
        self.profiles = profiles
        self.evidence = evidence
        self.references = references

    def cited(self, realm: str, tenant_id: str, member: str, ref: Any, pointer: str) -> None:
        """A seam-resolved citation (``reference_unresolved`` at ``pointer``)."""
        if self.references is None:
            raise ProposalRefusal("unavailable", "references_unavailable")
        if not self.references.resolves(realm, tenant_id, member, plain(ref)):
            raise ProposalRefusal("invalid", "reference_unresolved", pointer)

    def rule(self, realm: str, tenant_id: str, slot: str, ref: Any, pointer: str) -> None:
        """A recorded ``SemanticRule`` of the body kind ``slot`` needs."""
        found = None
        if ref.get("kind") == RULE_KIND:
            found = self.rules.resolve(realm, ref, tenant_id=tenant_id)
        if found is None:
            raise ProposalRefusal("invalid", "rule_unresolved", pointer)
        if found.document()["body"]["kind"] != RULE_SLOTS[slot]:
            raise ProposalRefusal("invalid", "rule_wrong_kind", pointer)

    def rules_at(self, realm: str, tenant_id: str, slot: str, refs: Any, pointer: str) -> None:
        for i, ref in enumerate(refs):
            self.rule(realm, tenant_id, slot, ref, f"{pointer}/{i}")

    def key_rule(self, realm: str, tenant_id: str, ref: Any, pointer: str) -> None:
        """A key pair's rule: a recorded rule or transform of the tenant, else a pinned
        artifact."""
        if ref.get("kind") in (RULE_KIND, TRANSFORM_KIND):
            if self.rules.resolve(realm, ref, tenant_id=tenant_id) is None:
                raise ProposalRefusal("invalid", "rule_unresolved", pointer)
            return
        self.cited(realm, tenant_id, "key_rule_ref", ref, pointer)

    def expression(self, realm: str, tenant_id: str, expression: Any, pointer: str) -> None:
        """Bound and walk a value expression; its citations are judged by the rule owner exactly
        as it judges its own (``SemanticRules.judge_citations``)."""
        try:
            citations = value_citations(expression, pointer)
            self.rules.judge_citations(realm, citations, tenant_id=tenant_id)
        except RuleRefusal as refusal:
            kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "invalid"
            raise ProposalRefusal(kind, refusal.code, refusal.pointer) from None

    def profile(self, realm: str, tenant_id: str, ref: Any, pointer: str) -> Version | Any:
        """The tenant's profile version named exactly by ``ref``."""
        if ref.get("kind") != PROFILE_KIND:
            raise ProposalRefusal("invalid", "profile_ref_wrong_kind", pointer)
        state = self.profiles.profile(realm, str(ref["id"]), tenant_id=tenant_id)
        version = None if state is None else state.version(str(ref["version"]))
        if version is None or not same(version.ref, ref):
            raise ProposalRefusal("invalid", "profile_unresolved", pointer)
        return version

    def view(
        self, realm: str, tenant_id: str, ref: Any, now: datetime, pointer: str
    ) -> tuple[Mapping[str, Any], str]:
        """The tenant's exact current evidence view and its lifecycle."""
        if ref.get("kind") != VIEW_KIND:
            raise ProposalRefusal("invalid", "evidence_view_wrong_kind", pointer)
        try:
            found = self.evidence.view(realm, tenant_id, plain(ref), now)
        except KnowledgeRefusal as refusal:
            kind: RefusalKind = "unavailable" if refusal.kind == "unavailable" else "forbidden"
            raise ProposalRefusal(kind, refusal.code, pointer) from None
        if found is None:
            raise ProposalRefusal("invalid", "evidence_view_unresolved", pointer)
        return found


def in_view(item: Mapping[str, Any], view: Mapping[str, Any]) -> bool:
    return any(plain(item) == plain(e) for e in view.get("evidence", ()))
