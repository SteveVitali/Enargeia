"""One approved join over the admitted records of its two sides.

The frame semantics are the interpreter's (``join_frame``: null never joins null, cardinality over
the whole frame, no first match) and the per-pair guard the contract owner's (``judge_pair``: key
authority, time, endpoint types, counts), asked for every pair the frame supports. Here: the
records of each side, the contract's own scope and conditions, the time two captures share and the
witness grain. Several observations of one occurrence that state the same key are one join record
and all its witnesses; an occurrence is never counted twice because it was observed twice.

A frame that is not whole (an observation withheld, a batch member the request left out, a batch
that is itself partial) can hide a second match, so the join abstains whole. An observation that
can support no pair (corrected since, or of a conflicting, missing or unresolved native key) still
counts as a match, so it can break a cardinality but never satisfy one.

Every record and pair that gives no relation leaves its own trace: a pair names both its records,
a record without a counterpart or a key is named on either side, as are a relation the witness
grain collapsed into another one and an occurrence whose captures state different keys.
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
    deduplicate_witnesses,
    execution_frame,
    join_frame,
)
from engine.semantic_proposals import UNKNOWN_TIME, KeyValue, PairCandidate, judge_pair
from engine.semantic_rules import parse_selector, plain

from .admission import Admitted
from .documents import stated_instant
from .ports import ExecutionFacts, ExecutionRules
from .records import Doc, NormalizationRefusal, document, known, require, texts

DISJOINT = "disjoint"  # no word of the contract owner's compatible vocabulary
# The one clock two captures are compared by, as the landed writers of native observations state
# it: the instants the source was actually read at, both bounds included.
CAPTURE_ROLE, CAPTURE_PRECISION = "actual_capture_interval", "instant"
Key = tuple[str | None, ...]


@dataclass(frozen=True, slots=True)
class Side:
    alias: str
    items: tuple[Admitted, ...]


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


@dataclass(slots=True)
class Joined:
    """What one contract gave: its supported pairs, each observation it abstains on and every
    other outcome, naming the records it is about."""

    pairs: list[Witnessed] = field(default_factory=list)
    abstained: list[tuple[Admitted, str]] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)

    def refuse(self, pair: Witnessed, reason: str) -> None:
        self.abstained.append((pair.left[0], reason))
        self.notes.append(Note("join_pair_unsupported", reason, (*pair.left, *pair.right)))


def rule_body(rules: ExecutionRules, ref: Doc, kind: str, pointer: str) -> dict[str, Any]:
    """The body of the ``SemanticRule`` ``ref`` names, current now and of ``kind``."""
    body = document(lambda: rules.rule(ref, kind, pointer), "rule_unknown", pointer).get("body")
    if type(body) is not dict:
        raise NormalizationRefusal("unavailable", "rule_unknown", pointer)
    return body


def key_text(cell: Doc | None) -> str | None:
    """The exact text of a key cell; anything but a present native string is a missing component
    (an identifier is never made from a number or a representation)."""
    if cell is None or cell["state"] != "present" or cell["native_type"] != "string":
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
        out = Joined()
        if self.gap is not None:
            out.abstained = [(i, self.gap) for i in left.items]
            if right.items:
                out.notes.append(Note("join_abstained", self.gap, right.items))
            return out
        lefts = _grouped(left.items, contract, "left_selector")
        rights = _grouped(right.items, contract, "right_selector")
        by_key = (_by_key(lefts), _by_key(rights))
        for key, a in by_key[0].items():  # every pair that may be judged, before any is
            b = by_key[1].get(key)
            if b is not None:
                members = [sum(len(items) for items in side.values()) for side in (a, b)]
                self.charge_group(sum(members), members[0] * members[1])
        _differing(lefts, out)
        _differing(rights, out)
        outcome = join_frame(
            [JoinRecord(*k) for k in lefts], [JoinRecord(*k) for k in rights],
            cardinality=contract["cardinality"], missing_key=null["missing_key"],
            multiple_matches=ambiguity["multiple_matches"],
        )  # fmt: skip
        named = _keys_of(lefts), _keys_of(rights)
        for pair in outcome.supported:
            shared = [k for k in named[0][pair.left] if k in named[1][pair.right]]
            found = Witnessed(
                tuple(i for k in shared for i in by_key[0][k][pair.left]),
                tuple(i for k in shared for i in by_key[1][k][pair.right]),
            )
            if len(shared) > 1:  # witnesses of one pair under two keys do not agree on its key
                reason: str | None = "pair_refused:key_value_differs"
            else:
                reason = self._judge(contract, conditions, left, right, found,
                                     pair.rights_for_left, pair.lefts_for_right)  # fmt: skip
            if reason is None:
                out.pairs.append(found)
            else:
                out.refuse(found, reason)
        _unsupported(outcome, by_key, lefts, rights, out)
        self._collapse(
            list(grain["deduplicate_witnesses_by"]), left, right, relation_scope, out, at
        )
        return out

    def _collapse(
        self, declared: list[str], left: Side, right: Side, relation_scope: str, out: Joined,
        at: str,
    ) -> None:  # fmt: skip
        """Keep one pair per value of the contract's declared witness keys, the first in order,
        and name each one it collapsed. Two different pairs never agree on both occurrences, so
        only a contract that declares fewer keys collapses any."""
        named = (f"{left.alias}.occurrence", f"{right.alias}.occurrence", "relation_scope")
        require(set(declared) <= set(named), "unavailable", "witness_key_unknown", at)
        witnesses = [
            dict(zip(named, (p.left[0].subject_id, p.right[0].subject_id, relation_scope),
                     strict=True))
            for p in out.pairs
        ]  # fmt: skip
        kept = deduplicate_witnesses(witnesses, declared)
        pairs, out.pairs = out.pairs, []
        for pair, witness in zip(pairs, witnesses, strict=True):
            if any(witness is k for k in kept):
                out.pairs.append(pair)
            else:
                out.notes.append(
                    Note("join_pair_collapsed", "one relation per " + ", ".join(declared),
                         (*pair.left, *pair.right))
                )  # fmt: skip

    def _judge(
        self, contract: Doc, conditions: Sequence[BoundExpression], left: Side, right: Side,
        pair: Witnessed, rights: int, lefts: int,
    ) -> str | None:  # fmt: skip
        """Why this pair is not the relation, or ``None``. Every pair of witnesses is judged."""
        for side, items in ((left, pair.left), (right, pair.right)):
            for item in items:
                if item.unjoinable is not None:
                    return item.unjoinable
                if not item.within(contract["scope"]):
                    return "join_contract_out_of_scope"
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


Grouped = dict[tuple[str, Key], list[Admitted]]
ByKey = dict[Key, dict[str, list[Admitted]]]


def _grouped(items: Sequence[Admitted], contract: Doc, side: str) -> Grouped:
    """The side's observations by occurrence and stated key, in order."""
    out: Grouped = {}
    for item in items:
        key = tuple(_component(item, spec[side]) for spec in contract["key_pairs"])
        out.setdefault((item.subject_id, key), []).append(item)
    return out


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


def _differing(records: Grouped, out: Joined) -> None:
    """Name each occurrence whose captures do not all state the same key: a relation one of them
    supports is contradicted by the others."""
    found = {occurrence for occurrence, keys in _keys_of(records).items() if len(keys) > 1}
    for occurrence in sorted(found, key=lambda o: o.encode("utf-8")):
        items = tuple(i for (o, _), held in records.items() if o == occurrence for i in held)
        out.notes.append(Note("join_key_stated_differently",
                              "captures of one record state different keys", items))  # fmt: skip


def _unsupported(
    outcome: JoinOutcome, by_key: tuple[ByKey, ByKey], lefts: Grouped, rights: Grouped, out: Joined
) -> None:
    """Every record and matched pair the frame did not support, with its reason."""
    missing = tuple(
        i for side in (lefts, rights) for (_, k), items in side.items() if None in k for i in items
    )
    if outcome.abstained:  # one missing key abstains the whole join, by the contract's null rule
        word = "join_abstained_missing_key"
        out.abstained += [(i, word) for items in lefts.values() for i in items]
        out.notes.append(Note("join_missing_key", word, missing))
        others = tuple(i for (_, k), items in rights.items() if None not in k for i in items)
        if others:
            out.notes.append(Note("join_abstained", word, others))
        return
    out.abstained += [(i, "join_missing_key") for i in missing]
    supported = {(p.left, p.right) for p in outcome.supported}
    retained = {(p.left, p.right) for p in outcome.candidates}
    for key, records in by_key[0].items():
        for a, items in records.items():
            for b, others_ in by_key[1].get(key, {}).items():
                if (a, b) not in supported:
                    word = "join_candidate_retained" if (a, b) in retained else "join_ambiguous"
                    out.refuse(Witnessed(tuple(items), tuple(others_)), f"{word}:{b}")
    alone = tuple(
        i for side, other in (by_key, by_key[::-1]) for key, records in side.items()
        if key not in other for items in records.values() for i in items
    )  # fmt: skip
    if alone:
        out.notes.append(Note("join_unmatched", "no counterpart in the declared frame", alone))
