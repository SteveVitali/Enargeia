"""The one current eligibility check of a C202 activation (SEM04E; D201 x-semantic-rules/22:
"rechecked at activation and actual invocation"; ADR-265).

``SemanticEligibility.require_activatable`` judges a binding about to be activated and
``require_current`` one a caller relies on (by its reference). Both run the same judgement over
the whole pinned chain, inside the caller's open transaction, and raise ``EligibilityRefusal``
at the first link that does not hold. The check writes nothing and caches nothing: every call
reads every owner again, so the normal, retried, idempotent and recovered paths of a caller are
the same call. (The evaluation owner's own reading may record, in its registry, a lock it finds
fallen; the caller's rollback does not undo that.) ``Eligible`` describes what was judged in one
transaction; it is not permission and no owner accepts it.

Order (a refusal names the first failing link):

1. the act: an open transaction, an aware instant, a realm with an environment, the control
   scopes the caller's change owns, those it only reads, and its intended effect;
2. every control scope, ascending over both kinds: its row locked as the canonical kernel locks
   it (owned ``FOR UPDATE``, only read ``FOR SHARE``), control available, unbarriered and
   witnessed, its epoch read; then, with every row held, each scope's generation (``controls``);
   the owned ones must be the binding's;
3. the binding and its head: exact body, active, inside its interval, epoch, generation and
   environment current, the slot's current activation exactly the expected one;
4. the program, manifest, compile and proposal agree and the closure holds now;
5. the profile review and every approved join's review, each the standing independent decision;
6. the task policy and the models it allows;
7. every evaluation, the replay and impact, the promotion, who recorded it and the authority
   they hold now;
8. the order in time: evidence, and the activation this one succeeds, then the promotion that
   rests on it, then the activation.

**Lock order and check-to-use** (ADR-265 §6, ADR-267 §3, ADR-268 §4). Control scope rows first,
all of them, in the kernel's strength and order, so a caller that checks and then accepts never
upgrades a lock. Then, question by question, the stores' own locks on ``conn`` (their strength is
in ``ports``) and the in-process registries' locks (each held only for one read, by no one who
waits for a control scope row: ADR-268 §1).

Those row locks last until the caller's transaction ends, or until a savepoint the check ran in is
rolled back: PostgreSQL then releases them, and the transaction is still the same one, so nothing
here can tell. The registries can change at any time. For both, the caller calls ``confirm`` with
the ``Eligible`` right before its first write: it takes every lock again, judges everything again
and refuses ``eligibility_changed`` unless every judged identity is the same. A caller that rolled
back a savepoint and does not confirm holds nothing. An ``Eligible`` is good for no other
transaction.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from fractions import Fraction
from functools import partial
from typing import Any

import psycopg

from engine.evaluation_design import INDEPENDENT_BASES, instant_of, parse_instant
from engine.semantic_programs import CHECKS, COMPILE_KIND, MANIFEST_KIND, PROGRAM_KIND
from engine.semantic_proposals import CONTRACT_KIND, MAPPING_KIND, scope_problems
from engine.semantic_rules import RuleRefusal, decode_c202, freeze, plain, same
from engine.task_configuration import POLICY_KIND

from .controls import StoredControls
from .ports import ActivationStores, ChainOwners, Connection, Standing
from .records import (
    ActiveHead,
    CompiledHeld,
    ControlState,
    DecidedSubject,
    EligibilityRefusal,
    EvaluationHeld,
    Held,
    JoinHeld,
    PolicyHeld,
    Ref,
    RefusalKind,
    answered,
)
from .vocabulary import (
    ACTIVATION_KIND,
    ELIGIBLE,
    ENVIRONMENT_OF,
    EVALUATION_KIND,
    MODEL_FREE_MODES,
    MODEL_METHODS,
    OBSERVED_AS,
    PRODUCTION,
    PROMOTION_KIND,
    REPLAY_KIND,
    REVIEW_KIND,
    SYNTHETIC,
    UNEXECUTED,
)


@dataclass(frozen=True, slots=True)
class Act:
    """What the caller is about to do: in which realm and tenant, which control scopes its change
    owns (``scope_ids``, at least one: a caller that writes nothing names the scope whose epoch it
    relies on), which effect it intends (never defaulted) and the trusted instant (its
    transaction's clock). ``read_scope_ids``: every other scope the change reads, as the kernel's
    proposal lists them; they are locked in the same pass, because a scope locked later would
    break the one ascending order."""

    realm: str
    tenant_id: str
    scope_ids: tuple[str, ...]
    effect: str
    now: datetime
    read_scope_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Eligible:
    """What one judgement read (module docstring: never permission). ``basis`` names every exact
    record and current value it rested on, ``transaction`` the one it was judged in. ``epochs`` is
    the stored policy epoch of every control scope of the act, owned or only read, as its locked
    row held it: only the owned ones are compared with the binding here."""

    act: Act
    transaction: str
    activating: bool
    binding_ref: Ref
    binding: Mapping[str, Any] = field(repr=False)
    program: Mapping[str, Any] = field(repr=False)
    joins: tuple[Mapping[str, Any], ...] = field(repr=False)
    epochs: tuple[tuple[str, int], ...]
    basis: tuple[str, ...] = field(repr=False)


def _name(ref: Ref | None) -> str:
    """The exact artifact ``ref`` names, its schema version included."""
    if ref is None:
        return "-"
    members = [ref[n] for n in ("kind", "id", "version", "digest")]
    return "|".join(str(m) for m in (*members, ref.get("schema_version")))


def _same_set(left: Sequence[Ref], right: Sequence[Ref]) -> bool:
    return {_name(r) for r in left} == {_name(r) for r in right}


def _refuse_unless(holds: bool, code: str, pointer: str, kind: RefusalKind = "stale") -> None:
    if not holds:
        raise EligibilityRefusal(kind, code, pointer)


def require_answer(answer: object, unknown: str, denied: str, pointer: str) -> None:
    """An owner's three-valued answer: exactly ``True`` holds, exactly ``False`` denies and
    anything else (``None``, a truthy value) is unknown."""
    if answer is False:
        raise EligibilityRefusal("forbidden", denied, pointer)
    if answer is not True:
        raise EligibilityRefusal("unavailable", unknown, pointer)


def require_scope(
    inner: Mapping[str, Any], outer: Mapping[str, Any], pointer: str, kind: RefusalKind = "stale"
) -> None:
    """``inner`` lies within ``outer``. An empty list restricts nothing, so an empty inner list
    is wider than a listed outer one (``scope_problems`` alone reads it as a subset). A listed
    inner one is beyond an empty outer one, which names nothing it could lie within."""
    wider = any(bool(listed) and not inner[name] for name, listed in outer.items())
    within = not wider and not scope_problems(inner, outer, "")
    _refuse_unless(within, "scope_beyond", pointer, kind)


def instant(value: Any, pointer: str) -> Fraction:
    """The exact instant a record's ``date-time`` names, at its full written precision."""
    try:
        return parse_instant(value)
    except (TypeError, ValueError):
        raise EligibilityRefusal("invalid", "instant_invalid", pointer) from None


def asked[Answer](
    ask: Callable[[], object], expected: type[Answer], name: str, pointer: str
) -> Answer:
    """An owner's record answer: ``None`` is absent (``<name>_unresolved``); an exception or
    anything that is not ``expected`` said nothing (``<name>_unknown``)."""
    found = answered(ask, f"{name}_unknown", pointer)
    if found is None:
        raise EligibilityRefusal("absent", f"{name}_unresolved", pointer)
    if type(found) is not expected:
        raise EligibilityRefusal("unavailable", f"{name}_unknown", pointer)
    return found


def exact_record(held: Held, ref: Any, kind: str, pointer: str, now: datetime) -> Mapping[str, Any]:
    """The closed body of the exact record ``ref`` names: its own identity equal to ``ref``, its
    recomputed digest equal, a valid ``kind`` and recorded by now."""
    if ref["kind"] != kind:
        raise EligibilityRefusal("invalid", "record_wrong_kind", pointer)
    try:
        body = decode_c202(plain(held.body), kind, "record_malformed")
    except RuleRefusal:
        raise EligibilityRefusal("invalid", "record_malformed", pointer) from None
    exact = plain(body["artifact"]) == ref and held.digest == ref["digest"]
    _refuse_unless(exact, "record_not_exact", pointer)
    if held.recorded_at is not None:  # a judgement is never dated before what it rests on
        _refuse_unless(held.recorded_at <= now, "clock_behind_records", pointer, "unavailable")
    return body


def _require_open(conn: Connection) -> None:
    try:
        status = conn.info.transaction_status
        is_open = not conn.closed and status == psycopg.pq.TransactionStatus.INTRANS
    except Exception:  # no connection at all
        is_open = False
    if not is_open:
        raise EligibilityRefusal("invalid", "transaction_required")


def current_transaction(conn: Connection) -> str:
    """The caller's transaction (its top-level ID; a savepoint is inside it)."""
    row = answered(
        lambda: conn.execute(b"SELECT pg_catalog.pg_current_xact_id()::text").fetchone(),
        "transaction_unknown", "/",
    )  # fmt: skip
    if row is None or type(row[0]) is not str:
        raise EligibilityRefusal("unavailable", "transaction_unknown")
    return row[0]


class _Judging:
    """One judgement: the act, what was read (``basis``), every instant the promotion and the
    activation must not precede (``rested_on``) and the checks every record passes."""

    def __init__(self, act: Act) -> None:
        self.act = act
        self.now = instant_of(act.now)
        self.basis: list[str] = []
        self.rested_on: list[Fraction] = []

    def record(self, held: Held, ref: Any, kind: str, pointer: str) -> Mapping[str, Any]:
        body = exact_record(held, ref, kind, pointer, self.act.now)
        self.basis.append(_name(ref))
        # Whatever the promotion and the activation cite was recorded first. A record whose owner
        # states no instant is bounded by the dated ones that cite its digest. The activation
        # judged and its promotion are what is compared; the predecessor is added in ``_replay``.
        if held.recorded_at is not None and kind not in (ACTIVATION_KIND, PROMOTION_KIND):
            self.rested_on.append(instant_of(held.recorded_at))
        return body

    def rests_on(self, value: Any, pointer: str) -> None:
        self.rested_on.append(self.by_now(value, pointer))

    def by_now(self, value: Any, pointer: str) -> Fraction:
        found = instant_of(value) if isinstance(value, datetime) else instant(value, pointer)
        _refuse_unless(found <= self.now, "clock_behind_records", pointer, "unavailable")
        return found

    def standing_review(self, subject: DecidedSubject, ref: Any, pointer: str) -> Mapping[str, Any]:
        """``ref`` is the last decision on the subject: ``reviewed``, with nothing required left
        open, by someone who authored no version up to the one reviewed."""
        if not subject.decisions:
            raise EligibilityRefusal("absent", "review_unresolved", pointer)
        body = self.record(subject.decisions[-1], ref, REVIEW_KIND, pointer)
        named = body["subject_ref"]
        _refuse_unless(any(same(named, r) for r in subject.refs), "review_of_another", pointer)
        _refuse_unless(body["decision"] == "reviewed", "review_not_approving", pointer, "forbidden")
        _refuse_unless(not body["required_unresolveds"], "review_unresolved_required", pointer)
        authors = subject.authors.get((named["id"], named["version"]), frozenset())
        _refuse_unless(bool(authors), "authorship_unknown", pointer, "unavailable")
        independent = body["independent_of_author"] is True and body["reviewer_id"] not in authors
        _refuse_unless(independent, "review_not_independent", pointer, "forbidden")
        self.rests_on(body["decided_at"], f"{pointer}/decided_at")
        return body


@dataclass(frozen=True, slots=True)
class SemanticEligibility:
    """The check over its owners (module docstring)."""

    owners: ChainOwners
    stores: ActivationStores
    standing: Standing
    controls: StoredControls

    # --- the entry points --------------------------------------------------------------------

    def require_activatable(self, conn: Connection, candidate: Held, act: Act) -> Eligible:
        """Judge the binding the trusted writer is about to activate: its slot's current
        activation must be exactly its ``expected_previous_binding_ref``. The candidate's digest
        is the caller's claim, so its store states that body's identity again."""
        return self._judge(conn, candidate, None, act)

    def require_current(self, conn: Connection, binding_ref: Ref, act: Act) -> Eligible:
        """Judge the activation ``binding_ref`` names: it must be its slot's current one."""
        return self._judge(conn, None, binding_ref, act)

    def confirm(self, conn: Connection, held: Eligible, now: datetime) -> Eligible:
        """Judge ``held``'s act again now, right before the caller's writes and in the transaction
        it was judged in (its locks ended with it: ``transaction_changed``): every identity and
        current value must be the one judged before (``eligibility_changed``). It takes the
        scope rows and the stores' locks again, so it also holds after a savepoint the first
        judgement ran in was rolled back."""
        if type(held) is not Eligible:
            raise EligibilityRefusal("invalid", "eligible_invalid")
        act = replace(held.act, now=now)
        _require_act(conn, act)
        _refuse_unless(now >= held.act.now, "clock_behind_records", "/", "unavailable")
        same_one = current_transaction(conn) == held.transaction
        _refuse_unless(same_one, "transaction_changed", "/", "conflict")
        if held.activating:
            candidate = Held(held.binding, str(held.binding_ref["digest"]))
            again = self._judge(conn, candidate, None, act)
        else:
            again = self.require_current(conn, held.binding_ref, act)
        _refuse_unless(again.basis == held.basis, "eligibility_changed", "/")
        return again

    # --- the judgement -----------------------------------------------------------------------

    def _judge(
        self, conn: Connection, candidate: Held | None, ref: Ref | None, act: Act
    ) -> Eligible:
        environment = _require_act(conn, act)
        # Every question has its own refusal below. Whatever still escapes one (a record no owner
        # could have meant) leaves the chain unjudged: refused, never an untyped failure.
        found = answered(
            lambda: self._judged(conn, candidate, ref, act, environment),
            "eligibility_unjudged", "/",
        )  # fmt: skip
        # The last question may have ended the transaction, and its locks with it.
        _require_open(conn)
        same_one = current_transaction(conn) == found.transaction
        _refuse_unless(same_one, "transaction_changed", "/", "conflict")
        return found

    def _judged(
        self, conn: Connection, candidate: Held | None, ref: Ref | None, act: Act,
        environment: str,
    ) -> Eligible:  # fmt: skip
        run = _Judging(act)
        owned = set(act.scope_ids)
        states = self.controls.current(conn, act.tenant_id, owned, set(act.read_scope_ids), act.now)
        run.basis.extend(f"control|{scope}|{state}" for scope, state in states.items())
        # A scope that is only read has an epoch of its own.
        controls = [state for scope, state in states.items() if scope in owned]
        transaction = current_transaction(conn)
        activating = candidate is not None
        named = plain(ref) if candidate is None else plain(candidate.body).get("artifact")
        # A native-preservation profile, an intake receipt or any other record is no activation.
        is_activation = type(named) is dict and named.get("kind") == ACTIVATION_KIND
        _refuse_unless(is_activation, "not_an_activation", "/", "invalid")
        held = candidate or asked(
            lambda: self.stores.binding(conn, act.realm, act.tenant_id, named),
            Held, "activation", "/",
        )  # fmt: skip
        binding = run.record(held, named, ACTIVATION_KIND, "/")
        if candidate is not None:
            identity = answered(
                lambda: self.stores.sealed_digest(plain(candidate.body)),
                "activation_identity_unknown", "/",
            )  # fmt: skip
            _refuse_unless(type(identity) is str, "activation_identity_unknown", "/", "unavailable")
            _refuse_unless(identity == candidate.digest, "record_not_exact", "/")
        self._binding(conn, run, binding, activating, environment, controls)
        compiled = self._program(run, binding)
        program = compiled.program.body
        reviews, joins = self._reviews(run, binding, program)
        policy = self._policy(run, binding, program, reviews)
        self._evaluations(run, binding, environment, activating)
        self._replay(conn, run, binding, activating, environment)
        promoted = self._promotion(conn, run, binding, program, compiled, reviews, policy)
        effective = instant(binding["effective_at"], "/effective_at")
        _refuse_unless(
            all(moment <= effective for moment in (*run.rested_on, promoted)),
            "activation_precedes_evidence", "/effective_at", "invalid",
        )  # fmt: skip
        _refuse_unless(
            all(moment <= promoted for moment in run.rested_on),
            "promotion_precedes_evidence", "/promotion_decision_ref", "invalid",
        )  # fmt: skip
        return Eligible(
            act, transaction, activating, freeze(named), freeze(binding), freeze(program),
            tuple(freeze(j) for j in joins),
            tuple((scope, state.policy_epoch) for scope, state in states.items()),
            tuple(run.basis),
        )  # fmt: skip

    def _binding(
        self, conn: Connection, run: _Judging, binding: Mapping[str, Any], activating: bool,
        environment: str, controls: Sequence[ControlState],
    ) -> None:  # fmt: skip
        act = run.act
        _refuse_unless(binding["state"] == "active", "activation_not_active", "/state")
        _refuse_unless(
            binding["environment"] == environment, "environment_mismatch", "/environment",
            "forbidden",
        )  # fmt: skip
        effective = run.by_now(binding["effective_at"], "/effective_at")
        expires = instant(binding["expires_at"], "/expires_at")
        _refuse_unless(effective <= run.now < expires, "activation_expired", "/expires_at")
        for state in controls:
            _refuse_unless(
                binding["policy_epoch"] == state.policy_epoch, "policy_epoch_changed",
                "/policy_epoch",
            )  # fmt: skip
            _refuse_unless(
                binding["control_generation"] == state.control_generation,
                "control_generation_changed", "/control_generation",
            )  # fmt: skip
        head = answered(
            lambda: self.stores.active(
                conn, act.realm, act.tenant_id, plain(binding), activating=activating
            ),
            "active_head_unknown", "/",
        )  # fmt: skip
        if type(head) is not ActiveHead:  # an owner that knows of no head says so in a head
            raise EligibilityRefusal("unavailable", "active_head_unknown", "/")
        wanted = binding["expected_previous_binding_ref"] if activating else binding["artifact"]
        current = None if head.ref is None else plain(head.ref)
        _refuse_unless(current == plain(wanted), "activation_head_changed", "/", "conflict")
        run.basis.append(f"head|{_name(current)}")

    def _program(self, run: _Judging, binding: Mapping[str, Any]) -> CompiledHeld:
        act = run.act
        ref = plain(binding["program_ref"])
        found = asked(
            lambda: self.owners.compiled(act.realm, act.tenant_id, ref),
            CompiledHeld, "program", "/program_ref",
        )  # fmt: skip
        program = run.record(found.program, ref, PROGRAM_KIND, "/program_ref")
        manifest_ref = plain(binding["dependency_manifest_ref"])
        manifest = run.record(
            found.manifest, manifest_ref, MANIFEST_KIND, "/dependency_manifest_ref"
        )
        compile_ref = plain(binding["compile_record_ref"])
        record = run.record(found.compile_record, compile_ref, COMPILE_KIND, "/compile_record_ref")
        proposal_ref = plain(program["mapping_proposal_ref"])
        proposal = run.record(
            found.proposal, proposal_ref, MAPPING_KIND, "/program_ref/mapping_proposal_ref"
        )
        for name, value in (
            ("program_ref", ref),
            ("dependency_manifest_ref", manifest_ref),
            ("proposal_ref", proposal_ref),
            ("compiler_ref", program["compiler_ref"]),
        ):
            _refuse_unless(plain(record[name]) == plain(value), "compile_of_another",
                           f"/compile_record_ref/{name}")  # fmt: skip
        _refuse_unless(plain(program["dependency_manifest_ref"]) == manifest_ref,
                       "manifest_of_another", "/dependency_manifest_ref")  # fmt: skip
        passed = record["status"] == "passed" and set(record["checks"]) == set(CHECKS)
        _refuse_unless(passed, "compile_not_passed", "/compile_record_ref", "forbidden")
        run.rests_on(record["compiled_at"], "/compile_record_ref/compiled_at")
        # Every version the program executes is an entry of the manifest it was compiled under.
        entries = {_name(e["ref"]) for e in manifest["entries"]}
        pinned = [
            program["source_profile_ref"], program["operator_registry_ref"],
            *program["emission_rule_refs"], *program["approved_join_refs"],
            *program["model_program_refs"],
        ]  # fmt: skip
        _refuse_unless(all(_name(r) in entries for r in pinned), "dependency_not_pinned",
                       "/dependency_manifest_ref/entries")  # fmt: skip
        _refuse_unless(bool(program["deterministic"]) == (not program["model_program_refs"]),
                       "deterministic_mismatch", "/program_ref/deterministic")  # fmt: skip
        judge: Callable[..., object] = self.owners.require_program_current
        said = answered(
            lambda: judge(act.realm, act.tenant_id, ref, act.now), "program_unknown", "/program_ref"
        )
        # The owner raises or says nothing: any answer is one this check cannot read.
        _refuse_unless(said is None, "program_unknown", "/program_ref", "unavailable")
        # No owner behind the closure knows the scope this binding claims.
        require_scope(
            binding["scope"], proposal["scope"], "/program_ref/mapping_proposal_ref/scope"
        )
        return CompiledHeld(
            replace(found.program, body=program), replace(found.manifest, body=manifest),
            replace(found.compile_record, body=record), replace(found.proposal, body=proposal),
        )  # fmt: skip

    def _reviews(
        self, run: _Judging, binding: Mapping[str, Any], program: Mapping[str, Any]
    ) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
        act = run.act
        pointer = "/profile_review_ref"
        subject = asked(
            lambda: self.owners.profile_review(
                act.realm, act.tenant_id, plain(program["source_profile_ref"])
            ),
            DecidedSubject, "review", pointer,
        )  # fmt: skip
        reviews = [run.standing_review(subject, plain(binding["profile_review_ref"]), pointer)]
        joins = []
        for i, contract_ref in enumerate(program["approved_join_refs"]):
            pointer = f"/program_ref/approved_join_refs/{i}"
            joins.append(self._join(run, binding, plain(contract_ref), pointer, reviews))
        return reviews, joins

    def _join(
        self, run: _Judging, binding: Mapping[str, Any], ref: Ref, pointer: str,
        reviews: list[Mapping[str, Any]],
    ) -> Mapping[str, Any]:  # fmt: skip
        act = run.act
        found = asked(
            lambda: self.owners.join(act.realm, act.tenant_id, ref, act.now),
            JoinHeld, "join", pointer,
        )  # fmt: skip
        contract = run.record(found.contract, ref, CONTRACT_KIND, pointer)
        reviewed = [plain(r) for r in found.review.refs]
        _refuse_unless(plain(contract["proposal_ref"]) in reviewed, "review_of_another", pointer)
        reviews.append(
            run.standing_review(
                found.review, plain(contract["review_ref"]), f"{pointer}/review_ref"
            )
        )
        require_scope(binding["scope"], contract["scope"], f"{pointer}/scope")
        return contract

    def _policy(
        self, run: _Judging, binding: Mapping[str, Any], program: Mapping[str, Any],
        reviews: list[Mapping[str, Any]],
    ) -> Mapping[str, Any]:  # fmt: skip
        act = run.act
        pointer = "/task_policy_ref"
        ref = plain(binding["task_policy_ref"])
        found = asked(
            lambda: self.owners.policy(act.realm, act.tenant_id, ref, act.now),
            PolicyHeld, "task_policy", pointer,
        )  # fmt: skip
        policy = run.record(found.policy, ref, POLICY_KIND, pointer)
        if found.omissions:
            raise EligibilityRefusal("stale", f"task_policy:{found.omissions[0]}", pointer)
        expiry = instant(policy["expiry"], f"{pointer}/expiry")
        _refuse_unless(run.now < expiry, "task_policy_expired", f"{pointer}/expiry")
        expires = instant(binding["expires_at"], "/expires_at")
        _refuse_unless(expires <= expiry, "activation_outlives_policy", "/expires_at", "invalid")
        require_scope(binding["scope"], policy["scope"], f"{pointer}/scope")
        allowed = {_name(r) for r in policy["allowed_model_program_refs"]}
        used = {_name(r) for r in program["model_program_refs"]}
        _refuse_unless(used <= allowed, "model_not_allowed", "/program_ref/model_program_refs",
                       "forbidden")  # fmt: skip
        modelled = policy["method"] in MODEL_METHODS
        _refuse_unless(modelled == bool(used), "method_mismatch", f"{pointer}/method", "forbidden")
        for i, review in enumerate(reviews):
            where = f"{pointer}/required_review_role"
            holds = answered(
                partial(
                    self.standing.may_review, act.realm, act.tenant_id, review["reviewer_id"],
                    plain(review["reviewer_authority_ref"]), policy["required_review_role"],
                    act.now,
                ),
                "reviewer_standing_unknown", where,
            )  # fmt: skip
            require_answer(holds, "reviewer_standing_unknown", "reviewer_without_role", where)
            run.basis.append(f"reviewer|{i}|{review['reviewer_id']}")
        return policy

    def _evaluations(
        self, run: _Judging, binding: Mapping[str, Any], environment: str, activating: bool
    ) -> None:
        act = run.act
        for i, raw in enumerate(binding["evaluation_refs"]):
            pointer, ref = f"/evaluation_refs/{i}", plain(raw)
            found = asked(
                partial(self.owners.evaluation, act.realm, act.tenant_id, ref, act.now),
                EvaluationHeld, "evaluation", pointer,
            )  # fmt: skip
            body = run.record(found.binding, ref, EVALUATION_KIND, pointer)
            for name in ("program_ref", "dependency_manifest_ref", "task_policy_ref"):
                _refuse_unless(plain(body[name]) == plain(binding[name]), "evaluation_of_another",
                               f"{pointer}/{name}")  # fmt: skip
            require_scope(binding["scope"], body["eligible_scope"], f"{pointer}/eligible_scope")
            if found.against:
                raise EligibilityRefusal("stale", f"evaluation_{found.against[0]}", pointer)
            # A revised charter supports no new claim and ends none already made (ADR-261 §8).
            _refuse_unless(not (activating and found.charter_superseded),
                           "evaluation_charter_superseded", pointer)  # fmt: skip
            if body["completed_at"] is not None:
                run.rests_on(body["completed_at"], f"{pointer}/completed_at")
            if found.locked_at is not None:
                run.rests_on(found.locked_at, f"{pointer}/locked_at")
            _require_evidence(body, found, environment, pointer)
            run.basis.append(f"evaluation|{found.locked_at}|{found.run_environment}")

    def _replay(
        self, conn: Connection, run: _Judging, binding: Mapping[str, Any], activating: bool,
        environment: str,
    ) -> None:  # fmt: skip
        act = run.act
        pointer, ref = "/replay_impact_ref", plain(binding["replay_impact_ref"])
        held = asked(
            lambda: self.stores.replay(conn, act.realm, act.tenant_id, ref),
            Held, "replay", pointer,
        )  # fmt: skip
        replay = run.record(held, ref, REPLAY_KIND, pointer)
        for name in ("program_ref", "dependency_manifest_ref"):
            _refuse_unless(plain(replay[name]) == plain(binding[name]), "replay_of_another",
                           f"{pointer}/{name}")  # fmt: skip
        ran = replay["replay_status"] == "complete" or (
            environment == SYNTHETIC and replay["replay_status"] == UNEXECUTED
        )
        _refuse_unless(ran, "replay_not_complete", f"{pointer}/replay_status", "forbidden")
        whole = (
            replay["complete_scope"] is True
            and replay["withheld_count"] == 0
            and not replay["unavailable_reasons"]
        )
        _refuse_unless(whole, "impact_incomplete", pointer, "forbidden")
        previous = binding["expected_previous_binding_ref"]
        baseline = None
        if previous is not None:
            prior_ref, where = plain(previous), "/expected_previous_binding_ref"
            found = asked(
                lambda: self.stores.binding(conn, act.realm, act.tenant_id, prior_ref),
                Held, "activation", where,
            )  # fmt: skip
            prior = run.record(found, prior_ref, ACTIVATION_KIND, where)
            # The promotion cites it, so it was recorded, and in effect, by then.
            if found.recorded_at is None:
                raise EligibilityRefusal("unavailable", "recorded_at_unknown", where)
            run.rests_on(found.recorded_at, where)
            run.rests_on(prior["effective_at"], f"{where}/effective_at")
            # No slot passes from a fixture activation to a real one, or back.
            _refuse_unless(prior["environment"] == environment, "environment_mismatch",
                           f"{where}/environment", "forbidden")  # fmt: skip
            baseline = plain(prior["program_ref"])
        _refuse_unless(plain(replay["baseline_program_ref"]) == baseline, "replay_baseline_changed",
                       f"{pointer}/baseline_program_ref")  # fmt: skip
        first = replay["correction_cause"] == "first_mapping"
        _refuse_unless(first == (baseline is None), "replay_cause_mismatch",
                       f"{pointer}/correction_cause", "invalid")  # fmt: skip
        self._plan(conn, act, plain(replay["repair_plan_ref"]), f"{pointer}/repair_plan_ref")
        where, heads = f"{pointer}/expected_head_refs", replay["expected_head_refs"]
        # A first mapping replaces nothing. A later one that names what it affects and no head it
        # was computed over has nothing to compare, which is not the same as nothing changed.
        silent = not first and bool(replay["affected_assertion_ids"]) and not heads
        _refuse_unless(not silent, "expected_heads_missing", where, "invalid")
        if activating and heads:
            # Later commits move the heads the impact was computed over, so they are only
            # required still current when the activation itself is decided.
            current = answered(
                lambda: self.stores.heads_current(conn, act.realm, act.tenant_id, plain(heads)),
                "expected_heads_unknown", where,
            )  # fmt: skip
            if current is False:
                raise EligibilityRefusal("stale", "expected_heads_changed", where)
            require_answer(current, "expected_heads_unknown", "expected_heads_changed", where)
        if held.recorded_at is None:  # it states no instant of its own
            raise EligibilityRefusal("unavailable", "recorded_at_unknown", pointer)

    def _promotion(
        self, conn: Connection, run: _Judging, binding: Mapping[str, Any],
        program: Mapping[str, Any], compiled: CompiledHeld, reviews: list[Mapping[str, Any]],
        policy: Mapping[str, Any],
    ) -> Fraction:  # fmt: skip
        act = run.act
        pointer, ref = "/promotion_decision_ref", plain(binding["promotion_decision_ref"])
        held = asked(
            lambda: self.stores.promotion(conn, act.realm, act.tenant_id, ref),
            Held, "promotion", pointer,
        )  # fmt: skip
        promotion = run.record(held, ref, PROMOTION_KIND, pointer)
        _refuse_unless(promotion["decision"] == "allow", "promotion_not_allowed",
                       f"{pointer}/decision", "forbidden")  # fmt: skip
        for name, wanted in (
            ("program_ref", binding["program_ref"]),
            ("proposal_ref", program["mapping_proposal_ref"]),
            ("dependency_manifest_ref", binding["dependency_manifest_ref"]),
            ("replay_ref", binding["replay_impact_ref"]),
            ("impact_ref", binding["replay_impact_ref"]),
            ("policy_ref", binding["task_policy_ref"]),
            ("authority_ref", binding["authority_ref"]),
            ("prior_binding_ref", binding["expected_previous_binding_ref"]),
            ("current_control_generation", binding["control_generation"]),
        ):
            _refuse_unless(plain(promotion[name]) == plain(wanted), "promotion_of_another",
                           f"{pointer}/{name}")  # fmt: skip
        _refuse_unless(_same_set(promotion["readout_refs"], binding["evaluation_refs"]),
                       "promotion_of_another", f"{pointer}/readout_refs")  # fmt: skip
        # Exactly the reviews judged above: one missing is no approval, and one this check did
        # not resolve is not evidence.
        _refuse_unless(
            _same_set(promotion["required_approval_refs"], [r["artifact"] for r in reviews]),
            "approvals_not_exact", f"{pointer}/required_approval_refs",
        )  # fmt: skip
        require_scope(binding["scope"], promotion["scope"], f"{pointer}/scope")
        expiry = instant(promotion["expires_at"], f"{pointer}/expires_at")
        _refuse_unless(run.now < expiry, "promotion_expired", f"{pointer}/expires_at")
        expires = instant(binding["expires_at"], "/expires_at")
        _refuse_unless(expires <= expiry, "activation_outlives_promotion", "/expires_at", "invalid")
        _refuse_unless(act.effect in promotion["allowed_effects"], "effect_not_allowed",
                       f"{pointer}/allowed_effects", "forbidden")  # fmt: skip
        model_free = promotion["discretion_mode"] in MODEL_FREE_MODES
        _refuse_unless(not (model_free and program["model_program_refs"]), "discretion_exceeded",
                       f"{pointer}/discretion_mode", "forbidden")  # fmt: skip
        _refuse_unless(bool(held.author_ids), "authorship_unknown", pointer, "unavailable")
        proposers = compiled.proposal.author_ids
        _refuse_unless(bool(proposers), "authorship_unknown", "/program_ref/mapping_proposal_ref",
                       "unavailable")  # fmt: skip
        _refuse_unless(not held.author_ids & proposers, "promotion_not_independent", pointer,
                       "forbidden")  # fmt: skip
        self._plan(conn, act, plain(promotion["rollback_plan_ref"]), f"{pointer}/rollback_plan_ref")
        for promoter in sorted(held.author_ids):  # everyone who recorded it, as recorded
            allowed = answered(
                partial(
                    self.standing.may_promote, act.realm, act.tenant_id, promoter,
                    plain(binding["authority_ref"]), plain(binding["scope"]), act.effect, act.now,
                ),
                "authority_unknown", "/authority_ref",
            )  # fmt: skip
            require_answer(allowed, "authority_unknown", "authority_denied", "/authority_ref")
            run.basis.append(f"promoter|{promoter}")
        if held.recorded_at is None:
            raise EligibilityRefusal("unavailable", "recorded_at_unknown", pointer)
        return instant_of(held.recorded_at)

    def _plan(self, conn: Connection, act: Act, ref: Ref, pointer: str) -> None:
        answer = answered(
            lambda: self.stores.plan(conn, act.realm, act.tenant_id, ref), "plan_unknown", pointer
        )
        require_answer(answer, "plan_unknown", "plan_not_admissible", pointer)


def _require_act(conn: Connection, act: Act) -> str:
    """The act is well formed; its realm's activation environment."""
    if type(act) is not Act or any(
        type(v) is not str or not v for v in (act.realm, act.tenant_id, act.effect)
    ):
        raise EligibilityRefusal("invalid", "act_invalid")
    scopes, reads = act.scope_ids, act.read_scope_ids
    if type(scopes) is not tuple or not scopes or type(reads) is not tuple or any(
        type(s) is not str or not s for s in (*scopes, *reads)
    ):  # fmt: skip
        raise EligibilityRefusal("invalid", "act_scopes_invalid")
    if type(act.now) is not datetime or act.now.tzinfo is None:
        raise EligibilityRefusal("invalid", "instant_invalid")
    _require_open(conn)
    environment = ENVIRONMENT_OF.get(act.realm)
    if environment is None:
        raise EligibilityRefusal("forbidden", "realm_unknown")
    return environment


def _require_evidence(
    body: Mapping[str, Any], found: EvaluationHeld, environment: str, pointer: str
) -> None:
    """The result authorizes this environment. The populated fixture's designed expectation
    (unexecuted, never observed) stands in only for its own synthetic environment; everything
    else is an executed, passing, locked result whose study readout supports a claim (never a
    descriptive one), and production also needs independent truth observed by a run outside a
    fixture, under the one evidence class such a run's results carry (C202; R1-truth)."""
    unexecuted = body["evidence_class"] == UNEXECUTED or body["result"] == "unexecuted"
    if unexecuted:
        designed = body["evidence_class"] == UNEXECUTED and body["result"] == "unexecuted"
        allowed = environment == SYNTHETIC and designed and body["completed_at"] is None
        _refuse_unless(allowed, "evaluation_unexecuted", pointer, "forbidden")
        return
    _refuse_unless(body["result"] == "pass", "evaluation_not_passed", f"{pointer}/result",
                   "forbidden")  # fmt: skip
    _refuse_unless(body["completed_at"] is not None, "evaluation_not_completed", pointer, "invalid")
    _refuse_unless(found.locked_at is not None, "evaluation_not_locked", pointer, "forbidden")
    _refuse_unless(found.eligibility == ELIGIBLE, "readout_not_eligible", pointer, "forbidden")
    if environment == PRODUCTION:
        _refuse_unless(body["truth_basis"] in INDEPENDENT_BASES, "truth_not_independent",
                       f"{pointer}/truth_basis", "forbidden")  # fmt: skip
        observed = OBSERVED_AS.get(found.run_environment or "")
        _refuse_unless(observed is not None, "fixture_evidence_only", pointer, "forbidden")
        _refuse_unless(body["evidence_class"] == observed, "evidence_class_mismatch",
                       f"{pointer}/evidence_class", "forbidden")  # fmt: skip
