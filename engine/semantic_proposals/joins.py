"""Joinability proposals and approved join contracts (C202 ``JoinabilityProposal``,
``ApprovedJoinContract``; 07 §4.1).

``JoinabilityProposals`` records a tenant's proposals in process (D-SEM01C-1); each create
(``e201_semantic_join_proposals_post``) is one new immutable record (the contract has no revision
route: a changed proposal is a new record). Nothing is joined: a proposal states a relation
schema, never the truth of any pair (AC2). Before it is recorded:

* ``status`` is authored ``opportunity_only`` or ``proposed`` (``status_unsupported``); a
  ``proposed`` join with ``unknown`` cardinality or temporal semantics, or with no key authority
  evidence, is refused (``cardinality_unknown_blocks_join``, ``temporal_unknown_blocks_join``,
  ``key_authority_missing``: C202 §2, 07 §4.1 "unknown material cardinality/temporal semantics
  blocks a canonical join while a labelled opportunity remains inspectable");
* a temporal rule is required exactly for a ruled temporal predicate (``as_of``,
  ``overlapping_valid_intervals``, ``explicit_source_relation``) and absent for ``unknown``;
* key components pair one to one and are listed once; every source profile is a recorded
  profile version of the tenant whose meaning is current (ADR-190 §1) and a profile-typed grain
  is one of them;
  key authority evidence is an item of a source profile's evidence view that supports a ``key``
  or ``namespace`` meaning claim of a source profile (``key_authority_not_claimed``: the C202
  ``MeaningClaim`` dimensions of key authority); the scope lies within every source view's
  (``scope_beyond``);
* the null, ambiguity, multiplicity and temporal rules are recorded ``SemanticRule`` versions of
  exactly the body kind their slot needs (a null rule is a ``null_policy``, whose
  ``null_equals_null`` is false; an ambiguity rule an ``ambiguity_policy``, whose
  ``auto_select_first`` is false): the null-null and first-match shortcuts cannot be cited.

``JoinReviewTarget`` is the kind's target in the one review-decision book (one decision per
exact record): only a ``proposed`` record is reviewable (``opportunity_not_reviewable``), and a
``reviewed`` decision needs every source profile version reviewed and every check to hold again.

``JoinContracts.record`` records an ``ApprovedJoinContract`` (a library act: the contract has a
read route only, ``e201_semantic_joins_get``; D-SEM01C-4) binding exactly what was reviewed
(ADR-189 §3):

* its ``review_ref`` is exactly the one independent ``reviewed`` decision on exactly its
  ``proposal_ref``, recorded at most once (``approval_already_contracted``), and the proposal
  still passes every review check now (a withdrawn view, a superseded profile or a stale rule
  refuses it with that reason);
* its cardinality, null, ambiguity and multiplicity rules, relation predicate, scope and temporal
  rule are the proposal's; with no reviewed temporal rule its valid-extent rule asserts no extent
  (mode ``unknown``: ``valid_extent_not_reviewed``);
* its sides are the proposal's: a profile-typed grain's profile, else by the proposal's order
  (left the first source profile, right the last), and two source profiles are never one side
  twice (``profile_not_proposed``; ADR-190 §5);
* key pair ``i`` pairs the proposal's ``i``-th left and right components: each selector is
  structurally parsed, never reads the native-subject handle, reads exactly the component's own
  native field ``/fields/<component>`` and carries no alias but its side's
  (``key_pairs_differ_from_proposal``);
* what the proposal states only by reference is the referenced owner's statement, through the
  references seam (D-SEM01C-2): the key authority (namespace and issuer) over the reviewed
  namespace evidence (``key_authority``), each side's grain text over its grain ref (``grain``)
  and the endpoint types over the relation predicate (``relation_endpoints``); endpoint types are
  listed once.

``grants_identity_equivalence`` is the schema's ``false``: an approved contract reviews
relation-schema admissibility only, never actual pair truth (C202 §22); the per-pair checks are
``pairs.judge_pair``. A proposal is served only while its whole ``check`` holds again, and a
contract only while its proposal is served and its own rules are current (``current_use``,
ADR-190 §4).
"""

from __future__ import annotations

import hashlib
import threading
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
from engine.semantic_rules import (
    RuleRefusal,
    freeze,
    plain,
    require_selector,
    same,
    scoped_id,
    seal,
)

from .book import Snapshot, VersionBook
from .checks import Resolver, as_read_refusal, in_view, repeated, scope_problems, selector_key
from .documents import decode
from .records import ProposalRefusal, RecordState, Version
from .vocabulary import (
    AUTHORABLE_JOIN_STATUS,
    CONTRACT_KIND,
    DECISION_KIND,
    E201_SCHEMA,
    JOIN_KIND,
    LIFECYCLE_OF_DECISION,
    PROFILE_KIND,
    REVIEW_PERMISSION,
    SCHEMA_URI,
    TEMPORAL_RULED,
    UNKNOWN,
)

JOIN_RUBRIC_TEXT: Final = (
    "Joinability review (07 §4.1, C202 §2/§22): grain, ordered key components and authority, "
    "cardinality and temporal compatibility known; null, ambiguity and multiplicity rules typed. "
    "Relation-schema admissibility only, never pair truth or identity."
)
JOIN_RUBRIC: Final = Locator(
    E201_SCHEMA,
    "ReviewRubric",
    "sem-join-review",
    "1",
    hashlib.sha256(encode({"rubric": JOIN_RUBRIC_TEXT})).hexdigest(),
)
# The C202 ``MeaningClaim`` dimensions whose support is key authority evidence.
KEY_AUTHORITY_DIMENSIONS: Final = frozenset({"key", "namespace"})
# The valid-extent mode of a contract over a proposal with no reviewed temporal rule.
NO_EXTENT: Final = "unknown"
# The proposal member each contract member must equal (a contract never widens its proposal).
_SAME_AS_PROPOSAL: Final = (
    ("cardinality", "cardinality"),
    ("null_rule_ref", "null_rule_ref"),
    ("ambiguity_rule_ref", "ambiguity_rule_ref"),
    ("multiplicity_rule_ref", "multiplicity_aggregation_rule_ref"),
    ("relation_predicate_ref", "output_relation_ref"),
    ("scope", "scope"),
)


def _rubric_ref(rubric: Locator) -> dict[str, str]:
    return {
        "id": rubric.id,
        "version": str(rubric.version),
        "kind": rubric.kind,
        "schema_version": "1",
        "digest": str(rubric.digest),
    }


def _locates(ref: Mapping[str, Any], cited: Locator) -> bool:
    return all(
        ref.get(n) == v
        for n, v in (
            ("kind", cited.kind),
            ("id", cited.id),
            ("version", cited.version),
            ("digest", cited.digest),
        )
    )


# The native record member whose fields a key component names (the packet's native field
# selector form, ``/fields/<name>``; ADR-190 §5).
NATIVE_FIELDS: Final = "fields"


def component_tokens(component: str) -> tuple[str, ...]:
    """The reference tokens of the reviewed key component's own selector: the native field
    ``/fields/<component>`` (a component is a native field name, never a pointer)."""
    return (NATIVE_FIELDS, component)


class JoinabilityProposals:
    """The in-process registry of a tenant's joinability proposals (module docstring)."""

    def __init__(
        self,
        resolver: Resolver,
        book: ReviewDecisionBook,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.resolver = resolver
        self.book = book
        self.clock = clock or (lambda: datetime.now(UTC))
        self._records = VersionBook(JOIN_KIND)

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
        if ref.get("kind") != JOIN_KIND:
            return None
        state = self.proposal(realm, str(ref.get("id")), tenant_id=tenant_id)
        version = None if state is None else state.version(str(ref.get("version")))
        return version if version is not None and same(version.ref, ref) else None

    def _state(self, realm: str, snapshot: Snapshot) -> RecordState:
        head = snapshot.versions[-1]
        decisions = [
            d.body()
            for d in self.book.decisions(realm, snapshot.tenant_id)
            if same(d.document["subject_ref"], head.ref)
        ]
        if decisions:
            state = LIFECYCLE_OF_DECISION[str(decisions[-1]["decision"])]
        else:
            state = str(head.document()["status"])
        return RecordState(
            snapshot.record_id,
            snapshot.tenant_id,
            JOIN_KIND,
            snapshot.versions,
            state,
            tuple(freeze(d) for d in decisions),
            snapshot.events,
            tuple(freeze(d) for d in decisions),
        )

    def check(self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime) -> None:
        r, status = self.resolver, body["status"]
        if status not in AUTHORABLE_JOIN_STATUS:
            raise ProposalRefusal("invalid", "status_unsupported", "/status")
        if status == "proposed" and body["cardinality"] == UNKNOWN:
            raise ProposalRefusal("invalid", "cardinality_unknown_blocks_join", "/cardinality")
        if status == "proposed" and body["temporal_predicate"] == UNKNOWN:
            raise ProposalRefusal("invalid", "temporal_unknown_blocks_join", "/temporal_predicate")
        if status == "proposed" and not body["namespace_evidence"]:
            raise ProposalRefusal("invalid", "key_authority_missing", "/namespace_evidence")
        temporal, rule = body["temporal_predicate"], body["temporal_rule_ref"]
        if temporal in TEMPORAL_RULED and rule is None:
            raise ProposalRefusal("invalid", "temporal_rule_required", "/temporal_rule_ref")
        if temporal == UNKNOWN and rule is not None:
            raise ProposalRefusal(
                "invalid", "temporal_rule_without_predicate", "/temporal_rule_ref"
            )
        left, right = body["left_key_components"], body["right_key_components"]
        if len(left) != len(right):
            raise ProposalRefusal("invalid", "key_components_unpaired", "/right_key_components")
        repeated(left, "/left_key_components", "key_component_repeated")
        repeated(right, "/right_key_components", "key_component_repeated")
        repeated(body["source_profile_refs"], "/source_profile_refs", "profile_repeated")
        views, claimed = [], []
        for i, ref in enumerate(body["source_profile_refs"]):
            version = r.profile(realm, tenant_id, ref, f"/source_profile_refs/{i}")
            document = version.document()
            views.append(
                r.view(realm, tenant_id, document["packet_ref"], now, f"/source_profile_refs/{i}")[
                    0
                ]
            )
            claimed += [
                item
                for claim in document["claims"]
                if claim["dimension"] in KEY_AUTHORITY_DIMENSIONS
                for item in claim["support"]
            ]
        for view in views:
            problems = scope_problems(body["scope"], view["scope"], "/scope")
            if problems:
                raise ProposalRefusal("invalid", problems[0][0], problems[0][1])
        for side in ("left_grain_ref", "right_grain_ref"):
            grain = body[side]
            if grain["kind"] == PROFILE_KIND:
                if not any(same(grain, p) for p in body["source_profile_refs"]):
                    raise ProposalRefusal("invalid", "grain_not_source_profile", f"/{side}")
            else:
                r.cited(realm, tenant_id, side, grain, f"/{side}")
        for i, item in enumerate(body["namespace_evidence"]):
            if not any(in_view(item, v) for v in views):
                raise ProposalRefusal("invalid", "evidence_not_in_view", f"/namespace_evidence/{i}")
            if not any(plain(item) == plain(c) for c in claimed):
                raise ProposalRefusal(
                    "invalid", "key_authority_not_claimed", f"/namespace_evidence/{i}"
                )
        for slot in ("null_rule_ref", "ambiguity_rule_ref", "multiplicity_aggregation_rule_ref"):
            r.rule(realm, tenant_id, slot, body[slot], f"/{slot}")
        if rule is not None:
            r.rule(realm, tenant_id, "temporal_rule_ref", rule, "/temporal_rule_ref")
        for member in ("output_relation_ref", "diagnostic_manifest_ref"):
            r.cited(realm, tenant_id, member, body[member], f"/{member}")
        for i, ref in enumerate(body["counterexample_refs"]):
            r.cited(realm, tenant_id, "counterexample_refs", ref, f"/counterexample_refs/{i}")
        r.cited(realm, tenant_id, "population_ref", body["scope"]["population_ref"], "/scope")
        r.cited(realm, tenant_id, "workload_binding", body["workload_binding"], "/workload_binding")

    def create(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> RecordState:
        """Record a new joinability proposal (``e201_semantic_join_proposals_post``)."""
        body = decode(raw, JOIN_KIND)
        self.check(realm, tenant_id, body, now)
        proposal_id = scoped_id("join-proposal", realm, tenant_id, command_id)
        sealed = seal(body, proposal_id, "1", JOIN_KIND)
        version = Version(freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed))
        self._records.add(realm, tenant_id, proposal_id, version)
        state = self.proposal(realm, proposal_id, tenant_id=tenant_id)
        assert state is not None  # just recorded under the book's lock
        return state

    def current_use(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime
    ) -> None:
        """Judge a recorded body again now by exactly the checks its review makes (``check``:
        its source profiles' current meaning, their evidence views, its rules and every seam
        citation; ADR-190 §4): ``forbidden`` with the reason, ``unavailable`` for unknown
        control."""
        try:
            self.check(realm, tenant_id, body, now)
        except ProposalRefusal as refusal:
            raise as_read_refusal(refusal) from None

    def review_problems(self, realm: str, tenant_id: str, version: Version) -> list[str]:
        """Why ``version`` may not be ``reviewed`` now (empty: it may)."""
        body = version.document()
        try:
            self.check(realm, tenant_id, body, self.clock())
        except ProposalRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            return [refusal.code]
        problems = []
        for ref in body["source_profile_refs"]:
            if not self.resolver.profile_reviewed(realm, tenant_id, ref, "/source_profile_refs"):
                problems.append("profile_not_reviewed")
        return problems


class JoinReviewTarget:
    """The ``JoinabilityProposal`` review target (module docstring): rubric the published join
    rubric, readouts the record's source profiles, impact the record itself."""

    permission: Final = REVIEW_PERMISSION
    single_decision: Final = True

    def __init__(self, proposals: JoinabilityProposals) -> None:
        self.proposals = proposals

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        if tenant_id is None or (cited.schema_uri, cited.kind) != (
            SCHEMA_URI[JOIN_KIND],
            JOIN_KIND,
        ):
            return None
        state = self.proposals.proposal(realm, cited.id, tenant_id=tenant_id)
        if state is None:
            return None
        head = state.head
        return ReviewSubject(
            Locator(
                SCHEMA_URI[JOIN_KIND],
                JOIN_KIND,
                state.record_id,
                head.version,
                str(head.ref["digest"]),
            ),
            plain(head.ref),
            state.author_ids,
            JOIN_RUBRIC,
        )

    def evidence(
        self, realm: str, tenant_id: str | None, cited: Locator, role: EvidenceRole
    ) -> Mapping[str, str] | None:
        if tenant_id is None:
            return None
        if role == "rubric":
            return _rubric_ref(JOIN_RUBRIC) if cited == JOIN_RUBRIC else None
        for state in self.proposals.proposals(realm, tenant_id=tenant_id):
            body = state.head.document()
            found = body["source_profile_refs"] if role == "readout" else [plain(state.head.ref)]
            for ref in found:
                if _locates(ref, cited):
                    return {k: str(v) for k, v in ref.items()}
        return None

    def check(self, subject: ReviewSubject, decision: str, review: Any) -> Sequence[str]:
        located = self.proposals.locate(subject.current.id)
        if located is None:
            return ["candidate_changed"]
        realm, tenant = located
        state = self.proposals.proposal(realm, subject.current.id, tenant_id=tenant)
        if state is None or state.head.version != subject.current.version:
            return ["candidate_changed"]
        if state.lifecycle == "opportunity_only":
            return ["opportunity_not_reviewable"]
        if state.lifecycle != "proposed":
            return ["proposal_not_proposed"]
        request: ReviewRequest = review
        profiles = state.head.document()["source_profile_refs"]
        if not request.readouts or not all(
            any(_locates(p, r) for p in profiles) for r in request.readouts
        ):
            return ["readout_not_source_profile"]
        if not _locates(plain(state.head.ref), request.impact):
            return ["impact_not_proposal"]
        if decision == "reviewed":
            return self.proposals.review_problems(realm, tenant, state.head)
        return []


class JoinContracts:
    """The in-process registry of a tenant's approved join contracts (module docstring)."""

    def __init__(self, proposals: JoinabilityProposals) -> None:
        self.proposals = proposals
        self._records = VersionBook(CONTRACT_KIND)
        # One contract per approval: the check and the append run under this lock.
        self._lock = threading.Lock()

    def contracts(self, realm: str, *, tenant_id: str) -> tuple[RecordState, ...]:
        found = (
            self.contract(realm, i, tenant_id=tenant_id)
            for i in self._records.ids(realm, tenant_id=tenant_id)
        )
        return tuple(s for s in found if s is not None)

    def current_use(self, realm: str, tenant_id: str, state: RecordState, now: datetime) -> None:
        """Judge the contract's proposal (its source profiles, views and rules), the contract's
        own seam statements (each pair's key authority, the relation endpoints and each side's
        grain, through ``_statements``, the function its recording uses; ADR-192) and its own
        rules again now: ``forbidden`` with the reason, ``unavailable`` for unknown control."""
        body = state.head.document()
        proposal = self.proposals.resolve(realm, body["proposal_ref"], tenant_id=tenant_id)
        if proposal is None:
            raise ProposalRefusal("forbidden", "proposal_unresolved", "/proposal_ref")
        source = proposal.document()
        self.proposals.current_use(realm, tenant_id, source, now)
        try:
            self._statements(realm, tenant_id, body, source)
            self._rules(realm, tenant_id, body)
        except ProposalRefusal as refusal:
            raise as_read_refusal(refusal) from None

    def _rules(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        r = self.proposals.resolver
        for i, pair in enumerate(body["key_pairs"]):
            r.key_rule(realm, tenant_id, pair["key_rule_ref"], f"/key_pairs/{i}/key_rule_ref")
        r.rule(realm, tenant_id, "valid_extent_rule_ref", body["valid_extent_rule_ref"],
               "/valid_extent_rule_ref")  # fmt: skip
        r.rules_at(realm, tenant_id, "condition_rule_refs", body["condition_rule_refs"],
                   "/condition_rule_refs")  # fmt: skip
        r.rules_at(realm, tenant_id, "evidence_selector_refs", body["evidence_selector_refs"],
                   "/evidence_selector_refs")  # fmt: skip

    def contract(self, realm: str, contract_id: str, *, tenant_id: str) -> RecordState | None:
        snapshot = self._records.snapshot(realm, contract_id, tenant_id=tenant_id)
        if snapshot is None:
            return None
        return RecordState(
            snapshot.record_id,
            snapshot.tenant_id,
            CONTRACT_KIND,
            snapshot.versions,
            "approved_schema",
            (),
            snapshot.events,
        )

    def check(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        proposals = self.proposals
        proposal = proposals.resolve(realm, body["proposal_ref"], tenant_id=tenant_id)
        if proposal is None:
            raise ProposalRefusal("invalid", "proposal_unresolved", "/proposal_ref")
        decisions = [
            d.document
            for d in proposals.book.decisions(realm, tenant_id)
            if same(d.document["subject_ref"], body["proposal_ref"])
        ]
        review = body["review_ref"]
        approving = (
            decisions
            and decisions[-1]["decision"] == "reviewed"
            and decisions[-1]["independent_of_author"] is True
            and review["kind"] == DECISION_KIND
            and same(decisions[-1]["artifact"], review)
        )
        if not approving:
            raise ProposalRefusal("invalid", "approving_review_unresolved", "/review_ref")
        for other in self.contracts(realm, tenant_id=tenant_id):
            if same(other.head.document()["review_ref"], review):
                raise ProposalRefusal("conflict", "approval_already_contracted", "/review_ref")
        stale = proposals.review_problems(realm, tenant_id, proposal)
        if stale:
            raise ProposalRefusal("invalid", stale[0], "/proposal_ref")
        source = proposal.document()
        for member, proposed in _SAME_AS_PROPOSAL:
            if plain(body[member]) != plain(source[proposed]):
                raise ProposalRefusal("invalid", "contract_differs_from_proposal", f"/{member}")
        r = proposals.resolver
        rule = source["temporal_rule_ref"]
        if rule is not None and not same(body["valid_extent_rule_ref"], rule):
            raise ProposalRefusal(
                "invalid", "contract_differs_from_proposal", "/valid_extent_rule_ref"
            )
        if rule is None:
            r.rule(realm, tenant_id, "valid_extent_rule_ref", body["valid_extent_rule_ref"],
                   "/valid_extent_rule_ref")  # fmt: skip
            extent = r.rules.resolve(realm, body["valid_extent_rule_ref"], tenant_id=tenant_id)
            if extent is None or extent.document()["body"]["mode"] != NO_EXTENT:
                raise ProposalRefusal(
                    "invalid", "valid_extent_not_reviewed", "/valid_extent_rule_ref"
                )
        self._sides(body, source)
        self._key_pairs(body, source)
        repeated(body["allowed_subject_types"], "/allowed_subject_types", "type_repeated")
        repeated(body["allowed_target_types"], "/allowed_target_types", "type_repeated")
        self._statements(realm, tenant_id, body, source)
        self._rules(realm, tenant_id, body)

    def _statements(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], source: Mapping[str, Any]
    ) -> None:
        """What the contract states only by reference, judged by the references seam at its
        recording and at every read (ADR-192): each key pair's authority over the proposal's
        namespace evidence, the relation endpoints and each side's grain text."""
        for i, pair in enumerate(body["key_pairs"]):
            authority = {
                "namespace": pair["namespace"],
                "issuer": pair["issuer"],
                "namespace_evidence": plain(source["namespace_evidence"]),
            }
            self._stated(realm, tenant_id, "key_authority", authority, f"/key_pairs/{i}/namespace",
                         "key_authority_not_evidenced")  # fmt: skip
        endpoints = {
            "relation_predicate_ref": plain(body["relation_predicate_ref"]),
            "allowed_subject_types": plain(body["allowed_subject_types"]),
            "allowed_target_types": plain(body["allowed_target_types"]),
        }
        self._stated(realm, tenant_id, "relation_endpoints", endpoints, "/allowed_subject_types",
                     "endpoint_types_not_declared")  # fmt: skip
        for side in ("left", "right"):
            grain = {
                "grain_ref": plain(source[f"{side}_grain_ref"]),
                "grain": body[f"{side}_grain"],
            }
            self._stated(realm, tenant_id, "grain", grain, f"/{side}_grain", "grain_not_proposed")

    def _stated(
        self, realm: str, tenant_id: str, member: str, value: Any, pointer: str, code: str
    ) -> None:
        """What the proposal states only by reference: the referenced owner's statement through
        the references seam (``code`` at ``pointer`` when it does not vouch for ``value``)."""
        references = self.proposals.resolver.references
        if references is None:
            raise ProposalRefusal("unavailable", "references_unavailable")
        if not references.resolves(realm, tenant_id, member, value):
            raise ProposalRefusal("invalid", code, pointer)

    @staticmethod
    def _sides(body: Mapping[str, Any], source: Mapping[str, Any]) -> None:
        """Each side is exactly the proposal's (ADR-190 §5): the profile its grain names when
        the grain is a profile, else by the proposal's order (left the first source profile,
        right the last); two source profiles are never one side twice."""
        profiles = source["source_profile_refs"]
        positional = {"left": profiles[0], "right": profiles[-1]}
        for side in ("left", "right"):
            ref, grain = body[f"{side}_profile_ref"], source[f"{side}_grain_ref"]
            expected = grain if grain["kind"] == PROFILE_KIND else positional[side]
            if not same(ref, expected) or not any(same(ref, p) for p in profiles):
                raise ProposalRefusal("invalid", "profile_not_proposed", f"/{side}_profile_ref")
        if len(profiles) > 1 and same(body["left_profile_ref"], body["right_profile_ref"]):
            raise ProposalRefusal("invalid", "profile_not_proposed", "/right_profile_ref")

    @staticmethod
    def _key_pairs(body: Mapping[str, Any], source: Mapping[str, Any]) -> None:
        pairs = body["key_pairs"]
        components = list(zip(source["left_key_components"], source["right_key_components"],
                              strict=True))  # fmt: skip
        if len(pairs) != len(components):
            raise ProposalRefusal("invalid", "key_pairs_differ_from_proposal", "/key_pairs")
        for i, (pair, sides) in enumerate(zip(pairs, components, strict=True)):
            for side, component in zip(("left", "right"), sides, strict=True):
                here = f"/key_pairs/{i}/{side}_selector"
                try:
                    require_selector(pair[f"{side}_selector"], here, handle="source_handle_derived")
                except RuleRefusal as refusal:
                    raise ProposalRefusal("invalid", refusal.code, refusal.pointer) from None
                alias, tokens, _, _ = selector_key(pair[f"{side}_selector"], here)
                if (alias is not None and alias != body[f"{side}_alias"]) or (
                    tokens != component_tokens(component)
                ):
                    raise ProposalRefusal("invalid", "key_pairs_differ_from_proposal", here)

    def record(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> RecordState:
        """Record an approved join contract (module docstring; no HTTP producer, D-SEM01C-4)."""
        body = decode(raw, CONTRACT_KIND)
        with self._lock:
            self.check(realm, tenant_id, body)
            contract_id = scoped_id("join-contract", realm, tenant_id, command_id)
            sealed = seal(body, contract_id, "1", CONTRACT_KIND)
            version = Version(freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed))
            self._records.add(realm, tenant_id, contract_id, version)
        state = self.contract(realm, contract_id, tenant_id=tenant_id)
        assert state is not None
        return state
