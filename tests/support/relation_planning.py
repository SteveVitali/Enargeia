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
from datetime import UTC, datetime
from types import SimpleNamespace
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
from .semantic_eligibility import JOIN, RELATION, AssertionWorld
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


def sites() -> Doc:
    """``Permit`` and ``License`` are credentials at one grain; ``Address`` is of none of them."""
    credential = type_ref("sites", "Credential")
    return module_document(
        "sites", "1", ("H3",),
        [type_row("Credential", "credential"), type_row("Permit", "credential", (credential,)),
         type_row("License", "credential", (credential,)), type_row("Site", "site"),
         type_row("Address", "address")],
        [predicate_row("at_site", credential, object_type=type_ref("sites", "Site"),
                       mode="unknown"),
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
    return Use("A", copy.deepcopy(RELATION["current_policy_binding"]))


def pair_facts(left: Operand, right: Operand, **changes: Any) -> PairFacts:
    """A whole frame of exactly this pair."""

    def frame(side: Operand) -> tuple[JoinRecord, ...]:
        return (JoinRecord(subject_name(side.subject), tuple(k.value for k in side.keys)),)

    facts = PairFacts(left, right, frame(left), frame(right), True, True,
                      "same_snapshot", (derive_use(),))  # fmt: skip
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
    located = effect["support"][0]
    clock = effect["observation_clocks"][0]
    named = body["evidence_refs"]
    effect |= {
        "effect_id": f"edge-{body['left']['id']}-{body['right']['id']}",
        "subject": body["left"], "predicate": body["predicate"],
        "valid_extent": body["valid_extent"], "approved_join_ref": body["join_contract_ref"],
        "support": [located | {"observation_ref": ref} for ref in named],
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

    def create(self, body: Doc, *, tenant: str = TENANT, actor: str = AUTHOR) -> Plan:
        return self.plans.create(
            REALM, unshared(body), tenant_id=tenant, actor=actor,
            command_id=self.proposals.command(), now=self.proposals.tick(),
            may_use=lambda uses, nodes: self.may_use,
        )  # fmt: skip

    def planned(self, **changes: Any) -> Plan:
        """R05's first edge, its facts ``changes``d, with its effect."""
        contract = self.contract()
        self.facts(contract, **changes)
        return self.create(self.with_effect(self.body(contract)))


def plan_world(tenant: str = TENANT) -> PlanWorld:
    world = proposals_world(tenant=tenant)
    activate_module(world.knowledge.ontology, sites(), world.tick())
    pairs = FixturePairs()
    return PlanWorld(world, pairs, RelationPlans(world.contracts, world.knowledge.ontology, pairs))


def verdicts(plan: Plan) -> dict[str, str]:
    return {check["code"]: check["verdict"] for check in plan.body()["checks"]}


# --- the pinned journey's relation, over its own approved contract ------------------------------


@dataclass
class JourneyContract:
    """``JoinContracts`` as far as the planner asks it: the journey's contract and its rules, under
    their own identities, for a database whose activation names exactly these. ``current``: what is
    raised instead of saying that the contract is current."""

    chain: Any
    current: Exception | None = None

    @property
    def proposals(self) -> Any:
        return SimpleNamespace(resolver=SimpleNamespace(rules=self))

    def contract(self, realm: str, contract_id: str, *, tenant_id: str) -> Any:
        if contract_id != JOIN or tenant_id != self.chain.tenant:
            return None
        return _held(self.chain.records[JOIN])

    def current_use(self, realm: str, tenant_id: str, state: Any, now: datetime) -> None:
        if self.current is not None:
            raise self.current

    def resolve(self, realm: str, ref: Any, *, tenant_id: str) -> Any:
        return _held(self.chain.records[ref["id"]]).head


def _held(body: Doc) -> Any:
    head = SimpleNamespace(ref=body["artifact"], document=lambda: copy.deepcopy(body))
    return SimpleNamespace(head=head)


class JourneyPredicate:
    """The journey's predicate is no registered one: it is read as ``sites/states_site``, whose
    value is the native link of two source records."""

    def __init__(self) -> None:
        self.registry = OntologyRegistry()
        activate_module(self.registry, sites(), datetime(2026, 11, 12, tzinfo=UTC))

    def resolve_predicate(self, realm: str, name: str, version: str) -> Any:
        known = name == RELATION["predicate"]["id"]
        return self.registry.resolve_predicate(REALM, "sites/states_site", "1") if known else None

    def resolve_type(self, realm: str, name: str, version: str) -> Any:
        return self.registry.resolve_type(REALM, name, version)


WITNESSES: Final = ("native-v2-1", "other-epoch")  # of the permit, and of the licence


def journey_plans(assertions: AssertionWorld) -> RelationPlans:
    """The planner over the journey's contract. Its pair shares one whole key."""
    contract = assertions.chain.records[JOIN]
    permit = operand(RELATION["subject"], contract["left_grain"], "0007", WITNESSES[0])
    target = {"kind": "source_record", "id": RELATION["value"]["value"]["target"]["id"]}
    licence = operand(target, contract["right_grain"], "0007", WITNESSES[1])
    pairs = FixturePairs()
    pairs.add(pair_facts(permit, replace(licence, type_id="sites/License")))
    clock = next(iter(assertions.clocks.values()))
    assertions.clocks[(OBSERVATION, WITNESSES[1])] = clock
    return RelationPlans(JourneyContract(assertions.chain), JourneyPredicate(), pairs)  # type: ignore[arg-type]


def journey_plan(plans: RelationPlans, assertions: AssertionWorld, name: str, until: str) -> Plan:
    """A supported plan of the journey's relation, its effect ``effect-<name>``."""
    effect = assertions.standing_assertion(RELATION, until)
    target = plans.observations.pairs  # type: ignore[union-attr]
    ((_, facts),) = target.items()
    named = [observation(n) for n in WITNESSES]
    support = [s | {"observation_ref": r} for s, r in zip(effect["support"], named, strict=True)]
    clocks = [c | {"observation_ref": r}
              for c, r in zip(effect["observation_clocks"], named, strict=True)]  # fmt: skip
    effect |= {"effect_id": f"effect-{name}", "support": support, "observation_clocks": clocks}
    claimed = {"code": "anything", "verdict": "pass", "reason": "said", "evidence_refs": named}
    body: Doc = {
        "contract_type": PLAN,
        "artifact": {"kind": PLAN, "id": "mine", "version": "1", "digest": "0" * 64},
        "join_contract_ref": assertions.chain.ref(JOIN), "predicate": effect["predicate"],
        "left": effect["subject"], "right": dict(facts.right.subject),
        "valid_extent": effect["valid_extent"],
        "cardinality": assertions.chain.records[JOIN]["cardinality"], "evidence_refs": named,
        "checks": [claimed], "effect": effect, "decision": "supported", "identity_claim": False,
    }  # fmt: skip
    return plans.create(
        assertions.chain.realm, copy.deepcopy(body), tenant_id=assertions.chain.tenant,
        actor=AUTHOR, command_id=f"plan-{name}", now=datetime.now(UTC),
        may_use=lambda uses, nodes: True,
    )  # fmt: skip
