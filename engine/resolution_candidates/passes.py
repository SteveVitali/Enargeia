"""The search itself, over inputs in memory: keys, partitions and pairs (ADR-345).

A pass groups the entities by their key, once, and then makes the pairs of each group: its work is
the number of inputs and the number of pairs, which is counted before one is made, and never the
product of two populations. A key goes to the partition that its digest names, so a partition is the
same whenever it is searched. A key is searched whole or not at all: one with more records than the
policy lets a key have, or whose pairs do not fit what is left of a limit, is left, its pairs are
counted, and its partition says ``overflow``. Nothing is cut after the first N.

An entity without a key is in the partition ``no-key``. A value that is stated and that the index
does not hold is another thing than no value: nobody can say what it would have joined, so that
partition is then ``partial`` with an unknown number.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

from engine.execution import scoped_ref

from .accounting import Account, Block, Input, Pair, Status
from .declared import CROSS_REFERENCE, IDENTIFIER, BlockingPass, Named

NO_KEY: Final = "no-key"
WHOLE: Final = "all"  # the one partition of a pass that cannot be searched
Key = tuple[str, ...]
Rest = Literal["waiting", "deferred", "blocked"]
_INPUT_OCTETS: Final = 220  # what a reference to an input takes besides its ID and version


@dataclass(frozen=True, slots=True)
class Feature:
    """One admitted assertion about an entity. ``held``: the index holds the value it states;
    ``stated``: it states one. ``identifier`` and ``target`` are the values that can be keys."""

    entity_id: str
    type: Named
    identity_scope: str
    source: Input
    predicate: Named
    asserts: bool
    stated: bool
    held: bool
    identifier: Mapping[str, str | None] | None = None
    target: tuple[str, str] | None = None


@dataclass(frozen=True, slots=True)
class Populations:
    """The two sides by entity ID. ``ordered``: the relation has a direction, so a pair is a left
    and a right one; otherwise it is one pair of two records of the one population."""

    left: frozenset[str]
    right: frozenset[str]
    ordered: bool

    @property
    def all(self) -> frozenset[str]:
        return self.left | self.right

    def pairs_of(self, members: Collection[str]) -> int:
        """How many pairs ``members`` make. No record is paired with itself."""
        if not self.ordered:
            return len(members) * (len(members) - 1) // 2
        left, right = self.left.intersection(members), self.right.intersection(members)
        return len(left) * len(right) - len(left & right)

    def pairs(self, members: Collection[str]) -> list[Pair]:
        """Those pairs, in the order of their IDs."""
        if not self.ordered:
            ids = sorted(members)
            return [(a, b) for at, a in enumerate(ids) for b in ids[at + 1 :]]
        left, right = self.left.intersection(members), self.right.intersection(members)
        return [(a, b) for a in sorted(left) for b in sorted(right) if a != b]


@dataclass(frozen=True, slots=True)
class Keys:
    """The keys of one pass: of each, the entities that have it and the inputs that say so."""

    groups: Mapping[Key, Mapping[str, tuple[Input, ...]]]
    without: frozenset[str]
    unseen: frozenset[str]


@dataclass
class Room:
    """What is left of the limits of a run: pairs of the run, and octets of its one document.
    ``each``: what a candidate takes there besides its ends and its inputs."""

    pairs: int
    octets: int
    each: int
    held: set[Pair] = field(default_factory=set)

    def take(self, block: Block) -> None:
        for pair, inputs in block.pairs.items():
            self.octets -= self.cost(pair, inputs)
            if pair not in self.held:
                self.held.add(pair)
                self.pairs -= 1

    def cost(self, pair: Pair, inputs: Sequence[Input]) -> int:
        """An upper bound of what the pair adds to the document, as it is stored and as a page
        writes it."""
        texts = (*pair, *(text for one in inputs for text in one[:2]))
        return self.each + _INPUT_OCTETS * len(inputs) + sum(len(json.dumps(t)) for t in texts)


def key_of(declared: BlockingPass, feature: Feature) -> Key | None:
    """The feature's key for the pass, or ``None``: it has none. A qualifier that the pass takes
    into the key and the value does not state makes no key: a null joins no other null."""
    if declared.family == CROSS_REFERENCE and feature.target is not None:
        return feature.target
    found = feature.identifier
    if declared.family != IDENTIFIER or found is None or found["unknown_reason"] is not None:
        return None
    parts = [found[name] for name in ("issuer", "namespace", *declared.qualifiers, "literal")]
    if any(part is None for part in parts):
        return None
    return tuple(str(part) for part in parts)


def keys_of(declared: BlockingPass, features: Sequence[Feature], populations: Populations) -> Keys:
    groups: dict[Key, dict[str, list[Input]]] = defaultdict(lambda: defaultdict(list))
    unseen, keyed = set[str](), set[str]()
    for one in features:
        if one.predicate != declared.predicate or not one.asserts or (
            one.entity_id not in populations.all
        ):  # fmt: skip
            continue
        key = key_of(declared, one) if one.held else None
        if key is not None:
            groups[key][one.entity_id].append(one.source)
            keyed.add(one.entity_id)
        elif one.stated and not one.held:
            unseen.add(one.entity_id)
    return Keys(
        {key: {e: tuple(sorted(of)) for e, of in group.items()} for key, group in groups.items()},
        populations.all - keyed, frozenset(unseen),
    )  # fmt: skip


def partitions_of(declared: BlockingPass, populations: Populations) -> tuple[str, ...]:
    """The partitions of the pass, in the order in which they are searched."""
    if declared.unavailable is not None or not populations.all:
        return (WHOLE,)
    return (*(f"keys-{at:02}" for at in range(declared.partitions)), NO_KEY)


def partition_of(declared: BlockingPass, key: Key) -> str:
    digest = scoped_ref("blocking-key", *key)
    return f"keys-{int(digest[-12:], 16) % declared.partitions:02}"


def unsearched(
    declared: BlockingPass, partition_id: str, populations: Populations, rest: Rest
) -> Block:
    """The row of a partition that was not searched: nobody counted its pairs, so their number is
    unknown. A pass that cannot be run on what is registered is ``unavailable``, and one that has no
    population is ``blocked``. Otherwise ``rest`` says why it was not searched: the job has not come
    to it (``waiting``), the run stopped before it and the same task goes on there (``deferred``),
    or what the frame rests on does not stand any more (``blocked``)."""
    status: Status = "blocked" if rest == "blocked" or not populations.all else "partial"
    if declared.unavailable is not None:
        status = "unavailable"
    account = Account(declared.pass_id, partition_id, len(populations.all), 0, 0, 0, None, status,
                      resumes=status == "partial" and rest == "deferred")  # fmt: skip
    return Block(account, {})


def search(
    declared: BlockingPass, partition_id: str, keys: Keys, populations: Populations, room: Room,
    made: int,
) -> Block:  # fmt: skip
    """What one partition of a pass that can be run finds. ``made``: the pairs that the pass made
    in the partitions before it."""
    if partition_id == NO_KEY:
        without, unseen = keys.without, keys.unseen
        return Block(Account(
            declared.pass_id, NO_KEY, len(without | unseen), 0, 0, len(without - unseen),
            None if unseen else 0, "partial" if unseen else "complete",
        ), {})  # fmt: skip
    found: dict[Pair, set[Input]] = {}
    eligible, generated, left_out, new = set[str](), 0, 0, 0
    octets = room.octets
    for key in sorted(keys.groups):
        if partition_of(declared, key) != partition_id:
            continue
        group = keys.groups[key]
        eligible |= set(group)
        count = populations.pairs_of(group)
        if (
            len(group) > declared.max_key_records
            or made + generated + count > declared.max_pairs
            or new + count > room.pairs
        ):
            left_out += count
            continue
        pairs = populations.pairs(group)
        cost = sum(room.cost(p, group[p[0]] + group[p[1]]) for p in pairs)
        if cost > octets:
            left_out += count
            continue
        octets -= cost
        generated += count
        new += sum(pair not in found and pair not in room.held for pair in pairs)
        for pair in pairs:
            found.setdefault(pair, set()).update(group[pair[0]] + group[pair[1]])
    return Block(Account(
        declared.pass_id, partition_id, len(eligible), generated, generated - len(found), 0,
        left_out, "overflow" if left_out else "complete",
    ), {pair: tuple(sorted(inputs)) for pair, inputs in found.items()})  # fmt: skip


__all__ = [
    "NO_KEY",
    "WHOLE",
    "Feature",
    "Keys",
    "Populations",
    "Rest",
    "Room",
    "key_of",
    "keys_of",
    "partition_of",
    "partitions_of",
    "search",
    "unsearched",
]
