"""Builders of the mapping, joinability and ontology-extension proposal tests.

``proposals_world`` composes the landed owners with the pinned review journey: the knowledge
world (fixture evidence views, the one review-decision book, the one ontology registry with the
active ``permits`` module, ``SourceProfiles``), the one rule registry holding the journey's eight
``SemanticRule`` bodies as recorded rules of the tenant, two reviewed profiles (permit and
licence) over two evidence views holding the journey's evidence items, the fixture seams
(``FixtureReferences``: exact refs per tenant and evidence bases; ``FixtureEmissions``: the
journey's two ``EmissionRule`` bodies over the recorded rules) and the three registries.
``mapping_body``/``join_body``/``contract_body`` start from the journey's ``mapping-proposal-1``,
``join-proposal-1`` and ``approved-join-1`` with every owned ref rewritten to the recorded one;
``extension_body`` is an E201 ``OntologyExtensionDraft`` over a new module signature. Nothing here
executes a mapping or a join.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.review_decisions import Locator, ReviewRequest, ReviewTargets
from engine.semantic_knowledge import PROFILE_SCHEMA_URI, ProfileState, claim_obligation
from engine.semantic_proposals import (
    E201_SCHEMA,
    EXTENSION_KIND,
    EXTENSION_RUBRIC,
    JOIN_KIND,
    JOIN_RUBRIC,
    MAPPING_KIND,
    MAPPING_RUBRIC,
    SCHEMA_URI,
    JoinabilityProposals,
    JoinContracts,
    JoinReviewTarget,
    MappingProposals,
    MappingReviewTarget,
    OntologyExtensions,
    ProposalRefusal,
    RecordState,
    Resolver,
    e201_ref,
)
from engine.semantic_rules import RULE_KIND
from engine.workbench.capability_catalog import catalog

from .semantic_knowledge import (
    AUTHOR,
    OTHER,
    REALM,
    REVIEWER,
    TENANT,
    KnowledgeWorld,
    _seam_profile,
    admit_pinned_references,
    knowledge_world,
    profile_body,
)
from .semantic_rules import FixtureArtifacts, journey_instance, pinned_refs
from .source_catalog import CatalogProvider, grant

Doc = dict[str, Any]
DECIDER = "principal-ontology-owner"
MAPPING_INDEX, JOIN_INDEX, CONTRACT_INDEX = 25, 22, 29
EMISSION_INDEXES = (17, 18)
RULE_INDEXES = tuple(range(6, 14))


def unshared(value: Any) -> Any:
    return json.loads(json.dumps(value))


def doc(value: Any) -> Doc:
    """A fresh JSON object copy of ``value``."""
    copied: Doc = json.loads(json.dumps(value))
    return copied


def _key(ref: Mapping[str, Any]) -> str:
    return json.dumps(dict(ref), sort_keys=True)


@dataclass
class FixtureReferences:
    """The fixture ``ProposalReferences``: exact refs each tenant may cite, evidence bases, the
    predicates vouched as native (asked at ``native_predicate_ref``) and the owners' statements a
    contract binds by reference (``key_authority``, ``grain``, ``relation_endpoints``: admitted
    like a ref, by exact value)."""

    admitted: set[tuple[str, str]] = field(default_factory=set)
    bases: dict[tuple[str, str], str] = field(default_factory=dict)
    native: set[tuple[str, str]] = field(default_factory=set)
    unknown: bool = False

    def add_native(self, ref: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        self.native.add((tenant, _key(ref)))

    def add(
        self, ref: Mapping[str, Any], *, tenant: str = TENANT, basis: str | None = None
    ) -> None:
        self.admitted.add((tenant, _key(ref)))
        if basis is not None:
            self.bases[(tenant, _key(ref))] = basis

    def drop(self, ref: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        self.admitted.discard((tenant, _key(ref)))

    def resolves(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> bool:
        if self.unknown:
            raise ProposalRefusal("unavailable", "current_control_unknown")
        if member == "native_predicate_ref":
            return (tenant_id, _key(ref)) in self.native
        return (tenant_id, _key(ref)) in self.admitted

    def basis(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> str | None:
        if (tenant_id, _key(ref)) not in self.admitted:
            return None
        return self.bases.get((tenant_id, _key(ref)), _key(ref))


@dataclass
class FixtureEmissions:
    """The fixture ``EmissionRules``: emission bodies keyed by their exact artifact ref."""

    rules: dict[tuple[str, str], Doc] = field(default_factory=dict)

    def add(self, body: Mapping[str, Any], *, tenant: str = TENANT) -> Doc:
        self.rules[(tenant, _key(body["artifact"]))] = unshared(body)
        return doc(body["artifact"])

    def rule(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any] | None:
        found = self.rules.get((tenant_id, _key(ref)))
        return None if found is None else unshared(found)


def _descriptors(value: Any, found: list[Doc]) -> list[Doc]:
    """Every ``ArtifactDescriptor``/``PolicyBinding``-like ref the journey bodies cite."""
    if isinstance(value, dict):
        if set(value) == {"id", "version", "kind", "schema_version", "digest"} and value[
            "kind"
        ] not in (RULE_KIND, MAPPING_KIND, JOIN_KIND, "SemanticMappingProfile", "EmissionRule"):
            found.append(value)
        for item in value.values():
            _descriptors(item, found)
    elif isinstance(value, list):
        for item in value:
            _descriptors(item, found)
    return found


def _rewrite(value: Any, table: Mapping[str, Any]) -> Any:
    """``value`` with every ref whose journey ``id`` is in ``table`` replaced by the recorded
    ref."""
    if isinstance(value, dict):
        if value.get("id") in table and "digest" in value and "kind" in value:
            return copy.deepcopy(table[value["id"]])
        return {k: _rewrite(v, table) for k, v in value.items()}
    if isinstance(value, list):
        return [_rewrite(v, table) for v in value]
    return value


@dataclass
class ProposalsWorld:
    knowledge: KnowledgeWorld
    artifacts: FixtureArtifacts
    references: FixtureReferences
    emissions: FixtureEmissions
    resolver: Resolver
    joins: JoinabilityProposals
    mappings: MappingProposals
    contracts: JoinContracts
    extensions: OntologyExtensions
    targets: ReviewTargets
    table: dict[str, Doc]
    profiles: dict[str, ProfileState]
    views: dict[str, Doc]
    tenant: str = TENANT
    commands: int = 0

    @property
    def book(self) -> Any:
        return self.knowledge.book

    def tick(self) -> datetime:
        return self.knowledge.tick()

    def command(self) -> str:
        self.commands += 1
        return f"proposal-cmd-{self.commands}"

    # --- bodies ---------------------------------------------------------------------------

    def join_body(self, **changes: Any) -> Doc:
        body = _rewrite(journey_instance(JOIN_INDEX), self.table)
        body["scope"] = copy.deepcopy(self.scope)
        return doc(body | changes)

    def mapping_body(self, join: RecordState | None = None, **changes: Any) -> Doc:
        body = _rewrite(journey_instance(MAPPING_INDEX), self.table)
        body["scope"] = copy.deepcopy(self.scope)
        for edge in body["edges"]:
            edge["scope"] = copy.deepcopy(self.scope)
        body["joinability_proposal_refs"] = [] if join is None else [dict(join.head.ref)]
        return doc(body | changes)

    def contract_body(self, join: RecordState, review: Mapping[str, Any], **changes: Any) -> Doc:
        body = _rewrite(journey_instance(CONTRACT_INDEX), self.table)
        body["scope"] = copy.deepcopy(self.scope)
        body["proposal_ref"] = dict(join.head.ref)
        body["review_ref"] = dict(review)
        return doc(body | changes)

    @property
    def scope(self) -> Doc:
        scope: Doc = copy.deepcopy(_seam_profile()["scope"])
        return scope

    # --- acts -----------------------------------------------------------------------------

    def create_join(
        self, body: Any = None, *, tenant: str | None = None, actor: str = AUTHOR
    ) -> Any:
        tenant = tenant or self.tenant
        return self.joins.create(
            REALM,
            unshared(body or self.join_body()),
            tenant_id=tenant,
            actor=actor,
            command_id=self.command(),
            now=self.tick(),
        )

    def create_mapping(
        self, body: Any = None, *, tenant: str | None = None, actor: str = AUTHOR
    ) -> Any:
        tenant = tenant or self.tenant
        return self.mappings.create(
            REALM,
            unshared(body or self.mapping_body()),
            tenant_id=tenant,
            actor=actor,
            command_id=self.command(),
            now=self.tick(),
        )

    def propose(self, state: RecordState, *, tenant: str | None = None) -> RecordState:
        tenant = tenant or self.tenant
        return self.mappings.propose(
            REALM, state.record_id, state.head.ref, tenant_id=tenant, actor=AUTHOR, now=self.tick()
        )

    def review(
        self,
        state: RecordState,
        decision: str = "approve",
        *,
        reviewer: str = REVIEWER,
        readouts: Sequence[Mapping[str, Any]] | None = None,
        impact: Mapping[str, Any] | None = None,
    ) -> Any:
        """One decision on ``state``'s head through the shared book and targets."""
        head = state.head
        kind = state.kind
        rubric = MAPPING_RUBRIC if kind == MAPPING_KIND else JOIN_RUBRIC
        if readouts is None:
            body = head.document()
            readouts = (
                [body["evidence_view_ref"]] if kind == MAPPING_KIND else body["source_profile_refs"]
            )
        request = ReviewRequest(
            locator(SCHEMA_URI[kind], head.ref),
            decision,
            rubric,
            tuple(locator(_C202, r) for r in readouts),
            locator(SCHEMA_URI[kind], impact or head.ref),
            (),
        )
        return self.book.record(
            self.targets,
            REALM,
            state.tenant_id,
            request,
            reviewer_id=reviewer,
            permissions=frozenset({"engine.meaning.review"}),
            authority={
                "id": f"grant-{reviewer}",
                "version": "1",
                "kind": "GrantAuthority",
                "schema_version": "1",
                "digest": "b" * 64,
            },
            command_id=self.command(),
            now=self.tick(),
        )

    def create_extension(
        self, body: Any = None, *, tenant: str | None = None, actor: str = AUTHOR
    ) -> RecordState:
        tenant = tenant or self.tenant
        return self.extensions.create(
            REALM,
            unshared(body or extension_body(self)),
            tenant_id=tenant,
            actor=actor,
            command_id=self.command(),
            now=self.tick(),
        )

    def decide(
        self,
        state: RecordState,
        decision: str = "approve",
        *,
        decider: str = DECIDER,
        readouts: Sequence[Mapping[str, Any]] | None = None,
    ) -> tuple[RecordState, Any]:
        head = state.head
        cited = head.document()["evidence_refs"] if readouts is None else readouts
        request = extension_request(state, decision, cited)
        return self.extensions.decide(
            REALM,
            state.record_id,
            request,
            tenant_id=state.tenant_id,
            reviewer_id=decider,
            permissions=frozenset({"engine.meaning.decide"}),
            authority={
                "id": f"grant-{decider}",
                "version": "1",
                "kind": "GrantAuthority",
                "schema_version": "1",
                "digest": "c" * 64,
            },
            command_id=self.command(),
            now=self.tick(),
        )


_C202 = "urn:enargeia:design:phase2:C202:contracts:1"


def locator(schema_uri: str, ref: Mapping[str, Any]) -> Locator:
    return Locator(
        schema_uri, str(ref["kind"]), str(ref["id"]), str(ref["version"]), str(ref["digest"])
    )


def extension_request(
    state: RecordState, decision: str, readouts: Sequence[Mapping[str, Any]]
) -> ReviewRequest:
    head = state.head
    return ReviewRequest(
        locator(SCHEMA_URI[EXTENSION_KIND], head.ref),
        decision,
        EXTENSION_RUBRIC,
        tuple(
            Locator(r["schema_uri"], r["kind"], r["id"], r["version"], r["digest"])
            for r in readouts
        ),
        locator(SCHEMA_URI[EXTENSION_KIND], head.ref),
        (),
    )


def evidence_ref(identifier: str) -> Doc:
    return {
        "schema_uri": E201_SCHEMA,
        "kind": "EvidenceDocument",
        "id": identifier,
        "version": "1",
        "digest": "d" * 64,
    }


def signature(module_id: str = "permit-extensions", horizons: Sequence[str] = ("H3",)) -> Doc:
    """A new module's E201 ``OntologyVersion`` (one type), modelled on the ``permits`` fixture."""
    from .ontology import permits

    base: Doc = permits()
    base["module_id"] = module_id
    base["horizon_ids"] = list(horizons)
    base["parent_ref"] = None
    base["dependency_refs"] = []
    base["predicate_signatures"] = []
    base["type_signatures"] = base["type_signatures"][:1]
    # A new meaning, never the active ``permits`` type it is modelled on (a shared extension
    # duplicating a served type is refused: ADR-189 §5).
    base["type_signatures"][0]["definition"] = "The operating status of a permit."
    return base


def extension_body(world: ProposalsWorld | None = None, **changes: Any) -> Doc:
    evidence = [evidence_ref("permit-codebook"), evidence_ref("licence-codebook")]
    body: Doc = {
        "name": "operating permit status",
        "version": "1",
        "expected_previous": None,
        "scope": "source_local",
        "family_ids": ["H3"],
        "proposed_definition": "A source-local operating status of a permit.",
        "proposed_signature": signature(),
        "nearest_existing_refs": [],
        "why_existing_insufficient": "No registered type distinguishes the operating status.",
        "evidence_refs": evidence[:1],
        "counterexample_refs": [],
        "query_ids": ["Q03"],
        "identity_constraints": [],
        "time_constraints": [],
        "value_constraints": [],
        "migration_plan_ref": None,
        "backward_compatibility": "compatible",
        "evaluation_case_refs": [],
        "owner_id": DECIDER,
    }
    return doc(body | changes)


def _review_profile(
    knowledge: KnowledgeWorld, state: ProfileState, tenant: str, decision: str = "approve"
) -> None:
    """An independent decision (default an approval) on ``state``'s head in ``tenant`` (the
    knowledge world's own ``review`` acts in its fixed tenant only)."""
    head = state.head
    body = head.document()
    request = ReviewRequest(
        locator(PROFILE_SCHEMA_URI, head.ref),
        decision,
        locator(_C202, body["assurance_policy_ref"]),
        (locator(_C202, body["packet_ref"]),),
        locator(PROFILE_SCHEMA_URI, head.ref),
        tuple(claim_obligation(head.ref, c) for c in body["required_unresolved_claims"]),
    )
    knowledge.book.record(
        knowledge.targets, REALM, tenant, request, reviewer_id=REVIEWER,
        permissions=frozenset({"engine.meaning.review"}),
        authority={"id": f"grant-{REVIEWER}", "version": "1", "kind": "GrantAuthority",
                   "schema_version": "1", "digest": "b" * 64},
        command_id=knowledge.command(), now=knowledge.tick(),
    )  # fmt: skip


def proposals_world(
    now: datetime | None = None,
    *,
    tenant: str = TENANT,
    clock: Callable[[], datetime] | None = None,
) -> ProposalsWorld:
    """The world of module docstring, recorded in ``tenant`` (``OTHER`` may cite the same
    fixture references); ``clock`` (default one second past the knowledge world's) is the
    registries' review-time clock."""
    owner_tenant = tenant
    knowledge = knowledge_world(now)
    admit_pinned_references(knowledge.references, owner_tenant)
    knowledge.tenant = owner_tenant
    artifacts = FixtureArtifacts()
    for tenant in (owner_tenant, OTHER):
        for ref in pinned_refs():
            artifacts.pin(tenant, ref)
    from engine.semantic_rules import SemanticRules

    rules = SemanticRules(artifacts, clock=lambda: knowledge.clock)
    table: dict[str, Doc] = {}
    for index in RULE_INDEXES:
        body = journey_instance(index)
        recorded = rules.create(
            REALM,
            RULE_KIND,
            unshared(body),
            tenant_id=owner_tenant,
            actor="rule-author",
            command_id=f"rule-{index}",
            operation_id="fixture",
            now=knowledge.clock,
        )
        table[body["artifact"]["id"]] = dict(recorded.ref)
    mapping, join = journey_instance(MAPPING_INDEX), journey_instance(JOIN_INDEX)
    permit_item = mapping["edges"][0]["support"][0]
    licence_item = join["namespace_evidence"][0]
    scope = _seam_profile()["scope"]
    views = {
        "permit": knowledge.evidence.add(
            [permit_item], identifier="view-permit", scope=scope, tenant=owner_tenant
        ),
        "licence": knowledge.evidence.add(
            [licence_item], identifier="view-licence", scope=scope, tenant=owner_tenant
        ),
    }
    profiles = {}
    for name, view in views.items():
        body = profile_body(view)
        if name == "licence":  # its key authority: a namespace claim over the licence item
            body["claims"] = [*body["claims"], namespace_claim(licence_item)]
        state = knowledge.create_profile(body, tenant=owner_tenant)
        state = knowledge.propose(state, tenant=owner_tenant)
        _review_profile(knowledge, state, owner_tenant)
        found = knowledge.profiles.profile(REALM, state.profile_id, tenant_id=owner_tenant)
        assert found is not None and found.lifecycle == "reviewed", found
        profiles[name] = found
    table["permit-profile-1"] = dict(profiles["permit"].head.ref)
    table["licence-profile-1"] = dict(profiles["licence"].head.ref)
    table["view-permit-0007"] = dict(views["permit"])
    table["view-licence-L001"] = dict(views["licence"])
    table["ontology-H3-H4"] = dict(knowledge.module)  # the active ``permits`` version
    references = FixtureReferences()
    emitted = [journey_instance(i) for i in EMISSION_INDEXES]
    seen = _descriptors([mapping, join, journey_instance(CONTRACT_INDEX), scope, *emitted], [])
    for tenant in (owner_tenant, OTHER):
        for ref in seen:
            references.add(ref, tenant=tenant)
        references.add(_seam_profile()["workload_binding"], tenant=tenant)
        references.add(join["workload_binding"], tenant=tenant)
        for name in ("permit-codebook", "licence-codebook"):
            references.add(evidence_ref(name), tenant=tenant, basis=name)
        for emitted_rule in emitted:  # the journey's two emitted predicates are native ones
            action = emitted_rule["action"]
            references.add_native(action.get("predicate_ref") or action["relation_ref"],
                                  tenant=tenant)  # fmt: skip
        contract = _rewrite(journey_instance(CONTRACT_INDEX), table)
        for statement in contract_statements(contract, _rewrite(join, table)):
            references.add(statement, tenant=tenant)
    emissions = FixtureEmissions()
    for index in EMISSION_INDEXES:
        emissions.add(_rewrite(journey_instance(index), table), tenant=owner_tenant)
    resolver = Resolver(
        rules, knowledge.profiles, knowledge.evidence, references, ontology=knowledge.ontology
    )
    clock = clock or (lambda: knowledge.clock + timedelta(seconds=1))
    joins = JoinabilityProposals(resolver, knowledge.book, clock=clock)
    mappings = MappingProposals(resolver, joins, knowledge.book, emissions=emissions, clock=clock)
    extensions = OntologyExtensions(
        knowledge.ontology, knowledge.book, references=references, clock=clock
    )
    targets = knowledge.targets.with_target(MAPPING_KIND, MappingReviewTarget(mappings))
    targets = targets.with_target(JOIN_KIND, JoinReviewTarget(joins))
    return ProposalsWorld(
        knowledge,
        artifacts,
        references,
        emissions,
        resolver,
        joins,
        mappings,
        JoinContracts(joins),
        extensions,
        targets,
        table,
        profiles,
        views,
        owner_tenant,
    )


def decide_profile(world: ProposalsWorld, state: ProfileState, decision: str) -> ProfileState:
    """Propose ``state``'s draft head and record one independent ``decision`` on it."""
    k = world.knowledge
    proposed = k.propose(state, tenant=world.tenant)
    _review_profile(k, proposed, world.tenant, decision)
    found = k.profiles.profile(REALM, state.profile_id, tenant_id=world.tenant)
    assert found is not None
    return found


def revise_profile(
    world: ProposalsWorld, name: str, *, tenant: str | None = None, **changes: Any
) -> ProfileState:
    """Record the next version of ``world.profiles[name]``'s profile: its head's body with
    ``changes`` (none: the same content; ADR-190 §1)."""
    tenant = tenant or world.tenant
    k = world.knowledge
    found = k.profiles.profile(REALM, world.profiles[name].profile_id, tenant_id=tenant)
    assert found is not None
    body = found.head.document() | {"artifact": dict(found.head.ref)} | copy.deepcopy(changes)
    return k.profiles.revise(REALM, found.profile_id, unshared(body), tenant_id=tenant,
                             actor=AUTHOR, command_id=k.command(), now=k.tick())  # fmt: skip


def change_profile_meaning(
    world: ProposalsWorld, name: str, *, tenant: str | None = None
) -> ProfileState:
    """A later version of ``name``'s profile that changes what it means (its first claim's
    statement): every version before it is superseded (``profile_superseded``)."""
    found = world.knowledge.profiles.profile(
        REALM, world.profiles[name].profile_id, tenant_id=tenant or world.tenant
    )
    assert found is not None
    claims = copy.deepcopy(found.head.document()["claims"])
    claims[0]["statement"] = f"{claims[0]['statement']} (restated)"
    return revise_profile(world, name, tenant=tenant, claims=claims,
                          review_state="needs_evidence", review_decision_ref=None)  # fmt: skip


def snapshot_profile(
    world: ProposalsWorld, name: str, *, decision: str = "reviewed"
) -> ProfileState:
    """SEM01B's authored same-content snapshot of ``name``'s decided head: ``review_state``
    ``decision`` (``reviewed`` or ``rejected``) and the decision it carries
    (``review_decision_ref``)."""
    k = world.knowledge
    found = k.profiles.profile(REALM, world.profiles[name].profile_id, tenant_id=world.tenant)
    assert found is not None
    recorded = k.profiles.decisions_on(REALM, world.tenant, found.head.ref)[-1]
    return revise_profile(world, name, review_state=decision,
                          review_decision_ref=dict(recorded.document["artifact"]))  # fmt: skip


def namespace_claim(item: Mapping[str, Any]) -> Doc:
    """A documented ``namespace`` meaning claim supported by ``item`` (key authority evidence)."""
    claim: Doc = copy.deepcopy(_seam_profile()["claims"][0])
    claim.update(
        claim_id="licence_permit_namespace",
        dimension="namespace",
        statement="related_permit_id names a permit in the publisher's permit namespace",
        basis="documented",
        support=[doc(item)],
        unknowns=[],
    )
    return claim


def contract_statements(contract: Mapping[str, Any], join: Mapping[str, Any]) -> list[Doc]:
    """The owners' statements the journey contract binds by reference over the journey join:
    each key pair's authority over the namespace evidence, each side's grain text over its grain
    ref and the endpoint types over the relation predicate."""
    found = [
        {"namespace": pair["namespace"], "issuer": pair["issuer"],
         "namespace_evidence": doc(join["namespace_evidence"])}
        for pair in contract["key_pairs"]
    ]  # fmt: skip
    found += [
        {"grain_ref": doc(join[f"{side}_grain_ref"]), "grain": contract[f"{side}_grain"]}
        for side in ("left", "right")
    ]
    found.append(
        {
            "relation_predicate_ref": doc(contract["relation_predicate_ref"]),
            "allowed_subject_types": list(contract["allowed_subject_types"]),
            "allowed_target_types": list(contract["allowed_target_types"]),
        }
    )
    return found


def head_ref(state: RecordState) -> Doc:
    return e201_ref(state.head.ref)


def proposals_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the semantic proposals purpose's own operations and permissions."""
    from engine.workbench.semantic_proposals import COMMANDS, READS, SEMANTIC_PROPOSALS_PURPOSE

    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == SEMANTIC_PROPOSALS_PURPOSE:
        operations = frozenset(
            {
                "e201_precondition_read",
                "e201_ops_1",
                "e201_ops_2",
                "e201_authoring_read",
                *READS,
                *COMMANDS,
            }
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class ProposalsProvider(CatalogProvider):
    """The fixture provider of the proposal route tests: the catalog provider with the proposals
    purpose's operations and permissions and the owner's item heads."""

    proposals_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = proposals_grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.proposals_owner is None:
            return None
        return self.proposals_owner.target_head(operation_id, path_parameters, scope)
