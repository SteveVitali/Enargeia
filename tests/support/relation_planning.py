"""Builders of the relation-plan tests. Synthetic only.

``PlanWorld`` is the proposals world with the active ontology module ``sites`` (a permit and a
licence are both ``Credential``s of one grain, and a credential is ``at_site``) and its
``RelationPlans``. ``contract`` records the approved join contract of one credential type with a
``Site``, by the landed owners' own acts. ``FixturePairs`` stands in for the owner of the observed
records (D-RES01D-1): ``facts`` of a pair are what an honest owner would say of D202's scenario R05,
and a test changes one thing of them. Nothing here is evidence of a source or of a runtime."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final

from engine.interpreter import JoinRecord
from engine.ontology import (
    REVIEW_RUBRIC,
    OntologyRegistry,
    activation_target,
    decode_module_version,
    impact,
)
from engine.relation_planning import (
    OBSERVATION,
    PLAN,
    Key,
    Operand,
    PairFacts,
    Plan,
    RelationPlans,
    Use,
    subject_name,
)
from engine.semantic_proposals import RecordState
from engine.semantic_rules import plain

from .ontology import module_document, predicate_row, type_ref, type_row
from .semantic_acceptance import UNTIL
from .semantic_eligibility import RELATION
from .semantic_knowledge import REALM, TENANT
from .semantic_proposals import (
    ProposalsWorld,
    contract_statements,
    proposals_world,
    unshared,
)

Doc = dict[str, Any]
AUTHOR: Final = "plan-author"
NAMESPACE, ISSUER = "synthetic-publisher:permits", "synthetic-publisher"
AT_SITE: Final = {"id": "sites/at_site", "version": "1"}
UNKNOWN_EXTENT: Final[Doc] = {
    "shape": "unknown", "lower": None, "upper": None, "lower_state": "unknown",
    "upper_state": "unknown", "bounds": "unknown", "uncertainty_reason": "not stated",
}  # fmt: skip


def sites(mode: str = "unknown", cardinality: str = "many") -> Doc:
    """``Permit`` and ``License`` are credentials at one grain; ``Address`` is of none of them.
    ``at_site`` is registered for valid times of ``mode`` and with this ``cardinality``."""
    credential = type_ref("sites", "Credential")
    return module_document(
        "sites", "1", ("H3",),
        [type_row("Credential", "credential"), type_row("Permit", "credential", (credential,)),
         type_row("License", "credential", (credential,)), type_row("Site", "site"),
         type_row("Address", "address")],
        [predicate_row("at_site", credential, object_type=type_ref("sites", "Site"),
                       mode=mode, cardinality=cardinality),
         predicate_row("states_site", credential, literal="text", mode="unknown")],
    )  # fmt: skip


def activate_module(registry: OntologyRegistry, document: Doc, now: datetime) -> None:
    """Registered, independently reviewed and activated."""
    version = decode_module_version(document)
    name = version.module_id
    registry.create(REALM, version, "ontology-author", f"create-{name}", now)
    state = registry.module(REALM, name)
    assert state is not None
    reference, _ = impact(state, state.head, "activate")
    registry.review(REALM, name, state.head.ref, "approve", "ontology-reviewer",
                    (REVIEW_RUBRIC, reference, (), ()), f"review-{name}", now)  # fmt: skip
    state = registry.module(REALM, name)
    assert state is not None
    target = activation_target(state)
    approval = state.approval(target)
    assert approval is not None
    reference, _ = impact(state, target, "activate")
    registry.activate(REALM, name, target.ref, "ontology-operator",
                      (REVIEW_RUBRIC, reference, (approval.ref,)), f"activate-{name}",
                      now)  # fmt: skip


def entity(name: str, type_name: str) -> Doc:
    scope = {"Site": "site", "Address": "address"}.get(type_name, "credential")
    return {"kind": "entity", "id": name, "type": {"id": f"sites/{type_name}", "version": "1"},
            "identity_scope": scope}  # fmt: skip


PERMIT, LICENCE, SITE = entity("P", "Permit"), entity("L", "License"), entity("Z", "Site")
CANDIDATE: Final = entity("U", "Site")


def observation(name: str) -> Doc:
    return {"kind": OBSERVATION, "id": name}


def operand(subject: Doc, grain: str, value: str | None, *evidence: str, **key: Any) -> Operand:
    """One side whose one key its issuer vouches for."""
    held = Key(value, NAMESPACE, ISSUER, "authoritative")
    of_type = subject.get("type", {"id": "sites/Permit", "version": "1"})
    return Operand(subject, of_type["id"], of_type["version"], grain, (replace(held, **key),),
                   frozenset(evidence))  # fmt: skip


def derive_use() -> Use:
    """The journey's, under a use evaluation that is valid until ``UNTIL``."""
    binding = copy.deepcopy(RELATION["current_policy_binding"])
    evaluation = binding["f1_evaluation"]
    evaluation["valid_until"] = evaluation["request_scope"]["valid_until"] = UNTIL
    return Use("A", binding)


def pair_facts(left: Operand, right: Operand, **changes: Any) -> PairFacts:
    """A whole frame of exactly this pair, whose time the contract's rule leaves unknown."""

    def frame(side: Operand) -> tuple[JoinRecord, ...]:
        return (JoinRecord(subject_name(side.subject), tuple(k.value for k in side.keys)),)

    facts = PairFacts(left, right, frame(left), frame(right), True, True,
                      "same_snapshot", UNKNOWN_EXTENT, (derive_use(),))  # fmt: skip
    return replace(facts, **changes)


@dataclass
class FixturePairs:
    """Answers by the names of the two subjects. ``answers`` replaces every answer."""

    pairs: dict[tuple[str, str], PairFacts] = field(default_factory=dict)
    answers: Callable[[], Any] | None = None
    asked: list[tuple[Any, ...]] = field(default_factory=list)

    def add(self, facts: PairFacts) -> PairFacts:
        self.pairs[(subject_name(facts.left.subject), subject_name(facts.right.subject))] = facts
        return facts

    def observed(
        self, realm: str, tenant_id: str, contract: Any, left: Any, right: Any, extent: Any,
        now: datetime,
    ) -> Any:  # fmt: skip
        self.asked.append((realm, tenant_id, contract["artifact"]["id"], left["id"], right["id"]))
        if self.answers is not None:
            return self.answers()
        return self.pairs.get((subject_name(left), subject_name(right)))


def record_contract(
    world: ProposalsWorld, predicate: str, subject: str, target: str, **join: Any
) -> RecordState:
    """The approved contract that relates a ``subject`` to a ``target`` by ``predicate``, proposed,
    reviewed and recorded by their owners."""
    relation = {"id": predicate, "version": "1", "kind": "ArtifactDescriptor",
                "schema_version": "1", "digest": "5" * 64}  # fmt: skip
    world.references.add(relation, tenant=world.tenant)
    world.references.add_native(relation, tenant=world.tenant)
    proposal = world.create_join(world.join_body(output_relation_ref=relation, **join))
    review = world.review(proposal).document["artifact"]
    members = {"cardinality": proposal.head.document()["cardinality"]}
    members |= {n: join[n] for n in ("null_rule_ref", "ambiguity_rule_ref") if n in join}
    if "temporal_rule_ref" in join:  # the same rule, under the contract's word for it
        members["valid_extent_rule_ref"] = join["temporal_rule_ref"]
    body = world.contract_body(proposal, review, relation_predicate_ref=relation,
                               allowed_subject_types=[subject], allowed_target_types=[target],
                               **members)  # fmt: skip
    for statement in contract_statements(body, proposal.head.document()):
        world.references.add(statement, tenant=world.tenant)
    return world.contracts.record(REALM, unshared(body), tenant_id=world.tenant,
                                  actor="contract-writer", command_id=world.command(),
                                  now=world.tick())  # fmt: skip


def edge_effect(body: Mapping[str, Any], **changes: Any) -> Doc:
    """The one assertion of exactly the plan ``body``, otherwise as the journey's relation."""
    effect = copy.deepcopy(RELATION)
    key, link = effect["support"]  # where the one side states its key, and the other names it
    clock = effect["observation_clocks"][0]
    named = body["evidence_refs"]
    effect |= {
        "effect_id": f"edge-{body['left']['id']}-{body['right']['id']}",
        "subject": body["left"], "predicate": body["predicate"],
        "valid_extent": body["valid_extent"], "approved_join_ref": body["join_contract_ref"],
        "support": [(key if ref["id"] == "E1" else link) | {"observation_ref": ref}
                    for ref in named],
        "observation_clocks": [clock | {"observation_ref": ref} for ref in named],
        "output_grain": "credential", "value": None, "object": body["right"],
    }  # fmt: skip
    return copy.deepcopy(effect | changes)


@dataclass
class PlanWorld:
    """Module docstring."""

    proposals: ProposalsWorld
    pairs: FixturePairs
    plans: RelationPlans
    may_use: Any = True

    def contract(self, subject: str = "Permit", target: str = "Site", **join: Any) -> RecordState:
        return record_contract(self.proposals, AT_SITE["id"], subject, target, **join)

    def rule(self, member: str, name: str, **changes: Any) -> dict[str, Doc]:
        """``member`` of a join proposal: its usual rule, recorded anew with ``changes``."""
        world = self.proposals
        ref = world.join_body()[member]
        held = world.resolver.rules.resolve(REALM, ref, tenant_id=world.tenant)
        assert held is not None
        body = held.document()
        body["artifact"] |= {"id": name}
        body["body"] |= changes
        made = world.resolver.rules.create(
            REALM, ref["kind"], body, tenant_id=world.tenant, actor="rule-author", command_id=name,
            operation_id="fixture", now=world.tick(),
        )  # fmt: skip
        return {member: dict(made.ref)}

    def body(
        self, contract: RecordState, left: Doc = PERMIT, right: Doc = SITE,
        *evidence: str, **changes: Any,
    ) -> Doc:  # fmt: skip
        """A plan as a caller states it: its identity, checks and decision are the caller's word,
        and here each of them is wrong."""
        held = contract.head.document()
        names = evidence or ("E1", "E0")
        claimed = {"code": "anything", "verdict": "pass", "reason": "the caller says so",
                   "evidence_refs": [observation(names[0])]}  # fmt: skip
        body: Doc = {
            "contract_type": PLAN,
            "artifact": {"kind": PLAN, "id": "mine", "version": "7", "digest": "0" * 64},
            "join_contract_ref": plain(contract.head.ref), "predicate": dict(AT_SITE),
            "left": left, "right": right, "valid_extent": UNKNOWN_EXTENT,
            "cardinality": held["cardinality"],
            "evidence_refs": [observation(n) for n in names], "checks": [claimed],
            "effect": None, "decision": "supported", "identity_claim": False,
        }  # fmt: skip
        return copy.deepcopy(body | changes)

    def with_effect(self, body: Doc, **changes: Any) -> Doc:
        return body | {"effect": edge_effect(body, **changes)}

    def facts(
        self, contract: RecordState, left: Doc = PERMIT, right: Doc = SITE, **changes: Any
    ) -> PairFacts:
        """R05's first edge: one key, which both sources state for the one whole frame."""
        held = contract.head.document()
        sides = (operand(left, held["left_grain"], "K1", "E1"),
                 operand(right, held["right_grain"], "K1", "E0"))  # fmt: skip
        return self.pairs.add(pair_facts(*sides, **changes))

    def create(self, body: Doc, *, tenant: str | None = None, actor: str = AUTHOR) -> Plan:
        """Recorded for ``tenant``, or for the world's own."""
        return self.plans.create(
            REALM, unshared(body), tenant_id=tenant or self.proposals.tenant, actor=actor,
            command_id=self.proposals.command(), now=self.proposals.tick(),
            may_use=lambda uses, nodes: self.may_use,
        )  # fmt: skip

    def require_current(self, plan: Plan, now: datetime) -> Any:
        return self.plans.require_current(REALM, plan, now, lambda uses, nodes: self.may_use)

    def planned(self, **changes: Any) -> Plan:
        """R05's first edge, its facts ``changes``d, with its effect."""
        contract = self.contract()
        self.facts(contract, **changes)
        return self.create(self.with_effect(self.body(contract)))


def plan_world(
    tenant: str = TENANT, start: datetime | None = None,
    clock: Callable[[], datetime] | None = None, **registered: str,
) -> PlanWorld:  # fmt: skip
    """``registered``: how ``at_site`` is registered (``sites``)."""
    world = proposals_world(start, tenant=tenant, clock=clock)
    activate_module(world.knowledge.ontology, sites(**registered), world.tick())
    pairs = FixturePairs()
    return PlanWorld(world, pairs, RelationPlans(world.contracts, world.knowledge.ontology, pairs))


def verdicts(plan: Plan) -> dict[str, str]:
    return {check["code"]: check["verdict"] for check in plan.body()["checks"]}
