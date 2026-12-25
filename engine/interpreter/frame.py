"""The execution frame: the only operands an evaluation may read.

A frame holds the admitted native cells of each observation alias (C201 ``F2_NativeCell``, keyed
by the RFC 6901 pointer a selector names, each observation cited by its exact D201 ``LogicalRef``)
and the trusted native-subject binding of the observation (C202 ``NativeSubjectBinding``). There
is no ambient database lookup, locale, zone or clock: a selector the frame does not hold is not
admitted (``unknown``), never a guessed source absence; an absent field is whatever native state
its admitted cell records.

Cells, refs and the binding are checked by the one schema validator. A native number keeps its
exact token: an ``int`` or a codec ``JsonNumber`` (a binary float has already lost its lexeme and
is refused). The validator reads plain JSON only, so it checks an exact number's place by its
JSON type (an integer stand-in) while the frame keeps the exact value.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from engine.codec import MAX_NESTING_DEPTH, JsonNumber
from engine.schemas import C201, C202, D201, InstanceError, schema_validator
from engine.semantic_rules import freeze, plain

from .records import RuntimeRefusal


@dataclass(frozen=True, slots=True)
class AdmittedRecord:
    """One admitted observation: its exact ref, its cells by pointer and the exact ``VersionRef``
    of the input schema it was admitted under (``None``: not stated, so no operand that names an
    input schema can be read from it)."""

    input_ref: Mapping[str, Any] = field(repr=False)
    cells: Mapping[str, Mapping[str, Any]] = field(repr=False)
    schema_ref: Mapping[str, Any] | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ExecutionFrame:
    """The admitted records by alias, the alias a bare selector names and the trusted subject
    binding (``None``: the observation has no registered source subject)."""

    records: Mapping[str, AdmittedRecord]
    default_alias: str | None = None
    subject: Mapping[str, Any] | None = field(default=None, repr=False)


def require_tree(value: Any, code: str, pointer: str) -> None:
    """Refuse ``invalid code`` at ``pointer`` a caller structure no recursive copy may walk: one
    that reaches a container again on its own path (a cycle) or nests deeper than the one
    validator's ``MAX_NESTING_DEPTH`` containers. Iterative, so it never raises
    ``RecursionError`` itself; it runs before ``plain``/``freeze`` or the validator copies the
    value (ADR-198). Shared, acyclic subtrees are left to the validator (a copy unshares them)."""
    on_path: set[int] = set()
    stack: list[tuple[Any, int, bool]] = [(value, 0, False)]
    while stack:
        node, depth, leaving = stack.pop()
        if leaving:
            on_path.discard(id(node))
            continue
        if isinstance(node, Mapping):
            children: list[Any] = list(node.values())
        elif isinstance(node, (list, tuple)):
            children = list(node)
        else:
            continue
        if id(node) in on_path or depth >= MAX_NESTING_DEPTH:
            raise RuntimeRefusal("invalid", code, pointer)
        on_path.add(id(node))
        stack.append((node, depth, True))
        stack.extend((child, depth + 1, False) for child in reversed(children))


def shape_view(value: Any) -> Any:
    """``value`` with each exact codec number as an integer of the same JSON type position."""
    if type(value) is JsonNumber:
        return 0
    if isinstance(value, Mapping):
        return {k: shape_view(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [shape_view(v) for v in value]
    return value


def _check(instance: Any, document: Any, definition: str, code: str, pointer: str) -> None:
    try:
        result = schema_validator().validate(
            shape_view(instance),
            document.uri,
            f"/$defs/{definition}",
            version=document.version,
            digest=document.sha256,
        )
    except InstanceError:
        raise RuntimeRefusal("invalid", code, pointer) from None
    if not result.valid:
        raise RuntimeRefusal("invalid", code, pointer)


def admitted_record(
    input_ref: Mapping[str, Any],
    cells: Mapping[str, Any],
    *,
    schema_ref: Mapping[str, Any] | None = None,
) -> AdmittedRecord:
    """An admitted observation after its ref, its input schema ref and every cell are checked
    (module docstring)."""
    require_tree(input_ref, "input_ref_invalid", "/input_ref")
    _check(plain(input_ref), D201, "LogicalRef", "input_ref_invalid", "/input_ref")
    if schema_ref is not None:
        require_tree(schema_ref, "schema_ref_invalid", "/schema_ref")
        _check(plain(schema_ref), D201, "VersionRef", "schema_ref_invalid", "/schema_ref")
        schema_ref = freeze({k: plain(schema_ref)[k] for k in ("kind", "id", "version", "digest")})
    checked: dict[str, Any] = {}
    for pointer, cell in cells.items():
        at = f"/cells/{pointer}"
        require_tree(cell, "native_cell_invalid", at)
        if (
            type(cell.get("native_value")) is float
            or type(cell.get("representation_value")) is float
        ):
            raise RuntimeRefusal("invalid", "inexact_native_number", at)
        _check(plain(cell), C201, "F2_NativeCell", "native_cell_invalid", at)
        checked[pointer] = freeze(plain(cell))
    return AdmittedRecord(freeze(plain(input_ref)), freeze(checked), schema_ref)


def execution_frame(
    records: Mapping[str, AdmittedRecord],
    *,
    default_alias: str | None = None,
    subject: Mapping[str, Any] | None = None,
) -> ExecutionFrame:
    """A frame over admitted records; the subject binding is checked and must name one of the
    frame's observations."""
    if default_alias is not None and default_alias not in records:
        raise RuntimeRefusal("invalid", "default_alias_not_admitted", "/default_alias")
    if subject is not None:
        require_tree(subject, "subject_binding_invalid", "/subject")
        _check(plain(subject), C202, "NativeSubjectBinding", "subject_binding_invalid", "/subject")
        if subject["observation_id"] not in {str(r.input_ref["id"]) for r in records.values()}:
            raise RuntimeRefusal("invalid", "subject_binding_not_in_frame", "/subject")
        subject = freeze(plain(subject))
    return ExecutionFrame(freeze(dict(records)), default_alias, subject)
