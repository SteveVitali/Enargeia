"""The search itself, over inputs in memory: keys, partitions and pairs (ADR-345, ADR-350).

A pass groups the entities by their key, once, and then makes the pairs of each group: its work is
the number of inputs and the number of pairs, which is counted before one is made, and never the
product of two populations. A key goes to the partition that its digest names, so a partition is the
same whenever it is searched. A key is searched whole or not at all: one with more records than the
policy lets a key have, or whose pairs do not fit what is left of a limit, is left, its pairs are
counted, and its partition says ``overflow``. Nothing is cut after the first N.

The entities without a key are in the partition ``no-key``. There are three kinds of them:

* ``unseen``: something is stated that no key was made of, also because it lacks a part that the
  pass takes into the key, or nobody knows whether something is. It may belong to any key, so no
  partition of the pass is complete and no number of it is known;
* without a key here and with one in another pass that runs: that pass looks at it;
* ``keyless``: without a key in any pass that runs. Nobody looks at it, so the partition is an
  ``overflow`` of all the pairs that it would be in (09 §5.1).
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Final, Literal

from engine.execution import scoped_ref

from .accounting import Account, Block, Input, Pair, Status
from .declared import IDENTIFIER, SAME_TARGET, BlockingPass, Named

NO_KEY: Final = "no-key"
WHOLE: Final = "all"  # the one partition of a pass that cannot be searched
Key = tuple[str, ...]
Rest = Literal["waiting", "deferred", "blocked"]
_INPUT_OCTETS: Final = 220  # what a reference to an input takes besides its ID and version


@dataclass(frozen=True, slots=True)
class Feature:
    """One admitted assertion about an entity. ``identifier`` and ``target`` are what it asserts and
    the index holds, which can be a key. ``unseen``: it may state a value that is not here."""

    entity_id: str
    type: Named
    identity_scope: str
    source: Input
    predicate: Named
    unseen: bool = False
    identifier: Mapping[str, str | None] | None = None
    target: str | None = None


@dataclass(frozen=True, slots=True)
class Eligible:
    """How much there is to search: the entities of the two sides and the pairs they make. ``right``
    is ``None`` where both sides are the one population. Two sides have no entity in common: they
    differ in its type or its identity scope, and it has one of each."""

    left: int
    right: int | None
    ordered: bool

    @property
    def entities(self) -> int:
        return self.left + (self.right or 0)

    @property
    def pairs(self) -> int:
        if self.right is not None:
            return self.left * self.right
        both_ways = self.left * (self.left - 1)
        return both_ways if self.ordered else both_ways // 2

    @property
    def lacking(self) -> tuple[str, ...]:
        """The sides that have nobody. Then there is nothing to search, whatever the other has."""
        if self.right is None:
            return () if self.left else ("population",)
        sides = (("left side", self.left), ("right side", self.right))
        return tuple(name for name, count in sides if not count)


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
    """The keys of one pass: of each, the entities that have it and the inputs that say so. Of the
    entities ``without`` one, those that are ``keyless`` have none in any pass that runs."""

    groups: Mapping[Key, Mapping[str, tuple[Input, ...]]]
    without: frozenset[str]
    unseen: frozenset[str]
    keyless: frozenset[str] = frozenset()


@dataclass
class Room:
    """What is left of the limits of a run: pairs of the run, and octets of its one document.
    ``each``: what a candidate takes there besides its ends and its inputs. ``own_octets``: the
    octets are what the task allows, which is less than a document can hold."""

    pairs: int
    octets: int
    each: int
    own_octets: bool = False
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
    into the key and the value does not state makes no key: a null joins no other null, and does not
    say whether there is none or nobody knows it (``_keys``: the entity is unseen). Of a link
    it is the record that it names, whatever type the source gives that record."""
    if declared.family == SAME_TARGET:
        return None if feature.target is None else (feature.target,)
    found = feature.identifier
    if declared.family != IDENTIFIER or found is None:
        return None
    parts = [found[name] for name in ("issuer", "namespace", *declared.qualifiers, "literal")]
    # an empty text is no value, so it is no key that all such entities share
    return None if not all(parts) else tuple(str(part) for part in parts)


def keys_of(
    passes: Iterable[BlockingPass], features: Sequence[Feature], populations: Populations
) -> dict[str, Keys]:
    """The keys of every pass that can be run, by its ID."""
    found = {
        one.pass_id: _keys(one, features, populations) for one in passes if one.unavailable is None
    }
    keyless = populations.all.intersection(*(keys.without for keys in found.values()))
    return {
        name: replace(keys, keyless=keyless - keys.unseen) for name, keys in found.items()
    }  # fmt: skip


def _keys(
    declared: BlockingPass, features: Sequence[Feature], populations: Populations
) -> Keys:  # fmt: skip
    groups: dict[Key, dict[str, list[Input]]] = defaultdict(lambda: defaultdict(list))
    unseen, keyed = set[str](), set[str]()
    for one in features:
        if one.predicate != declared.predicate or one.entity_id not in populations.all:
            continue
        key = key_of(declared, one)
        if key is not None:
            groups[key][one.entity_id].append(one.source)
            keyed.add(one.entity_id)
        elif one.unseen or one.identifier is not None:  # one that lacks a part of the key
            unseen.add(one.entity_id)
    return Keys(
        {key: {e: tuple(sorted(of)) for e, of in group.items()} for key, group in groups.items()},
        populations.all - keyed, frozenset(unseen),
    )  # fmt: skip


def partitions_of(declared: BlockingPass, *, searchable: bool) -> tuple[str, ...]:
    """The partitions of the pass, in the order in which they are searched. There is one of a pass
    that cannot be run, and of each where a side has nobody (not ``searchable``)."""
    if declared.unavailable is not None or not searchable:
        return (WHOLE,)
    return (*(f"keys-{at:02}" for at in range(declared.partitions)), NO_KEY)


def partition_of(declared: BlockingPass, key: Key) -> str:
    digest = scoped_ref("blocking-key", *key)
    return f"keys-{int(digest[-12:], 16) % declared.partitions:02}"


def unsearched(
    declared: BlockingPass, partition_id: str, populations: Populations, rest: Rest
) -> Block:
    """The row of a partition that was not searched: nobody counted its pairs, so their number is
    unknown. ``eligible_records`` is then the population that it is a part of. A pass that cannot be
    run on what is registered is ``unavailable``, and one that lacks a side is ``blocked``.
    Otherwise ``rest`` says why it was not searched: the job has not come to it (``waiting``), the
    run stopped before it and the same task goes on there (``deferred``), or what the frame rests on
    does not stand any more (``blocked``)."""
    lacks = not populations.left or not populations.right
    status: Status = "blocked" if rest == "blocked" or lacks else "partial"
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
        return Block(_without(declared, keys, populations), {})
    found: dict[Pair, set[Input]] = {}
    eligible, generated, left_out, new, spent = set[str](), 0, 0, 0, False
    octets = room.octets
    for key in sorted(keys.groups):
        if partition_of(declared, key) != partition_id:
            continue
        group = keys.groups[key]
        eligible |= set(group)
        count = populations.pairs_of(group)
        if len(group) > declared.max_key_records or made + generated + count > declared.max_pairs:
            left_out += count
            continue
        pairs = populations.pairs(group)
        fresh = sum(pair not in found and pair not in room.held for pair in pairs)
        cost = sum(room.cost(p, group[p[0]] + group[p[1]]) for p in pairs)
        if new + fresh > room.pairs or cost > octets:
            left_out += count
            spent = spent or new + fresh > room.pairs or room.own_octets
            continue
        octets -= cost
        generated += count
        new += fresh
        for pair in pairs:
            found.setdefault(pair, set()).update(group[pair[0]] + group[pair[1]])
    status: Status = "overflow" if left_out else "partial" if keys.unseen else "complete"
    return Block(Account(
        declared.pass_id, partition_id, len(eligible), generated, generated - len(found), 0,
        None if keys.unseen else left_out, status, spent=spent,
    ), {pair: tuple(sorted(inputs)) for pair, inputs in found.items()})  # fmt: skip


def _without(declared: BlockingPass, keys: Keys, populations: Populations) -> Account:
    """The row of the entities that the pass has no key of (module docstring)."""
    everybody = populations.all
    left = populations.pairs_of(everybody) - populations.pairs_of(everybody - keys.keyless)
    status: Status = "complete"
    if keys.unseen or keys.keyless:  # one that is in no pair at all is still not looked at
        status = "overflow" if keys.keyless and left else "partial"
    return Account(
        declared.pass_id, NO_KEY, len(keys.without | keys.unseen), 0, 0,
        len(keys.without - keys.unseen), None if keys.unseen else left, status,
    )  # fmt: skip


__all__ = [
    "NO_KEY",
    "WHOLE",
    "Eligible",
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
