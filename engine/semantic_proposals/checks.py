"""The exact-reference checks the proposal owners share.

``Resolver`` resolves what a proposal cites, never by ID alone and never to a newer or other
version: a ``SemanticRule`` or ``TransformRule`` through the one rule registry
(``engine.semantic_rules.SemanticRules.resolve``) with the body kind its slot needs
(``vocabulary.RULE_SLOTS``), a profile version through ``engine.semantic_knowledge``, an evidence
view through the profile owner's ``EvidenceSource``, an ontology version or type through the one
``engine.ontology`` registry, and every other artifact through the ``ProposalReferences`` seam.
An expression's citations (``engine.semantic_rules.value_citations``: bounded, structurally parsed
selectors, no derived native-subject handle) are judged by the slot the rule owner assigns them.

Currentness (ADR-189 §2): a cited rule is current only while the rule owner reads it so
(``SemanticRules.currentness``: ``cited_stale``); a cited profile version only while it is its
profile's head (``profile_superseded``); an ontology version or type only while that exact
version is active in the registry (``ontology_version_not_current``). Unknown authority is
``unavailable``; a missing seam refuses (503) rather than resolving nothing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from engine.codec import unescape
from engine.ontology import ContractRef, OntologyRegistry
from engine.semantic_knowledge import EvidenceSource, KnowledgeRefusal, SourceProfiles
from engine.semantic_rules import (
    Recorded,
    RuleRefusal,
    SemanticRules,
    parse_selector,
    plain,
    same,
    value_citations,
)

from .records import ProposalReferences, ProposalRefusal, RefusalKind, Version
from .vocabulary import (
    E201_SCHEMA,
    ONTOLOGY_TYPE_KIND,
    ONTOLOGY_VERSION_KIND,
    PROFILE_KIND,
    RULE_KIND,
    RULE_SLOTS,
    TRANSFORM_KIND,
    VIEW_KIND,
)

# The ref kinds the one ontology registry answers (never the references seam).
ONTOLOGY_KINDS = frozenset({ONTOLOGY_VERSION_KIND, ONTOLOGY_TYPE_KIND})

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


Key = tuple[str | None, tuple[str, ...], bool, bool]


def selector_key(selector: str, pointer: str) -> Key:
    """A selector compared structurally: its alias, its pointer's reference tokens (RFC 6901,
    unescaped), whether it names the native-subject handle, and ``False`` (not a bare name);
    malformed text is refused (``selector_malformed`` at ``pointer``)."""
    try:
        parsed = parse_selector(selector, pointer)
    except RuleRefusal as refusal:
        raise ProposalRefusal("invalid", refusal.code, refusal.pointer) from None
    if parsed.handle:
        return parsed.alias, (), True, False
    tokens = tuple(unescape(t) for t in parsed.target.split("/")[1:])
    return parsed.alias, tokens, False, False


def unmapped_key(text: str, pointer: str) -> Key:
    """An ``unmapped_selectors`` entry compared structurally: a selector (``selector_key``) or a
    bare native field name (no alias, no pointer: the journey's form), which names the field a
    selector reads as its final reference token."""
    if type(text) is str and text and ":" not in text and not text.startswith(("/", "$")):
        return None, (text,), False, True
    return selector_key(text, pointer)


def selectors_overlap(left: Key, right: Key) -> bool:
    """Whether two structural selectors can name the same cell: a bare field name the other's
    final token (or the same name); else compatible aliases (equal, or either without one: the
    default observation), the same handle, and one pointer a token prefix of the other (a
    selector inside or containing the other)."""
    if left[3] or right[3]:
        bare, other = (left, right) if left[3] else (right, left)
        if other[3]:
            return bare[1] == other[1]
        return not other[2] and bool(other[1]) and other[1][-1] == bare[1][0]
    if left[0] is not None and right[0] is not None and left[0] != right[0]:
        return False
    if left[2] or right[2]:
        return left[2] == right[2]
    shorter, longer = sorted((left[1], right[1]), key=len)
    return longer[: len(shorter)] == shorter


def structure(value: Any, pointer: str) -> Any:
    """A bounded, already-walked expression compared structurally: every ``read`` selector
    parsed (``selector_key``), members by name, items in order."""
    if isinstance(value, Mapping):
        if value.get("op") == "read":
            return ("read", selector_key(str(value["selector"]), pointer))
        return tuple(sorted((str(k), structure(v, pointer)) for k, v in value.items()))
    if isinstance(value, list | tuple):
        return tuple(structure(v, pointer) for v in value)
    return plain(value)


def contract_ref(ref: Mapping[str, Any]) -> ContractRef:
    return ContractRef(
        E201_SCHEMA, str(ref["kind"]), str(ref["id"]), str(ref["version"]), str(ref["digest"])
    )


def active_in(ontology: OntologyRegistry, realm: str, ref: Mapping[str, Any]) -> bool:
    """Whether ``ref`` (an ``OntologyVersion``, or an ``OntologyType``
    ``<module_id>/<type_id>`` at a module version) names exactly a version the one ontology
    registry holds active now (kind, ID, version and digest; never a draft, reviewed,
    suspended, superseded or retired version)."""
    kind, identifier = ref.get("kind"), ref.get("id")
    if type(identifier) is not str or "version" not in ref or "digest" not in ref:
        return False
    if kind == ONTOLOGY_VERSION_KIND:
        found = contract_ref(ref)
        return ontology.resolve(realm, found) is not None and ontology.is_active(realm, found)
    if kind == ONTOLOGY_TYPE_KIND and identifier.count("/") == 1:
        module_id = identifier.split("/")[0]
        state = ontology.module(realm, module_id)
        record = (
            None
            if state is None
            else next((v for v in state.versions if v.version.version == ref["version"]), None)
        )
        return (
            record is not None
            and record.digest == ref["digest"]
            and ontology.resolve_type(realm, identifier, str(ref["version"])) is not None
        )
    return False


class Resolver:
    def __init__(
        self,
        rules: SemanticRules,
        profiles: SourceProfiles,
        evidence: EvidenceSource,
        references: ProposalReferences | None,
        *,
        ontology: OntologyRegistry,
    ) -> None:
        self.rules = rules
        self.profiles = profiles
        self.evidence = evidence
        self.references = references
        self.ontology = ontology

    def active_ontology(self, realm: str, ref: Mapping[str, Any]) -> bool:
        return active_in(self.ontology, realm, ref)

    def ontology_ref(self, realm: str, ref: Any, pointer: str) -> None:
        """A mapping's ontology version: an ``OntologyVersion`` active now in the one registry."""
        if ref.get("kind") != ONTOLOGY_VERSION_KIND:
            raise ProposalRefusal("invalid", "ontology_ref_wrong_kind", pointer)
        if not self.active_ontology(realm, ref):
            raise ProposalRefusal("invalid", "ontology_version_not_current", pointer)

    def meaning(self, realm: str, tenant_id: str, member: str, ref: Any, pointer: str) -> None:
        """A cited predicate or type: an ontology kind through the one registry (active now),
        any other kind through the references seam."""
        if ref.get("kind") in ONTOLOGY_KINDS:
            if not self.active_ontology(realm, ref):
                raise ProposalRefusal("invalid", "ontology_version_not_current", pointer)
            return
        self.cited(realm, tenant_id, member, ref, pointer)

    def current_rule(self, realm: str, found: Recorded, pointer: str) -> None:
        """A cited rule is current only while the rule owner reads it so (ADR-186 §1)."""
        judged = self.rules.currentness(realm, found)
        if judged.omissions:
            raise ProposalRefusal("invalid", "cited_stale", pointer)
        if judged.unknown:
            raise ProposalRefusal("unavailable", "current_authority_unknown", pointer)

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
        self.current_rule(realm, found, pointer)

    def rules_at(self, realm: str, tenant_id: str, slot: str, refs: Any, pointer: str) -> None:
        for i, ref in enumerate(refs):
            self.rule(realm, tenant_id, slot, ref, f"{pointer}/{i}")

    def key_rule(self, realm: str, tenant_id: str, ref: Any, pointer: str) -> None:
        """A key pair's rule: a recorded rule or transform of the tenant, else a pinned
        artifact."""
        if ref.get("kind") in (RULE_KIND, TRANSFORM_KIND):
            found = self.rules.resolve(realm, ref, tenant_id=tenant_id)
            if found is None:
                raise ProposalRefusal("invalid", "rule_unresolved", pointer)
            self.current_rule(realm, found, pointer)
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
        """The tenant's profile version named exactly by ``ref``, while it is its profile's head
        (a superseded profile version is no longer the profile's meaning)."""
        if ref.get("kind") != PROFILE_KIND:
            raise ProposalRefusal("invalid", "profile_ref_wrong_kind", pointer)
        state = self.profiles.profile(realm, str(ref["id"]), tenant_id=tenant_id)
        version = None if state is None else state.version(str(ref["version"]))
        if state is None or version is None or not same(version.ref, ref):
            raise ProposalRefusal("invalid", "profile_unresolved", pointer)
        if not same(state.head.ref, ref):
            raise ProposalRefusal("invalid", "profile_superseded", pointer)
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


def as_read_refusal(refusal: ProposalRefusal) -> ProposalRefusal:
    """A refusal met while re-judging a record for a read: unknown authority stays
    ``unavailable``; anything else means the record may not be served now (``forbidden``, its
    code kept: ``use_not_current``, ``profile_superseded``, ``cited_stale``, ...)."""
    if refusal.kind in ("unavailable", "forbidden"):
        return refusal
    return ProposalRefusal("forbidden", refusal.code, refusal.pointer)


def in_view(item: Mapping[str, Any], view: Mapping[str, Any]) -> bool:
    return any(plain(item) == plain(e) for e in view.get("evidence", ()))
