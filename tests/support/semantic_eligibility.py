"""Builders of the current semantic eligibility tests.

``JourneyChain`` answers every port of ``engine.semantic_eligibility`` from the pinned C202 review
journey (``engine.synthetic.review_journey``): its 66 records under their own fixture identities,
recomputed from the bodies on every answer, and a closure walk over the journey's manifest. It is
the exact synthetic-realm chain (``program-1``/``activation-1``), never runtime evidence.

``change`` edits one stored body and leaves every reference as it was (a record changed under the
same activation); ``reseal`` edits one body and gives it, and every record citing it, its new
identity (a schema-valid chain that is consistent with itself: only a semantic check refuses it).
``fails`` names the questions that raise, ``answers`` overrides one answer and ``given`` keeps what
each question was asked with. ``FakeConnection`` stands in for the caller's open transaction, its
identity and its ``control_scope`` rows.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cache
from types import SimpleNamespace
from typing import Any, cast

import psycopg

from engine.canonical_content import ContentContext, ContentItem, NativeRef
from engine.codec import VersionRef, fixture_python_json_ascii_sha256
from engine.semantic_eligibility import (
    Act,
    ActiveHead,
    AssertionEligibility,
    CompiledHeld,
    DecidedSubject,
    EligibilityRefusal,
    EvaluationHeld,
    Held,
    JoinHeld,
    PolicyHeld,
    PredicateOwners,
    Replaced,
    SemanticEligibility,
    StoredControls,
)
from engine.synthetic import REALM
from engine.synthetic.review_journey import PopulatedFixture, load_journey

from .canonical_commits import d201_example, two_scope_trace

Doc = dict[str, Any]
Ref = Mapping[str, Any]
TENANT = "tenant-eligibility"
NOW = datetime(2026, 11, 12, 12, 20, tzinfo=UTC)
# When the journey's replay and promotion, which state no instant, were recorded (its compile's).
RECORDED = datetime(2026, 11, 12, 12, 12, tzinfo=UTC)
# When a hypothetical executed evaluation's readout was locked, and a promotion that rests on it.
LOCKED = datetime(2026, 11, 12, 12, 14, 10, tzinfo=UTC)
PROMOTED = datetime(2026, 11, 12, 12, 14, 30, tzinfo=UTC)
# When the activation another one succeeds took effect, and was recorded.
PRECEDED = datetime(2026, 11, 12, 12, 0, tzinfo=UTC)
PROMOTER = "scenario-promoter"
EFFECT = "emit_proposal"  # the fixture promotion's one allowed effect
EPOCH = GENERATION = 3
ACTIVATION, PROGRAM, PROMOTION = "activation-1", "program-1", "fixture-promotion-1"
EVALUATION, REPLAY, POLICY = "evaluation-1", "replay-impact-1", "task-policy-1"
PROFILE, PROFILE_REVIEW = "permit-profile-1", "profile-review-1"
JOIN, JOIN_PROPOSAL, JOIN_REVIEW = "approved-join-1", "join-proposal-1", "join-review-1"
OTHER = {"kind": "ArtifactDescriptor", "id": "program-runtime_ref", "version": "1",
         "schema_version": "1", "digest": "a" * 64}  # fmt: skip
MODEL = {"kind": "ModelProgramVersion", "id": "model-x", "version": "1", "digest": "d" * 64}
MANIFEST, COMPILE, MAPPING = "dependency-closure-1", "compile-1", "mapping-proposal-1"
EVIDENCE_VIEWS = ("view-permit-0007", "view-licence-L001")


def fixture_digest(body: Mapping[str, Any]) -> str:
    """The journey's own identity of ``body`` (its declared fixture codec, less its digest)."""
    subject = {**body, "artifact": {k: v for k, v in body["artifact"].items() if k != "digest"}}
    return fixture_python_json_ascii_sha256(subject)


def _rewrite(value: Any, moved: Mapping[tuple[str, str, str], str]) -> Any:
    """``value`` with every reference to a moved ``(kind, id, old digest)`` at its new digest."""
    if isinstance(value, dict):
        out = {k: _rewrite(v, moved) for k, v in value.items()}
        key = (str(value.get("kind")), str(value.get("id")), str(value.get("digest")))
        return out | {"digest": moved[key]} if key in moved else out
    if isinstance(value, list):
        return [_rewrite(v, moved) for v in value]
    return value


class FakeConnection:
    """An open transaction whose ``control_scope`` rows are ``rows`` (scope -> epoch, available,
    barrier); ``locked`` lists the scopes read, in order, with the exact statement, and
    ``transaction`` is the identity of the transaction it is in."""

    def __init__(self, rows: Mapping[str, tuple[Any, ...]] | None = None) -> None:
        self.rows = dict(rows if rows is not None else {s: (EPOCH, True, False) for s in "AB"})
        self.closed = False
        self.info = SimpleNamespace(transaction_status=psycopg.pq.TransactionStatus.INTRANS)
        self.locked: list[str] = []
        self.statements: list[str] = []
        self.transaction: Any = "740"

    def execute(self, query: bytes, params: Sequence[Any] = ()) -> Any:
        if b"pg_current_xact_id" in query:
            return SimpleNamespace(fetchone=lambda: (self.transaction,))
        self.statements.append(query.decode())
        self.locked.append(params[0])
        return SimpleNamespace(fetchone=lambda: self.rows.get(params[0]))


@dataclass
class Witness:
    """A connection-bound witness answering ``answer`` for the connection it was asked on."""

    connection: Any
    scope_id: str
    answer: Any = True

    def bound_to(self, connection: object, scope_id: str) -> bool:
        return connection is self.connection and scope_id == self.scope_id

    def available(self, tenant_id: str, now: datetime) -> bool:
        return cast(bool, self.answer)


@dataclass
class JourneyChain:
    records: dict[str, Doc]
    tenant: str = TENANT
    realm: str = REALM
    head: Doc | None = None  # the slot's current activation
    authors: dict[str, str] = field(default_factory=dict)
    recorded: dict[str, datetime] = field(default_factory=dict)
    omissions: tuple[str, ...] = ()
    against: tuple[str, ...] = ()
    locked: bool = False
    locked_at: datetime = LOCKED
    eligibility: str | None = None  # the study readout's word
    charter_superseded: bool = False
    run_environment: str | None = None
    later_reviews: list[Doc] = field(default_factory=list)
    fails: set[str] = field(default_factory=set)
    answers: dict[str, Any] = field(default_factory=dict)
    asked: list[str] = field(default_factory=list)
    given: list[tuple[str, tuple[Any, ...]]] = field(default_factory=list)
    before: Callable[[str], None] | None = None  # runs before each answer

    # --- the chain -------------------------------------------------------------------------

    def ref(self, name: str) -> Doc:
        return copy.deepcopy(self.records[name]["artifact"])

    def change(self, name: str, edit: Callable[[Doc], Any]) -> None:
        edit(self.records[name])

    def reseal(self, name: str, edit: Callable[[Doc], Any]) -> None:
        edit(self.records[name])
        pending = [name]
        while pending:
            body = self.records[pending.pop(0)]
            old, new = body["artifact"], fixture_digest(body)
            if old["digest"] == new:
                continue
            moved = {(old["kind"], old["id"], old["digest"]): new}
            for other, cited in list(self.records.items()):
                changed = _rewrite(cited, moved)
                if changed != cited:
                    self.records[other] = changed
                    if changed["artifact"]["id"] != old["id"]:
                        pending.append(other)
            if self.head is not None:
                self.head = _rewrite(self.head, moved)

    def current(self, value: Any) -> Any:
        """``value`` with every reference to one of the chain's records at its identity now."""
        if isinstance(value, dict):
            out = {k: self.current(v) for k, v in value.items()}
            held = self.records.get(str(value.get("id")))
            if held is not None and value.get("kind") == held["artifact"]["kind"]:
                return out | {"digest": held["artifact"]["digest"]}
            return out
        return [self.current(v) for v in value] if isinstance(value, list) else value

    def held(self, name: str) -> Held:
        body = copy.deepcopy(self.records[name])
        who = self.authors.get(name, "scenario-author")
        authors = frozenset({who}) if who else frozenset()
        return Held(body, fixture_digest(body), authors, self.recorded.get(name))

    def _exact(self, realm: str, tenant_id: str, ref: Ref) -> str | None:
        """The record ``ref`` names by kind, ID and version (its digest is the check's)."""
        held = self.records.get(str(ref["id"]))
        same = held is not None and all(held["artifact"][n] == ref[n] for n in ("kind", "version"))
        return str(ref["id"]) if same and (realm, tenant_id) == (self.realm, self.tenant) else None

    def _ask(self, name: str, answer: Callable[[], Any], *given: Any) -> Any:
        self.asked.append(name)
        self.given.append((name, copy.deepcopy(given)))
        if self.before is not None:
            self.before(name)
        if name in self.fails:
            raise ConnectionError(f"synthetic: {name} is unreachable")
        return self.answers[name] if name in self.answers else answer()

    def _one(self, name: str, realm: str, tenant_id: str, ref: Ref) -> Any:
        def answer() -> Held | None:
            found = self._exact(realm, tenant_id, ref)
            return None if found is None else self.held(found)

        return self._ask(name, answer, realm, tenant_id, ref)

    def asked_with(self, name: str) -> list[tuple[Any, ...]]:
        """What every question ``name`` was asked with, in order."""
        return [given for asked, given in self.given if asked == name]

    # --- ChainOwners -----------------------------------------------------------------------

    def compiled(self, realm: str, tenant_id: str, program_ref: Ref) -> Any:
        def answer() -> CompiledHeld | None:
            if self._exact(realm, tenant_id, program_ref) is None:
                return None
            return CompiledHeld(*(self.held(n) for n in (PROGRAM, MANIFEST, COMPILE, MAPPING)))

        return self._ask("compiled", answer, realm, tenant_id, program_ref)

    def require_program_current(
        self, realm: str, tenant_id: str, program_ref: Ref, now: datetime
    ) -> Any:
        """Every manifest entry the journey holds still has exactly its pinned identity."""

        def answer() -> None:
            for entry in self.records[MANIFEST]["entries"]:
                body = self.records.get(entry["ref"]["id"])
                held = body is not None and body["artifact"]["kind"] == entry["ref"]["kind"]
                if held and fixture_digest(body or {}) != entry["ref"]["digest"]:
                    raise EligibilityRefusal("stale", "closure_changed", "/program_ref")

        return self._ask("require_program_current", answer, realm, tenant_id, program_ref, now)

    def _decided(self, subject: str, review: str) -> DecidedSubject:
        ref = self.ref(subject)
        later = tuple(Held(d, fixture_digest(d)) for d in self.later_reviews
                      if d["subject_ref"]["id"] == subject)  # fmt: skip
        author = frozenset({self.authors.get(subject, "scenario-author")} - {""})
        return DecidedSubject(
            (ref,), {(ref["id"], ref["version"]): author}, (self.held(review), *later)
        )

    def profile_review(self, realm: str, tenant_id: str, profile_ref: Ref) -> Any:
        def answer() -> DecidedSubject | None:
            found = self._exact(realm, tenant_id, profile_ref)
            return None if found is None else self._decided(found, PROFILE_REVIEW)

        return self._ask("profile_review", answer, realm, tenant_id, profile_ref)

    def join(self, realm: str, tenant_id: str, contract_ref: Ref, now: datetime) -> Any:
        def answer() -> JoinHeld | None:
            found = self._exact(realm, tenant_id, contract_ref)
            if found is None:
                return None
            return JoinHeld(self.held(found), self._decided(JOIN_PROPOSAL, JOIN_REVIEW))

        return self._ask("join", answer, realm, tenant_id, contract_ref, now)

    def emission_rule(self, realm: str, tenant_id: str, ref: Ref) -> Any:
        return self._one("emission_rule", realm, tenant_id, ref)

    def policy(self, realm: str, tenant_id: str, ref: Ref, now: datetime) -> Any:
        def answer() -> PolicyHeld | None:
            found = self._exact(realm, tenant_id, ref)
            return None if found is None else PolicyHeld(self.held(found), self.omissions)

        return self._ask("policy", answer, realm, tenant_id, ref, now)

    def evaluation(self, realm: str, tenant_id: str, ref: Ref, now: datetime) -> Any:
        def answer() -> EvaluationHeld | None:
            found = self._exact(realm, tenant_id, ref)
            if found is None:
                return None
            return EvaluationHeld(
                self.held(found), self.locked_at if self.locked else None, self.run_environment,
                self.against, self.eligibility, self.charter_superseded,
            )  # fmt: skip

        return self._ask("evaluation", answer, realm, tenant_id, ref, now)

    # --- ActivationStores ------------------------------------------------------------------

    def sealed_digest(self, binding: Mapping[str, Any]) -> Any:
        return self._ask("sealed_digest", lambda: fixture_digest(binding), binding)

    def binding(self, conn: Any, realm: str, tenant_id: str, ref: Ref) -> Any:
        return self._one("binding", realm, tenant_id, ref)

    def promotion(self, conn: Any, realm: str, tenant_id: str, ref: Ref) -> Any:
        return self._one("promotion", realm, tenant_id, ref)

    def replay(self, conn: Any, realm: str, tenant_id: str, ref: Ref) -> Any:
        return self._one("replay", realm, tenant_id, ref)

    def active(
        self, conn: Any, realm: str, tenant_id: str, binding: Mapping[str, Any], *, activating: bool
    ) -> Any:
        def answer() -> ActiveHead:
            return ActiveHead(copy.deepcopy(self.head))

        return self._ask("active", answer, realm, tenant_id, binding, activating)

    def heads_current(self, conn: Any, realm: str, tenant_id: str, refs: Sequence[Ref]) -> Any:
        return self._ask("heads_current", lambda: True, realm, tenant_id, refs)

    def plan(self, conn: Any, realm: str, tenant_id: str, ref: Ref) -> Any:
        return self._ask("plan", lambda: ref["id"] in self.records, realm, tenant_id, ref)

    # --- Standing and ControlGenerations ---------------------------------------------------

    def may_promote(
        self, realm: str, tenant_id: str, promoter_id: str, authority_ref: Ref,
        scope: Mapping[str, Any], effect: str, now: datetime,
    ) -> Any:  # fmt: skip
        held = (promoter_id, authority_ref["id"], effect)
        return self._ask(
            "may_promote", lambda: held == (PROMOTER, "fixture-authority", EFFECT),
            realm, tenant_id, promoter_id, authority_ref, scope, effect, now,
        )  # fmt: skip

    def may_review(
        self, realm: str, tenant_id: str, reviewer_id: str, authority_ref: Ref, role: str,
        now: datetime,
    ) -> Any:  # fmt: skip
        held = (reviewer_id, authority_ref["id"], role)
        wanted = ("scenario-reviewer", "reviewer-role", "semantic-reviewer")
        return self._ask(
            "may_review", lambda: held == wanted,
            realm, tenant_id, reviewer_id, authority_ref, role, now,
        )  # fmt: skip

    def generation(self, conn: Any, scope_id: str) -> Any:
        return self._ask("generation", lambda: GENERATION, scope_id)

    # --- the check -------------------------------------------------------------------------

    def check(self, witness: Callable[[Any, str], Any] = Witness) -> SemanticEligibility:
        return SemanticEligibility(self, self, self, StoredControls(witness, self))

    def act(self, **changes: Any) -> Act:
        values: Doc = {"realm": self.realm, "tenant_id": self.tenant, "scope_ids": ("A", "B"),
                  "effect": EFFECT, "now": NOW}  # fmt: skip
        return Act(**(values | changes))


@cache
def _journey() -> PopulatedFixture:
    return load_journey(realm=REALM)


def journey_chain(*, active: bool = True) -> JourneyChain:
    """The pinned journey's chain; ``active``: its activation is the slot's current one (else
    the slot is empty, as before the activation)."""
    records = {
        r.identity.id: r.body() for r in _journey().registry if r.origin == "artifact"
    }  # fmt: skip
    chain = JourneyChain(records, authors={PROMOTION: PROMOTER})
    chain.recorded = {REPLAY: RECORDED, PROMOTION: RECORDED}
    chain.head = chain.ref(ACTIVATION) if active else None
    return chain


def _journey_scope() -> Doc:
    """The scope the pinned journey states for its mapping."""
    (body,) = [r.body() for r in _journey().registry if r.identity.id == MAPPING]
    return cast(Doc, body["scope"])


def rekinded(name: str, kind: str) -> Callable[[JourneyChain], Any]:
    """The record ``name`` and every reference to it calling itself a ``kind``."""

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if value.get("id") == name and "kind" in value:
                value["kind"] = kind
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    def edit(chain: JourneyChain) -> None:
        walk(chain.records)
        chain.reseal(name, lambda b: None)

    return edit


def standing_chain(until: str) -> JourneyChain:
    """The journey's chain resealed to expire at ``until``, for a judgement at a database's own
    clock (the pinned chain expired on 2026-11-13)."""
    chain = journey_chain()
    chain.reseal(POLICY, lambda b: b.update(expiry=until))
    chain.reseal(PROMOTION, lambda b: b.update(expires_at=until))
    chain.reseal(ACTIVATION, lambda b: b.update(expires_at=until))
    return chain


def executed(body: Doc) -> None:
    """An evaluation binding as a passing executed run would have recorded it."""
    body.update(result="pass", evidence_class="source_observed", truth_basis="independent_human",
                completed_at="2026-11-12T12:14:00Z")  # fmt: skip


def production_chain() -> JourneyChain:
    """The journey's chain resealed as a hypothetical production activation: executed, locked,
    independently judged and replayed. It exists only to show what each production rule adds."""
    chain = journey_chain()
    chain.realm, chain.locked, chain.run_environment = "production", True, "admitted_source"
    chain.eligibility = "eligible_scoped"
    chain.recorded[PROMOTION] = PROMOTED
    chain.reseal(EVALUATION, executed)
    chain.reseal(REPLAY, lambda b: b.update(replay_status="complete"))
    chain.reseal(ACTIVATION, lambda b: b.update(environment="production"))
    return chain


def evidence_scope() -> Doc:
    """The scope the pinned journey's own evidence views state for the permit and the licence: the
    four source resources and the two representations its observations came from."""
    views = [r.body() for r in _journey().registry if r.identity.kind == "SemanticEvidenceView"]
    scopes = [cast(Doc, v["scope"]) for v in views if v["artifact"]["id"] in EVIDENCE_VIEWS]
    assert len(scopes) == len(EVIDENCE_VIEWS) and all(s == scopes[0] for s in scopes)
    return copy.deepcopy(scopes[0])


def succeeding(chain: JourneyChain) -> JourneyChain:
    """``activation-1`` of ``chain`` succeeding an earlier activation of another program, recorded
    and in effect before the promotion that cites it."""
    prior = dict(chain.held(ACTIVATION).body)
    for member in ("replay_impact_ref", "promotion_decision_ref"):  # its own, not the successor's
        prior[member] = prior[member] | {"id": "earlier"}
    prior["artifact"] = prior["artifact"] | {"id": "activation-0"}
    chain.records["activation-0"] = prior | {"program_ref": dict(OTHER)}
    chain.reseal("activation-0", lambda b: b.update(state="superseded",
                                                    effective_at="2026-11-12T12:00:00Z"))
    chain.recorded["activation-0"] = PRECEDED
    before = chain.ref("activation-0")
    chain.reseal(REPLAY, lambda b: b.update(baseline_program_ref=dict(OTHER),
                                            correction_cause="mapping_only_change",
                                            expected_head_refs=[dict(OTHER)]))  # fmt: skip
    chain.reseal(PROMOTION, lambda b: b.update(prior_binding_ref=before))
    chain.reseal(ACTIVATION, lambda b: b.update(expected_previous_binding_ref=before))
    return chain


def modelled(chain: JourneyChain) -> JourneyChain:
    """``chain`` with a program that runs ``MODEL``, allowed by its policy and promotion."""
    ref = MODEL | {"schema_version": "1"}
    chain.reseal(MANIFEST, lambda b: b["entries"].append(
        {"ref": dict(ref), "role": "dependency", "schema_def": "ModelProgramVersion",
         "requires": []}))  # fmt: skip
    chain.reseal(PROGRAM, lambda b: b.update(model_program_refs=[dict(ref)], deterministic=False))
    chain.reseal(POLICY, lambda b: b.update(allowed_model_program_refs=[dict(ref)],
                                            method="fixed_model"))  # fmt: skip
    chain.reseal(PROMOTION, lambda b: b.update(discretion_mode="D2"))
    return chain


def approved_for(chain: JourneyChain, **scope: Any) -> JourneyChain:
    """``chain`` whose every record states the journey's scope with the ``scope`` members."""

    def narrow(body: Doc) -> None:
        body["eligible_scope" if "eligible_scope" in body else "scope"].update(copy.deepcopy(scope))

    for name in (MAPPING, JOIN, POLICY, EVALUATION, PROMOTION, ACTIVATION):
        chain.reseal(name, narrow)
    return chain


# --- assertions -------------------------------------------------------------------------------

STATUS, RELATION = (d201_example(i)["instance"]["proposal"] for i in (10, 11))


@dataclass
class AssertionWorld:
    """The assertion handler over ``chain`` with fixture evidence, native, use and signature
    owners. ``clocks``: the capture clock each observation was recorded with.

    ``placement`` is what the evidence owner answers, and by default it is **not** what an honest
    one would say of the pinned journey: it repeats the approval's own scope, which the port
    forbids. The journey's evidence came from four named sources in two representations
    (``evidence_scope``) and every scope its activation was approved under names none, so the
    honest answer is refused (``test_scope_of_the_journeys_own_evidence.py``, D-SEM04E-5 (18)). The
    copy stands in for an owner of evidence inside the approval, so that the rules after this one
    can be exercised on the exact journey.

    ``accepted``: the accepted assertion each ``replaces`` entry names; one nobody listed is an
    earlier version of the assertion that replaces it."""

    chain: JourneyChain
    clocks: dict[tuple[str, str], Doc] = field(default_factory=dict)
    unresolved: set[str] = field(default_factory=set)
    placement: Doc = field(default_factory=lambda: _journey_scope())
    accepted: dict[str, Replaced] = field(default_factory=dict)
    resolver: VersionRef = field(
        default_factory=lambda: VersionRef("NativeResolver", "fixture-native", "1", "b" * 64)
    )

    def __post_init__(self) -> None:
        for body in (STATUS, RELATION):
            for entry in body["observation_clocks"]:
                ref = entry["observation_ref"]
                self.clocks[(ref["kind"], ref["id"])] = copy.deepcopy(entry["clock"])

    def placed(self, conn: Any, body: Doc, scope: Doc, context: Any) -> Any:
        return self.chain._ask("placed", lambda: copy.deepcopy(self.placement), body, scope)

    def covered(self, conn: Any, body: Doc, context: Any) -> Any:
        return self.chain._ask("covered", lambda: True, body)

    def located(
        self, conn: Any, locators: Sequence[Any], body: Doc, scope: Doc, context: Any
    ) -> Any:
        return self.chain._ask("located", lambda: True, locators, body, scope)

    def clock(self, conn: Any, observation: Ref, context: Any) -> Any:
        key = (observation["kind"], observation["id"])
        return self.chain._ask("clock", lambda: self.clocks.get(key), observation)

    def replaced(self, conn: Any, ref: Ref, body: Doc, scope: Doc, context: Any) -> Any:
        def answer() -> Replaced:
            return self.accepted.get(ref["id"]) or self.replacement(body)

        return self.chain._ask("replaced", answer, ref, body, scope)

    def replacement(self, body: Doc, **changes: Any) -> Replaced:
        """An accepted, effective assertion of the same subject, predicate and owner."""
        values: Doc = {"subject": body["subject"], "predicate": body["predicate"],
                       "owner": self.owners()[(body["predicate"]["id"], "1")],
                       "effective": True}  # fmt: skip
        return Replaced(**(values | changes))

    def resolve(self, conn: Any, refs: tuple[NativeRef, ...], **where: Any) -> Any:
        return self.chain._ask(
            "resolve", lambda: frozenset(r for r in refs if r.id not in self.unresolved),
            refs, where,
        )  # fmt: skip

    def conforms(self, realm: str, body: Mapping[str, Any], scope: Mapping[str, Any]) -> Any:
        return self.chain._ask("conforms", lambda: True, realm, body, scope)

    def judge(self, binding: Any, scope_id: str, tenant_id: str, now: datetime) -> Any:
        return self.chain._ask("use", lambda: True, binding, scope_id, tenant_id, now)

    @staticmethod
    def owners() -> dict[tuple[str, str], str]:
        return {(p, "1"): s for p, s in two_scope_trace()["scope_ownership_rule"].items()}

    def handler(self, **changes: Any) -> AssertionEligibility:
        values: Doc = {
            "handler": VersionRef("ContentHandler", "assertion-eligibility", "1", "c" * 64),
            "eligibility": self.chain.check(), "realm": self.chain.realm, "effect": EFFECT,
            "predicates": PredicateOwners(self.owners()), "signatures": self, "use": self,
            "native": self, "evidence": self,
        }  # fmt: skip
        return AssertionEligibility(**(values | changes))

    def assertion(self, body: Doc, **changes: Any) -> Doc:
        """``body`` citing the chain's records as they are identified now."""
        found: Doc = self.chain.current(copy.deepcopy(body)) | changes
        return found

    def standing_assertion(self, body: Doc, until: str) -> Doc:
        """``assertion`` under a use binding valid until ``until``."""
        found = self.assertion(body)
        evaluation = found["current_policy_binding"]["f1_evaluation"]
        evaluation["valid_until"] = evaluation["request_scope"]["valid_until"] = until
        return found


def item(body: Doc) -> ContentItem:
    key = f'["assertion_effects","{body["effect_id"]}"]'
    return ContentItem("assertion_effects", key, body, None)


def content_context(now: datetime = NOW, tenant: str = TENANT) -> ContentContext:
    """The parts of a content change the handler reads."""
    proposal = SimpleNamespace(owning_scopes=("A", "B"), read_scopes=("A", "B"))
    union = SimpleNamespace(base_snapshot=(("A", 1), ("B", 1)))
    return ContentContext(cast(Any, proposal), cast(Any, union), tenant, now)
