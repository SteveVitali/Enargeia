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

from .records import OBSERVATION, Checked, Decision, Doc, Operand, PairFacts, Verdict, subject_name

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
NO_EXTENT: Final = "unknown"  # the mode of a valid-extent rule that asserts none
_UNREAD: Final = "pair_facts_unknown"
Said = tuple[Verdict, str]
Types = Callable[[str, str], TypeSignature | None]  # the active registered types


def judge(
    plan: Doc, contract: Doc, policies: Mapping[str, Doc], predicate: ResolvedPredicate | None,
    types: Types, facts: PairFacts,
) -> Checked:  # fmt: skip
    """The checks of ``plan``, in the order of ``CODES``. ``policies``: the bodies of the null,
    ambiguity and valid-extent rules of the ``contract``."""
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
        CARDINALITY: _cardinality(outcome, pair),
        EVIDENCE: _evidence(plan, facts),
        TIME: _time(plan, policies, predicate, refused),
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
    """Facts about another pair, or with another number of keys, say nothing about this one."""
    for side, operand, frame in (("left", facts.left, facts.lefts),
                                 ("right", facts.right, facts.rights)):  # fmt: skip
        name = subject_name(plan[side])
        keys = tuple(key.value for key in operand.keys)
        exact = (
            subject_name(operand.subject) == name
            and len(keys) == len(contract["key_pairs"])
            and any((record.subject, record.key) == (name, keys) for record in frame)
            and all(len(record.key) == len(keys) for record in frame)
        )
        if not exact:
            raise ProposalRefusal("unavailable", _UNREAD, f"/{side}")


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


def _cardinality(outcome: JoinOutcome, pair: JoinedPair | None) -> Said:
    if outcome.abstained:
        return "unknown", "a record of the frame has no whole key, and the null rule abstains"
    if pair in outcome.supported:
        return "pass", "the whole frame keeps the contract's cardinality for this pair"
    if pair is not None:
        return "fail", "a subject matches more records than the contract allows; none is chosen"
    return "unknown", "the frame does not hold this pair, or its ambiguity rule abstains"


def _evidence(plan: Doc, facts: PairFacts) -> Said:
    named = {ref["id"] for ref in plan["evidence_refs"] if ref["kind"] == OBSERVATION}
    if not named <= facts.left.evidence | facts.right.evidence:
        return "fail", "an observation that the plan names does not state a key of this pair"
    both = named & facts.left.evidence and named & facts.right.evidence
    return _stated(bool(both), "the key of each subject is stated by an observation of the plan",
                   "the plan names no observation that states one subject's key", "")  # fmt: skip


def _time(
    plan: Doc, policies: Mapping[str, Doc], predicate: ResolvedPredicate | None,
    refused: frozenset[str],
) -> Said:  # fmt: skip
    if "time_not_compatible" in refused:
        return "fail", "the two records are known to share no time"
    shape = plan["valid_extent"]["shape"]
    if policies["extent"]["mode"] == NO_EXTENT and shape != NO_EXTENT:
        return "unknown", "the contract's rule asserts no valid time, so this one was not reviewed"
    if predicate is None or shape != predicate.predicate.temporal_mode:
        return "unknown", "the predicate is not registered for a valid time of this shape"
    if "time_unknown" in refused:
        return "unknown", "nobody can say whether the two records share a time"
    return "pass", "the two records share a time, and the predicate allows this shape"


__all__ = ["AGAINST", "CODES", "decide", "judge"]
