"""The assertion-effect content handler: no assertion is accepted without a currently eligible
activation (DATA02C's ``assertion_effects`` seam; D202 x_required_semantic_checks/0, D201
x-semantic-rules/11 and /22; ADR-265 §5).

``AssertionEligibility.judge`` runs inside the canonical transaction, before anything is
accepted, over every C202 ``AssertionProposalV2`` of the change. For each it requires:

* its ``activation_ref`` eligible **now** through the one check
  (``SemanticEligibility.require_current``; an activation several items share is judged once per
  ``judge`` call, never remembered between calls), then confirmed again after every item;
* its program, emission rule, predicate, profile, join and model exactly the activation's: the
  rule is one the program declares and emits this predicate (an ``abstain`` rule emits nothing),
  a predicate an approved join relates names one of those joins;
* the operation's own shape (assert and supersede: exactly one value or object, with support;
  supersede and retract: a nonempty ``replaces``; retract: neither value nor object);
* the ontology owner's signature check of the predicate, value, object and grain;
* support and contrary disjoint, each located in its accepted batch by the evidence owner, the
  subject, object, any link target and every replaced assertion resolved, and each observation clock
  exactly the one the observation was captured with (a replay never restates it);
* its own current-use binding: a permit for exactly the act the gate runs (``derive``), at the
  owning scope's policy epoch, inside its interval, and permitted by the use owner now;
* ``produced_at`` not before the activation's ``effective_at``, any observation's capture or in
  the future.

The owning scope of an effect is its exact predicate version's registered owner
(``PredicateOwners``: never inferred from a subject). Nothing is registered or connected in the
shipped runtime, so the category has no handler and every assertion refuses.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from types import MappingProxyType
from typing import Any, Final, Protocol

from engine.canonical_commits import CommitRefusal, UseGate
from engine.canonical_content import (
    ContentContext,
    ContentItem,
    Judgement,
    NativeRef,
    NativeReferences,
)
from engine.codec import VersionRef
from engine.evaluation_design import instant_of
from engine.semantic_programs import EMISSION_KIND
from engine.semantic_rules import RuleRefusal, decode_c202, plain, same

from .check import (
    Act,
    Eligible,
    SemanticEligibility,
    asked,
    exact_record,
    instant,
    require_answer,
)
from .ports import Connection
from .records import EligibilityRefusal, Held, RefusalKind, answered
from .vocabulary import ASSERTION_KIND

CATEGORY: Final = "assertion_effects"
ACT: Final = "derive"
# The causes that say the source itself retracted or corrected: a retraction shows it.
SOURCE_CAUSES: Final = frozenset({"source_retraction", "source_declared_correction"})


class AssertionEvidence(Protocol):
    """The accepted native evidence and the accepted assertions, from their owners, read inside
    the caller's transaction at the change's base snapshot. ``None``: unknown."""

    def located(
        self, conn: Connection, locators: Sequence[Mapping[str, Any]], context: ContentContext
    ) -> bool | None:
        """Whether every D202 ``EvidenceLocator`` names an observation of its own accepted
        batch, at that exact locator, selector and representation digest."""
        ...

    def clock(
        self, conn: Connection, observation: Mapping[str, Any], context: ContentContext
    ) -> Mapping[str, Any] | None:
        """The capture clock the observation was recorded with."""
        ...

    def replaceable(
        self, conn: Connection, refs: Sequence[Mapping[str, Any]], context: ContentContext
    ) -> bool | None:
        """Whether every reference names an accepted, still effective assertion."""
        ...


class PredicateSignatures(Protocol):
    """The one ontology owner's signature check (``engine.ontology.check_proposal``)."""

    def conforms(self, realm: str, body: Mapping[str, Any]) -> bool | None:
        """Whether the assertion matches its registered active predicate (value or object type,
        subject type, grain, extent) or is permitted native evidence of it. ``None``: unknown."""
        ...


class PredicateOwners:
    """The immutable registered owning scope of each exact predicate version."""

    __slots__ = ("_owners",)

    def __init__(self, owners: Mapping[tuple[str, str], str]) -> None:
        self._owners = MappingProxyType(dict(owners))

    def owner(self, predicate: Mapping[str, Any]) -> str | None:
        return self._owners.get((str(predicate["id"]), str(predicate["version"])))


def _require(holds: bool, code: str, pointer: str, kind: RefusalKind = "invalid") -> None:
    if not holds:
        raise EligibilityRefusal(kind, code, pointer)


@dataclass(frozen=True, slots=True)
class AssertionEligibility:
    """The ``ContentHandler`` of ``assertion_effects`` (module docstring). ``realm`` and
    ``effect`` are the installer's: which realm this runtime serves, and which effect a promotion
    must allow for its program's assertions to be accepted."""

    handler: VersionRef
    eligibility: SemanticEligibility
    realm: str
    effect: str
    predicates: PredicateOwners
    signatures: PredicateSignatures
    use: UseGate
    native: NativeReferences
    evidence: AssertionEvidence
    category: str = CATEGORY

    def judge(
        self, conn: Connection, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        owners: dict[str, str] = {}
        judged: dict[str, Eligible] = {}
        for item in items:
            try:
                owners[item.key] = answered(
                    partial(self._item, conn, context, item, judged), "assertion_unjudged", "/"
                )
            except EligibilityRefusal as refusal:
                raise _commit(refusal, item.key) from None
        try:
            for held in judged.values():
                self.eligibility.confirm(conn, held, context.now)
        except EligibilityRefusal as refusal:
            raise _commit(refusal, "confirm") from None
        return Judgement(owners)

    def _item(
        self, conn: Connection, context: ContentContext, item: ContentItem,
        judged: dict[str, Eligible],
    ) -> str:  # fmt: skip
        try:
            body = decode_c202(plain(item.body), ASSERTION_KIND, "assertion_malformed")
        except RuleRefusal as refusal:
            raise EligibilityRefusal("invalid", refusal.code, refusal.pointer or "/") from None
        owner = self.predicates.owner(body["predicate"])
        if owner is None:
            raise EligibilityRefusal("unavailable", "predicate_owner_unregistered", "/predicate")
        held = self._activation(conn, context, body["activation_ref"], judged)
        self._lineage(context, body, held)
        _shape(body)
        conforms = answered(
            lambda: self.signatures.conforms(self.realm, plain(body)),
            "predicate_signature_unknown", "/predicate",
        )  # fmt: skip
        require_answer(conforms, "predicate_signature_unknown", "predicate_signature_mismatch",
                       "/predicate")  # fmt: skip
        self._evidence(conn, context, body)
        self._current_use(context, body, owner, held)
        _times(context, body, held)
        return owner

    def _activation(
        self, conn: Connection, context: ContentContext, ref: Mapping[str, Any],
        judged: dict[str, Eligible],
    ) -> Eligible:  # fmt: skip
        name = repr(sorted(ref.items()))
        found = judged.get(name)
        if found is None:
            # The effects' own scopes: the kernel locks and gates the read scopes itself.
            scopes = tuple(context.proposal.owning_scopes)
            act = Act(self.realm, context.tenant_id, scopes, self.effect, context.now)
            found = judged[name] = self.eligibility.require_current(conn, ref, act)
        return found

    def _lineage(self, context: ContentContext, body: Mapping[str, Any], held: Eligible) -> None:
        program = held.program
        _require(plain(body["program_ref"]) == plain(program["artifact"]),
                 "program_not_activated", "/program_ref", "stale")  # fmt: skip
        rule_ref = plain(body["emission_rule_ref"])
        _require(any(plain(r) == rule_ref for r in program["emission_rule_refs"]),
                 "emission_rule_not_in_program", "/emission_rule_ref", "stale")  # fmt: skip
        rule = asked(
            partial(
                self.eligibility.owners.emission_rule, self.realm, context.tenant_id, rule_ref
            ),
            Held, "emission_rule", "/emission_rule_ref",
        )  # fmt: skip
        pointer = "/emission_rule_ref"
        action = exact_record(rule, rule_ref, EMISSION_KIND, pointer, context.now)["action"]
        emitted = action.get("predicate_ref") or action.get("relation_ref")
        _require(emitted is not None and _names(emitted, body["predicate"]),
                 "predicate_not_emitted", "/predicate", "forbidden")  # fmt: skip
        _require(same(body["mapping_ref"], _version(program["source_profile_ref"])),
                 "mapping_not_activated", "/mapping_ref", "stale")  # fmt: skip
        self._join(body, held)
        model = body["rule_model_ref"]
        if program["deterministic"]:
            _require(model is None, "model_not_activated", "/rule_model_ref", "forbidden")
        else:
            activated = [_version(r) for r in program["model_program_refs"]]
            _require(model is not None and any(same(model, r) for r in activated),
                     "model_not_activated", "/rule_model_ref", "forbidden")  # fmt: skip

    def _join(self, body: Mapping[str, Any], held: Eligible) -> None:
        relating = [
            plain(j["artifact"])
            for j in held.joins
            if _names(j["relation_predicate_ref"], body["predicate"])
        ]
        named = body["approved_join_ref"]
        if relating:
            _require(plain(named) in relating, "join_not_activated",
                     "/approved_join_ref", "forbidden")  # fmt: skip
        else:
            _require(named is None, "join_not_activated", "/approved_join_ref", "forbidden")

    def _evidence(self, conn: Connection, context: ContentContext, body: Mapping[str, Any]) -> None:
        support, contrary = body["support"], body["contrary"]
        _require(not any(c in support for c in contrary), "evidence_both_ways", "/contrary")
        located = answered(
            lambda: self.evidence.located(conn, (*support, *contrary), context),
            "evidence_unknown", "/support",
        )  # fmt: skip
        require_answer(located, "evidence_unknown", "evidence_not_accepted", "/support")
        targets = {_native(r) for r in _subjects(body)}
        resolved = answered(
            lambda: self.native.resolve(
                conn, tuple(sorted(targets, key=lambda r: (r.kind, r.id))),
                scopes=tuple(s for s, _ in context.union.base_snapshot),
                base_snapshot=context.union.base_snapshot, tenant_id=context.tenant_id,
            ),
            "native_reference_unknown", "/subject",
        )  # fmt: skip
        _require(isinstance(resolved, frozenset), "native_reference_unknown", "/subject",
                 "unavailable")  # fmt: skip
        _require(targets <= resolved, "native_reference_unresolved", "/subject", "absent")
        if body["replaces"]:
            effective = answered(
                lambda: self.evidence.replaceable(conn, body["replaces"], context),
                "replaced_unknown", "/replaces",
            )  # fmt: skip
            require_answer(effective, "replaced_unknown", "replaced_not_effective", "/replaces")
        clocks = body["observation_clocks"]
        clocked = [_native(c["observation_ref"]) for c in clocks]
        observed = {_native(e["observation_ref"]) for e in (*support, *contrary)}
        _require(len(set(clocked)) == len(clocked) and observed <= set(clocked),
                 "observation_clock_missing", "/observation_clocks")  # fmt: skip
        for i, entry in enumerate(clocks):
            pointer = f"/observation_clocks/{i}"
            recorded = answered(
                partial(self.evidence.clock, conn, entry["observation_ref"], context),
                "observation_clock_unknown", pointer,
            )  # fmt: skip
            _require(isinstance(recorded, Mapping), "observation_clock_unknown", pointer,
                     "unavailable")  # fmt: skip
            _require(plain(recorded) == plain(entry["clock"]), "observation_clock_rewritten",
                     pointer, "forbidden")  # fmt: skip

    def _current_use(
        self, context: ContentContext, body: Mapping[str, Any], owner: str, held: Eligible
    ) -> None:
        pointer = "/current_policy_binding"
        binding = body["current_policy_binding"]
        evaluation = binding["f1_evaluation"]
        scope = evaluation["request_scope"]
        _require(binding["gate_act"] == scope["act"] == ACT, "use_act_mismatch",
                 f"{pointer}/gate_act", "forbidden")  # fmt: skip
        _require(evaluation["result"] == "permit", "use_denied", pointer, "forbidden")
        epoch = held.binding["policy_epoch"]  # the owning scope's, as the check just read it
        _require(binding["current_policy_epoch_at_gate"] == epoch == evaluation["policy_epoch"],
                 "policy_epoch_changed", pointer, "stale")  # fmt: skip
        now = instant_of(context.now)
        starts = [evaluation["evaluated_at"], scope["valid_from"]]
        ends = [t for t in (evaluation["valid_until"], scope["valid_until"]) if t is not None]
        current = all(instant(t, pointer) <= now for t in starts) and all(
            now < instant(t, pointer) for t in ends
        )
        _require(current, "use_expired", pointer, "stale")
        allowed = answered(
            lambda: self.use.judge(plain(binding), owner, context.tenant_id, context.now),
            "current_use_unknown", pointer,
        )  # fmt: skip
        require_answer(allowed, "current_use_unknown", "use_denied", pointer)


def _version(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The D202 ``VersionRef`` of a C202 ``ArtifactRef`` (which also carries a schema version)."""
    return {n: ref[n] for n in ("kind", "id", "version", "digest")}


def _names(ref: Mapping[str, Any], predicate: Mapping[str, Any]) -> bool:
    return bool(ref["id"] == predicate["id"] and ref["version"] == predicate["version"])


def _native(ref: Mapping[str, Any]) -> NativeRef:
    return NativeRef(str(ref["kind"]), str(ref["id"]))


def _subjects(body: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Every record the assertion is about, native or entity: its subject, its object and a
    native link's target. A link to a source resource names a version no connected owner resolves
    here, so it is refused instead of passing unread (D-SEM04E-4)."""
    inner = body["value"]["value"] if _inherited(body["value"]) else {}
    target = inner["target"] if inner.get("kind") == "EntityLinkValue" else None
    if target is not None and target["kind"] == "source_resource":
        raise EligibilityRefusal("unavailable", "resource_target_unresolved", "/value")
    return [r for r in (body["subject"], body["object"], target) if r is not None]


def _inherited(value: Mapping[str, Any] | None) -> bool:
    return value is not None and value["kind"] == "inherited_native"


def _shape(body: Mapping[str, Any]) -> None:
    present = (body["value"] is not None) + (body["object"] is not None)
    operation, cause = body["operation"], body["cause"]
    if operation == "retract":
        _require(present == 0, "retraction_with_value", "/value")
        _require(bool(body["support"]) or cause not in SOURCE_CAUSES, "support_missing", "/support")
    else:
        _require(present == 1, "assertion_value_not_one", "/value")
        _require(bool(body["support"]), "support_missing", "/support")
    replacing = operation in ("retract", "supersede")
    _require(replacing == bool(body["replaces"]), "replaces_mismatch", "/replaces")
    _require(not (replacing and cause == "initial"), "cause_mismatch", "/cause")


def _times(context: ContentContext, body: Mapping[str, Any], held: Eligible) -> None:
    produced = instant(body["produced_at"], "/produced_at")
    _require(produced <= instant_of(context.now), "produced_in_future", "/produced_at")
    effective = instant(held.binding["effective_at"], "/activation_ref")
    _require(effective <= produced, "produced_before_activation", "/produced_at", "forbidden")
    for i, entry in enumerate(body["observation_clocks"]):
        for bound in (entry["clock"]["lower"], entry["clock"]["upper"]):
            # A coarser bound (a day, a month) names no instant to compare; the evidence owner's
            # recorded clock already equals it exactly.
            if bound is not None and "T" in bound:
                pointer = f"/observation_clocks/{i}"
                _require(instant(bound, pointer) <= produced, "observed_after_produced", pointer)


def _commit(refusal: EligibilityRefusal, key: str) -> CommitRefusal:
    """The kernel's refusal of the whole change: the same code and disposition."""
    return CommitRefusal(refusal.code, refusal.kind, f"{key} {refusal.pointer}")
