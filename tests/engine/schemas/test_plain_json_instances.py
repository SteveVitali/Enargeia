"""Only plain JSON reaches the validator: an instance holding a lone surrogate, a cycle, a
container reached twice, nesting deeper than the codec's bound, an ``int`` beyond the integer
limit or a value of a subclass or foreign type is refused as non-JSON (``InstanceError`` from
``validate`` and ``json_instance``; one problem per occurrence from ``instance_problems``), and the
refusal terminates promptly.

See ADR-026, ADR-027 and ADR-028 (E1-02-001, E1-02-002, E1-02-r2-002, E1-02-r2-005).
"""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
import textwrap
from typing import Any

import pytest

from engine import schemas
from engine.codec import canonical_json as cjson
from engine.codec.canonical_json import MAX_NESTING_DEPTH, JsonNumber
from engine.schemas import (
    InstanceError,
    SchemaValidator,
    instance_problems,
    json_instance,
)
from tests.engine.schemas.support import (
    DIGEST,
    IR,
    PINNED,
    digest_instance,
)
from tests.support.deadlines import output_after_ready, time_limit
from tests.support.paths import REPO_ROOT
from tests.support.schemas import c202_entry

# Lone surrogates.


def test_a_lone_surrogate_on_a_pattern_path_is_a_non_json_instance(
    composed_validator: SchemaValidator,
) -> None:
    """A lone surrogate on a ``pattern`` path is refused as non-JSON before the ECMA engine sees
    it (it raised ``UnicodeEncodeError`` there). See E1-02-001."""
    with pytest.raises(InstanceError, match="lone surrogate"):
        composed_validator.validate(digest_instance("\ud800" * 64), DIGEST, **PINNED)
    assert instance_problems(digest_instance("\ud800" * 64)) == [
        "/hex: string holds a lone surrogate (not JSON text)"
    ]


def test_a_lone_surrogate_on_a_non_pattern_path_is_a_non_json_instance(
    composed_validator: SchemaValidator,
) -> None:
    """A lone surrogate anywhere is refused as non-JSON, not validated to an ordinary keyword
    failure. See E1-02-001."""
    with pytest.raises(InstanceError, match="lone surrogate"):
        composed_validator.validate(digest_instance("a" * 64, subject="\udfff"), DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="lone surrogate"):
        json_instance({"a": ["ok", "x\udc00y"]})


def test_a_lone_surrogate_member_name_is_a_non_json_instance(
    composed_validator: SchemaValidator,
) -> None:
    instance = {**digest_instance("a" * 64), "\ud83d": 1}
    assert instance_problems(instance) == ["/: member name holds a lone surrogate (not JSON text)"]
    with pytest.raises(InstanceError, match="lone surrogate"):
        composed_validator.validate(instance, DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="lone surrogate"):
        json_instance({"\udfff": 1})
    # Scalar text outside the BMP (a valid pair decoded to one code point) stays JSON text.
    assert instance_problems({"\U0001f600": "\U0001f600"}) == []
    assert composed_validator.validate(digest_instance("a" * 64), DIGEST, **PINNED).valid


# Cycles, depth and shared containers.


def _nested(depth: int) -> list[Any]:
    """``depth`` nested arrays: ``[]`` is 1, ``[[]]`` is 2 (cjson's count)."""
    value: list[Any] = []
    for _ in range(depth - 1):
        value = [value]
    return value


def _cycles() -> list[object]:
    direct: dict[str, Any] = {}
    direct["self"] = direct
    listed: list[Any] = []
    listed.append(listed)
    a: dict[str, Any] = {"x": 1}
    b: list[Any] = [a]
    a["back"] = {"via": b}  # a -> {via} -> b -> a
    return [direct, listed, a]


@pytest.mark.parametrize(
    "index",
    [
        pytest.param(0, id="dict-holding-itself"),
        pytest.param(1, id="list-holding-itself"),
        pytest.param(2, id="cycle-through-a-list"),
    ],
)
def test_a_cyclic_instance_is_reported_and_terminates(
    composed_validator: SchemaValidator, index: int
) -> None:
    """A cyclic instance is reported and refused, and the walk terminates (it looped forever;
    the time limit turns that into a failure). See E1-02-002."""
    instance = _cycles()[index]
    with time_limit(5):
        problems = instance_problems(instance)
        assert problems and all("cyclic reference" in p for p in problems)
        with pytest.raises(InstanceError, match="cyclic"):
            composed_validator.validate(instance, DIGEST, **PINNED)


def test_json_instance_refuses_cycles_and_over_deep_values_without_recursion_error() -> None:
    """``json_instance`` refuses cycles and over-deep values as ``InstanceError``, not
    ``RecursionError``; the bound is the codec's."""
    for cyclic in _cycles():
        with time_limit(5), pytest.raises(InstanceError, match="cyclic"):
            json_instance(cyclic)  # type: ignore[arg-type]
    with pytest.raises(InstanceError, match=f"deeper than {MAX_NESTING_DEPTH}"):
        json_instance(_nested(5000))
    with pytest.raises(InstanceError, match=f"deeper than {MAX_NESTING_DEPTH}"):
        json_instance(_nested(MAX_NESTING_DEPTH + 1))
    # The bound is cjson's: a value cjson itself would parse converts.
    deepest = _nested(MAX_NESTING_DEPTH)
    assert cjson.parse(json.dumps(deepest).encode()) == deepest
    assert json_instance(deepest) == deepest


def test_over_deep_and_shared_instances(composed_validator: SchemaValidator) -> None:
    with pytest.raises(InstanceError, match="deeper than"):
        composed_validator.validate(_nested(5000), DIGEST, **PINNED)
    assert instance_problems(_nested(MAX_NESTING_DEPTH)) == []
    assert len(instance_problems(_nested(MAX_NESTING_DEPTH + 1))) == 1
    # A container reached by two paths is not a cycle, but it is not a JSON tree either: it is
    # refused as shared (ADR-027; ADR-026 accepted it as its tree expansion).
    shared = [1, {"k": "v"}]
    assert instance_problems({"a": shared, "b": [shared, shared]}) == [
        "/b/0: container already reached by another path (shared)",
        "/b/1: container already reached by another path (shared)",
    ]
    with pytest.raises(InstanceError, match="shared"):
        json_instance({"a": shared, "b": shared})  # type: ignore[dict-item]
    # The same value as a tree (no container object twice) is plain JSON.
    tree = {"a": shared, "b": [copy.deepcopy(shared), copy.deepcopy(shared)]}
    assert instance_problems(tree) == []
    assert json_instance(tree) == {"a": shared, "b": [shared, shared]}  # type: ignore[arg-type]


def test_a_container_reached_shallow_and_again_deep_is_refused_as_shared() -> None:
    """A shared container is refused where it recurs; the same value as a tree is still held to
    the nesting bound. See ADR-027."""
    shared = _nested(MAX_NESTING_DEPTH - 2)  # fits at depth 1, too deep at depth 3
    assert instance_problems([shared, [[shared]]]) == [
        "/1/0/0: container already reached by another path (shared)"
    ]
    assert instance_problems([shared, [shared]]) == [
        "/1/0: container already reached by another path (shared)"
    ]
    tree = [shared, [[copy.deepcopy(shared)]]]
    problems = instance_problems(tree)
    assert len(problems) == 1 and problems[0].startswith("/1/0/0/")
    assert "deeper than" in problems[0]
    with pytest.raises(InstanceError, match="deeper than"):
        json_instance(tree)  # type: ignore[arg-type]
    assert instance_problems([shared, [copy.deepcopy(shared)]]) == []


def _shared_levels(levels: int) -> list[Any]:
    """``n = [n, n]`` ``levels`` times: ``levels + 1`` containers deep, 2**levels leaves as a
    tree, but only ``levels + 1`` container objects."""
    value: list[Any] = []
    for _ in range(levels):
        value = [value, value]
    return value


SHARED = "container already reached by another path (shared)"


SHARED_VALUE = (
    f"from {schemas.__name__} import InstanceError, schema_validator, json_instance\n"
    f"from {schemas.__name__} import C201\n"
) + textwrap.dedent(
    """

    validator = schema_validator()
    value = []
    for _ in range(40):
        value = [value, value]
    calls = {
        "validate": lambda: validator.validate(
            value, f"{C201.uri}#/$defs/Digest", version=C201.version, digest=C201.sha256
        ),
        "json_instance": lambda: json_instance(value),
    }
    print("ready", flush=True)
    for name, call in calls.items():
        try:
            call()
            print(name, "accepted", flush=True)
        except InstanceError as exc:
            print(name, "refused:", str(exc).partition(";")[0], flush=True)
    """
)


def test_a_shared_container_value_is_refused_quickly() -> None:
    """A 40-level shared value is refused by ``validate`` and ``json_instance`` within the time
    budget, in a fresh interpreter that is killed after it (the 2**40-leaf expansion is built in
    C, where no interrupt runs). See ADR-027."""
    with subprocess.Popen(
        [sys.executable, "-c", SHARED_VALUE], stdout=subprocess.PIPE, text=True, cwd=REPO_ROOT
    ) as process:
        output = output_after_ready(process, "a 40-level shared value")
    first = f"{'/0' * 39}/1: {SHARED}"  # the deepest shared level is met first
    assert output.splitlines() == [f"validate refused: {first}", f"json_instance refused: {first}"]


def test_shared_containers_are_refused_by_the_walk() -> None:
    """The walk reports each shared level once, deepest first; a dict placed twice is refused
    too, while parsed JSON (which never shares a container) is accepted. See ADR-027."""
    instance = _shared_levels(40)
    # One problem per shared level (the second occurrence of each list object), deepest first.
    with time_limit(2):
        assert instance_problems(instance) == [
            f"{'/0' * k}/1: {SHARED}" for k in reversed(range(40))
        ]
    # A dict placed twice is refused too (cjson and stdlib json never share a container).
    member = {"k": "v"}
    with pytest.raises(InstanceError, match=re.escape(SHARED)):
        json_instance({"a": member, "b": [member]})
    for parsed in (cjson.parse(b'{"a":{"k":"v"},"b":[{"k":"v"}]}'),
                   json.loads('{"a":{"k":"v"},"b":[{"k":"v"}]}')):  # fmt: skip
        assert instance_problems(parsed) == []
        assert json_instance(parsed) == {"a": member, "b": [member]}


def test_instance_problems_walks_each_container_once() -> None:
    """A 120-level shared value is walked once per container (one problem per level), not as its
    2**120-leaf expansion (mutant V6). See ADR-027."""
    instance = _shared_levels(120)
    with time_limit(2):
        problems = instance_problems(instance)
    assert len(problems) == 120 and all(p.endswith(SHARED) for p in problems)


# Subclasses and foreign types.


class _OverridingStr(str):
    """A ``str`` whose ``encode`` hides its surrogate."""

    def encode(self, *args: Any, **kwargs: Any) -> bytes:  # type: ignore[override]
        return b"x"


def test_a_str_subclass_is_not_a_plain_json_value(composed_validator: SchemaValidator) -> None:
    """A ``str`` subclass is not plain JSON: ``validate`` refuses it before the ECMA ``pattern``
    and ``json_instance`` never returns it unchanged. See ADR-027."""
    hidden = _OverridingStr("\ud800" * 64)
    with pytest.raises(InstanceError, match="_OverridingStr is not a plain JSON value"):
        composed_validator.validate(digest_instance(hidden), DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="_OverridingStr is not a plain JSON value"):
        json_instance(_OverridingStr("plain text"))  # type: ignore[arg-type]
    assert instance_problems({"s": _OverridingStr("a")}) == [
        "/s: _OverridingStr is not a plain JSON value"
    ]


class _FlippingDict(dict[str, Any]):
    """Checked once, then a cycle on the next ``items()`` call."""

    calls = 0

    def items(self) -> Any:
        self.calls += 1
        if self.calls > 1:
            return {"loop": self}.items()
        return super().items()


class _PlainList(list[Any]):
    pass


def test_dict_and_list_subclasses_are_not_plain_json_values(
    composed_validator: SchemaValidator,
) -> None:
    """A dict or list subclass is not plain JSON, so ``json_instance`` never iterates it again to
    convert it. See ADR-027."""
    flipping = _FlippingDict(a=1)
    with time_limit(5), pytest.raises(InstanceError, match="_FlippingDict is not a plain JSON"):
        json_instance(flipping)
    with pytest.raises(InstanceError, match="_PlainList is not a plain JSON value"):
        json_instance({"a": _PlainList([1])})
    with pytest.raises(InstanceError, match="_FlippingDict is not a plain JSON value"):
        composed_validator.validate(_FlippingDict(digest_instance("a" * 64)), DIGEST, **PINNED)


class _Int(int):
    pass


class _Number(JsonNumber):
    pass


def test_int_and_json_number_subclasses_are_not_plain_json_values(
    composed_validator: SchemaValidator,
) -> None:
    """An ``int`` or ``JsonNumber`` subclass is not plain JSON (mutant V9, ``type(node) is int``
    -> ``isinstance``). See ADR-028."""
    assert instance_problems({"n": _Int(3)}) == ["/n: _Int is not a plain JSON value"]
    with pytest.raises(InstanceError, match="_Int is not a plain JSON value"):
        json_instance(_Int(3))  # type: ignore[arg-type]
    with pytest.raises(InstanceError, match="_Int is not a plain JSON value"):
        composed_validator.validate(_Int(3), DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="_Number is not a plain JSON value"):
        json_instance(_Number(False, "1", 0))


class _NamelessMeta(type):
    @property
    def __name__(cls) -> str:  # type: ignore[override]
        raise RuntimeError("no name")


class _Nameless(metaclass=_NamelessMeta):
    pass


def test_a_type_whose_name_raises_is_reported(composed_validator: SchemaValidator) -> None:
    """A value or member name of a type whose ``__name__`` raises is reported by its type name,
    read through ``type`` itself, never by raising. See ADR-029."""
    value, key = _Nameless(), _Nameless()
    assert instance_problems({"a": value}) == ["/a: _Nameless is not a plain JSON value"]
    assert instance_problems({key: 1}) == ["/: member name of type _Nameless is not a string"]
    with pytest.raises(InstanceError, match="_Nameless is not a plain JSON value"):
        json_instance([value])  # type: ignore[list-item]
    with pytest.raises(InstanceError, match="_Nameless is not a plain JSON value"):
        composed_validator.validate_entry([value], c202_entry(composed_validator, IR))


class _UnprintableKey:
    def __repr__(self) -> str:
        raise RuntimeError("no repr")


def test_a_member_name_whose_repr_raises_is_reported() -> None:
    """A member name whose ``repr`` raises is reported by its type, never by raising. See
    ADR-028."""
    key = _UnprintableKey()
    assert instance_problems({key: 1}) == ["/: member name of type _UnprintableKey is not a string"]
    with pytest.raises(InstanceError, match="member name of type _UnprintableKey"):
        json_instance({key: 1})  # type: ignore[dict-item]
