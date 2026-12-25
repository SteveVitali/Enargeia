"""Mapping proposals: immutable C202 ``MappingProposal`` versions and their review.

``MappingProposals`` records a tenant's proposals in process (D-SEM01C-1). Each create
(``sem_c04_4``) or revision (``sem_c04_5``) is one new immutable version with a server-assigned
identity; nothing is executed (07 §4 step 5; no mapping runs against any data here). A version
is checked before it is recorded (AC1, C202 §3/§24, 07 §4):

* its ``profile_ref`` names exactly a recorded profile version of the tenant and its
  ``evidence_view_ref`` is exactly that version's evidence view, current now; every edge's
  support and contrary item is an evidence item of that view (``evidence_not_in_view``), never
  both ways (``evidence_both_ways``); its scope lies within the view's and each edge's within the
  proposal's (``scope_beyond``);
* each edge's direction is explicit: ``no_supported_mapping``/``not_representable`` has a null
  target (``target_must_be_null``) and an abstaining emission (``emission_must_abstain``); every
  other relation names a target (``target_required``) that is never an ontology extension draft
  (``target_is_extension_draft``: a source-local extension stays source-native knowledge until the
  ontology registry adopts a new version, 07 §4.2); a broader or approximate edge never emits its
  target, by predicate identity: another version of the target is still the target
  (``narrower_target_emitted``, an assertion or a native relation alike), and asserts only the
  preserved native value (``native_value_required``) under a native predicate the references seam
  vouches as one (``emitted_predicate_not_native``; an ontology predicate never is), or abstains,
  so an unsupported narrowing abstains (C202 §24); an equivalent or narrower edge needs support
  (``support_required``) and asserts its own target or a preserved native value
  (``emission_predicate_differs``); composite and partial mappings are typed expression trees and
  listed ``unmapped_selectors``, compared structurally (parsed selectors; a selector without an
  alias names the default observation; a bare native field name is the field a selector reads as
  its final token): a selector an edge with a target or its emission reads, or one inside or
  containing it, is never also unmapped (``selector_mapped_and_unmapped``);
* one proposal relates one source expression (compared structurally) to one target (by predicate
  identity) by one relation, and never both to a target and as unmapped, wherever two edges'
  scopes overlap (``relation_contradicted``; disjoint edge scopes may relate one source
  differently, ADR-190 §3);
* its ontology refs are ``OntologyVersion`` refs active now in the one ontology registry, and so is
  an ontology-kind target or emitted predicate (``ontology_version_not_current``); its profile's
  meaning is current (no later version changes it: ``profile_superseded``; its lineage not
  rejected: ``profile_withdrawn``; ADR-190 §1) and every cited rule current (``cited_stale``;
  ADR-189);
* its expressions are bounded and walked by the rule owner (structural selectors, no derived
  native-subject handle) and every citation resolves exactly: rules through the one rule
  registry with the body kind their slot needs, joinability proposals through
  ``JoinabilityProposals``, the emission rule through ``EmissionRules`` (decoded by the one
  validator, its identity exactly the cited one), everything else through
  ``ProposalReferences``;
* ``status`` is authored ``proposed`` only (``status_unsupported``).

The owner's lifecycle of a version: ``draft`` -> ``proposed`` by the declared transition
(``sem_c04_6``, the exact head, its evidence view current), then ``reviewed``,
``needs_evidence`` or ``rejected`` by the one independent decision on exactly that version in the
one review-decision book (``MappingReviewTarget``, ``single_decision``); a revised version's
predecessors read as ``superseded``. A join diagnostic (``sem_c04_7``) would run over admitted
snapshots: no diagnostic executor exists, so it is refused after its guards (D-SEM01C-3).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from engine.codec import encode
from engine.review_decisions import (
    EvidenceRole,
    Locator,
    ReviewDecisionBook,
    ReviewRequest,
    ReviewSubject,
)
from engine.semantic_rules import freeze, plain, same, scoped_id, seal, value_selectors

from .book import Snapshot, VersionBook
from .checks import (
    ONTOLOGY_KINDS,
    Key,
    Resolver,
    as_read_refusal,
    in_view,
    repeated,
    scope_problems,
    scopes_disjoint,
    selector_key,
    selectors_overlap,
    structure,
    unless_withheld,
    unmapped_key,
)
from .documents import decode
from .joins import JoinabilityProposals
from .records import EmissionRules, Event, ProposalRefusal, RecordState, Version
from .vocabulary import (
    AUTHORABLE_MAPPING_STATUS,
    BROAD_RELATIONS,
    E201_SCHEMA,
    EMISSION_KIND,
    EXTENSION_KIND,
    LIFECYCLE_OF_DECISION,
    MAPPING_KIND,
    NATIVE_VALUE_OPERATOR,
    REVIEW_PERMISSION,
    SCHEMA_URI,
    UNMAPPED_RELATIONS,
)

MAPPING_RUBRIC_TEXT: Final = (
    "Mapping review (07 §4 steps 5-6, C202 §3/§24): direction explicit; a no-supported or "
    "not-representable edge abstains; a broader or approximate edge never emits the narrower "
    "target as a fact; every citation exact; complete current evidence. A review grants no "
    "execution or activation."
)
MAPPING_RUBRIC: Final = Locator(
    E201_SCHEMA,
    "ReviewRubric",
    "sem-c04-mapping-review",
    "1",
    hashlib.sha256(encode({"rubric": MAPPING_RUBRIC_TEXT})).hexdigest(),
)


def rubric_ref(rubric: Locator) -> dict[str, str]:
    """A published rubric as the C202 ``ArtifactRef`` a decision cites."""
    return {
        "id": rubric.id,
        "version": str(rubric.version),
        "kind": rubric.kind,
        "schema_version": "1",
        "digest": str(rubric.digest),
    }


def locates(ref: Mapping[str, Any], cited: Locator) -> bool:
    return all(
        ref.get(name) == value
        for name, value in (
            ("kind", cited.kind),
            ("id", cited.id),
            ("version", cited.version),
            ("digest", cited.digest),
        )
    )


def names_version(target: Mapping[str, Any], ref: Mapping[str, Any]) -> bool:
    """Whether a transition's target (an E201 ``Ref``: no schema version) names exactly the
    recorded version ``ref``: kind, ID, version and digest."""
    names = ("kind", "id", "version", "digest")
    return all(target.get(n) is not None and target.get(n) == ref.get(n) for n in names)


def same_meaning(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Whether two predicate refs name the same predicate whatever its version (its ID)."""
    return left.get("id") is not None and left.get("id") == right.get("id")


def lifecycle(
    snapshot: Snapshot, decisions: Sequence[Mapping[str, Any]], *, base: str = "draft"
) -> str:
    """The head's owner lifecycle: its latest decision, else its transition mark, else ``base``."""
    if decisions:
        return LIFECYCLE_OF_DECISION[str(decisions[-1]["decision"])]
    return snapshot.marks.get(snapshot.versions[-1].version, base)


class MappingProposals:
    """The in-process registry of a tenant's mapping proposals (module docstring)."""

    def __init__(
        self,
        resolver: Resolver,
        joins: JoinabilityProposals,
        book: ReviewDecisionBook,
        *,
        emissions: EmissionRules | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.resolver = resolver
        self.joins = joins
        self.book = book
        # No emission seam (SEM02B owns emission rules): nothing resolves, so nothing is recorded.
        self.emissions = emissions
        self.clock = clock or (lambda: datetime.now(UTC))
        self._records = VersionBook(MAPPING_KIND)

    # --- reads ----------------------------------------------------------------------------

    def proposal(self, realm: str, proposal_id: str, *, tenant_id: str) -> RecordState | None:
        snapshot = self._records.snapshot(realm, proposal_id, tenant_id=tenant_id)
        return None if snapshot is None else self._state(realm, snapshot)

    def proposals(self, realm: str, *, tenant_id: str) -> tuple[RecordState, ...]:
        found = (
            self.proposal(realm, i, tenant_id=tenant_id)
            for i in self._records.ids(realm, tenant_id=tenant_id)
        )
        return tuple(s for s in found if s is not None)

    def locate(self, proposal_id: str) -> tuple[str, str] | None:
        return self._records.locate(proposal_id)

    def resolve(self, realm: str, ref: Mapping[str, Any], *, tenant_id: str) -> Version | None:
        """The tenant's version named exactly by ``ref`` (never another version)."""
        if ref.get("kind") != MAPPING_KIND:
            return None
        state = self.proposal(realm, str(ref.get("id")), tenant_id=tenant_id)
        version = None if state is None else state.version(str(ref.get("version")))
        return version if version is not None and same(version.ref, ref) else None

    def decisions_on(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> list[Any]:
        return [
            d.body()
            for d in self.book.decisions(realm, tenant_id)
            if same(d.document["subject_ref"], ref)
        ]

    def _state(self, realm: str, snapshot: Snapshot) -> RecordState:
        tenant = snapshot.tenant_id
        decisions = self.decisions_on(realm, tenant, snapshot.versions[-1].ref)
        every = [
            d.body()
            for d in self.book.decisions(realm, tenant)
            if any(same(d.document["subject_ref"], v.ref) for v in snapshot.versions)
        ]
        return RecordState(
            snapshot.record_id,
            tenant,
            MAPPING_KIND,
            snapshot.versions,
            lifecycle(snapshot, decisions),
            tuple(freeze(d) for d in decisions),
            snapshot.events,
            tuple(freeze(d) for d in every),
        )

    # --- checks ---------------------------------------------------------------------------

    def check(self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime) -> None:
        """Every AC1 rule of the module docstring (refused at the first problem)."""
        r = self.resolver
        if body["status"] != AUTHORABLE_MAPPING_STATUS:
            raise ProposalRefusal("invalid", "status_unsupported", "/status")
        profile = r.profile(realm, tenant_id, body["profile_ref"], "/profile_ref")
        if not same(profile.document()["packet_ref"], body["evidence_view_ref"]):
            raise ProposalRefusal("invalid", "evidence_view_differs", "/evidence_view_ref")
        view, _ = r.view(realm, tenant_id, body["evidence_view_ref"], now, "/evidence_view_ref")
        problems = scope_problems(body["scope"], view["scope"], "/scope")
        for i, ref in enumerate(body["ontology_refs"]):
            r.ontology_ref(realm, ref, f"/ontology_refs/{i}")
        for i, ref in enumerate(body["joinability_proposal_refs"]):
            if self.joins.resolve(realm, ref, tenant_id=tenant_id) is None:
                raise ProposalRefusal(
                    "invalid", "joinability_unresolved", f"/joinability_proposal_refs/{i}"
                )
        for i, ref in enumerate(body["production_trace_refs"]):
            r.cited(realm, tenant_id, "production_trace_refs", ref, f"/production_trace_refs/{i}")
        r.cited(realm, tenant_id, "population_ref", body["scope"]["population_ref"], "/scope")
        repeated(body["unmapped_selectors"], "/unmapped_selectors", "selector_repeated")
        unmapped = [
            unmapped_key(s, f"/unmapped_selectors/{i}")
            for i, s in enumerate(body["unmapped_selectors"])
        ]
        repeated([e["edge_id"] for e in body["edges"]], "/edges", "edge_id_repeated")
        for i, edge in enumerate(body["edges"]):
            problems += scope_problems(edge["scope"], body["scope"], f"/edges/{i}/scope")
        if problems:
            raise ProposalRefusal("invalid", problems[0][0], problems[0][1])
        for i, edge in enumerate(body["edges"]):
            self._edge(realm, tenant_id, edge, unmapped, view, f"/edges/{i}")
        self._coherent(body["edges"])

    @staticmethod
    def _coherent(edges: Sequence[Mapping[str, Any]]) -> None:
        """Where two edges' scopes overlap (``scopes_disjoint``: a relation is scope-qualified,
        so disjoint scopes may relate one source differently, ADR-190 §3): one relation per
        (source expression, target predicate) and never a target beside an unmapped relation for
        one source (``relation_contradicted``); every expression is already bounded and
        walked."""
        by_source: dict[Any, list[tuple[Any, str, Mapping[str, Any]]]] = {}
        for i, edge in enumerate(edges):
            source = structure(edge["source_expression"], f"/edges/{i}/source_expression")
            target = edge["target_predicate_ref"]
            meaning = None if target is None else target.get("id")
            for other, relation, scope in by_source.get(source, []):
                if scopes_disjoint(scope, edge["scope"]):
                    continue
                if (other is None) != (meaning is None) or (
                    other == meaning and relation != edge["relation"]
                ):
                    raise ProposalRefusal(
                        "invalid", "relation_contradicted", f"/edges/{i}/relation"
                    )
            by_source.setdefault(source, []).append((meaning, str(edge["relation"]), edge["scope"]))

    def _edge(
        self,
        realm: str,
        tenant_id: str,
        edge: Mapping[str, Any],
        unmapped: Sequence[Key],
        view: Mapping[str, Any],
        at: str,
    ) -> None:
        r, relation, target = self.resolver, edge["relation"], edge["target_predicate_ref"]
        if relation in UNMAPPED_RELATIONS and target is not None:
            raise ProposalRefusal("invalid", "target_must_be_null", f"{at}/target_predicate_ref")
        if relation not in UNMAPPED_RELATIONS:
            if target is None:
                raise ProposalRefusal("invalid", "target_required", f"{at}/target_predicate_ref")
            if target["kind"] == EXTENSION_KIND:
                raise ProposalRefusal(
                    "invalid", "target_is_extension_draft", f"{at}/target_predicate_ref"
                )
            r.meaning(
                realm, tenant_id, "target_predicate_ref", target, f"{at}/target_predicate_ref"
            )
        r.expression(realm, tenant_id, edge["source_expression"], f"{at}/source_expression")
        r.rules_at(
            realm,
            tenant_id,
            "condition_rule_refs",
            edge["condition_rule_refs"],
            f"{at}/condition_rule_refs",
        )
        r.rule(
            realm,
            tenant_id,
            "native_preservation_rule_ref",
            edge["native_preservation_rule_ref"],
            f"{at}/native_preservation_rule_ref",
        )
        for side in ("support", "contrary"):
            for j, item in enumerate(edge[side]):
                if not in_view(item, view):
                    raise ProposalRefusal("invalid", "evidence_not_in_view", f"{at}/{side}/{j}")
        for j, item in enumerate(edge["support"]):
            if any(plain(item) == plain(c) for c in edge["contrary"]):
                raise ProposalRefusal("invalid", "evidence_both_ways", f"{at}/support/{j}")
        supported = relation in ("equivalent_in_scope", "source_narrower_than_target")
        if supported and not edge["support"]:
            raise ProposalRefusal("invalid", "support_required", f"{at}/support")
        for j, ref in enumerate(edge["counterexample_refs"]):
            r.cited(realm, tenant_id, "counterexample_refs", ref, f"{at}/counterexample_refs/{j}")
        emitted = self._emission(realm, tenant_id, edge, f"{at}/emission_rule_ref")
        if relation not in UNMAPPED_RELATIONS:
            read = [
                (selector_key(s, f"{at}/source_expression"), f"{at}/source_expression")
                for s in value_selectors(edge["source_expression"])
            ]
            read += [(selector_key(s, f"{at}/emission_rule_ref"), f"{at}/emission_rule_ref")
                     for s in emitted]  # fmt: skip
            for key, where in read:
                if any(selectors_overlap(key, u) for u in unmapped):
                    raise ProposalRefusal("invalid", "selector_mapped_and_unmapped", where)

    def _native(self, realm: str, tenant_id: str, predicate: Mapping[str, Any], at: str) -> None:
        """A broad or approximate edge's emitted predicate is a native predicate: never an
        ontology predicate, and vouched as native by the references seam (C202 §24)."""
        if predicate.get("kind") in ONTOLOGY_KINDS:
            raise ProposalRefusal("invalid", "emitted_predicate_not_native", at)
        references = self.resolver.references
        if references is None:
            raise ProposalRefusal("unavailable", "references_unavailable")
        if not references.resolves(realm, tenant_id, "native_predicate_ref", plain(predicate)):
            raise ProposalRefusal("invalid", "emitted_predicate_not_native", at)

    def _emission(self, realm: str, tenant_id: str, edge: Mapping[str, Any], at: str) -> list[str]:
        """The edge's emission rule resolves exactly and is compatible with its relation and
        target (C202 §3, §15, §24)."""
        if self.emissions is None:
            raise ProposalRefusal("unavailable", "emission_rules_unavailable")
        ref = edge["emission_rule_ref"]
        found = None if ref["kind"] != EMISSION_KIND else self.emissions.rule(realm, tenant_id, ref)
        if found is None:
            raise ProposalRefusal("invalid", "emission_rule_unresolved", at)
        try:
            rule = decode(plain(found), EMISSION_KIND)
        except ProposalRefusal:
            raise ProposalRefusal("unavailable", "emission_rule_invalid", at) from None
        if not same(rule["artifact"], ref):
            raise ProposalRefusal("unavailable", "emission_rule_invalid", at)
        action, relation, target = rule["action"], edge["relation"], edge["target_predicate_ref"]
        op = action["op"]
        if op == "abstain":
            return []
        if relation in UNMAPPED_RELATIONS:
            raise ProposalRefusal("invalid", "emission_must_abstain", at)
        broad = relation in BROAD_RELATIONS
        if op == "emit_assertion":
            emitted, member = action["predicate_ref"], "predicate_ref"
            emits_target = target is not None and same_meaning(emitted, target)
            native = action["value_expression"]["op"] == NATIVE_VALUE_OPERATOR
            if broad and emits_target:
                raise ProposalRefusal("invalid", "narrower_target_emitted", at)
            if broad and not native:
                raise ProposalRefusal("invalid", "native_value_required", at)
            if not emits_target and not native:
                raise ProposalRefusal("invalid", "emission_predicate_differs", at)
            expressions: tuple[str, ...] = ("subject_expression", "value_expression")
        else:  # emit_native_relation: a source-qualified native relation, never a canonical fact
            emitted, member = action["relation_ref"], "relation_ref"
            if broad and target is not None and same_meaning(emitted, target):
                raise ProposalRefusal("invalid", "narrower_target_emitted", at)
            expressions = ("subject_expression", "target_expression")
        if broad:
            self._native(realm, tenant_id, emitted, at)
        self.resolver.meaning(realm, tenant_id, member, emitted, at)
        for name in expressions:
            self.resolver.expression(realm, tenant_id, action[name], at)
        self.resolver.rule(
            realm, tenant_id, "valid_extent_rule_ref", action["valid_extent_rule_ref"], at
        )
        for side in ("support_selector_refs", "contrary_selector_refs"):
            self.resolver.rules_at(realm, tenant_id, side, action[side], at)
        return [s for name in expressions for s in value_selectors(action[name])]

    def program_emission(
        self,
        realm: str,
        tenant_id: str,
        ref: Mapping[str, Any],
        proposal: Mapping[str, Any],
        at: str,
    ) -> None:
        """The emission ABI of a program-level emission rule that no edge of the recorded
        ``proposal`` body cites (SEM02B declares every manifest rule, C202 journey
        ``program-1``; ADR-206 §2). With no edge vouching a target, it is judged as a rule of an
        edge with no supported target (a broad relation): it may only abstain, assert a
        preserved native value (``native_value_required``) under a predicate the references seam
        vouches as native (``emitted_predicate_not_native``) or emit a source-qualified native
        relation under one; its valid-extent rule and selectors hold their slots' rule kinds and
        its expressions are walked, exactly as ``_emission`` judges an edge's rule; no selector
        its expressions read is one the proposal lists unmapped (``selector_mapped_and_unmapped``,
        as ``_edge`` compares an edge's emission, ADR-207 §2); and it never emits the target of
        a broad or approximate edge of the proposal (``narrower_target_emitted``)."""
        unvouched = {"relation": "approximate", "target_predicate_ref": None,
                     "emission_rule_ref": ref}  # fmt: skip
        read = self._emission(realm, tenant_id, unvouched, at)
        unmapped = [
            unmapped_key(s, f"/unmapped_selectors/{i}")
            for i, s in enumerate(proposal["unmapped_selectors"])
        ]
        for selector in read:
            key = selector_key(selector, at)
            if any(selectors_overlap(key, u) for u in unmapped):
                raise ProposalRefusal("invalid", "selector_mapped_and_unmapped", at)
        found = None if self.emissions is None else self.emissions.rule(realm, tenant_id, ref)
        if found is None:  # ``_emission`` resolved it just now
            raise ProposalRefusal("invalid", "emission_rule_unresolved", at)
        action = decode(plain(found), EMISSION_KIND)["action"]
        emitted = action.get("predicate_ref") or action.get("relation_ref")
        if emitted is None:  # abstain
            return
        for edge in proposal["edges"]:
            target = edge["target_predicate_ref"]
            broad = edge["relation"] in BROAD_RELATIONS
            if broad and target is not None and same_meaning(emitted, target):
                raise ProposalRefusal("invalid", "narrower_target_emitted", at)

    # --- acts -----------------------------------------------------------------------------

    def _version(
        self,
        body: Mapping[str, Any],
        identifier: str,
        number: str,
        actor: str,
        command: str,
        now: datetime,
    ) -> Version:
        sealed = seal(body, identifier, number, MAPPING_KIND)
        return Version(freeze(sealed["artifact"]), actor, command, now, freeze(sealed))

    def create(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> RecordState:
        """Record a new proposal's first version (``sem_c04_4``)."""
        body = decode(raw, MAPPING_KIND)
        self.check(realm, tenant_id, body, now)
        proposal_id = scoped_id("mapping-proposal", realm, tenant_id, command_id)
        version = self._version(body, proposal_id, "1", actor, command_id, now)
        self._records.add(realm, tenant_id, proposal_id, version)
        return self.require(realm, tenant_id, proposal_id)

    def revise(
        self,
        realm: str,
        proposal_id: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> RecordState:
        """A new immutable version of the path's proposal (``sem_c04_5``) over the head read now
        (the shared If-Match checked it just before; D-SEM03A-8 keeps the admission-to-handler
        window); the head is re-checked under the book's lock (``proposal_head_changed``). A
        revision is the repair of a withheld head (ADR-192): it relies only on its new body's
        full ``check``, so the head's withheld use does not refuse it; unknown control does."""
        body = decode(raw, MAPPING_KIND)
        current = self.require(realm, tenant_id, proposal_id)
        unless_withheld(lambda: self.current_use(realm, tenant_id, current, now))
        self.check(realm, tenant_id, body, now)
        self._records.append(
            realm,
            tenant_id,
            proposal_id,
            current.head.ref,
            lambda n: self._version(body, proposal_id, n, actor, command_id, now),
            changed="proposal_head_changed",
        )
        return self.require(realm, tenant_id, proposal_id)

    def propose(
        self,
        realm: str,
        proposal_id: str,
        target: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        now: datetime,
    ) -> RecordState:
        """The declared transition ``draft`` -> ``proposed`` of exactly the head (``sem_c04_6``):
        its evidence view must resolve exactly and be current, and the head's use current as a
        read judges it (``current_use``, ADR-190 §2)."""
        current = self.require_head(realm, tenant_id, proposal_id, target)
        if current.lifecycle != "draft":
            raise ProposalRefusal("conflict", "transition_not_declared")
        view = current.head.document()["evidence_view_ref"]
        self.resolver.view(realm, tenant_id, view, now, "/input/target_ref")
        self.current_use(realm, tenant_id, current, now)
        ref = current.head.ref
        event = Event(0, now, actor, "proposed", ref, ref, (view,))
        self._records.mark(
            realm, tenant_id, proposal_id, ref, "proposed", event, changed="proposal_head_changed"
        )
        return self.require(realm, tenant_id, proposal_id)

    def join_diagnostics(
        self,
        realm: str,
        proposal_id: str,
        target: Mapping[str, Any],
        snapshots: Sequence[Mapping[str, Any]],
        *,
        tenant_id: str,
        now: datetime,
    ) -> RecordState:
        """``sem_c04_7``: a diagnostic job over admitted snapshots for the head's joinability
        proposals. Its guards run (the exact head, at least one cited joinability proposal still
        recorded, at least one admitted snapshot cited); no diagnostic executor exists and no
        join is ever executed here, so the request is then refused (``unavailable``
        ``join_diagnostics_unavailable``, D-SEM01C-3). Nothing is recorded."""
        current = self.require_head(realm, tenant_id, proposal_id, target)
        self.current_use(realm, tenant_id, current, now)
        cited = current.head.document()["joinability_proposal_refs"]
        if not cited:
            raise ProposalRefusal("invalid", "no_joinability_proposal", "/input/target_ref")
        for ref in cited:
            if self.joins.resolve(realm, ref, tenant_id=tenant_id) is None:
                raise ProposalRefusal("conflict", "joinability_unresolved", "/input/target_ref")
        if not snapshots:
            raise ProposalRefusal("invalid", "admitted_snapshot_required", "/input/basis_refs")
        for i, ref in enumerate(snapshots):
            self.resolver.cited(
                realm, tenant_id, "admitted_snapshot", ref, f"/input/basis_refs/{i}"
            )
        raise ProposalRefusal("unavailable", "join_diagnostics_unavailable")

    def require(self, realm: str, tenant_id: str, proposal_id: str) -> RecordState:
        state = self.proposal(realm, proposal_id, tenant_id=tenant_id)
        if state is None:
            raise ProposalRefusal("absent", "proposal_absent")
        return state

    def require_head(
        self, realm: str, tenant_id: str, proposal_id: str, target: Mapping[str, Any]
    ) -> RecordState:
        current = self.require(realm, tenant_id, proposal_id)
        if not names_version(target, current.head.ref):
            older = any(names_version(target, v.ref) for v in current.versions)
            raise ProposalRefusal(
                "conflict" if older else "invalid",
                "proposal_head_changed" if older else "target_differs",
            )
        return current

    def current_use(self, realm: str, tenant_id: str, state: RecordState, now: datetime) -> None:
        """Judge the head again now by exactly the checks its review makes (``check``, ADR-190
        §4: the profile, evidence view, ontology refs and targets, every rule, the emission rule
        and its cited rules, the expression citations and every seam citation): a read, a
        precondition read and an item command serve a proposal only while they hold, as SEM01B
        serves a profile. ``forbidden`` with the reason (``use_not_current``,
        ``profile_superseded``, ``cited_stale``, ...), ``unavailable`` for unknown control."""
        try:
            self.check(realm, tenant_id, state.head.document(), now)
        except ProposalRefusal as refusal:
            raise as_read_refusal(refusal) from None

    def evidence_problems(self, realm: str, tenant_id: str, version: Version) -> list[str]:
        """Why ``version`` is not complete and current for a ``reviewed`` decision now (empty:
        complete): every check again, the evidence view validated, the profile version
        reviewed."""
        body = version.document()
        try:
            self.check(realm, tenant_id, body, self.clock())
            _, state = self.resolver.view(
                realm, tenant_id, body["evidence_view_ref"], self.clock(), "/evidence_view_ref"
            )
        except ProposalRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            return [refusal.code]
        problems = [] if state == "valid" else ["evidence_view_not_validated"]
        if not self.resolver.profile_reviewed(realm, tenant_id, body["profile_ref"], "/"):
            problems.append("profile_not_reviewed")
        return problems


class MappingReviewTarget:
    """The ``MappingProposal`` review target in the one review-decision book: the subject is a
    proposal's exact head, its rubric the published mapping rubric, its readout the head's exact
    evidence view and its impact the head itself; one decision per exact version."""

    permission: Final = REVIEW_PERMISSION
    single_decision: Final = True

    def __init__(self, proposals: MappingProposals) -> None:
        self.proposals = proposals

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        if tenant_id is None or (cited.schema_uri, cited.kind) != (
            SCHEMA_URI[MAPPING_KIND],
            MAPPING_KIND,
        ):
            return None
        state = self.proposals.proposal(realm, cited.id, tenant_id=tenant_id)
        if state is None:
            return None
        head = state.head
        return ReviewSubject(
            Locator(
                SCHEMA_URI[MAPPING_KIND],
                MAPPING_KIND,
                state.record_id,
                head.version,
                str(head.ref["digest"]),
            ),
            plain(head.ref),
            state.author_ids,
            MAPPING_RUBRIC,
        )

    def evidence(
        self, realm: str, tenant_id: str | None, cited: Locator, role: EvidenceRole
    ) -> Mapping[str, str] | None:
        if tenant_id is None:
            return None
        if role == "rubric":
            return rubric_ref(MAPPING_RUBRIC) if cited == MAPPING_RUBRIC else None
        for state in self.proposals.proposals(realm, tenant_id=tenant_id):
            found = (
                state.head.document()["evidence_view_ref"]
                if role == "readout"
                else plain(state.head.ref)
            )
            if locates(found, cited):
                return {k: str(v) for k, v in found.items()}
        return None

    def check(self, subject: ReviewSubject, decision: str, review: Any) -> Sequence[str]:
        current = subject.current
        located = self.proposals.locate(current.id)
        if located is None:
            return ["candidate_changed"]
        realm, tenant = located
        state = self.proposals.proposal(realm, current.id, tenant_id=tenant)
        if state is None or state.head.version != current.version:
            return ["candidate_changed"]
        if state.lifecycle != "proposed":
            return ["proposal_not_proposed"]
        request: ReviewRequest = review
        view = state.head.document()["evidence_view_ref"]
        if not request.readouts or not all(locates(view, r) for r in request.readouts):
            return ["readout_not_proposal_evidence"]
        if not locates(plain(state.head.ref), request.impact):
            return ["impact_not_proposal"]
        if decision == "reviewed":
            return self.proposals.evidence_problems(realm, tenant, state.head)
        return []
