"""Numbers at the limits of ``Decimal``, ``int`` and the interpreter are refused as problems,
never as escaping exceptions or hangs.

At registration, a count or ``multipleOf`` out of range is a selection problem and a short huge
count is refused promptly. In an instance, an integer beyond the interpreter's integer-string
limit and a ``JsonNumber`` exponent out of range are non-JSON instances.

See ADR-024 (registration) and ADR-028 (instances).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap

import pytest

from engine.codec.canonical_json import JsonNumber
from engine.schemas import (
    C201,
    InstanceError,
    SchemaRegistrationError,
    SchemaValidator,
    instance_problems,
    json_instance,
)
from tests.engine.schemas.support import (
    DIGEST,
    PINNED,
    register_with_digest_prefix,
)
from tests.support.paths import REPO_ROOT

# Counts and multipleOf at Decimal's edge (registration).


@pytest.mark.parametrize(
    ("inserted", "expected"),
    [
        pytest.param(
            '"minLength": 1e1000000000000000000,',
            "minLength exceeds the count bound",
            id="min-length-huge-exponent",
        ),
        pytest.param(
            '"maxItems": 10000000000000000000,',
            "maxItems exceeds the count bound",
            id="max-items-over-the-bound",
        ),
        pytest.param(
            '"minProperties": -1e1000000000000000000,',
            "minProperties is a non-negative integer",
            id="min-properties-negative-huge",
        ),
        pytest.param(
            '"maxLength": 1.5,', "maxLength is a non-negative integer", id="max-length-fraction"
        ),
        pytest.param(
            '"multipleOf": 1e1000000000000000000,',
            "multipleOf reject_decimal_range",
            id="multiple-of-huge-exponent",
        ),
        pytest.param(
            '"multipleOf": -1e1000000000000000000,',
            "multipleOf is a positive number",
            id="multiple-of-negative-huge",
        ),
    ],
)
def test_an_out_of_range_count_or_multiple_of_is_a_selection_problem(
    closure_originals: dict[str, bytes], inserted: str, expected: str
) -> None:
    with pytest.raises(SchemaRegistrationError) as info:
        register_with_digest_prefix(closure_originals[C201.path], inserted)
    assert info.value.code == "selection"
    assert [p for p in info.value.problems if expected in p], info.value.problems


def test_a_count_at_the_bound_still_registers(closure_originals: dict[str, bytes]) -> None:
    closure_only_registry = register_with_digest_prefix(
        closure_originals[C201.path],
        '"maxLength": 9990000000000000000, "minLength": 0, "multipleOf": 7,',
    )
    assert len(closure_only_registry) == 114


_HANG_PROBE = textwrap.dedent(
    """
    import dataclasses, hashlib, json
    from engine.schemas import C201, C202, D201, F2, SchemaRegistrationError, Selection, register
    from tests.support.schemas import CLOSURE_SELECTIONS
    from tests.support.paths import REPO_ROOT

    anchor = '    "Digest": {\\n'
    text = (REPO_ROOT / C201.path).read_text(encoding="utf-8")
    data = text.replace(anchor, anchor + '      "minLength": 1e100000000,\\n').encode()
    changed = dataclasses.replace(C201, sha256=hashlib.sha256(data).hexdigest())
    documents = {C201: changed, C202: C202, D201: D201, F2: F2}
    try:
        register("X", [Selection(documents[d], s) for d, s in CLOSURE_SELECTIONS],
                 sources={C201.path: data})
        print(json.dumps({"code": None}))
    except SchemaRegistrationError as exc:
        print(json.dumps({"code": exc.code, "problems": list(exc.problems)}))
    """
)


def test_a_short_huge_count_is_refused_promptly_not_built_as_an_int() -> None:
    """``{"minLength": 1e100000000}`` is refused within the time budget, not built as an ``int``
    from the ``Decimal`` (which hung ``register`` for more than 150 s). The timeout turns a hang
    into a failure. See ADR-024."""
    try:
        completed = subprocess.run(
            [sys.executable, "-c", _HANG_PROBE],
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
            cwd=REPO_ROOT,
            env=os.environ.copy(),
        )
    except subprocess.TimeoutExpired:
        pytest.fail("register did not return within 60 s for minLength 1e100000000")
    outcome = json.loads(completed.stdout.strip().splitlines()[-1])
    assert outcome["code"] == "selection"
    assert any("minLength exceeds the count bound" in p for p in outcome["problems"])


# Integers and exponents at the interpreter's limits (instances).


def test_an_over_long_integer_is_a_non_json_instance(composed_validator: SchemaValidator) -> None:
    """An integer beyond the interpreter's integer-string limit is a non-JSON instance
    (``InstanceError``), not a ``ValueError`` from the engine's messages. The bound is the
    interpreter's own limit, which the stdlib parser enforces, so no parsed instance is refused;
    it is exact at the boundary. See ADR-028."""
    limit = sys.get_int_max_str_digits()
    assert limit == 4300
    with pytest.raises(InstanceError, match="integer-string limit"):
        composed_validator.validate(10**5000, DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="integer-string limit"):
        composed_validator.validate({"hex": -(10**limit)}, DIGEST, **PINNED)
    assert instance_problems(10**limit - 1) == []  # 4300 digits: within the limit
    assert instance_problems(-(10**limit) + 1) == []
    assert instance_problems([10**limit]) == [
        "/0: integer exceeds the interpreter's integer-string limit (ADR-028)"
    ]
    assert instance_problems(json.loads("9" * limit)) == []


def test_json_instance_refuses_out_of_range_exponents_with_instance_error() -> None:
    """A ``JsonNumber`` exponent out of range, negative or positive, is an ``InstanceError``,
    never a ``CodecError`` from ``as_decimal``. See ADR-028."""
    for exponent in (-(10**30), -5000, -4096, 4096, 10**30):
        with pytest.raises(InstanceError, match=f"exponent {exponent} is out of range"):
            json_instance(JsonNumber(False, "1", exponent))
    assert json_instance(JsonNumber(False, "5", -1)) == 0.5
    assert json_instance(JsonNumber(False, "1", 4095)) == 10**4095


def test_json_instance_refuses_an_integer_beyond_a_lowered_limit(
    lowered_int_digit_limit: int,
) -> None:
    """With a lowered interpreter limit a convertible ``JsonNumber`` that would exceed it is
    refused, not handed to ``validate`` (the conversion side of the bound). See ADR-028."""
    assert sys.get_int_max_str_digits() == lowered_int_digit_limit == 1000
    with pytest.raises(InstanceError, match="integer of 2001 digits"):
        json_instance(JsonNumber(False, "1", 2000))
    assert json_instance(JsonNumber(False, "1", 999)) == 10**999
