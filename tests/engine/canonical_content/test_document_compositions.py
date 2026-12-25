"""The compositions over registered definitions agree with the original definitions (ADR-191 §2,
ADR-193 §8: the allocation composition is the transaction's one reading).

``PartitionContent`` (D202) and ``EffectAllocationManifest``/``AllocationPartition`` (D201) are not
in the production registry; the production decoders judge them through the one validator over
registered definitions plus their closed member sets. Each decoder's verdict is compared with the
independent oracle (the one validator over a registry extended with the original definitions) on
the fixtures and on mutants of every member. This is the schema-validity check D-DATA00F1-2 owed
for the two corpus bodies (D201 correction_registry/2 ``allocation-AB`` and /18
``native-allocation-AB``).
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator, Mapping
from typing import Any

import pytest

from engine.canonical_commits import (
    CommitRefusal,
    decode_allocation,
    decode_allocation_partition,
    plain_copy,
)
from engine.canonical_content import decode_manifest, decode_partition
from engine.schemas import D201, D202, InstanceError
from tests.support.canonical_commits import d201_registry
from tests.support.canonical_content import d202_example, oracle_valid
from tests.support.deadlines import time_limit

LONG = "x" * 513
BAD_DIGEST = "Z" * 64


def accepts(decoder: Callable[[Any], Any], body: Any) -> bool:
    try:
        decoder(body)
    except CommitRefusal:
        return False
    return True


def mutants(body: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Every member removed, replaced by a wrong type, an over-long identifier or a bad digest,
    plus an extra member, applied one at a time (recursively into the first list item)."""
    found: list[tuple[str, dict[str, Any]]] = []

    def walk(node: Any, path: list[Any]) -> None:
        if isinstance(node, dict):
            for key in list(node):
                for label, value in (
                    ("removed", None), ("int", 7), ("long", LONG), ("empty", ""),
                    ("digest", BAD_DIGEST), ("list", []), ("zero", 0),
                ):  # fmt: skip
                    mutant = copy.deepcopy(body)
                    target = mutant
                    for step in path:
                        target = target[step]
                    if label == "removed":
                        del target[key]
                    else:
                        target[key] = value
                    found.append((f"{'/'.join(map(str, [*path, key]))}:{label}", mutant))
                walk(node[key], [*path, key])
            mutant = copy.deepcopy(body)
            target = mutant
            for step in path:
                target = target[step]
            target["extra"] = True
            found.append((f"{'/'.join(map(str, path))}:extra", mutant))
        elif isinstance(node, list) and node:
            walk(node[0], [*path, 0])

    walk(body, [])
    return found


ALLOCATIONS = {
    "allocation-AB": d201_registry(2),
    "native-allocation-AB": d201_registry(18),
    "two-scope-complete": d202_example(23)["instance"],
    "two-scope-wrong-owner": d202_example(28)["instance"],
}


@pytest.mark.parametrize("name", sorted(ALLOCATIONS))
def test_the_allocation_bodies_are_schema_valid_by_the_composition_and_the_oracle(
    name: str,
) -> None:
    body = ALLOCATIONS[name]
    assert oracle_valid(body, D201, "EffectAllocationManifest")
    assert accepts(decode_allocation, body)


@pytest.mark.parametrize("name", sorted(ALLOCATIONS))
def test_every_allocation_mutant_gets_the_oracles_verdict(name: str) -> None:
    disagreements = [
        label
        for label, mutant in mutants(copy.deepcopy(ALLOCATIONS[name]))
        if accepts(decode_allocation, mutant)
        != oracle_valid(mutant, D201, "EffectAllocationManifest")
    ]
    assert disagreements == []


def partitioned_allocation() -> dict[str, Any]:
    return {
        "artifact": {"kind": "EffectAllocationManifest", "id": "p", "version": "1",
                     "digest": "0" * 64},
        "form": "partitioned",
        "partitions": [
            {
                "partition_ref": {"kind": "AllocationPartition", "id": "ap-0", "version": "1",
                                  "digest": "1" * 64},
                "first_effect_key": "k0",
                "last_effect_key": "k1",
                "count": 2,
            }
        ],
        "total_count": 2,
        "complete": True,
    }  # fmt: skip


def allocation_partition() -> dict[str, Any]:
    return {
        "artifact": {"kind": "AllocationPartition", "id": "ap-0", "version": "1",
                     "digest": "1" * 64},
        "allocations": [
            {"effect_key": "k0", "owning_scope_id": "A"},
            {"effect_key": "k1", "owning_scope_id": "B"},
        ],
        "first_effect_key": "k0",
        "last_effect_key": "k1",
        "count": 2,
    }  # fmt: skip


def test_the_partitioned_allocation_form_and_its_partitions_get_the_oracles_verdict() -> None:
    body = partitioned_allocation()
    assert accepts(decode_allocation, body)
    assert oracle_valid(body, D201, "EffectAllocationManifest")
    part = allocation_partition()
    assert accepts(decode_allocation_partition, part)
    assert oracle_valid(part, D201, "AllocationPartition")
    wrong = [
        label
        for label, mutant in mutants(body)
        if accepts(decode_allocation, mutant)
        != oracle_valid(mutant, D201, "EffectAllocationManifest")
    ] + [
        label
        for label, mutant in mutants(part)
        if accepts(decode_allocation_partition, mutant)
        != oracle_valid(mutant, D201, "AllocationPartition")
    ]
    assert wrong == []


@pytest.mark.parametrize("index", [15, 16])
def test_every_partition_mutant_gets_the_oracles_verdict(index: int) -> None:
    body = d202_example(index)["instance"]
    assert accepts(decode_partition, body)
    shallow = [(l, m) for l, m in mutants(body) if l.count("/") <= 1]  # noqa: E741
    disagreements = [
        label
        for label, mutant in shallow
        if accepts(decode_partition, mutant) != oracle_valid(mutant, D202, "PartitionContent")
    ]
    assert disagreements == []
    assert len(shallow) > 100


@pytest.mark.parametrize(
    ("member", "value"),
    [("contract_type", "ContentManifest"), ("storage_form", "partitioned"), ("partition_id", "")],
)
def test_the_two_members_a_partition_differs_in_are_checked(member: str, value: Any) -> None:
    body = d202_example(15)["instance"]
    body[member] = value
    assert not oracle_valid(body, D202, "PartitionContent")
    with pytest.raises(CommitRefusal) as caught:
        decode_partition(body)
    assert caught.value.code == "partition_shape"


# ADR-193 §8 (audit 7, 8): what is not JSON, or cannot be stored, is a typed refusal, never a raw
# error; the composition differs from the oracle only where the decision is recorded.


def nested(depth: int) -> Any:
    value: Any = "leaf"
    for _ in range(depth):
        value = [value]
    return value


def refusal_of(decoder: Callable[[Any], Any], body: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        decoder(body)
    return caught.value.code


def test_a_lone_surrogate_partition_id_is_refused_as_the_oracle_refuses_it() -> None:
    body = d202_example(15)["instance"]
    body["partition_id"] = "p-\ud800"
    with pytest.raises(InstanceError):  # the oracle refuses it as non-JSON
        oracle_valid(body, D202, "PartitionContent")
    assert refusal_of(decode_partition, body) == "partition_shape"


def test_an_integer_beyond_the_digit_limit_is_refused_as_the_oracle_refuses_it() -> None:
    body = partitioned_allocation()
    body["total_count"] = 10**5000
    with pytest.raises(InstanceError):  # the oracle refuses it as non-JSON
        oracle_valid(body, D201, "EffectAllocationManifest")
    assert refusal_of(decode_allocation, body) == "allocation_manifest"


def test_an_integral_float_count_is_refused_by_the_recorded_decision() -> None:
    """JSON Schema's integer admits 1.0; the one codec seals no binary float, so the transaction
    refuses it (ADR-193 §8: the composition's one deliberate difference)."""
    body = allocation_partition()
    body["count"] = 2.0
    assert oracle_valid(body, D201, "AllocationPartition")
    assert refusal_of(decode_allocation_partition, body) == "allocation_manifest"


@pytest.mark.parametrize(
    ("decoder", "body", "member"),
    [
        (decode_partition, lambda: d202_example(15)["instance"], "partition_id"),
        (decode_manifest, lambda: d202_example(10)["instance"], "contract_type"),
        (decode_allocation, partitioned_allocation, "form"),
    ],
    ids=["partition", "manifest", "allocation"],
)
def test_a_nul_anywhere_is_refused_before_anything_is_stored(
    decoder: Callable[[Any], Any], body: Callable[[], dict[str, Any]], member: str
) -> None:
    value = body()
    value[member] = str(value[member]) + "\x00"
    assert refusal_of(decoder, value) == "nul_character"
    keyed = body()
    keyed["extra\x00"] = 1
    assert refusal_of(decoder, keyed) == "nul_character"


@pytest.mark.parametrize(
    ("decoder", "body", "code"),
    [
        (decode_partition, lambda: d202_example(15)["instance"], "partition_shape"),
        (decode_manifest, lambda: d202_example(10)["instance"], "content_shape"),
        (decode_allocation, partitioned_allocation, "allocation_manifest"),
        (decode_allocation_partition, allocation_partition, "allocation_manifest"),
    ],
    ids=["partition", "manifest", "allocation", "allocation-partition"],
)
def test_deep_nesting_is_refused_typed(
    decoder: Callable[[Any], Any], body: Callable[[], dict[str, Any]], code: str
) -> None:
    value = body()
    value["deep"] = nested(5_000)
    assert refusal_of(decoder, value) == code


def _cyclic(value: dict[str, Any]) -> None:
    value["loop"] = value


def _cyclic_list(value: dict[str, Any]) -> None:
    inner: list[Any] = []
    inner.append(inner)
    value["loop"] = [inner]


def _shared(value: dict[str, Any]) -> None:
    twice: dict[str, Any] = {"x": [1]}
    value["first"] = twice
    value["second"] = [twice]


@pytest.mark.parametrize(
    "graft", [_cyclic, _cyclic_list, _shared], ids=["self-cycle", "list-cycle", "shared"]
)
@pytest.mark.parametrize(
    ("decoder", "body", "code"),
    [
        (decode_partition, lambda: d202_example(15)["instance"], "partition_shape"),
        (decode_manifest, lambda: d202_example(10)["instance"], "content_shape"),
        (decode_allocation, partitioned_allocation, "allocation_manifest"),
        (decode_allocation_partition, allocation_partition, "allocation_manifest"),
    ],
    ids=["partition", "manifest", "allocation", "allocation-partition"],
)
def test_a_cyclic_or_shared_body_is_refused_typed(
    decoder: Callable[[Any], Any],
    body: Callable[[], dict[str, Any]],
    code: str,
    graft: Callable[[dict[str, Any]], None],
) -> None:
    """Re-review MINOR-B: a JSON value is a tree (``instance_problems``), so the copy refuses a
    cycle or a container met on two paths while walking, instead of never returning."""
    value = body()
    graft(value)
    with time_limit(10), pytest.raises(CommitRefusal) as caught:
        decoder(value)
    where = "a container on two paths" if graft is _shared else "a cycle"
    assert (caught.value.code, caught.value.detail) == (code, f"not plain JSON: {where}")


def test_the_copy_refuses_a_shared_container_that_the_members_would_admit() -> None:
    twice: list[Any] = [1]
    with pytest.raises(CommitRefusal) as caught:
        plain_copy({"a": twice, "b": {"c": twice}}, "content_shape")
    assert caught.value.detail == "not plain JSON: a container on two paths"
    assert plain_copy({"a": (), "b": ()}, "content_shape") == {"a": [], "b": []}


class _Endless(Mapping[str, Any]):
    """A mapping that builds a fresh, equally endless child on every access."""

    def __getitem__(self, key: str) -> Any:
        if key != "next":
            raise KeyError(key)
        return _Endless()

    def __iter__(self) -> Iterator[str]:
        return iter(["next"])

    def __len__(self) -> int:
        return 1


class _Fresh(Mapping[str, Any]):
    """A mapping that builds fresh children on every access, ``levels`` deep."""

    def __init__(self, levels: int) -> None:
        self.levels = levels

    def __getitem__(self, key: str) -> Any:
        if key not in {str(n) for n in range(20)}:
            raise KeyError(key)
        return _Fresh(self.levels - 1) if self.levels > 1 else {}

    def __iter__(self) -> Iterator[str]:
        return iter(str(n) for n in range(20))

    def __len__(self) -> int:
        return 20


class _Longer(list[Any]):
    """A list that yields more members than its length."""

    def __iter__(self) -> Iterator[Any]:
        yield from (1, 2, 3)


def test_the_copy_bounds_its_walk() -> None:
    """Re-review NIT-4 (ADR-197 §8): the depth bound is applied while walking (a lazily endless
    mapping ends), every entered container is kept alive (a mapping that builds its children on
    access recycles no identity, so it is never "on two paths"), and a sequence that yields past
    its length is a typed refusal, never a raw ``IndexError``."""
    with time_limit(10), pytest.raises(CommitRefusal) as caught:
        plain_copy({"a": _Endless()}, "content_shape")
    assert (caught.value.code, caught.value.detail) == (
        "content_shape", "not plain JSON: deeper than 128",
    )  # fmt: skip
    deep: dict[str, Any] = {}
    node = deep
    for _ in range(127):  # the root and 127 nested containers: the deepest plain JSON
        node["n"] = {}
        node = node["n"]
    assert plain_copy(deep, "content_shape") == deep
    node["n"] = {}
    with pytest.raises(CommitRefusal):
        plain_copy(deep, "content_shape")
    copied = plain_copy({"fresh": _Fresh(2)}, "content_shape")
    assert copied == {"fresh": {str(n): {str(m): {} for m in range(20)} for n in range(20)}}
    with pytest.raises(CommitRefusal) as caught:
        plain_copy({"a": _Longer([1])}, "content_shape")
    assert caught.value.detail == "not plain JSON: a sequence past its length"
