"""One approved join over the admitted records of its two sides.

The frame semantics are the interpreter's (``join_frame``: null never joins null, cardinality over
the whole frame, no first match) and the per-pair guard the contract owner's (``judge_pair``: key
authority, time, endpoint types, counts), asked for every pair the frame supports. Here: the
records of each side, the contract's own conditions, the time two captures share and the witness
grain. Several observations of one occurrence that state the same key are one join record and all
its witnesses; an occurrence is never counted twice because it was observed twice.

A frame that is not whole (an observation withheld, or a batch member the request left out) can
hide a second match, so the join abstains whole. Every matched pair that is not supported is
abstained with its reason; none disappears.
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
from .documents import instant
from .ports import ExecutionFacts, ExecutionRules
from .records import Doc, known, require

DISJOINT = "disjoint"  # no word of the contract owner's compatible vocabulary
Key = tuple[str | None, ...]


@dataclass(frozen=True, slots=True)
class Side:
    alias: str
    items: tuple[Admitted, ...]


@dataclass(frozen=True, slots=True)
class Witnessed:
    """One supported pair of occurrences with every observation that witnesses it."""

    left: tuple[Admitted, ...]
    right: tuple[Admitted, ...]


@dataclass(frozen=True, slots=True)
class Joined:
    pairs: tuple[Witnessed, ...]
    abstained: tuple[tuple[Admitted, str], ...]
    unmatched: tuple[Admitted, ...] = field(default=())


def key_text(cell: Doc | None) -> str | None:
    """The exact text of a key cell; anything but a present native string is a missing component
    (an identifier is never made from a number or a representation)."""
    if cell is None or cell["state"] != "present" or cell["native_type"] != "string":
        return None
    value = cell["native_value"]
    return value if type(value) is str and value else None


def shared_time(left: Doc, right: Doc) -> str:
    """What the two capture intervals say: the same one, overlapping, disjoint or unknown."""
    bounds = [
        (o["observation_clock"]["lower"], o["observation_clock"]["upper"]) for o in (left, right)
    ]
    if any(b is None or "T" not in b for pair in bounds for b in pair):
        return UNKNOWN_TIME
    (a, b), (c, d) = [
        (instant(low, "/observation_clock"), instant(high, "/observation_clock"))
        for low, high in bounds
    ]
    if (a, b) == (c, d):
        return "same_snapshot"
    return "overlapping" if max(a, c) <= min(b, d) else DISJOINT


@dataclass(frozen=True, slots=True)
class JoinRun:
    """What every join of one run shares."""

    realm: str
    tenant_id: str
    rules: ExecutionRules
    facts: ExecutionFacts
    interpreter: Interpreter
    records: dict[str, AdmittedRecord]
    complete: bool
    charge_pairs: Callable[[int], None]

    def frame(self, items: dict[str, Admitted], subject: str) -> ExecutionFrame:
        """Both records under their aliases, the trusted handle being ``subject``'s."""
        return execution_frame(
            {alias: self.records[i.observation_id] for alias, i in items.items()},
            default_alias=subject,
            subject=items[subject].binding,
        )

    def run(self, contract: Doc, left: Side, right: Side, relation_scope: str) -> Joined:
        at = f"/approved_join_refs/{contract['artifact']['id']}"
        null = self.rules.rule(contract["null_rule_ref"], "null_policy", f"{at}/null_rule_ref")
        ambiguity = self.rules.rule(
            contract["ambiguity_rule_ref"], "ambiguity_policy", f"{at}/ambiguity_rule_ref"
        )
        grain = self.rules.rule(
            contract["multiplicity_rule_ref"], "multiplicity_policy", f"{at}/multiplicity_rule_ref"
        )["body"]
        require(grain["aggregate"] == "none", "unavailable", "aggregate_unavailable", at)
        for spec in contract["key_pairs"]:  # the key is used exactly as the source states it
            self.rules.rule(spec["key_rule_ref"], "native_preservation", f"{at}/key_pairs")
        conditions = [
            self.interpreter.bind_condition(ref, f"{at}/condition_rule_refs/{i}")
            for i, ref in enumerate(contract["condition_rule_refs"])
        ]
        if not self.complete:
            return Joined((), tuple((i, "join_frame_incomplete") for i in left.items))
        lefts = _grouped(left.items, contract, "left_selector")
        rights = _grouped(right.items, contract, "right_selector")
        self.charge_pairs(sum(1 for _, a in lefts for _, b in rights if a == b and None not in a))
        outcome = join_frame(
            [JoinRecord(*k) for k in lefts], [JoinRecord(*k) for k in rights],
            cardinality=contract["cardinality"], missing_key=null["body"]["missing_key"],
            multiple_matches=ambiguity["body"]["multiple_matches"],
        )  # fmt: skip
        pairs: list[tuple[Witnessed, dict[str, Any]]] = []
        abstained: list[tuple[Admitted, str]] = []
        for pair in outcome.supported:
            shared = {k for s, k in lefts if s == pair.left} & {
                k for s, k in rights if s == pair.right
            }
            found = Witnessed(
                tuple(i for k in lefts if k[0] == pair.left and k[1] in shared for i in lefts[k]),
                tuple(
                    i for k in rights if k[0] == pair.right and k[1] in shared for i in rights[k]
                ),
            )
            reason = self._judge(contract, conditions, left, right, found,
                                 pair.rights_for_left, pair.lefts_for_right)  # fmt: skip
            if reason is None:
                witness = {f"{left.alias}.occurrence": pair.left,
                           f"{right.alias}.occurrence": pair.right,
                           "relation_scope": relation_scope}  # fmt: skip
                pairs.append((found, witness))
            else:
                abstained.append((found.left[0], reason))
        declared = list(grain["deduplicate_witnesses_by"])
        named = {f"{left.alias}.occurrence", f"{right.alias}.occurrence", "relation_scope"}
        require(set(declared) <= named, "unavailable", "witness_key_unknown", at)
        kept = deduplicate_witnesses([w for _, w in pairs], declared)
        supported = tuple(p for p, w in pairs if any(w is k for k in kept))
        abstained.extend(_unsupported(outcome, lefts, rights))
        held = {k for _, k in rights}
        unmatched = tuple(lefts[k][0] for k in lefts if None not in k[1] and k[1] not in held)
        return Joined(supported, tuple(abstained), () if outcome.abstained else unmatched)

    def _judge(
        self, contract: Doc, conditions: Sequence[BoundExpression], left: Side, right: Side,
        pair: Witnessed, rights: int, lefts: int,
    ) -> str | None:  # fmt: skip
        """Why this pair is not the relation, or ``None``. Every pair of witnesses is judged."""
        for a in pair.left:
            for b in pair.right:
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
            namespace, issuer = known(
                lambda selector=selector: self.facts.key_authority(  # type: ignore[misc]
                    self.realm, self.tenant_id, plain(item.body), selector
                ),
                tuple, "key_authority_unknown", pointer,
            )  # fmt: skip
            keys.append(KeyValue(_component(item, selector), namespace, issuer))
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


def _grouped(
    items: Sequence[Admitted], contract: Doc, side: str
) -> dict[tuple[str, Key], list[Admitted]]:
    """The side's observations by occurrence and stated key, in order."""
    out: dict[tuple[str, Key], list[Admitted]] = {}
    for item in items:
        key = tuple(_component(item, spec[side]) for spec in contract["key_pairs"])
        out.setdefault((item.subject_id, key), []).append(item)
    return out


def _unsupported(
    outcome: JoinOutcome,
    lefts: dict[tuple[str, Key], list[Admitted]],
    rights: dict[tuple[str, Key], list[Admitted]],
) -> list[tuple[Admitted, str]]:
    """Every record the join could not decide, with its reason."""
    if outcome.abstained:
        return [(items[0], "join_abstained_missing_key") for items in lefts.values()]
    out = [
        (items[0], "join_missing_key")
        for side in (lefts, rights)
        for (_, key), items in side.items()
        if None in key
    ]
    supported = {(p.left, p.right) for p in outcome.supported}
    retained = {(p.left, p.right) for p in outcome.candidates}
    for (a, key), items in lefts.items():
        for b, other in rights:
            if None not in key and key == other and (a, b) not in supported:
                word = "join_candidate_retained" if (a, b) in retained else "join_ambiguous"
                out.append((items[0], f"{word}:{b}"))
    return out
