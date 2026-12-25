"""Join frame semantics: exact scoped keys, null policy, cardinality over the whole eligible
frame, ambiguity and witness multiplicity (C202 ``ApprovedJoinContract`` with its null, ambiguity
and multiplicity policy rules).

A record with a missing key component never joins (null never equals null): it is excluded with
its reason, or the whole join abstains under ``abstain``. Keys match only exactly, component by
component. Cardinality is checked across the whole declared frame, never per arrival: when a key
group violates a declared one-side uniqueness its pairs are kept as candidates
(``retain_candidates``) or dropped with the group abstained (``abstain``); never a first match.
Matching keys alone do not satisfy the relation: each supported pair still passes the per-pair
guard of the contract owner (time, authority and endpoint checks) before any emission, with the
frame counts computed here. A side that repeats a record (the same subject and key), or under
``one_one`` names one subject twice, is refused (``join_record_repeated``,
``join_subject_repeated``): a repeated witness never counts twice nor breaks a one-side uniqueness.
Witnesses deduplicate only by their declared witness keys, compared by their canonical encoding
(member order never matters).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.codec import CodecError, encode
from engine.semantic_rules import plain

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
        subjects: set[str] = set()
        for record in records:
            if (record.subject, record.key) in seen:
                raise RuntimeRefusal("invalid", "join_record_repeated", f"/{side}")
            if cardinality == "one_one" and record.subject in subjects:
                raise RuntimeRefusal("invalid", "join_subject_repeated", f"/{side}")
            seen.add((record.subject, record.key))
            subjects.add(record.subject)
            if any(component is None for component in record.key):
                excluded.append((record.subject, "missing_key"))
                continue
            key = tuple(c for c in record.key if c is not None)
            groups.setdefault(key, ([], []))[side].append(record.subject)
    if excluded and missing_key == "abstain":
        return JoinOutcome((), (), tuple(sorted(excluded, key=lambda e: _order(e[0]))), 0, True)
    supported: list[JoinedPair] = []
    candidates: list[JoinedPair] = []
    abstained = 0
    for lefts, rights in groups.values():
        if not lefts or not rights:
            continue
        pairs = [
            JoinedPair(a, b, len(rights), len(lefts))
            for a in sorted(lefts, key=_order)
            for b in sorted(rights, key=_order)
        ]
        violated = (len(rights) > 1 and not fan_out[0]) or (len(lefts) > 1 and not fan_out[1])
        if not violated:
            supported.extend(pairs)
        elif multiple_matches == "retain_candidates":
            candidates.extend(pairs)
        else:
            abstained += 1
    by_pair = lambda p: (_order(p.left), _order(p.right))  # noqa: E731
    return JoinOutcome(
        tuple(sorted(supported, key=by_pair)),
        tuple(sorted(candidates, key=by_pair)),
        tuple(sorted(excluded, key=lambda e: _order(e[0]))),
        abstained,
    )


def deduplicate_witnesses(
    witnesses: Sequence[Mapping[str, Any]], keys: Sequence[str]
) -> tuple[Mapping[str, Any], ...]:
    """Witnesses with one kept per value of exactly the declared witness keys (first in the
    given declared order); a witness missing a declared key is kept apart, never merged."""
    seen: set[tuple[bytes, ...]] = set()
    kept: list[Mapping[str, Any]] = []
    for witness in witnesses:
        if any(k not in witness or witness[k] is None for k in keys):
            kept.append(witness)
            continue
        try:
            identity = tuple(encode(plain(witness[k])) for k in keys)
        except (CodecError, TypeError, ValueError):
            kept.append(witness)  # no canonical value: kept apart, never merged
            continue
        if identity not in seen:
            seen.add(identity)
            kept.append(witness)
    return tuple(kept)
