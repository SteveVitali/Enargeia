"""The per-pair guard of an approved join contract: what a contract never answers.

An ``ApprovedJoinContract`` reviews relation-schema admissibility only, never actual pair truth
(C202 §22: "key, time, authority, predicate endpoint type, null, ambiguity, multiplicity and
support checks run per pair"). ``judge_pair`` is the pure check a later executor runs for each
candidate pair it has already observed (SEM02B/RES01B; D-SEM01C-4): it reads no data, executes no
join and never makes a pair true. Each shortcut is refused by name (AC2):

* a null or missing key value on either side never equals anything, another null included
  (``null_key_equality``; C202 §23 "no null-key equality shortcut"), and two present values pair
  only when equal under the contract's comparison: each value is what the executor observed after
  the pair's ``key_rule_ref`` (the comparison is then exact equality: ``key_value_differs``);
* more than one candidate on the side the cardinality bounds to one is ``ambiguous_candidates``
  (never the first match: the ambiguity policy's ``auto_select_first`` is false), and a fan-out
  the cardinality forbids is ``cardinality_exceeded``; a match count below one is
  ``match_count_invalid`` and a cardinality outside the contract's closed set is
  ``cardinality_not_admissible`` (fail closed, never an error);
* the temporal relation is a word of a closed vocabulary (``TEMPORAL_COMPATIBLE``): an unknown
  relation abstains (``time_unknown``; no unknown-to-false) and any other word is refused
  (``time_not_compatible``), never passed;
* a key whose namespace or issuer is not the contract's is ``key_authority_differs``;
* an endpoint type outside the contract's allowed types is ``endpoint_type_not_allowed``.

An admissible pair is only *admissible for the per-pair checks*: its truth still needs the
executor's evidence (``pair_truth_not_established`` is always reported).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

PAIR_TRUTH: Final = "pair_truth_not_established"
# The temporal relations an executor may report that admit a pair (``UNKNOWN_TIME`` abstains).
TEMPORAL_COMPATIBLE: Final = frozenset({"same_snapshot", "overlapping", "as_of_match"})
UNKNOWN_TIME: Final = "unknown"
# Cardinality -> (left may match many rights, right may be matched by many lefts).
_FAN_OUT: Final = {
    "one_one": (False, False),
    "one_many": (True, False),
    "many_one": (False, True),
    "many_many": (True, True),
}


@dataclass(frozen=True, slots=True)
class KeyValue:
    """One observed key component: its value (``None``: null or missing), namespace, issuer."""

    value: str | None
    namespace: str
    issuer: str


@dataclass(frozen=True, slots=True)
class PairCandidate:
    """A candidate pair as an executor observed it, never a claim that it holds."""

    left_keys: tuple[KeyValue, ...]
    right_keys: tuple[KeyValue, ...]
    left_type: str
    right_type: str
    # ``same_snapshot``, ``overlapping``, ``as_of_match`` or ``unknown``: what the executor found.
    temporal: str
    # How many rights this left matched and how many lefts this right was matched by.
    rights_for_left: int
    lefts_for_right: int


@dataclass(frozen=True, slots=True)
class PairJudgement:
    admissible: bool
    refusals: tuple[str, ...]
    notes: tuple[str, ...] = (PAIR_TRUTH,)


def judge_pair(contract: Mapping[str, Any], pair: PairCandidate) -> PairJudgement:
    """The per-pair shortcut guard (module docstring) over a recorded contract body."""
    refusals: list[str] = []
    pairs: Sequence[Mapping[str, Any]] = contract["key_pairs"]
    if len(pair.left_keys) != len(pairs) or len(pair.right_keys) != len(pairs):
        refusals.append("key_arity_differs")
    for spec, left, right in zip(pairs, pair.left_keys, pair.right_keys, strict=False):
        if left.value is None or right.value is None:
            refusals.append("null_key_equality")
        elif left.value != right.value:
            refusals.append("key_value_differs")
        for key in (left, right):
            if (key.namespace, key.issuer) != (spec["namespace"], spec["issuer"]):
                refusals.append("key_authority_differs")
    counts = (pair.rights_for_left, pair.lefts_for_right)
    if any(type(c) is not int or c < 1 for c in counts):
        refusals.append("match_count_invalid")
    fan_out = _FAN_OUT.get(str(contract["cardinality"]))
    if fan_out is None:
        refusals.append("cardinality_not_admissible")
    else:
        if type(pair.rights_for_left) is int and pair.rights_for_left > 1 and not fan_out[0]:
            refusals.append("ambiguous_candidates")
        if type(pair.lefts_for_right) is int and pair.lefts_for_right > 1 and not fan_out[1]:
            refusals.append("cardinality_exceeded")
    if pair.temporal == UNKNOWN_TIME:
        refusals.append("time_unknown")
    elif type(pair.temporal) is not str or pair.temporal not in TEMPORAL_COMPATIBLE:
        refusals.append("time_not_compatible")
    if pair.left_type not in contract["allowed_subject_types"]:
        refusals.append("endpoint_type_not_allowed")
    if pair.right_type not in contract["allowed_target_types"]:
        refusals.append("endpoint_type_not_allowed")
    found = tuple(dict.fromkeys(refusals))
    return PairJudgement(not found, found)
