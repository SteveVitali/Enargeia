"""REPAIR01B second-audit corrections for DATA00J0 (ADR-024).

Finding 2 (a count or ``multipleOf`` whose exponent ``Decimal``/``int`` cannot handle is a
registration problem, never an escaping exception or a hang) and finding 3 (a ``$ref`` must land
on a schema *position*, not merely on an object or a boolean). Each test fails on the tree at
``c7d52700`` (the run ledger records the run). No committed byte is edited: the probes hash their
own altered copies of C201.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import subprocess
import sys
import textwrap

import pytest

from engine.schemas import (
    C201,
    C202,
    D201,
    F2,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    register,
)
from tests.support.paths import REPO_ROOT
from tests.support.schemas import CLOSURE_SELECTIONS

_ANCHOR = '    "Digest": {\n'


def _register_with_digest_prefix(original: bytes, inserted: str) -> SchemaRegistry:
    """Register J0's selections with ``inserted`` (keyword members) added at the start of C201
    ``Digest``, in re-hashed source bytes."""
    text = original.decode("utf-8")
    assert text.count(_ANCHOR) == 1
    data = text.replace(_ANCHOR, _ANCHOR + "      " + inserted + "\n").encode("utf-8")
    changed = dataclasses.replace(C201, sha256=hashlib.sha256(data).hexdigest())
    documents = {C201: changed, C202: C202, D201: D201, F2: F2}
    selections = [Selection(documents[d], s) for d, s in CLOSURE_SELECTIONS]
    return register("X", selections, sources={C201.path: data})


# --- finding 2: counts and multipleOf at Decimal's edge ------------------------------------


@pytest.mark.parametrize(
    ("inserted", "expected"),
    [
        ('"minLength": 1e1000000000000000000,', "minLength exceeds the count bound"),
        ('"maxItems": 10000000000000000000,', "maxItems exceeds the count bound"),
        ('"minProperties": -1e1000000000000000000,', "minProperties is a non-negative integer"),
        ('"maxLength": 1.5,', "maxLength is a non-negative integer"),
        ('"multipleOf": 1e1000000000000000000,', "multipleOf reject_decimal_range"),
        ('"multipleOf": -1e1000000000000000000,', "multipleOf is a positive number"),
    ],
)
def test_an_out_of_range_count_or_multiple_of_is_a_selection_problem(
    originals: dict[str, bytes], inserted: str, expected: str
) -> None:
    with pytest.raises(SchemaRegistrationError) as info:
        _register_with_digest_prefix(originals[C201.path], inserted)
    assert info.value.code == "selection"
    assert [p for p in info.value.problems if expected in p], info.value.problems


def test_a_count_at_the_bound_still_registers(originals: dict[str, bytes]) -> None:
    closure_only_registry = _register_with_digest_prefix(
        originals[C201.path], '"maxLength": 9990000000000000000, "minLength": 0, "multipleOf": 7,'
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
    """``{"minLength": 1e100000000}`` hung ``register`` for more than 150 s at ``c7d52700``
    (``int(Decimal)`` in ``shape._integer``). The timeout guard turns a hang into a failure."""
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


# --- finding 3: a $ref lands on a schema position -------------------------------------------


@pytest.mark.parametrize(
    "ref",
    [
        "#/$defs/Digest/properties",  # the bare map of a schema-map keyword
        "#/$defs/Digest/examples/0",  # an object inside examples
        "#/$defs/Digest/const",  # an object const
        "#/$defs/Digest/default",
    ],
)
def test_a_ref_to_an_object_that_is_not_a_schema_position_is_refused(
    originals: dict[str, bytes], ref: str
) -> None:
    inserted = (
        '"examples": [{"type": "string"}], "const": {"type": "string"}, '
        '"default": true, "allOf": [true], "not": {"$ref": "' + ref + '"},'
    )
    with pytest.raises(SchemaRegistrationError) as info:
        _register_with_digest_prefix(originals[C201.path], inserted)
    assert info.value.code == "closure"
    assert len(info.value.problems) == 1
    assert ref in info.value.problems[0] and "not a schema position" in info.value.problems[0]


def test_resolve_ref_refuses_a_non_schema_position_directly(
    closure_only_registry: SchemaRegistry,
) -> None:
    owner = closure_only_registry.lookup_uri(f"{C202.uri}#/$defs/ArtifactDescriptor")
    for ref in ("#/$defs/ArtifactRef/properties", f"{C201.uri}#/$defs/Digest/properties"):
        with pytest.raises(SchemaLookupError, match="not a schema position"):
            closure_only_registry.resolve_ref(owner, ref)


def test_schema_positions_still_resolve(originals: dict[str, bytes]) -> None:
    inserted = (
        '"allOf": [{"not": {"items": {"prefixItems": [true]}}}], '
        '"$defs": {"Inner": {"if": true, "then": {"contains": false}, "else": true}}, '
        '"dependentSchemas": {"a": {"propertyNames": true}}, '
        '"patternProperties": {"^x": {"unevaluatedProperties": false}}, '
        '"anyOf": [{"$ref": "#/$defs/Digest/allOf/0/not/items/prefixItems/0"}, '
        '{"$ref": "#/$defs/Digest/$defs/Inner/then/contains"}, '
        '{"$ref": "#/$defs/Digest/dependentSchemas/a/propertyNames"}, '
        '{"$ref": "#/$defs/Digest/patternProperties/^x/unevaluatedProperties"}, '
        '{"$ref": "#/$defs/Digest/properties/hex"}, '
        '{"$ref": "#/$defs/Digest/additionalProperties"}, {"$ref": "#/$defs/Digest"}],'
    )
    closure_only_registry = _register_with_digest_prefix(originals[C201.path], inserted)
    assert closure_only_registry.closure_problems() == []


def test_every_registered_body_ref_lands_on_a_schema_position() -> None:
    from engine.schemas import schema_registry

    union = schema_registry()
    resolved = [union.resolve_ref(entry, ref) for entry in union for _at, ref in entry.refs()]
    assert len(union) == 180 and resolved  # every one resolves under the repaired check
    assert union.closure_problems() == []
