"""Join frame semantics: exact scoped keys, null policy, cardinality over the whole eligible
frame, ambiguity and witness multiplicity (C202 ``ApprovedJoinContract`` with its null, ambiguity
and multiplicity policy rules).

A record with a missing key component never joins (null never equals null): it is excluded with
its reason, or the whole join abstains under ``abstain``. Keys match only exactly, component by
component. Cardinality is checked across the whole declared frame, never per arrival or per key
group: a subject's partners are counted over every key group it joins in (a left named under two
keys that match two rights has two). A key group holding a pair whose subject breaks a declared
one-side uniqueness keeps its pairs as candidates (``retain_candidates``) or is dropped and
abstained (``abstain``): the declared ``multiple_matches`` policy, never a first match and never
a refusal of the whole join. ``rights_for_left``/``lefts_for_right`` are those frame-wide counts.
Matching keys alone do not satisfy the relation: each supported pair still passes the per-pair
guard of the contract owner (time, authority and endpoint checks) before any emission, with the
frame counts computed here. A pair matched under several keys is one pair: supported once when
any key group that holds it supports it (and then never also a candidate), else retained once as a
candidate (ADR-202 §2, a reading routed to D-RES01A-2). A side that repeats a record (the same
subject and key) is refused (``join_record_repeated``): a duplicate witness is a faulty frame,
not a multiple match, so it never counts twice (a reading routed to D-RES01A-2, ADR-198 §6).
Witnesses deduplicate only by their declared witness keys, compared by their canonical encoding
(member order never matters).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.codec import CodecError, encode
from engine.semantic_rules import plain

from .frame import require_tree
from .records import RuntimeRefusal

# Whether a left may match many rights, and a right many lefts.
FAN_OUT: Final = {
    "one_one": (False, False),
    "one_many": (True, False),
    "many_one": (False, True),
    "many_many": (True, True),
}


@dataclass(frozen=True, slots=True)
class JoinRecord:
    """One eligible record of a side: its witness identity and its ordered scoped key
    components (``None``: the component is missing)."""

    subject: str
    key: tuple[str | None, ...]


@dataclass(frozen=True, slots=True)
class JoinedPair:
    left: str
    right: str
    rights_for_left: int
    lefts_for_right: int


@dataclass(frozen=True, slots=True)
class JoinOutcome:
    """Supported pairs, retained candidate pairs, excluded records (with reasons) and abstained
    key groups, each in bytewise UTF-8 order; ``abstained`` when the whole join abstained."""

    supported: tuple[JoinedPair, ...]
    candidates: tuple[JoinedPair, ...]
    excluded: tuple[tuple[str, str], ...]
    abstained_groups: int
    abstained: bool = False


def _order(text: str) -> bytes:
    return text.encode("utf-8")


def join_frame(
    left: Sequence[JoinRecord],
    right: Sequence[JoinRecord],
    *,
    cardinality: str,
    missing_key: str,
    multiple_matches: str,
) -> JoinOutcome:
    """The join of two eligible frames (module docstring)."""
    fan_out = FAN_OUT[cardinality]
    excluded: list[tuple[str, str]] = []
    groups: dict[tuple[str, ...], tuple[list[str], list[str]]] = {}
    for side, records in ((0, left), (1, right)):
        seen: set[tuple[str, tuple[str | None, ...]]] = set()
        for record in records:
            if (record.subject, record.key) in seen:
                raise RuntimeRefusal("invalid", "join_record_repeated", f"/{side}")
            seen.add((record.subject, record.key))
            if any(component is None for component in record.key):
                excluded.append((record.subject, "missing_key"))
                continue
            key = tuple(c for c in record.key if c is not None)
            groups.setdefault(key, ([], []))[side].append(record.subject)
    if excluded and missing_key == "abstain":
        return JoinOutcome((), (), tuple(sorted(excluded, key=lambda e: _order(e[0]))), 0, True)
    # each subject's distinct partners across the whole frame (every key group it joins in)
    partners: tuple[dict[str, set[str]], dict[str, set[str]]] = ({}, {})
    matched = [(lefts, rights) for lefts, rights in groups.values() if lefts and rights]
    for lefts, rights in matched:
        for a in lefts:
            partners[0].setdefault(a, set()).update(rights)
        for b in rights:
            partners[1].setdefault(b, set()).update(lefts)
    # each pair once, however many key groups it matches in (re-review round 2 MINOR-B); a pair's
    # counts are frame-wide, so every group that holds it holds the same pair
    supported: dict[tuple[str, str], JoinedPair] = {}
    candidates: dict[tuple[str, str], JoinedPair] = {}
    abstained = 0
    for lefts, rights in matched:
        pairs = [
            JoinedPair(a, b, len(partners[0][a]), len(partners[1][b]))
            for a in sorted(lefts, key=_order)
            for b in sorted(rights, key=_order)
        ]
        violated = any(
            (p.rights_for_left > 1 and not fan_out[0]) or (p.lefts_for_right > 1 and not fan_out[1])
            for p in pairs
        )
        if not violated:
            supported.update(((p.left, p.right), p) for p in pairs)
        elif multiple_matches == "retain_candidates":
            candidates.update(((p.left, p.right), p) for p in pairs)
        else:
            abstained += 1
    # a pair some key group supports is supported, never also a candidate (ADR-202 §2)
    retained = [p for pair, p in candidates.items() if pair not in supported]
    by_pair = lambda p: (_order(p.left), _order(p.right))  # noqa: E731
    return JoinOutcome(
        tuple(sorted(supported.values(), key=by_pair)),
        tuple(sorted(retained, key=by_pair)),
        tuple(sorted(excluded, key=lambda e: _order(e[0]))),
        abstained,
    )


def deduplicate_witnesses(
    witnesses: Sequence[Mapping[str, Any]], keys: Sequence[str]
) -> tuple[Mapping[str, Any], ...]:
    """Witnesses with one kept per value of exactly the declared witness keys (first in the
    given declared order); a witness missing a declared key, or whose key value is no bounded
    JSON tree (``frame.require_tree``: a cycle, too deep, or too large once copied), is kept
    apart, never merged, and never copied (re-review round 3 NIT-5, ADR-205 §3)."""
    seen: set[tuple[bytes, ...]] = set()
    kept: list[Mapping[str, Any]] = []
    for witness in witnesses:
        if any(k not in witness or witness[k] is None for k in keys):
            kept.append(witness)
            continue
        try:
            for k in keys:
                require_tree(witness[k], "witness_not_json", "")
            identity = tuple(encode(plain(witness[k])) for k in keys)
        except (CodecError, RuntimeRefusal, TypeError, ValueError):
            kept.append(witness)  # no canonical value: kept apart, never merged
            continue
        if identity not in seen:
            seen.add(identity)
            kept.append(witness)
    return tuple(kept)
