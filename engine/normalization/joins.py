"""One approved join over the admitted records of its two sides.

The frame semantics are the interpreter's (``join_frame``: null never joins null, cardinality over
the whole frame, no first match) and the per-pair guard the contract owner's (``judge_pair``: key
authority, time, endpoint types, counts), asked for every pair the frame supports. Here: the
records of each side, the contract's conditions, the time two captures share and the
witness grain. Several observations of one occurrence that state the same key are one join record
and all its witnesses; an occurrence is never counted twice because it was observed twice.

A frame that is not whole (an observation withheld, a batch member the request left out, a batch
that is itself partial) can hide a second match, so the join abstains whole. An observation that
can support no pair (corrected since, or of a conflicting, missing or unresolved native key) still
counts as a match, so it can break a cardinality but never satisfy one. A corrected capture is no
witness: a pair stands or falls by the other captures of its two records. One without a whole key
is left out when its record has a current capture, and named: it says nothing about any match.

Every record and pair that gives no relation leaves its own trace: a pair names both its records,
a record without a counterpart or a key is named on either side, as are a corrected capture and an
occurrence whose captures state different keys. Each trace names cells of its own records only: the
missing ones for a missing key, else the side's whole key. Pairs that are one relation by the
contract's witness grain stay together, in order: which of them states it is known only once one is
stated.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from engine.codec import escape
from engine.interpreter import (
    AdmittedRecord,
    BoundExpression,
    ExecutionFrame,
    Interpreter,
    JoinOutcome,
    JoinRecord,
    execution_frame,
    join_frame,
)
from engine.semantic_proposals import UNKNOWN_TIME, KeyValue, PairCandidate, judge_pair
from engine.semantic_rules import parse_selector, plain

from .admission import Admitted
from .documents import stated_instant
from .ports import ExecutionFacts, ExecutionRules
from .records import Doc, NormalizationRefusal, document, known, require, texts

PAIR_UNSUPPORTED = "join_pair_unsupported"  # the trace of every pair that is no relation
# why a pair without a current capture on both sides is none; which record was corrected is said of
# that record, never of its counterpart
PAIR_SUPERSEDED = "pair_witness_superseded"
WITNESS_SUPERSEDED = "join_witness_superseded"  # the trace of a capture left out of its pairs
KEY_DIFFERS = "join_key_stated_differently"
KEYS_DIFFER = "captures of one record state different keys"
DISJOINT = "disjoint"  # no word of the contract owner's compatible vocabulary
# The one clock two captures are compared by, as the landed writers of native observations state
# it: the instants the source was actually read at, both bounds included.
CAPTURE_ROLE, CAPTURE_PRECISION = "actual_capture_interval", "instant"
Key = tuple[str | None, ...]


@dataclass(frozen=True, slots=True)
class Side:
    alias: str
    items: tuple[Admitted, ...]
    key: tuple[str, ...]  # the cell of each part of the key on this side, as the contract has them


@dataclass(frozen=True, slots=True)
class Witnessed:
    """One pair of occurrences with every observation that witnesses it."""

    left: tuple[Admitted, ...]
    right: tuple[Admitted, ...]


@dataclass(frozen=True, slots=True)
class Note:
    code: str
    reason: str
    items: tuple[Admitted, ...]
    cells: tuple[str, ...]


@dataclass(slots=True)
class Joined:
    """What one contract gave: its supported pairs, those that are one relation by its witness
    ``grain`` in one group, each observation it abstains on and every other outcome, naming the
    records it is about and only cells of their own side (``left`` and ``right``: the key cells)."""

    left: tuple[str, ...]
    right: tuple[str, ...]
    groups: list[list[Witnessed]] = field(default_factory=list)
    grain: str = ""
    abstained: list[tuple[Admitted, tuple[str, ...], str]] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)

    def note(
        self, code: str, reason: str, lefts: Sequence[Admitted], rights: Sequence[Admitted]
    ) -> None:
        """An outcome about the whole key of the records named on each side."""
        where = together(self.left if lefts else (), self.right if rights else ())
        self.notes.append(Note(code, reason, (*lefts, *rights), where))

    def refuse(self, pair: Witnessed, reason: str) -> None:
        self.abstained.append((pair.left[0], self.left, reason))
        self.note(PAIR_UNSUPPORTED, reason, pair.left, pair.right)

    def left_out(self, lefts: Sequence[Admitted], rights: Sequence[Admitted]) -> None:
        self.note(WITNESS_SUPERSEDED, "a corrected capture witnesses no pair", lefts, rights)


def together(*several: Sequence[str]) -> tuple[str, ...]:
    """Every cell once, in order: both sides may name theirs alike."""
    return tuple(dict.fromkeys(c for some in several for c in some))


def rule_body(rules: ExecutionRules, ref: Doc, kind: str, pointer: str) -> dict[str, Any]:
    """The body of the ``SemanticRule`` ``ref`` names, current now and of ``kind``."""
    body = document(lambda: rules.rule(ref, kind, pointer), "rule_unknown", pointer).get("body")
    if type(body) is not dict:
        raise NormalizationRefusal("unavailable", "rule_unknown", pointer)
    return body


def key_text(cell: Doc | None) -> str | None:
    """The exact text of a key cell; anything but a present native string is a missing component
    (an identifier is never made from a number or a representation), and so is a literal that
    failed its parse: an invalid operand equals nothing (09 section 4.5 step 6)."""
    if cell is None or cell["state"] != "present" or cell["native_type"] != "string":
        return None
    if cell.get("parse_state") == "invalid":
        return None
    value = cell["native_value"]
    return value if type(value) is str and value else None


def capture(observation: Doc) -> tuple[Any, Any] | None:
    """The capture interval an observation's clock states, or ``None``: a clock of another role,
    one that says why it is unknown, a coarser precision, a bound that is no instant and bounds in
    the wrong order say nothing two captures could be compared by."""
    clock = observation["observation_clock"]
    stated = (clock["role"], clock["precision"], clock["unknown_reason"])
    if stated != (CAPTURE_ROLE, CAPTURE_PRECISION, None):
        return None
    if clock["lower"] is None or clock["upper"] is None:
        return None
    lower, upper = stated_instant(clock["lower"]), stated_instant(clock["upper"])
    return None if lower is None or upper is None or lower > upper else (lower, upper)


def shared_time(left: Doc, right: Doc) -> str:
    """What the two capture intervals say: the same one, overlapping, disjoint or unknown. The
    bounds are inclusive (an instant is written as two equal ones), so intervals that only touch
    share that instant."""
    first, second = capture(left), capture(right)
    if first is None or second is None:
        return UNKNOWN_TIME
    if first == second:
        return "same_snapshot"
    overlap = max(first[0], second[0]) <= min(first[1], second[1])
    return "overlapping" if overlap else DISJOINT


@dataclass(frozen=True, slots=True)
class JoinRun:
    """What every join of one run shares."""

    realm: str
    tenant_id: str
    rules: ExecutionRules
    facts: ExecutionFacts
    interpreter: Interpreter
    records: dict[str, AdmittedRecord]
    gap: str | None  # why the declared frame is not whole
    charge_group: Callable[[int, int], None]  # the members and the pairs of one key group
    tick: Callable[[], None]  # refuses once the run's time is over
    # why the mapping edges behind the relation do not state it for this record of this alias
    unmapped: Callable[[Doc, str, Admitted], str | None]

    def frame(self, items: dict[str, Admitted], subject: str) -> ExecutionFrame:
        """Both records under their aliases, the trusted handle being ``subject``'s."""
        return execution_frame(
            {alias: self.records[i.observation_id] for alias, i in items.items()},
            default_alias=subject,
            subject=items[subject].binding,
        )

    def run(self, contract: Doc, left: Side, right: Side, relation_scope: str) -> Joined:
        at = f"/approved_join_refs/{contract['artifact']['id']}"
        null = rule_body(
            self.rules, contract["null_rule_ref"], "null_policy", f"{at}/null_rule_ref"
        )
        ambiguity = rule_body(
            self.rules, contract["ambiguity_rule_ref"], "ambiguity_policy",
            f"{at}/ambiguity_rule_ref",
        )  # fmt: skip
        grain = rule_body(
            self.rules, contract["multiplicity_rule_ref"], "multiplicity_policy",
            f"{at}/multiplicity_rule_ref",
        )  # fmt: skip
        require(grain["aggregate"] == "none", "unavailable", "aggregate_unavailable", at)
        for spec in contract["key_pairs"]:  # the key is used exactly as the source states it
            rule_body(self.rules, spec["key_rule_ref"], "native_preservation", f"{at}/key_pairs")
        conditions = [
            self.interpreter.bind_condition(ref, f"{at}/condition_rule_refs/{i}")
            for i, ref in enumerate(contract["condition_rule_refs"])
        ]
        out = Joined(left.key, right.key)
        if self.gap is not None:
            out.abstained = [(i, left.key, self.gap) for i in left.items]
            if right.items:
                out.note("join_abstained", self.gap, (), right.items)
            return out
        held_left, gone_left = _keyed(left.items, contract, "left_selector")
        held_right, gone_right = _keyed(right.items, contract, "right_selector")
        if gone_left:
            out.left_out(gone_left, ())
        if gone_right:
            out.left_out((), gone_right)
        lefts = _grouped(held_left, contract, "left_selector")
        rights = _grouped(held_right, contract, "right_selector")
        by_key = (_by_key(lefts), _by_key(rights))
        for key, a in by_key[0].items():  # every pair that may be judged, before any is
            b = by_key[1].get(key)
            if b is not None:
                members = [sum(len(items) for items in side.values()) for side in (a, b)]
                self.charge_group(sum(members), members[0] * members[1])
        for items in _differing(lefts):
            out.note(KEY_DIFFERS, KEYS_DIFFER, items, ())
        for items in _differing(rights):
            out.note(KEY_DIFFERS, KEYS_DIFFER, (), items)
        outcome = join_frame(
            [JoinRecord(*k) for k in lefts], [JoinRecord(*k) for k in rights],
            cardinality=contract["cardinality"], missing_key=null["missing_key"],
            multiple_matches=ambiguity["multiple_matches"],
        )  # fmt: skip
        named = _keys_of(lefts), _keys_of(rights)
        supported = []
        for pair in outcome.supported:
            shared = [k for k in named[0][pair.left] if k in named[1][pair.right]]
            held = [(by_key[0][k][pair.left], by_key[1][k][pair.right]) for k in shared]
            found = _witnessed(held)
            gone = [[i for i in side if i.superseded] for side in (found.left, found.right)]
            current = _witnessed([(_current(a), _current(b)) for a, b in held])
            if not current.left:
                out.refuse(found, PAIR_SUPERSEDED)
                continue
            if any(gone):
                out.left_out(*gone)
            # witnesses of one pair under two keys do not agree on its key: judged, they differ
            reason = self._judge(contract, conditions, left, right, current,
                                 pair.rights_for_left, pair.lefts_for_right)  # fmt: skip
            if reason is None:
                supported.append(current)
            else:
                out.refuse(current, reason)
        _unsupported(outcome, by_key, lefts, rights, out)
        declared = list(grain["deduplicate_witnesses_by"])
        out.grain = "one relation per " + ", ".join(declared)
        out.groups = self._groups(declared, left, right, relation_scope, supported, at)
        return out

    def _groups(
        self, declared: list[str], left: Side, right: Side, relation_scope: str,
        pairs: Sequence[Witnessed], at: str,
    ) -> list[list[Witnessed]]:  # fmt: skip
        """The supported pairs, in order, by the value of the contract's declared witness keys.
        Two different pairs never agree on both occurrences, so only a contract that declares
        fewer keys puts two in one group."""
        named = (f"{left.alias}.occurrence", f"{right.alias}.occurrence", "relation_scope")
        require(set(declared) <= set(named), "unavailable", "witness_key_unknown", at)
        out: dict[tuple[str, ...], list[Witnessed]] = {}
        for pair in pairs:
            stated = (pair.left[0].subject_id, pair.right[0].subject_id, relation_scope)
            witness = dict(zip(named, stated, strict=True))
            out.setdefault(tuple(witness[k] for k in declared), []).append(pair)
        return list(out.values())

    def _judge(
        self, contract: Doc, conditions: Sequence[BoundExpression], left: Side, right: Side,
        pair: Witnessed, rights: int, lefts: int,
    ) -> str | None:  # fmt: skip
        """Why this pair is not the relation, or ``None``. Every pair of witnesses is judged."""
        for side, items in ((left, pair.left), (right, pair.right)):
            for item in items:
                if item.unjoinable is not None:
                    return item.unjoinable
                unmapped = self.unmapped(contract, side.alias, item)
                if unmapped is not None:
                    return unmapped
        for a in pair.left:
            for b in pair.right:
                self.tick()
                candidate = PairCandidate(
                    self._keys(contract, a, "left_selector"),
                    self._keys(contract, b, "right_selector"),
                    a.registered_type, b.registered_type, shared_time(a.body, b.body),
                    rights, lefts,
                )  # fmt: skip
                judged = judge_pair(contract, candidate)
                if not judged.admissible:
                    return "pair_refused:" + ",".join(judged.refusals)
                frame = self.frame({left.alias: a, right.alias: b}, left.alias)
                for bound in conditions:
                    truth, _ = self.interpreter.holds(bound, frame)
                    if truth != "true":
                        return f"join_condition_{truth}"
        return None

    def _keys(self, contract: Doc, item: Admitted, side: str) -> tuple[KeyValue, ...]:
        keys = []
        for i, spec in enumerate(contract["key_pairs"]):
            pointer = f"/approved_join_refs/{contract['artifact']['id']}/key_pairs/{i}"
            selector = spec[side]
            stated = known(
                lambda selector=selector: self.facts.key_authority(  # type: ignore[misc]
                    self.realm, self.tenant_id, plain(item.body), selector
                ),
                tuple, "key_authority_unknown", pointer,
            )  # fmt: skip
            exact = len(stated) == 2 and texts(*stated)
            require(exact, "unavailable", "key_authority_unknown", pointer)
            keys.append(KeyValue(_component(item, selector), *stated))
        return tuple(keys)


def cell_of(item: Admitted, selector: str) -> Doc | None:
    target = parse_selector(selector, "/selector").target
    cell: Doc | None = cells(item.body).get(target)
    return cell


def cells(observation: Doc) -> dict[str, Doc]:
    """The observation's native cells by the pointer a selector names."""
    return {f"/fields/{escape(name)}": cell for name, cell in observation["fields"].items()}


def _component(item: Admitted, selector: str) -> str | None:
    return key_text(cell_of(item, selector))


def _key(item: Admitted, contract: Doc, side: str) -> Key:
    """The whole key the observation states on this side; ``None`` for each missing component."""
    return tuple(_component(item, spec[side]) for spec in contract["key_pairs"])


def _current(items: Sequence[Admitted]) -> list[Admitted]:
    return [i for i in items if not i.superseded]


def _witnessed(held: Sequence[tuple[Sequence[Admitted], Sequence[Admitted]]]) -> Witnessed:
    """The witnesses of one pair under every key that has some on both sides."""
    both = [(a, b) for a, b in held if a and b]
    return Witnessed(tuple(i for a, _ in both for i in a), tuple(i for _, b in both for i in b))


Grouped = dict[tuple[str, Key], list[Admitted]]
ByKey = dict[Key, dict[str, list[Admitted]]]


def _grouped(items: Sequence[Admitted], contract: Doc, side: str) -> Grouped:
    """The side's observations by occurrence and stated key, in order."""
    out: Grouped = {}
    for item in items:
        out.setdefault((item.subject_id, _key(item, contract, side)), []).append(item)
    return out


def _keyed(
    items: Sequence[Admitted], contract: Doc, side: str
) -> tuple[list[Admitted], list[Admitted]]:
    """The side's observations without the corrected captures that state no whole key and whose
    record has a current capture; and those captures. A capture that still states a key stays: a
    correction replaces a whole observation, so that key may be what the source says yet."""
    current = {i.subject_id for i in items if not i.superseded}
    kept: list[Admitted] = []
    gone: list[Admitted] = []
    for item in items:
        keyless = None in _key(item, contract, side)
        closed = item.superseded and item.subject_id in current and keyless
        (gone if closed else kept).append(item)
    return kept, gone


def _by_key(records: Grouped) -> ByKey:
    """The side's records by each whole key they state, then by occurrence."""
    out: ByKey = {}
    for (occurrence, key), items in records.items():
        if None not in key:
            out.setdefault(key, {})[occurrence] = items
    return out


def _keys_of(records: Grouped) -> dict[str, list[Key]]:
    out: dict[str, list[Key]] = {}
    for occurrence, key in records:
        out.setdefault(occurrence, []).append(key)
    return out


def _differing(records: Grouped) -> list[list[Admitted]]:
    """The captures of each occurrence that do not all state the same key: a relation one of them
    supports is contradicted by the others."""
    found = {occurrence for occurrence, keys in _keys_of(records).items() if len(keys) > 1}
    return [
        [i for (o, _), held in records.items() if o == occurrence for i in held]
        for occurrence in sorted(found, key=lambda o: o.encode("utf-8"))
    ]


def _lacking(records: Grouped, parts: tuple[str, ...]) -> list[tuple[Admitted, tuple[str, ...]]]:
    """The side's observations without a whole key, each with exactly the key cells it lacks."""
    return [
        (item, tuple(c for c, stated in zip(parts, key, strict=True) if stated is None))
        for (_, key), items in records.items() if None in key for item in items
    ]  # fmt: skip


def _unsupported(
    outcome: JoinOutcome, by_key: tuple[ByKey, ByKey], lefts: Grouped, rights: Grouped, out: Joined
) -> None:
    """Every record and matched pair the frame did not support, with its reason."""
    lacking = _lacking(lefts, out.left)
    missing = [*lacking, *_lacking(rights, out.right)]
    if outcome.abstained:  # one missing key abstains the whole join, by the contract's null rule
        word = "join_abstained_missing_key"
        lacks = {i.observation_id: parts for i, parts in lacking}
        out.abstained += [
            (i, lacks.get(i.observation_id, out.left), word)
            for items in lefts.values() for i in items
        ]  # fmt: skip
        out.notes.append(Note("join_missing_key", word, tuple(i for i, _ in missing),
                              together(*(parts for _, parts in missing))))  # fmt: skip
        others = [i for (_, k), items in rights.items() if None not in k for i in items]
        if others:
            out.note("join_abstained", word, (), others)
        return
    out.abstained += [(i, parts, "join_missing_key") for i, parts in missing]
    supported = {(p.left, p.right) for p in outcome.supported}
    retained = {(p.left, p.right) for p in outcome.candidates}
    for key, records in by_key[0].items():
        for a, items in records.items():
            for b, others_ in by_key[1].get(key, {}).items():
                if (a, b) not in supported:
                    word = "join_candidate_retained" if (a, b) in retained else "join_ambiguous"
                    out.refuse(Witnessed(tuple(items), tuple(others_)), f"{word}:{b}")
    alone = [
        [i for key, records in side.items() if key not in other
         for items in records.values() for i in items]
        for side, other in (by_key, by_key[::-1])
    ]  # fmt: skip
    if any(alone):
        out.note("join_unmatched", "no counterpart in the declared frame", *alone)
