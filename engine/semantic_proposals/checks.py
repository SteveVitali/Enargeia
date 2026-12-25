"""The exact-reference checks the proposal owners share.

``Resolver`` resolves what a proposal cites, never by ID alone and never to a newer or other
version: a ``SemanticRule`` or ``TransformRule`` through the one rule registry
(``engine.semantic_rules.SemanticRules.resolve``) with the body kind its slot needs
(``vocabulary.RULE_SLOTS``), a profile version through ``engine.semantic_knowledge``, an evidence
view through the profile owner's ``EvidenceSource``, an ontology version or type through the one
``engine.ontology`` registry, and every other artifact through the ``ProposalReferences`` seam.
An expression's citations (``engine.semantic_rules.value_citations``: bounded, structurally parsed
selectors, no derived native-subject handle) are judged by the slot the rule owner assigns them.

Currentness (ADR-189 §2, ADR-190 §1): a cited rule is current only while the rule owner reads it
so (``SemanticRules.currentness``: ``cited_stale``); an ontology version or type only while that
exact version is active in the registry (``ontology_version_not_current``). A cited profile
version is current while no later version of its profile changes what it means: its meaning is
its body without its identity, SEM01B's authored review snapshot and the proposal refs it lists
(``PROFILE_LISTING_MEMBERS``), so SEM01B's same-content reviewed snapshot, or a version that only
lists the proposals over it, never supersedes it; a later version that changes any other member
does (``profile_superseded``). Its review lineage is the run of versions carrying that meaning up
to the head (``meaning_lineage``): the latest decision on any of them is the profile's review of
that meaning (``lineage_decision``), so a ``reject`` withdraws it (``profile_withdrawn``) and only
``reviewed`` approves it. Unknown authority is ``unavailable``; a missing seam refuses (503)
rather than resolving nothing.

A withheld head refuses only the acts that rely on it (ADR-192): a revision (whose new body passes
the full check) and a non-approving decision run under ``unless_withheld``, which lets a
``forbidden`` judgement of the head pass and still refuses unknown control.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.codec import unescape
from engine.ontology import ContractRef, OntologyRegistry
from engine.semantic_knowledge import (
    EvidenceSource,
    KnowledgeRefusal,
    ProfileState,
    ProfileVersion,
    SourceProfiles,
)
from engine.semantic_rules import (
    Recorded,
    RuleRefusal,
    SemanticRules,
    parse_selector,
    plain,
    same,
    value_citations,
)

from .records import ProposalReferences, ProposalRefusal, RefusalKind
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

# The profile members that never change what a profile means (ADR-190 §1): its identity and
# SEM01B's authored review snapshot (the members a same-content reviewed snapshot may change) and
# the mapping and joinability proposals it lists (each of which cites the profile in turn).
PROFILE_LISTING_MEMBERS: Final = (
    "artifact",
    "review_state",
    "review_decision_ref",
    "mapping_proposal_refs",
    "joinability_proposal_refs",
)


def profile_meaning(body: Mapping[str, Any]) -> dict[str, Any]:
    """A profile body without ``PROFILE_LISTING_MEMBERS``: what the profile means."""
    return {k: plain(v) for k, v in body.items() if k not in PROFILE_LISTING_MEMBERS}


def meaning_lineage(
    state: ProfileState, version: ProfileVersion
) -> tuple[ProfileVersion, ...] | None:
    """The versions of ``state`` that carry exactly ``version``'s meaning, through the head
    (``version`` among them); ``None`` when a later version changes that meaning (superseded)."""
    versions = state.versions
    index = next(i for i, v in enumerate(versions) if same(v.ref, version.ref))
    meaning = profile_meaning(version.document())
    if any(profile_meaning(v.document()) != meaning for v in versions[index + 1 :]):
        return None
    start = index
    while start > 0 and profile_meaning(versions[start - 1].document()) == meaning:
        start -= 1
    return versions[start:]


def lineage_decision(state: ProfileState, lineage: Sequence[ProfileVersion]) -> str | None:
    """The latest recorded decision (``reviewed``, ``reject``, ``needs_evidence``) on any version
    of ``lineage``, in the one book's order; ``None``: none."""
    found = [
        d["decision"]
        for d in state.all_decisions
        if any(same(d["subject_ref"], v.ref) for v in lineage)
    ]
    return str(found[-1]) if found else None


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


def scopes_disjoint(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Whether two C202 ``Scope``s can never hold of one case (ADR-190 §3): some listed member
    (jurisdictions, families, sources, representation versions) is non-empty on both sides with
    no item in common, compared structurally. Anything else overlaps, failing closed: an empty
    list claims no restriction, and differing single members (task kind, classes, population)
    are not shown disjoint."""
    for name in _SCOPE_LISTS:
        mine, theirs = left[name], right[name]
        if mine and theirs and not any(plain(a) == plain(b) for a in mine for b in theirs):
            return True
    return False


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

    def _profile(
        self, realm: str, tenant_id: str, ref: Any, pointer: str
    ) -> tuple[ProfileState, ProfileVersion, tuple[ProfileVersion, ...]]:
        if ref.get("kind") != PROFILE_KIND:
            raise ProposalRefusal("invalid", "profile_ref_wrong_kind", pointer)
        state = self.profiles.profile(realm, str(ref["id"]), tenant_id=tenant_id)
        version = None if state is None else state.version(str(ref["version"]))
        if state is None or version is None or not same(version.ref, ref):
            raise ProposalRefusal("invalid", "profile_unresolved", pointer)
        lineage = meaning_lineage(state, version)
        if lineage is None:
            raise ProposalRefusal("invalid", "profile_superseded", pointer)
        if lineage_decision(state, lineage) == "reject":
            raise ProposalRefusal("invalid", "profile_withdrawn", pointer)
        return state, version, lineage

    def profile(self, realm: str, tenant_id: str, ref: Any, pointer: str) -> ProfileVersion:
        """The tenant's profile version named exactly by ``ref``, while its meaning is current
        (module docstring: never superseded by a later meaning, never withdrawn by a ``reject``
        of its lineage)."""
        return self._profile(realm, tenant_id, ref, pointer)[1]

    def profile_reviewed(self, realm: str, tenant_id: str, ref: Any, pointer: str) -> bool:
        """Whether ``ref``'s current meaning is approved: the latest decision on its lineage
        is ``reviewed`` (a same-content reviewed snapshot carries its decision's lineage)."""
        state, _, lineage = self._profile(realm, tenant_id, ref, pointer)
        return lineage_decision(state, lineage) == "reviewed"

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


def unless_withheld(judge: Callable[[], None]) -> None:
    """Run ``judge`` (a record's ``current_use``) for an act that does not rely on the judged
    head: a repair (a revision whose new body is fully checked) or a decision that closes the
    record (ADR-192). A withheld head (``forbidden``) does not refuse the act; unknown control
    (``unavailable``) still does."""
    try:
        judge()
    except ProposalRefusal as refusal:
        if refusal.kind != "forbidden":
            raise


def as_read_refusal(refusal: ProposalRefusal) -> ProposalRefusal:
    """A refusal met while re-judging a record for a read: unknown authority stays
    ``unavailable``; anything else means the record may not be served now (``forbidden``, its
    code kept: ``use_not_current``, ``profile_superseded``, ``cited_stale``, ...)."""
    if refusal.kind in ("unavailable", "forbidden"):
        return refusal
    return ProposalRefusal("forbidden", refusal.code, refusal.pointer)


def in_view(item: Mapping[str, Any], view: Mapping[str, Any]) -> bool:
    return any(plain(item) == plain(e) for e in view.get("evidence", ()))
