"""D202 condition parameter artifacts (C202 ``Parameter_ConditionParameters``): typed exact
comparison and three-valued Kleene logic over selector and literal operands.

The parameters are decoded closed (every member, constant and bound of the definition and its
``Parameter_ConditionExpression``/``Parameter_ConditionOperand`` variants; a literal operand is a
D202 ``ValuePayload`` checked by the one schema validator); nesting deeper than ``max_depth`` is
refused, and a cyclic or over-deep body is refused before anything copies it.
``eq``/``ne``/``lt``/``le``/``gt``/``ge`` compare typed values exactly (``logic``): a nonpresent,
null, invalid or unknown operand is unknown, operands of different types an error.
``is_native_state`` tests a genuine native state only: a present native cell is ``present``, a
preserved nonpresent state is itself, and the program constant ``null`` or a derived literal is
no native state (false). A literal operand is a program constant, never a native value: a literal
whose payload claims inherited native provenance is refused at decode, and ``is_native_state``
reads only selector operands. A selector operand is read only from an admitted record whose input
schema is exactly its ``input_schema_ref`` (kind, ID, version, digest); any other record, or one
admitted without a schema ref, makes the operand unknown. ``and``/``or``/``not`` are Kleene.
Unknown and error both abstain (``unknown_behavior`` and ``error_behavior`` are ``abstain``):
neither is ever false.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.schemas import C202, InstanceError, schema_validator
from engine.semantic_rules import RuleRefusal, freeze, parse_selector, plain

from .evaluation import read_selector
from .frame import ExecutionFrame, require_tree
from .logic import compare, kleene_and, kleene_not, kleene_or, truth
from .records import RuntimeRefusal
from .values import Failure, Lineage, NativeNonpresent, Present, Result, native_cell
from .vocabulary import (
    FALSE,
    NATIVE_STATES,
    ORDER_OPERATORS,
    TRUE,
    UNKNOWN,
    UNKNOWN_TRUTH,
    Truth,
)

_COMPARISONS: Final = ("eq", "ne", *ORDER_OPERATORS)
_VERSION_REF: Final = ("kind", "id", "version", "digest")
_MAX_DEPTH: Final = 32
_MAX_OPERANDS: Final = 1024


@dataclass(frozen=True, slots=True)
class ConditionOutcome:
    """The condition's value and the lineage of every operand consulted; ``abstains`` when the
    value is unknown or an error."""

    value: Truth
    lineage: Lineage

    @property
    def abstains(self) -> bool:
        return self.value not in (TRUE, FALSE)


def _fail(pointer: str) -> RuntimeRefusal:
    return RuntimeRefusal("invalid", "condition_parameters_invalid", pointer)


def _members(value: Any, names: tuple[str, ...], pointer: str) -> Mapping[str, Any]:
    if type(value) is not dict or set(value) != set(names):
        raise _fail(pointer)
    return value


def _text(value: Any, pointer: str) -> None:
    if type(value) is not str or not value:
        raise _fail(pointer)


def _operand(value: Any, pointer: str) -> None:
    kind = value.get("kind") if type(value) is dict else None
    if kind == "source_selector":
        operand = _members(value, ("kind", "selector", "input_schema_ref"), pointer)
        _text(operand["selector"], f"{pointer}/selector")
        ref = _members(operand["input_schema_ref"], _VERSION_REF, f"{pointer}/input_schema_ref")
        for name in _VERSION_REF:
            _text(ref[name], f"{pointer}/input_schema_ref/{name}")
    elif kind == "literal":
        operand = _members(value, ("kind", "value"), pointer)
        try:
            checked = schema_validator().validate(
                plain(operand["value"]),
                C202.uri,
                "/$defs/Port_D202_ValuePayload",
                version=C202.version,
                digest=C202.sha256,
            )
        except InstanceError:
            raise _fail(f"{pointer}/value") from None
        if not checked.valid:
            raise _fail(f"{pointer}/value")
        if operand["value"].get("kind") == "inherited_native":
            raise _fail(f"{pointer}/value")  # a program literal never claims native provenance
    else:
        raise _fail(pointer)


def _expression(value: Any, pointer: str, depth: int, limit: int) -> None:
    if depth > limit:
        raise RuntimeRefusal("invalid", "condition_too_deep", pointer)
    op = value.get("op") if type(value) is dict else None
    if op in _COMPARISONS:
        node = _members(value, ("op", "left", "right"), pointer)
        _operand(node["left"], f"{pointer}/left")
        _operand(node["right"], f"{pointer}/right")
    elif op == "is_native_state":
        node = _members(value, ("op", "input", "native_state"), pointer)
        _operand(node["input"], f"{pointer}/input")
        if node["native_state"] not in NATIVE_STATES:
            raise _fail(f"{pointer}/native_state")
    elif op in ("and", "or"):
        node = _members(value, ("op", "operands"), pointer)
        operands = node["operands"]
        if type(operands) is not list or not 2 <= len(operands) <= _MAX_OPERANDS:
            raise _fail(f"{pointer}/operands")
        for i, child in enumerate(operands):
            _expression(child, f"{pointer}/operands/{i}", depth + 1, limit)
    elif op == "not":
        node = _members(value, ("op", "input"), pointer)
        _expression(node["input"], f"{pointer}/input", depth + 1, limit)
    else:
        raise _fail(pointer)


def decode_condition_parameters(raw: Any) -> Mapping[str, Any]:
    """A closed D202 ``ConditionParameters`` body (module docstring), else a refusal."""
    names = (
        "expression",
        "unknown_behavior",
        "error_behavior",
        "comparison_collation",
        "max_depth",
    )
    require_tree(raw, "condition_parameters_invalid", "")  # before any recursive copy
    body = _members(raw, names, "")
    for member, constant in (
        ("unknown_behavior", "abstain"),
        ("error_behavior", "abstain"),
        ("comparison_collation", "typed_exact"),
    ):
        if body[member] != constant:
            raise _fail(f"/{member}")
    depth = body["max_depth"]
    if type(depth) is not int or not 1 <= depth <= _MAX_DEPTH:
        raise _fail("/max_depth")
    _expression(body["expression"], "/expression", 1, depth)
    decoded: Mapping[str, Any] = freeze(plain(body))
    return decoded


def _value(operand: Mapping[str, Any], frame: ExecutionFrame, pointer: str) -> Result:
    if operand["kind"] == "literal":
        return Present(freeze(plain(operand["value"])))
    selector = str(operand["selector"])
    try:
        parsed = parse_selector(selector, f"{pointer}/selector")
    except RuleRefusal:
        raise _fail(f"{pointer}/selector") from None
    alias = parsed.alias or frame.default_alias
    record = None if alias is None else frame.records.get(alias)
    stated = operand["input_schema_ref"]
    if record is not None and (
        record.schema_ref is None
        or any(record.schema_ref[name] != stated[name] for name in _VERSION_REF)
    ):
        lineage = Lineage((record.input_ref,), (selector,))
        return Failure(UNKNOWN, "input_schema_not_admitted", lineage=lineage)
    return read_selector(selector, frame, pointer)


def _native_state(result: Result) -> str | None:
    """The genuine native state ``result`` carries. A literal operand never has one, with no
    operand test needed: decode refuses a literal claiming ``inherited_native`` provenance, so its
    ``Present`` is never a native cell, and only a selector read yields ``NativeNonpresent``
    (ADR-198 §3: the former operand-kind guard was an equivalent mutant and is removed)."""
    if native_cell(result) is not None:
        return "present"
    return result.native_state if isinstance(result, NativeNonpresent) else None


def _evaluate(
    node: Mapping[str, Any], frame: ExecutionFrame, pointer: str
) -> tuple[Truth, Lineage]:
    op = node["op"]
    if op in ("and", "or"):
        parts = [
            _evaluate(c, frame, f"{pointer}/operands/{i}") for i, c in enumerate(node["operands"])
        ]
        combine = kleene_and if op == "and" else kleene_or
        return combine(p[0] for p in parts), Lineage().merge(*(p[1] for p in parts))
    if op == "not":
        inner, lineage = _evaluate(node["input"], frame, f"{pointer}/input")
        return kleene_not(inner), lineage
    if op == "is_native_state":
        operand = _value(node["input"], frame, f"{pointer}/input")
        if isinstance(operand, Failure) or operand.state == "conflict":
            return UNKNOWN_TRUTH, operand.lineage
        state = _native_state(operand)
        return truth(state == node["native_state"]), operand.lineage
    left = _value(node["left"], frame, f"{pointer}/left")
    right = _value(node["right"], frame, f"{pointer}/right")
    return compare(op, left, right), left.lineage.merge(right.lineage)


def evaluate_condition_parameters(
    parameters: Mapping[str, Any], frame: ExecutionFrame
) -> ConditionOutcome:
    """The three-valued value of decoded condition parameters over ``frame``."""
    value, lineage = _evaluate(parameters["expression"], frame, "/expression")
    return ConditionOutcome(value, lineage)
