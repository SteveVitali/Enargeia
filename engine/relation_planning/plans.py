"""``RelationPlans``: a tenant's relation plans, each recorded once and never changed (ADR-311).

A plan states one relation under one approved join contract. ``create`` decides it from its checks
(``checks.judge``) over what the owner of the observed records says, and keeps the decision and the
checks it made, never the caller's. An ``effect`` is kept with a supported plan only: a candidate,
an abstention and a contradiction have none (canonical §11.3, "candidate/abstained relations cannot
enter the supported edge index"). A supported plan without an effect says that the sources support
the relation; it holds no assertion, so there is nothing to apply.

**Later plans.** No operation revises a plan. A later plan about the same question (contract,
predicate, both subjects and valid time, whatever words explain it) takes the place of an earlier
one that was not applied, whatever either decided: the earlier stays readable as ``superseded`` and
can no longer be applied. One that is being applied, or whose outcome nobody knows, keeps its place
until that is settled, and an applied plan stays ``applied``. Meanwhile a later plan is recorded and
cannot be applied (``questions``, ADR-314 §2).

**Now.** A plan is judged again whenever somebody relies on it: ``require_current`` asks the
contract's owner whether the contract is current, makes every check again and asks whether the
records it read for them may be used. In process, like the proposals it rests on (D-RES01D-2).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial
from typing import Any, Final

from engine.canonical_commits import conforms
from engine.codec import encode
from engine.interpreter import JoinRecord
from engine.ontology import OntologyRegistry
from engine.schemas import C201, D201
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
from .questions import UNSETTLED, Question, question_of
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
BUSY: Final = "plan_being_applied"
# Whether the records that the facts name may be used now; ``None``: nobody can say.
MayUse = Callable[[Sequence[Use], Sequence[Node]], bool | None]
_RULES: Final = (("null", "null_rule_ref"), ("ambiguity", "ambiguity_rule_ref"),
                 ("extent", "valid_extent_rule_ref"))  # fmt: skip
EVIDENCE_RULES: Final = "evidence_selector_refs"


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
        self._questions: dict[bytes, Question] = {}
        self._of: dict[str, Question] = {}  # the question of each plan
        self._lock = threading.RLock()  # one for every look at a question and every change

    # --- reads ------------------------------------------------------------------------------

    def plan(self, realm: str, plan_id: str, *, tenant_id: str) -> Plan | None:
        found = self._book.snapshot(realm, plan_id, tenant_id=tenant_id)
        if found is None:
            return None
        head = found.versions[-1]
        lifecycle = found.marks.get(head.version) or str(head.document()["decision"])
        with self._lock:
            if plan_id in self._of[plan_id].accepted:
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
        if supported and not self._signed(realm, body, contract):
            raise ProposalRefusal("invalid", "effect_signature_mismatch", "/effect")
        plan_id = scoped_id("relation-plan", realm, tenant_id, command_id)
        body |= {
            "artifact": {"kind": PLAN, "id": plan_id, "version": "1", "digest": "0" * 64},
            "checks": list(plain(checked.checks)), "decision": checked.decision,
            "effect": body["effect"] if supported else None,
        }  # fmt: skip
        body["artifact"]["digest"] = artifact_digest(body)
        version = Version(freeze(body["artifact"]), actor, command_id, now, freeze(body))
        with self._lock:
            asked = encode([realm, tenant_id, *question_of(body)])
            question = self._questions.setdefault(asked, Question())
            self._uses.setdefault(plan_id, facts.uses)  # both before anybody can read the plan
            self._of.setdefault(plan_id, question)
            self._book.add(realm, tenant_id, plan_id, version)
            earlier, question.latest = question.latest, plan_id
            if earlier:
                self._make_way(realm, self._now(realm, earlier, tenant_id))
            return self._now(realm, plan_id, tenant_id)

    def _now(self, realm: str, plan_id: str, tenant_id: str) -> Plan:
        found = self.plan(realm, plan_id, tenant_id=tenant_id)
        assert found is not None  # a recorded plan is never removed
        return found

    def _make_way(self, realm: str, earlier: Plan) -> None:
        """The latest plan takes the place of ``earlier``, unless that is open or has become
        something already. The caller holds the lock."""
        question = self._of[earlier.plan_id]
        done = earlier.state.lifecycle in (APPLIED, SUPERSEDED)
        if done or question.open(earlier.plan_id) or question.latest == earlier.plan_id:
            return
        later = self._now(realm, question.latest, earlier.state.tenant_id).state.head
        at = max(later.recorded_at, earlier.state.events[-1].at)
        event = Event(0, at, later.author_id, SUPERSEDED, earlier.ref, later.ref)
        self._book.mark(realm, earlier.state.tenant_id, earlier.plan_id, earlier.ref, SUPERSEDED,
                        event, changed="plan_changed")  # fmt: skip

    def require_current(self, realm: str, plan: Plan, now: datetime, may_use: MayUse) -> Doc:
        """The body of ``plan``, once nothing else of its question stands in its way, every check
        made now supports it again and the records that were read for them may be used. ``stale``
        where it is no longer supported."""
        tenant_id, body = plan.state.tenant_id, plan.body()
        refused = self.refusal(realm, plan)
        if refused is not None:
            raise ProposalRefusal("conflict", refused)
        contract = self._contract(realm, tenant_id, body["join_contract_ref"], now, "stale")
        facts = self._facts(realm, tenant_id, body, contract, now)
        uses = [*facts.uses, *(u for u in plan.uses if u not in facts.uses)]
        if may_use(uses, plan.nodes) is not True:
            raise ProposalRefusal("unavailable", UNREAD)
        again = self._judged(realm, tenant_id, body, contract, facts)
        if again.decision != "supported" or not self._signed(realm, body, contract):
            raise ProposalRefusal("stale", "plan_no_longer_supported")
        return body

    # --- applying: one change of a question at a time -----------------------------------------

    def refusal(self, realm: str, plan: Plan) -> str | None:
        """Why no change that holds ``plan`` may be sent, as far as the plan and its question say.
        It tells nothing of another plan but that the same relation is open or accepted."""
        with self._lock:
            lifecycle = self._now(realm, plan.plan_id, plan.state.tenant_id).state.lifecycle
            if lifecycle != "supported":
                return f"plan_{lifecycle}"
            return self._of[plan.plan_id].refusal(plan.plan_id)

    def blocked(self, realm: str, plan: Plan) -> str | None:
        """Why an apply that begins now could only be refused, as ``refusal`` says it."""
        with self._lock:
            if self._of[plan.plan_id].applying == plan.plan_id:
                return BUSY
            return self.refusal(realm, plan)

    def begin(self, plan: Plan) -> str | None:
        """Take the plan's question for one apply; why not, where another has it."""
        with self._lock:
            question = self._of[plan.plan_id]
            if question.applying is None:
                question.applying = plan.plan_id
                return None
            return BUSY if question.applying == plan.plan_id else UNSETTLED

    def end(self, realm: str, plan: Plan) -> None:
        """Give it back. A plan that is not open any more makes way for the latest."""
        with self._lock:
            self._of[plan.plan_id].applying = None
            self._make_way(realm, self._now(realm, plan.plan_id, plan.state.tenant_id))

    def sent(self, realm: str, plan: Plan) -> tuple[Plan, Any] | None:
        """The plan of the same question whose change was sent, nobody knows with what outcome, and
        what ``sending`` kept of it."""
        with self._lock:
            held = self._of[plan.plan_id].sent
            if held is None:
                return None
            return self._now(realm, held[0], plan.state.tenant_id), held[1]

    def sending(self, plan: Plan, change: Any) -> None:
        """From here on nobody knows what became of ``change``, until somebody says."""
        with self._lock:
            self._of[plan.plan_id].sent = plan.plan_id, change

    def not_accepted(self, realm: str, plan: Plan) -> None:
        """What was sent was not accepted, and no longer can be."""
        with self._lock:
            self._of[plan.plan_id].sent = None
            self._make_way(realm, self._now(realm, plan.plan_id, plan.state.tenant_id))

    def mark_applied(self, realm: str, plan: Plan, receipt: Doc, actor: str, now: datetime) -> None:
        """Record that the one acceptance act accepted ``plan``'s effect. Saying it again changes
        nothing."""
        with self._lock:
            question = self._of[plan.plan_id]
            if plan.plan_id in question.accepted:
                return
            question.accepted.add(plan.plan_id)
            if question.sent is not None and question.sent[0] == plan.plan_id:
                question.sent = None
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
            if said is not None and _exact(said):
                held = tuple(Use(u.scope_id, freeze(plain(u.binding))) for u in said.uses)
                return replace(said, uses=held)
        except Exception:  # an answer that cannot even be read through says nothing
            pass
        raise ProposalRefusal("unavailable", UNREAD)

    def _judged(
        self, realm: str, tenant_id: str, body: Doc, contract: Doc, facts: PairFacts
    ) -> Checked:
        rules = self.contracts.proposals.resolver.rules

        def rule(member: str, ref: Doc) -> Doc:
            held = rules.resolve(realm, ref, tenant_id=tenant_id)
            if held is None:
                raise ProposalRefusal("unavailable", "join_contract_unknown", f"/{member}")
            body: Doc = held.document()["body"]
            return body

        policies = {name: rule(member, contract[member]) for name, member in _RULES}
        selectors = [rule(EVIDENCE_RULES, ref) for ref in contract[EVIDENCE_RULES]]
        predicate = body["predicate"]
        found = self.registry.resolve_predicate(realm, predicate["id"], predicate["version"])
        types = partial(self.registry.resolve_type, realm)
        return judge(body, contract, policies, found, types, facts, selectors)

    def _signed(self, realm: str, body: Doc, contract: Doc) -> bool:
        """The ontology owner's own judgement of the edge assertion, with grain and references."""
        effect = body["effect"]
        return effect is None or (
            self.signatures.conforms(realm, effect, contract["scope"]) is True
        )


def _nodes(body: Doc) -> tuple[Node, ...]:
    named = [subject_key(body["left"]), subject_key(body["right"]),
             key_of(body["join_contract_ref"]), *map(key_of, body["evidence_refs"])]  # fmt: skip
    return tuple(dict.fromkeys(named))


def _exact(said: object) -> bool:
    """Whether ``said`` is a ``PairFacts`` through and through, within the limits."""
    if type(said) is not PairFacts or type(said.temporal) is not str:
        return False
    if said.temporal not in TEMPORAL:
        return False
    if said.extent is not None and not conforms(plain(said.extent), D201, "Extent"):
        return False
    flags = all(f is None or type(f) is bool for f in (said.complete, said.conditions))
    frames = type(said.lefts) is tuple and type(said.rights) is tuple
    bounded = frames and len(said.lefts) + len(said.rights) <= FRAME_MAX
    listed = bounded and all(map(_record, (*said.lefts, *said.rights)))
    used = type(said.uses) is tuple and 1 <= len(said.uses) <= USES_MAX
    uses = used and all(
        type(u) is Use and _text(u.scope_id) and isinstance(u.binding, Mapping)
        and conforms(plain(u.binding), C201, "F2_PolicyBinding")
        for u in said.uses
    )  # fmt: skip
    return flags and listed and uses and _operand(said.left) and _operand(said.right)


def _record(record: object) -> bool:
    return (
        type(record) is JoinRecord
        and _text(record.subject)
        and type(record.key) is tuple
        and all(part is None or _text(part) for part in record.key)
    )


def _text(value: object) -> bool:
    """Text that can be written down: one with half a character in it cannot even be ordered."""
    return type(value) is str and not any("\ud800" <= c <= "\udfff" for c in value)


def _operand(operand: object) -> bool:
    if type(operand) is not Operand or type(operand.keys) is not tuple:
        return False
    if not isinstance(operand.subject, Mapping):
        return False
    words = (operand.type_id, operand.type_version, operand.grain,
             operand.subject.get("kind"), operand.subject.get("id"))  # fmt: skip
    return (
        all(map(_text, words))
        and type(operand.evidence) is frozenset
        and all(
            type(key) is Key
            and (key.value is None or _text(key.value))
            and _text(key.namespace)
            and _text(key.issuer)
            and key.basis in KEY_BASES
            for key in operand.keys
        )
    )


__all__ = ["APPLIED", "SUPERSEDED", "UNREAD", "MayUse", "Plan", "RelationPlans"]
