"""``RelationPlans``: a tenant's relation plans, each recorded once and never changed (ADR-311).

A plan states one relation under one approved join contract. ``create`` decides it from its checks
(``checks.judge``) over what the owner of the observed records says, and keeps the decision and the
checks it made, never the caller's. An ``effect`` is kept with a supported plan only: a candidate,
an abstention and a contradiction have none (canonical §11.3, "candidate/abstained relations cannot
enter the supported edge index"). A supported plan without an effect says that the sources support
the relation; it holds no assertion, so there is nothing to apply.

**Later plans.** No operation revises a plan. A later plan about the same question (contract,
predicate, both subjects and valid time) takes the place of an earlier one that was not applied,
whatever either decided: the earlier stays readable as ``superseded`` and can no longer be applied.
An applied plan stays ``applied``: what was accepted changes only by another acceptance.

**Now.** A plan is judged again whenever somebody relies on it: ``require_current`` asks the
contract's owner whether the contract is current and makes every check again. In process, like the
proposals it rests on (D-RES01D-2).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial
from typing import Any, Final

from engine.codec import encode
from engine.interpreter import JoinRecord
from engine.ontology import OntologyRegistry
from engine.semantic_acceptance import OntologySignatures, key_of, subject_key
from engine.semantic_eligibility import PredicateSignatures
from engine.semantic_proposals import (
    Event,
    JoinContracts,
    ProposalRefusal,
    RecordState,
    Version,
    VersionBook,
)
from engine.semantic_rules import artifact_digest, freeze, plain, same, scoped_id

from .checks import judge
from .records import (
    FRAME_MAX,
    KEY_BASES,
    PLAN,
    TEMPORAL,
    USES_MAX,
    Checked,
    Doc,
    Key,
    Node,
    Operand,
    PairFacts,
    PairObservations,
    Use,
)
from .statements import decode_plan, require_contract, require_effect

SUPERSEDED: Final = "superseded"
APPLIED: Final = "applied"
UNREAD: Final = "pair_facts_unknown"
# Whether the records that the facts name may be used now; ``None``: nobody can say.
MayUse = Callable[[Sequence[Use], Sequence[Node]], bool | None]
_RULES: Final = (("null", "null_rule_ref"), ("ambiguity", "ambiguity_rule_ref"),
                 ("extent", "valid_extent_rule_ref"))  # fmt: skip


@dataclass(frozen=True, slots=True)
class Plan:
    """One recorded plan: its state and the uses that its facts were read under."""

    state: RecordState
    uses: tuple[Use, ...] = field(repr=False)

    @property
    def plan_id(self) -> str:
        return self.state.record_id

    @property
    def ref(self) -> Doc:
        return self.state.head.ref

    def body(self) -> dict[str, Any]:
        return self.state.head.document()

    @property
    def nodes(self) -> tuple[Node, ...]:
        """Every record the plan names, as the causal graph knows it."""
        return _nodes(self.body())


class RelationPlans:
    """The registry (module docstring)."""

    def __init__(
        self, contracts: JoinContracts, registry: OntologyRegistry,
        observations: PairObservations | None = None,
        signatures: PredicateSignatures | None = None,
    ) -> None:  # fmt: skip
        self.contracts, self.registry, self.observations = contracts, registry, observations
        self.signatures = signatures or OntologySignatures(registry)
        self._book = VersionBook(PLAN)
        self._uses: dict[str, tuple[Use, ...]] = {}
        # the plan that stands for each question; the look and the change are one step
        self._standing: dict[bytes, str] = {}
        self._applied: set[str] = set()
        self._lock = threading.Lock()

    # --- reads ------------------------------------------------------------------------------

    def plan(self, realm: str, plan_id: str, *, tenant_id: str) -> Plan | None:
        found = self._book.snapshot(realm, plan_id, tenant_id=tenant_id)
        if found is None:
            return None
        head = found.versions[-1]
        lifecycle = found.marks.get(head.version) or str(head.document()["decision"])
        if plan_id in self._applied:  # even if a later plan took its place meanwhile
            lifecycle = APPLIED
        state = RecordState(plan_id, tenant_id, PLAN, found.versions, lifecycle, (), found.events)
        return Plan(state, self._uses[plan_id])

    def plans(self, realm: str, *, tenant_id: str) -> tuple[Plan, ...]:
        """The latest first."""
        found = [self.plan(realm, i, tenant_id=tenant_id)
                 for i in self._book.ids(realm, tenant_id=tenant_id)]  # fmt: skip
        known = [p for p in found if p is not None]
        return tuple(sorted(known, key=lambda p: (p.state.head.recorded_at, p.plan_id),
                            reverse=True))  # fmt: skip

    def recorded(self, realm: str, ref: Doc, *, tenant_id: str) -> Plan | None:
        """The plan that ``ref`` names exactly."""
        if ref.get("kind") != PLAN:
            return None
        found = self.plan(realm, str(ref.get("id")), tenant_id=tenant_id)
        return found if found is not None and same(found.ref, ref) else None

    # --- acts -------------------------------------------------------------------------------

    def create(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str,
        now: datetime, may_use: MayUse,
    ) -> Plan:  # fmt: skip
        """Record the plan that ``raw`` states. What cannot be read and what may not be used are one
        refusal: a caller learns nothing of a record that is withheld."""
        body = decode_plan(raw)
        contract = self._contract(realm, tenant_id, body["join_contract_ref"], now, "invalid")
        require_contract(body, contract)
        require_effect(body, contract)
        facts = self._facts(realm, tenant_id, body, contract, now)
        if may_use(facts.uses, _nodes(body)) is not True:
            raise ProposalRefusal("unavailable", UNREAD)
        checked = self._judged(realm, tenant_id, body, contract, facts)
        supported = checked.decision == "supported"
        if supported:
            self._require_signature(realm, body, contract)
        plan_id = scoped_id("relation-plan", realm, tenant_id, command_id)
        body |= {
            "artifact": {"kind": PLAN, "id": plan_id, "version": "1", "digest": "0" * 64},
            "checks": list(plain(checked.checks)), "decision": checked.decision,
            "effect": body["effect"] if supported else None,
        }  # fmt: skip
        body["artifact"]["digest"] = artifact_digest(body)
        version = Version(freeze(body["artifact"]), actor, command_id, now, freeze(body))
        question = _question(realm, tenant_id, body)
        with self._lock:
            self._uses.setdefault(plan_id, facts.uses)  # before anybody can read the plan
            self._book.add(realm, tenant_id, plan_id, version)
            self._supersede(realm, tenant_id, question, version)
            self._standing[question] = plan_id
        found = self.plan(realm, plan_id, tenant_id=tenant_id)
        assert found is not None  # just recorded
        return found

    def _supersede(self, realm: str, tenant_id: str, question: bytes, later: Version) -> None:
        standing = self._standing.get(question)
        earlier = None if standing is None else self.plan(realm, standing, tenant_id=tenant_id)
        if earlier is None or earlier.state.lifecycle == APPLIED:
            return
        event = Event(0, later.recorded_at, later.author_id, SUPERSEDED, earlier.ref, later.ref)
        self._book.mark(realm, tenant_id, earlier.plan_id, earlier.ref, SUPERSEDED, event,
                        changed="plan_changed")  # fmt: skip

    def require_current(self, realm: str, plan: Plan, now: datetime) -> Doc:
        """The body of ``plan``, once it still stands for its question and every check made now
        supports it again. ``stale`` where it does not."""
        tenant_id, body = plan.state.tenant_id, plan.body()
        if plan.state.lifecycle != "supported":
            raise ProposalRefusal("conflict", f"plan_{plan.state.lifecycle}")
        contract = self._contract(realm, tenant_id, body["join_contract_ref"], now, "stale")
        facts = self._facts(realm, tenant_id, body, contract, now)
        again = self._judged(realm, tenant_id, body, contract, facts)
        if again.decision != "supported":
            raise ProposalRefusal("stale", "plan_no_longer_supported")
        self._require_signature(realm, body, contract)
        return body

    def mark_applied(self, realm: str, plan: Plan, receipt: Doc, actor: str, now: datetime) -> None:
        """Record that the one acceptance act accepted ``plan``'s effect. Saying it again changes
        nothing."""
        with self._lock:
            if plan.plan_id in self._applied:
                return
            self._applied.add(plan.plan_id)
        event = Event(0, now, actor, APPLIED, plan.ref, freeze(plain(receipt)))
        self._book.note(realm, plan.state.tenant_id, plan.plan_id, event)

    def note(self, realm: str, plan: Plan, action: str, actor: str, now: datetime) -> None:
        """An entry of the history that changes nothing of the plan."""
        event = Event(0, now, actor, action, plan.ref, plan.ref)
        self._book.note(realm, plan.state.tenant_id, plan.plan_id, event)

    # --- what the checks rest on ------------------------------------------------------------

    def contract_current(self, realm: str, plan: Plan, now: datetime) -> bool | None:
        """Whether the plan's contract may be relied on now; ``None``: nobody can say."""
        try:
            self._contract(realm, plan.state.tenant_id, plan.body()["join_contract_ref"], now,
                           "stale")  # fmt: skip
        except ProposalRefusal as refusal:
            return None if refusal.kind == "unavailable" else False
        return True

    def _contract(self, realm: str, tenant_id: str, ref: Doc, now: datetime, otherwise: Any) -> Doc:
        at = "/join_contract_ref"
        state = self.contracts.contract(realm, str(ref["id"]), tenant_id=tenant_id)
        if state is None or not same(state.head.ref, ref):
            raise ProposalRefusal(otherwise, "join_contract_unresolved", at)
        try:
            self.contracts.current_use(realm, tenant_id, state, now)
        except ProposalRefusal as refusal:
            if refusal.kind == "unavailable":
                raise ProposalRefusal("unavailable", "join_contract_unknown", at) from None
            # as one that was never recorded: a withheld contract is not told of
            raise ProposalRefusal(otherwise, "join_contract_unresolved", at) from None
        except Exception:  # somebody that the owner asks did not answer
            raise ProposalRefusal("unavailable", "join_contract_unknown", at) from None
        return state.head.document()

    def _facts(
        self, realm: str, tenant_id: str, body: Doc, contract: Doc, now: datetime
    ) -> PairFacts:
        """What the owner of the records says, if it is what it should be. One that is not
        connected, raises, or answers nothing or another thing has said nothing."""
        owner = self.observations
        try:
            said = None if owner is None else owner.observed(
                realm, tenant_id, plain(contract), plain(body["left"]), plain(body["right"]),
                plain(body["valid_extent"]), now,
            )  # fmt: skip
        except Exception:
            said = None
        if not _exact(said):
            raise ProposalRefusal("unavailable", UNREAD)
        assert said is not None
        held = tuple(Use(u.scope_id, freeze(plain(u.binding))) for u in said.uses)
        return replace(said, uses=held)

    def _judged(
        self, realm: str, tenant_id: str, body: Doc, contract: Doc, facts: PairFacts
    ) -> Checked:
        rules = self.contracts.proposals.resolver.rules
        policies = dict[str, Doc]()
        for name, member in _RULES:
            held = rules.resolve(realm, contract[member], tenant_id=tenant_id)
            if held is None:
                raise ProposalRefusal("unavailable", "join_contract_unknown", f"/{member}")
            policies[name] = held.document()["body"]
        predicate = body["predicate"]
        found = self.registry.resolve_predicate(realm, predicate["id"], predicate["version"])
        types = partial(self.registry.resolve_type, realm)
        return judge(body, contract, policies, found, types, facts)

    def _require_signature(self, realm: str, body: Doc, contract: Doc) -> None:
        """The ontology owner's own judgement of the edge assertion, with grain and references."""
        effect = body["effect"]
        if effect is None:
            return
        if self.signatures.conforms(realm, effect, contract["scope"]) is not True:
            raise ProposalRefusal("invalid", "effect_signature_mismatch", "/effect")


def _nodes(body: Doc) -> tuple[Node, ...]:
    named = [subject_key(body["left"]), subject_key(body["right"]),
             key_of(body["join_contract_ref"]), *map(key_of, body["evidence_refs"])]  # fmt: skip
    return tuple(dict.fromkeys(named))


def _question(realm: str, tenant_id: str, body: Doc) -> bytes:
    members = ("join_contract_ref", "predicate", "left", "right", "valid_extent")
    return encode([realm, tenant_id, *(plain(body[m]) for m in members)])


def _exact(said: object) -> bool:
    """Whether ``said`` is a ``PairFacts`` through and through, within the limits."""
    if type(said) is not PairFacts or type(said.temporal) is not str:
        return False
    if said.temporal not in TEMPORAL:
        return False
    flags = all(f is None or type(f) is bool for f in (said.complete, said.conditions))
    frames = type(said.lefts) is tuple and type(said.rights) is tuple
    bounded = frames and len(said.lefts) + len(said.rights) <= FRAME_MAX
    listed = bounded and all(map(_record, (*said.lefts, *said.rights)))
    used = type(said.uses) is tuple and 1 <= len(said.uses) <= USES_MAX
    uses = used and all(type(u) is Use and type(u.scope_id) is str for u in said.uses)
    return flags and listed and uses and _operand(said.left) and _operand(said.right)


def _record(record: object) -> bool:
    return (
        type(record) is JoinRecord
        and type(record.subject) is str
        and type(record.key) is tuple
        and all(part is None or type(part) is str for part in record.key)
    )


def _operand(operand: object) -> bool:
    if type(operand) is not Operand or type(operand.keys) is not tuple:
        return False
    words = (operand.type_id, operand.type_version, operand.grain)
    return (
        all(type(word) is str for word in words)
        and isinstance(operand.subject, Mapping)
        and {"kind", "id"} <= operand.subject.keys()
        and type(operand.evidence) is frozenset
        and all(
            type(key) is Key
            and (key.value is None or type(key.value) is str)
            and type(key.namespace) is str
            and type(key.issuer) is str
            and key.basis in KEY_BASES
            for key in operand.keys
        )
    )


__all__ = ["APPLIED", "SUPERSEDED", "UNREAD", "MayUse", "Plan", "RelationPlans"]
