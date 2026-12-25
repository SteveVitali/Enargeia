"""The per-pair guard of an approved join contract: what a contract never answers.

An ``ApprovedJoinContract`` reviews relation-schema admissibility only, never actual pair truth
(C202 §22: "key, time, authority, predicate endpoint type, null, ambiguity, multiplicity and
support checks run per pair"). ``judge_pair`` is the pure check a later executor runs for each
candidate pair it has already observed (SEM02B/RES01B; D-SEM01C-4): it reads no data, executes no
join and never makes a pair true. Each shortcut is refused by name (AC2):

* a null or missing key value on either side never equals anything, another null included
  (``null_key_equality``; C202 §23 "no null-key equality shortcut");
* more than one candidate on the side the cardinality bounds to one is ``ambiguous_candidates``
  (never the first match: the ambiguity policy's ``auto_select_first`` is false), and a fan-out
  the cardinality forbids is ``cardinality_exceeded``;
* an unknown temporal relation abstains (``time_unknown``; no unknown-to-false);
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
        for key in (left, right):
            if (key.namespace, key.issuer) != (spec["namespace"], spec["issuer"]):
                refusals.append("key_authority_differs")
    left_many, right_many = _FAN_OUT[str(contract["cardinality"])]
    if pair.rights_for_left > 1 and not left_many:
        refusals.append("ambiguous_candidates")
    if pair.lefts_for_right > 1 and not right_many:
        refusals.append("cardinality_exceeded")
    if pair.temporal == "unknown":
        refusals.append("time_unknown")
    if pair.left_type not in contract["allowed_subject_types"]:
        refusals.append("endpoint_type_not_allowed")
    if pair.right_type not in contract["allowed_target_types"]:
        refusals.append("endpoint_type_not_allowed")
    found = tuple(dict.fromkeys(refusals))
    return PairJudgement(not found, found)
