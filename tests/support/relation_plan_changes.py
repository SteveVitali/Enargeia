"""The journey's relation as a plan, its change and its apply. Synthetic only.

``journey_plans`` is the planner over the journey's own approved contract, whose activation the
seeded database holds. ``plan_change`` stages one change that holds plans and assertions, and
``ApplyWorld`` is ``PlanApplication`` with a stager, an evidence owner and an act that answer what
a test tells them: the act accepts nothing, and its receipts are fixtures."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    ChangeProposal,
    CommitOutcomeUnknown,
    CommitRefusal,
    Disposition,
)
from engine.canonical_content import ContentHandlers
from engine.codec import VersionRef
from engine.ontology import OntologyRegistry
from engine.reconciliation import SupportReferences
from engine.relation_planning import (
    OBSERVATION,
    PLAN,
    ApplyRequest,
    Plan,
    PlanApplication,
    PlanRelease,
    Prepared,
    RelationHandler,
    RelationPlans,
    Use,
)
from engine.semantic_acceptance import AssertionIdentity, StoredAssertions, StoredHandles
from engine.semantic_eligibility import PredicateOwners, StoredControls

from .canonical_commits import TENANT as COMMIT_TENANT
from .canonical_commits import FixtureUse, available_witness
from .canonical_content import content_validator
from .first_change import FirstChange, Later
from .relation_planning import (
    AUTHOR,
    FixturePairs,
    activate_module,
    observation,
    operand,
    pair_facts,
    sites,
)
from .release_holds import NO_HOLDS
from .semantic_acceptance import UNTIL
from .semantic_eligibility import JOIN, RELATION, AssertionWorld
from .semantic_knowledge import REALM
from .semantic_proposals import unshared
from .support_attachments import RESOLVER, later_change

Doc = dict[str, Any]
NOW: Final = datetime(2026, 12, 31, 9, tzinfo=UTC)
HANDLER: Final = VersionRef("ContentHandler", "relation-plans", "1", "d" * 64)
OWNERS: Final = PredicateOwners(AssertionWorld.owners() | {(RELATION["predicate"]["id"], "1"): "A"})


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
    """The planner over the journey's contract. Its pair shares one whole key. No registry can hold
    the journey's predicate ID, so the effect's signature is judged as the assertion tests do."""
    contract = assertions.chain.records[JOIN]
    permit = operand(RELATION["subject"], contract["left_grain"], "0007", WITNESSES[0])
    target = {"kind": "source_record", "id": RELATION["value"]["value"]["target"]["id"]}
    licence = operand(target, contract["right_grain"], "0007", WITNESSES[1])
    pairs = FixturePairs()
    use = assertions.standing_assertion(RELATION, UNTIL)["current_policy_binding"]
    licence = replace(licence, type_id="sites/License")
    pairs.add(pair_facts(permit, licence, uses=(Use("A", use),)))
    licence_clock = RELATION["observation_clocks"][1]["clock"]
    assertions.clocks[(OBSERVATION, WITNESSES[1])] = copy.deepcopy(licence_clock)
    contracts, registry = JourneyContract(assertions.chain), JourneyPredicate()
    return RelationPlans(contracts, registry, pairs, assertions)  # type: ignore[arg-type]


def journey_plan(
    plans: RelationPlans, assertions: AssertionWorld, name: str, until: str, *, bare: bool = False
) -> Plan:  # fmt: skip
    """A supported plan of the journey's relation, its effect ``effect-<name>``; ``bare``: none."""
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
        "checks": [claimed], "effect": None if bare else effect,
        "decision": "supported", "identity_claim": False,
    }  # fmt: skip
    return plans.create(
        assertions.chain.realm, unshared(body), tenant_id=assertions.chain.tenant,
        actor=AUTHOR, command_id=f"plan-{name}", now=datetime.now(UTC),
        may_use=lambda uses, nodes: True,
    )  # fmt: skip


def plan_names(plan: Plan) -> dict[str, AssertionIdentity]:
    """The identity that the plan's one assertion is accepted under."""
    return {plan.body()["effect"]["effect_id"]: AssertionIdentity(f"edge-{plan.plan_id}", "1")}


def plan_change(
    conn: Any, assertions: AssertionWorld, name: str, effects: Sequence[Doc], *plans: Doc
) -> ChangeProposal:
    """A change that holds ``plans`` and the assertions ``effects``. ``conn`` may only stage."""
    edges, held = unshared(list(effects)), [copy.deepcopy(p) for p in plans]
    return later_change(conn, assertions, "assertion_effects", lambda _: edges, 2, name,
                        beside={"relation_plans": held})  # fmt: skip


def plan_release(plans: RelationPlans, use: Any = None, holds: Any = NO_HOLDS) -> PlanRelease:
    """The judge whose scopes are open; without ``use`` every use is permitted."""
    controls = StoredControls(available_witness, None)  # type: ignore[arg-type]
    return PlanRelease(plans, use or FixtureUse(), controls, holds)


def plan_validator(
    assertions: AssertionWorld, plans: RelationPlans, owners: Any = OWNERS, **judge: Any
) -> Any:
    """The content validator with the handlers of assertions and of relation plans. ``judge``: of
    ``plan_release``."""
    release = plan_release(plans, **judge)
    own = RelationHandler(HANDLER, release, assertions.chain.realm, owners)
    handlers = ContentHandlers().with_handler(assertions.handler(predicates=OWNERS))
    return content_validator(
        handlers.with_handler(own),
        native_references=SupportReferences(RESOLVER, StoredHandles(RESOLVER)),
        record_references=StoredAssertions(),
    )


class ApplyConnection(FirstChange):
    """The connection of an apply: what was staged, and how often its transaction ended. Once
    ``lost``, it answers as psycopg does of a connection whose server is gone."""

    ended = 0
    lost = False

    def execute(self, query: bytes, params: Sequence[Any] = ()) -> Any:
        if self.lost:
            raise psycopg.OperationalError("the connection is lost")
        return super().execute(query, params)

    def rollback(self) -> None:
        self.ended += 1
        if self.lost:
            raise psycopg.OperationalError("the connection is lost")


@dataclass
class FixtureAct:
    """Answers each ``commit`` by the next of ``script``: an exception to raise, or ``None`` for
    an acceptance. Without a script it accepts. ``replays``: it says that it had accepted before.
    ``loses``: an unknown outcome is a connection that is lost at its COMMIT."""

    script: list[BaseException | None] = field(default_factory=list)
    sent: list[tuple[ChangeProposal, Mapping[str, Any], str]] = field(default_factory=list)
    replays: bool = False
    loses: bool = False

    def commit(self, conn: Any, proposal: Any, identities: Any, *, tenant_id: str) -> Any:
        self.sent.append((proposal, identities, tenant_id))
        error = self.script.pop(0) if self.script else None
        if self.loses and isinstance(error, CommitOutcomeUnknown):
            conn.lost = True
        if error is not None:
            raise error
        accepted = SimpleNamespace(receipt_ref=receipt(proposal), replayed=self.replays)
        return SimpleNamespace(acceptance=accepted)


def looked_up(code: str, disposition: Disposition = "stale") -> CommitRefusal:
    """A refusal after the kernel had looked the effect up and had not found it."""
    refusal = CommitRefusal(code, disposition)
    refusal.effect_absent = True
    return refusal


def receipt(proposal: ChangeProposal) -> VersionRef:
    return VersionRef("CommitGroupReceipt", f"receipt:{proposal.group_id}", "1", "e" * 64)


def member_ref(name: str, digit: str) -> Doc:
    return {"kind": "FixtureEvidence", "id": name, "version": "1", "digest": digit * 64}


@dataclass
class ApplyWorld:
    """Module docstring. ``says``: what the evidence owner answers for a member (an exception is
    raised). ``stages``: what the stager answers instead of the plan's own change."""

    assertions: AssertionWorld
    act: FixtureAct = field(default_factory=FixtureAct)
    says: dict[str, Any] = field(default_factory=dict)
    stages: Any = None
    asked: list[tuple[str, int]] = field(default_factory=list)
    use: FixtureUse = field(default_factory=FixtureUse)
    options: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.plans = journey_plans(self.assertions)
        self.staging = Later()
        self.change: dict[str, Prepared] = {}
        release = plan_release(self.plans, self.use)
        members: dict[str, Any] = {"act": self.act, "stager": self, "evidence": self}
        self.application = PlanApplication(
            self.plans, release, lambda conn: NOW, **(members | self.options)
        )
        self.reconnect()

    def reconnect(self) -> None:
        self.conn = ApplyConnection(self.staging.staged, {})

    # --- the owners an apply asks ---------------------------------------------------------------

    def holds(self, member: str, refs: Any, plan: Doc, tenant_id: str, now: datetime) -> Any:
        self.asked.append((member, len(refs)))
        answer = self.says.get(member, True)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def prepared(self, plan: Doc, request: ApplyRequest, tenant_id: str) -> Any:
        if isinstance(self.stages, Exception):
            raise self.stages
        return self.change[plan["artifact"]["id"]] if self.stages is None else self.stages

    # --- a plan, its change and its request -----------------------------------------------------

    def planned(self, name: str = "edge") -> Plan:
        """A recorded plan whose change is staged. Every one is about the same question."""
        plan = journey_plan(self.plans, self.assertions, name, UNTIL)
        self.stage(plan, name, [plan.body()["effect"]], plan.body())
        return plan

    def stage(self, plan: Plan, name: str, effects: Sequence[Doc], *plans: Doc) -> Prepared:
        proposal = plan_change(self.staging, self.assertions, name, effects, *plans)
        self.change[plan.plan_id] = Prepared(proposal, plan_names(plan))
        self.reconnect()
        return self.change[plan.plan_id]

    def request(self, plan: Plan, /, **changes: Any) -> ApplyRequest:
        heads = self.change[plan.plan_id].proposal.effect()["expected_heads"]
        asked = ApplyRequest(
            dict(plan.ref), member_ref("validation", "1"), (), (), member_ref("impact", "2"),
            tuple(heads), plan.body()["effect"]["activation_ref"],
        )  # fmt: skip
        return replace(asked, **changes)

    def apply(self, plan: Plan, /, **changes: Any) -> tuple[Plan, Any]:
        return self.application.apply(
            self.conn, self.assertions.chain.realm, self.request(plan, **changes),  # type: ignore[arg-type]
            tenant_id=COMMIT_TENANT, actor=AUTHOR,
        )  # fmt: skip

    def unknown(self, plan: Plan) -> bool:
        return self.application.outcome_unknown(self.assertions.chain.realm, plan)

    def read(self, plan: Plan) -> Plan:
        found = self.plans.plan(self.assertions.chain.realm, plan.plan_id, tenant_id=COMMIT_TENANT)
        assert found is not None
        return found
