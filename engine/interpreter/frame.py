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
from typing import Any, Final

from engine.codec import MAX_NESTING_DEPTH, JsonNumber
from engine.schemas import C201, C202, D201, InstanceError, schema_validator
from engine.semantic_rules import freeze, plain

from .records import RuntimeRefusal


@dataclass(frozen=True, slots=True)
class AdmittedRecord:
    """One admitted observation: its exact ref, its cells by pointer and the exact ``VersionRef``
    of the input schema it was admitted under (``None``: not stated, so no operand that names an
    input schema can be read from it). Checked on construction, so a record built directly is
    checked exactly as ``admitted_record`` checks it (re-review round 2 NIT-8)."""

    input_ref: Mapping[str, Any] = field(repr=False)
    cells: Mapping[str, Mapping[str, Any]] = field(repr=False)
    schema_ref: Mapping[str, Any] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        input_ref, schema_ref = self.input_ref, self.schema_ref
        require_tree(input_ref, "input_ref_invalid", "/input_ref")
        _check(plain(input_ref), D201, "LogicalRef", "input_ref_invalid", "/input_ref")
        if schema_ref is not None:
            require_tree(schema_ref, "schema_ref_invalid", "/schema_ref")
            _check(plain(schema_ref), D201, "VersionRef", "schema_ref_invalid", "/schema_ref")
            stated = plain(schema_ref)
            schema_ref = freeze({k: stated[k] for k in ("kind", "id", "version", "digest")})
        if not isinstance(self.cells, Mapping):
            raise RuntimeRefusal("invalid", "native_cell_invalid", "/cells")
        checked: dict[str, Any] = {}
        for pointer, cell in self.cells.items():
            at = f"/cells/{pointer}"
            require_tree(cell, "native_cell_invalid", at)
            if type(pointer) is not str or not isinstance(cell, Mapping):
                raise RuntimeRefusal("invalid", "native_cell_invalid", at)
            if (
                type(cell.get("native_value")) is float
                or type(cell.get("representation_value")) is float
            ):
                raise RuntimeRefusal("invalid", "inexact_native_number", at)
            _check(plain(cell), C201, "F2_NativeCell", "native_cell_invalid", at)
            checked[pointer] = freeze(plain(cell))
        object.__setattr__(self, "input_ref", freeze(plain(input_ref)))
        object.__setattr__(self, "cells", freeze(checked))
        object.__setattr__(self, "schema_ref", schema_ref)


@dataclass(frozen=True, slots=True)
class ExecutionFrame:
    """The admitted records by alias, the alias a bare selector names and the trusted subject
    binding (``None``: the observation has no registered source subject). Checked on
    construction, as ``execution_frame`` checks it: every record is an ``AdmittedRecord`` (itself
    checked when built), the default alias is admitted, and the subject binding is checked and
    names one of the frame's observations (re-review round 2 NIT-8)."""

    records: Mapping[str, AdmittedRecord]
    default_alias: str | None = None
    subject: Mapping[str, Any] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        records, subject = self.records, self.subject
        if not isinstance(records, Mapping) or any(
            type(alias) is not str or type(record) is not AdmittedRecord
            for alias, record in records.items()
        ):
            raise RuntimeRefusal("invalid", "frame_record_not_admitted", "/records")
        if self.default_alias is not None and self.default_alias not in records:
            raise RuntimeRefusal("invalid", "default_alias_not_admitted", "/default_alias")
        if subject is not None:
            require_tree(subject, "subject_binding_invalid", "/subject")
            stated = plain(subject)
            _check(stated, C202, "NativeSubjectBinding", "subject_binding_invalid", "/subject")
            if stated["observation_id"] not in {str(r.input_ref["id"]) for r in records.values()}:
                raise RuntimeRefusal("invalid", "subject_binding_not_in_frame", "/subject")
            object.__setattr__(self, "subject", freeze(stated))
        object.__setattr__(self, "records", freeze(dict(records)))


# The nodes (every container and every scalar) a recursive copy of a caller structure makes,
# counting a shared subtree once per path that reaches it, as a copy expands it (re-review round 2
# MINOR-A, ADR-202 §1). Far above any admitted document (an expression has at most 1024 nodes),
# far below a copy that exhausts the host.
MAX_TREE_NODES: Final = 1 << 20


def _is_container(node: Any) -> bool:
    return isinstance(node, (Mapping, list, tuple))


def _members(node: Any) -> list[Any]:
    """A copy of a container's members: the one place ``require_tree`` reads them (the harness
    seam that counts its visits)."""
    return list(node.values()) if isinstance(node, Mapping) else list(node)


def require_tree(value: Any, code: str, pointer: str) -> None:
    """Refuse ``invalid code`` at ``pointer`` a caller structure no recursive copy may walk: one
    that reaches a container again on its own path (a cycle), nests deeper than the one
    validator's ``MAX_NESTING_DEPTH`` containers, or would copy to more than ``MAX_TREE_NODES``
    nodes (a shared subtree counts once per path that reaches it, as a copy expands it).

    Iterative, so it never raises ``RecursionError``, and linear in the distinct containers and
    their members: each container's members are read (``_members``) once, and a shared container
    met again is judged by its remembered height and expanded size before its members are read,
    so a shared nested structure is refused without expanding it (re-review round 2 MINOR-A,
    round 3 NIT-4; ADR-205 §3). It runs before
    ``plain``/``freeze`` or the validator copies the value (ADR-198 §4, ADR-202 §1). A shared,
    acyclic subtree within the bounds is left to the validator (a copy unshares it)."""
    walked: dict[int, tuple[int, int]] = {}  # container id: (height in containers, copy size)
    alive: list[Any] = []  # every walked container: no id is reused while the walk runs
    on_path: set[int] = set()

    def enter(node: Any, depth: int) -> tuple[int, int] | list[Any]:
        """The measure of a scalar or of a container already walked, or the walk frame of a
        container met for the first time: [node, its members left (reversed), height, size]."""
        if not _is_container(node):
            return (0, 1)
        known = walked.get(id(node))
        if known is not None:
            if depth + known[0] > MAX_NESTING_DEPTH:
                raise RuntimeRefusal("invalid", code, pointer)
            return known
        if id(node) in on_path or depth >= MAX_NESTING_DEPTH:
            raise RuntimeRefusal("invalid", code, pointer)
        on_path.add(id(node))
        alive.append(node)
        return [node, _members(node)[::-1], 1, 1]

    first = enter(value, 0)
    if isinstance(first, tuple):
        return
    stack: list[list[Any]] = [first]
    while stack:
        top = stack[-1]
        if top[1]:
            measure = enter(top[1].pop(), len(stack))
            if isinstance(measure, list):
                stack.append(measure)
                continue
        else:
            stack.pop()
            on_path.discard(id(top[0]))
            measure = walked[id(top[0])] = (top[2], top[3])
            if not stack:
                return
            top = stack[-1]
        top[2] = max(top[2], measure[0] + 1)
        top[3] += measure[1]
        if top[3] > MAX_TREE_NODES:
            raise RuntimeRefusal("invalid", code, pointer)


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
    (module docstring; ``AdmittedRecord`` runs the checks on construction)."""
    return AdmittedRecord(input_ref, cells, schema_ref)


def execution_frame(
    records: Mapping[str, AdmittedRecord],
    *,
    default_alias: str | None = None,
    subject: Mapping[str, Any] | None = None,
) -> ExecutionFrame:
    """A frame over admitted records; the subject binding is checked and must name one of the
    frame's observations (``ExecutionFrame`` runs the checks on construction)."""
    return ExecutionFrame(records, default_alias, subject)
