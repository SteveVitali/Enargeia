"""The constraint checks of one relation plan, and the decision that follows from them (canonical
§12.5, 09 §6.1).

Every check compares what an owner says with the approved contract and the registered predicate; the
caller's own ``checks`` and ``decision`` are never read. The join is the interpreter's
(``join_frame``: cardinality over the whole frame, null never equal to null, no first match) and the
judgement of the pair the contract owner's (``judge_pair``). Nothing counts or scores.

A check says ``pass``, ``fail`` or ``unknown``. What nobody can say is unknown and never a pass. The
decision is

* ``contradicted`` when an observed fact speaks against the relation (``AGAINST``): authoritative
  keys that differ, times that exclude each other, a condition of the contract that is false;
* else ``candidate`` when another check fails: the pair is kept and nothing is promoted (09,
  RES-C07: "failure preserves candidate without canonical promotion");
* else ``abstained`` when a check is unknown;
* else ``supported``: the sources state the association under the contract. It is not verified, and
  it says nothing about identity.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from engine.interpreter import JoinedPair, JoinOutcome, RuntimeRefusal, join_frame
from engine.ontology import ResolvedPredicate, TypeSignature, endpoint_admits
from engine.semantic_proposals import KeyValue as ContractKey
from engine.semantic_proposals import PairCandidate, ProposalRefusal, judge_pair
from engine.semantic_rules import parse_selector, plain

from .records import (
    OBSERVATION,
    Checked,
    Decision,
    Doc,
    Operand,
    PairFacts,
    Verdict,
    extent_bounds,
    subject_name,
)

SIGNATURE: Final = "predicate_signature"
TYPES: Final = "endpoint_types"
GRAIN: Final = "operand_grain"
AUTHORITY: Final = "key_authority"
EQUALITY: Final = "key_equality"
CONDITIONS: Final = "contract_conditions"
FRAME: Final = "frame_complete"
CARDINALITY: Final = "cardinality"
EVIDENCE: Final = "required_evidence"
TIME: Final = "valid_time"
CODES: Final = (SIGNATURE, TYPES, GRAIN, AUTHORITY, EQUALITY, CONDITIONS, FRAME, CARDINALITY,
                EVIDENCE, TIME)  # fmt: skip
# A failure of one of these is an observed fact that speaks against the relation.
AGAINST: Final = frozenset({EQUALITY, CONDITIONS, TIME})
ONE: Final = "one"  # the registered cardinality of at most one value for a subject
POINT: Final = "point"
SPANS: Final = ("state_interval", "change_window")
_UNREAD: Final = "pair_facts_unknown"
Said = tuple[Verdict, str]
Types = Callable[[str, str], TypeSignature | None]  # the active registered types


def judge(
    plan: Doc, contract: Doc, policies: Mapping[str, Doc], predicate: ResolvedPredicate | None,
    types: Types, facts: PairFacts, selectors: Sequence[Doc] = (),
) -> Checked:  # fmt: skip
    """The checks of ``plan``, in the order of ``CODES``. ``policies``: the bodies of the null,
    ambiguity and valid-extent rules of the ``contract``; ``selectors``: of its evidence rules."""
    _require_exact(plan, contract, facts)
    outcome = _frame(contract, policies, facts)
    pair = _held(outcome, facts)
    refused = frozenset(_judged(contract, facts, pair))
    said: dict[str, Said] = {
        SIGNATURE: _signature(plan, predicate),
        TYPES: _types(plan, predicate, types, facts, refused),
        GRAIN: _grain(contract, facts),
        AUTHORITY: _authority(facts, refused),
        EQUALITY: _equality(facts, refused),
        CONDITIONS: _stated(facts.conditions, "every condition of the contract holds",
                            "a condition of the contract does not hold",
                            "nobody can say whether the contract's conditions hold"),
        FRAME: _stated(facts.complete or None, "the whole frame was seen", "",
                       "the frame may lack records, so another match may be missing"),
        CARDINALITY: _cardinality(outcome, pair, predicate),
        EVIDENCE: _evidence(plan, contract, facts, selectors),
        TIME: _time(plan, policies["extent"], predicate, refused, facts),
    }  # fmt: skip
    cited = _cited(plan, contract)
    checks = tuple(
        {"code": code, "verdict": said[code][0], "evidence_refs": cited[code],
         "reason": said[code][1]}
        for code in CODES
    )  # fmt: skip
    return Checked(checks, decide({code: said[code][0] for code in CODES}))


def decide(verdicts: Mapping[str, Verdict]) -> Decision:
    """What follows from the verdicts (module docstring)."""
    failed = {code for code, verdict in verdicts.items() if verdict == "fail"}
    if failed & AGAINST:
        return "contradicted"
    if failed:
        return "candidate"
    return "supported" if set(verdicts.values()) == {"pass"} else "abstained"


def _cited(plan: Doc, contract: Doc) -> dict[str, list[dict[str, Any]]]:
    """What each check rests on: the contract, or the evidence that the plan names."""
    exact = {k: contract["artifact"][k] for k in ("kind", "id", "version", "digest")}
    named = [dict(ref) for ref in plan["evidence_refs"]]
    observed = {AUTHORITY, EQUALITY, CONDITIONS, EVIDENCE, TIME}
    return {code: [exact, *(named if code in observed else ())] for code in CODES}


# --- what was observed --------------------------------------------------------------------------


def _require_exact(plan: Doc, contract: Doc, facts: PairFacts) -> None:
    """Facts about another pair, or with another number of keys, say nothing about this one. Nor
    does an owner who states one type of a subject and another of the same subject's record."""
    for side, operand, frame in (("left", facts.left, facts.lefts),
                                 ("right", facts.right, facts.rights)):  # fmt: skip
        name = subject_name(plan[side])
        keys = tuple(key.value for key in operand.keys)
        exact = (
            subject_name(operand.subject) == name
            and _typed(operand)
            and len(keys) == len(contract["key_pairs"])
            and any((record.subject, record.key) == (name, keys) for record in frame)
            and all(len(record.key) == len(keys) for record in frame)
        )
        if not exact:
            raise ProposalRefusal("unavailable", _UNREAD, f"/{side}")


def _typed(operand: Operand) -> bool:
    stated = operand.subject.get("type")
    own = {"id": operand.type_id, "version": operand.type_version}
    return stated is None or plain(stated) == own


def _frame(contract: Doc, policies: Mapping[str, Doc], facts: PairFacts) -> JoinOutcome:
    try:
        return join_frame(
            facts.lefts, facts.rights, cardinality=contract["cardinality"],
            missing_key=policies["null"]["missing_key"],
            multiple_matches=policies["ambiguity"]["multiple_matches"],
        )  # fmt: skip
    except RuntimeRefusal:  # a repeated record: the frame is faulty
        raise ProposalRefusal("unavailable", _UNREAD, "/join_contract_ref") from None


def _held(outcome: JoinOutcome, facts: PairFacts) -> JoinedPair | None:
    names = subject_name(facts.left.subject), subject_name(facts.right.subject)
    pairs = (*outcome.supported, *outcome.candidates)
    return next((p for p in pairs if (p.left, p.right) == names), None)


def _judged(contract: Doc, facts: PairFacts, pair: JoinedPair | None) -> Sequence[str]:
    counts = (1, 1) if pair is None else (pair.rights_for_left, pair.lefts_for_right)
    left, right = facts.left, facts.right
    candidate = PairCandidate(
        _keys(left), _keys(right), _word(left), _word(right), facts.temporal, *counts
    )
    return judge_pair(contract, candidate).refusals


def _keys(operand: Operand) -> tuple[ContractKey, ...]:
    return tuple(ContractKey(key.value, key.namespace, key.issuer) for key in operand.keys)


def _word(operand: Operand) -> str:
    """The contract names a type by its own word, the registry as ``<module>/<type>``."""
    return operand.type_id.rpartition("/")[2]


# --- the checks ---------------------------------------------------------------------------------


def _stated(said: bool | None, holds: str, fails: str, unknown: str) -> Said:
    if said is None:
        return "unknown", unknown
    return ("pass", holds) if said else ("fail", fails)


def _signature(plan: Doc, predicate: ResolvedPredicate | None) -> Said:
    if predicate is None:
        return "fail", "the predicate is not registered"
    return _stated(predicate.active, "the contract's own predicate is registered and active",
                   "the module version of the predicate is not active", "")  # fmt: skip


def _types(
    plan: Doc, predicate: ResolvedPredicate | None, types: Types, facts: PairFacts,
    refused: frozenset[str],
) -> Said:  # fmt: skip
    if predicate is None:
        return "unknown", "no registered signature states the types"
    for side, operand in (("left", facts.left), ("right", facts.right)):
        if dict(operand.subject) != dict(plan[side]):
            return "fail", f"the plan states the {side} subject otherwise than its owner"
    if "endpoint_type_not_allowed" in refused:
        return "fail", "the contract does not allow the type of a subject"
    signature = predicate.predicate
    left, right = facts.left, facts.right
    subject = signature.subject_type_ref
    if not endpoint_admits(predicate, subject, left.type_id, left.type_version, types):
        return "fail", "the left subject is not of the predicate's subject type"
    target = signature.object_type_ref
    if target is None:
        named = (right.type_id, right.type_version)
        if types(*named) is None and named not in predicate.pinned_types:
            return "fail", "the type of the right subject is not registered"
        if plan["right"]["kind"] != "source_record":
            return "fail", "the predicate relates no entity"
        return "pass", "the contract allows both types, and the registry states the subject's"
    if plan["right"]["kind"] != "entity":
        return "fail", "the predicate's object is an entity, and a source record is none"
    if not endpoint_admits(predicate, target, right.type_id, right.type_version, types):
        return "fail", "the right subject is not of the predicate's object type"
    return "pass", "both types are those of the predicate and of the contract, in this direction"


def _grain(contract: Doc, facts: PairFacts) -> Said:
    grains = (facts.left.grain, facts.right.grain)
    return _stated(grains == (contract["left_grain"], contract["right_grain"]),
                   "both subjects are at the contract's grain",
                   "a subject is at another grain than the contract's", "")  # fmt: skip


def _authority(facts: PairFacts, refused: frozenset[str]) -> Said:
    bases = {key.basis for operand in (facts.left, facts.right) for key in operand.keys}
    if "approximate" in bases:
        return "fail", "an approximate name or address is a candidate, never an equality"
    if "reused" in bases:
        return "fail", "the issuer uses the key again, so it does not identify"
    if "key_authority_differs" in refused:
        return "fail", "a key is of another namespace or issuer than the contract's"
    if "unknown" in bases:
        return "unknown", "nobody can say whether the key identifies"
    return "pass", "every key is authoritative, in the contract's namespace, by its issuer"


def _equality(facts: PairFacts, refused: frozenset[str]) -> Said:
    if "null_key_equality" in refused:
        return "unknown", "a part of a key is missing, and a missing key equals nothing"
    identifies = _authority(facts, refused)[0] == "pass"
    if "key_value_differs" in refused:
        if identifies:
            return "fail", "the two records state different keys"
        return "unknown", "the keys differ, but they do not identify"
    return "pass", "every part of the key is equal on both sides"


def _cardinality(
    outcome: JoinOutcome, pair: JoinedPair | None, predicate: ResolvedPredicate | None
) -> Said:
    """The contract's cardinality is the join's. The registered ``one`` is the ontology owner's
    (``check_batch``): "under a ``one`` predicate, one extraction never asserts two different
    values for one subject". Here it is one frame that matches the left subject twice."""
    one = predicate is not None and predicate.predicate.cardinality == ONE
    if one and pair is not None and pair.rights_for_left > 1:
        return "fail", "the predicate takes one value for a subject, and the frame gives it more"
    if outcome.abstained:
        return "unknown", "a record of the frame has no whole key, and the null rule abstains"
    if pair in outcome.supported:
        return "pass", "the whole frame keeps the contract's cardinality for this pair"
    if pair is not None:
        return "fail", "a subject matches more records than the contract allows; none is chosen"
    return "unknown", "the frame does not hold this pair, or its ambiguity rule abstains"


def _evidence(
    plan: Doc, contract: Doc, facts: PairFacts, selectors: Sequence[Doc]
) -> Said:  # fmt: skip
    named = {ref["id"] for ref in plan["evidence_refs"] if ref["kind"] == OBSERVATION}
    left, right = facts.left.evidence, facts.right.evidence
    if not named <= left | right:
        return "fail", "an observation that the plan names does not state a key of this pair"
    if not (named & left and named & right):
        return "fail", "the plan names no observation that states one subject's key"
    effect = plan["effect"]
    if effect is not None and effect["contrary"]:
        return "unknown", "the effect cites evidence against the relation, and that is no support"
    sides = {contract["left_alias"]: left, contract["right_alias"]: right}
    if effect is not None and not all(_located(effect, rule, sides) for rule in selectors):
        return "fail", "the effect locates no cell that an evidence rule of the contract names"
    return "pass", "the key of each subject is stated by an observation of the plan"


def _located(effect: Doc, rule: Doc, sides: Mapping[str, frozenset[str]]) -> bool:
    """Whether the support locates each cell of an evidence rule in an observation of its side."""
    stating = sides.get(rule["observation_alias"], frozenset())
    held = {s["selector"] for s in effect["support"] if s["observation_ref"]["id"] in stating}
    return {parse_selector(c, "/").target for c in rule["cell_or_region_selectors"]} <= held


def _time(
    plan: Doc, rule: Doc, predicate: ResolvedPredicate | None, refused: frozenset[str],
    facts: PairFacts,
) -> Said:  # fmt: skip
    if "time_not_compatible" in refused:
        return "fail", "the two records are known to share no time"
    if facts.extent is None:
        return "unknown", "nobody can say which valid time the contract's rule gives this pair"
    if extent_bounds(facts.extent) != extent_bounds(plan["valid_extent"]):
        return "fail", "the contract's rule gives this pair another valid time than the plan states"
    shape = plan["valid_extent"]["shape"]
    if not _reviewed(rule, shape):
        return "unknown", "the contract's rule gives no valid time of this shape"
    if predicate is None or shape != predicate.predicate.temporal_mode:
        return "unknown", "the predicate is not registered for a valid time of this shape"
    if "time_unknown" in refused:
        return "unknown", "nobody can say whether the two records share a time"
    return "pass", "the contract's rule gives exactly this time, and the predicate allows its shape"


def _reviewed(rule: Doc, shape: str) -> bool:
    """Whether the contract's extent rule gives a time of this shape: the kind it states itself
    (the member that the kernel reads), where one field can only give a point, and two a span."""
    kind = rule["extent"]["kind"]
    fields = sum(rule[end] is not None for end in ("start_selector", "end_selector"))
    return shape == kind and (not fields or kind in ((POINT,) if fields == 1 else SPANS))


__all__ = ["AGAINST", "CODES", "decide", "judge"]
