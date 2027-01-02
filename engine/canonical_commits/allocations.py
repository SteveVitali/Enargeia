"""The one reading of the D201 ``EffectAllocationManifest`` and ``AllocationPartition`` bodies
(D201 §4.5, D-DATA00F1-2, ADR-193 §8): the transaction reads the stored allocation here before any
validator runs, and passes it to the validator (``PendingChange.allocation``); no subtype reads it
again.

Neither definition is in the production registry, so each body is judged by a composition over the
one schema validator: the closed member sets, constants, list bounds and counts of the definition's
two ``oneOf`` forms are checked here, and every identifier and reference by the one validator over
the registered D201 ``/$defs/Id`` and ``/$defs/VersionRef``. Before any member is read, the whole
body must be plain JSON as the one validator defines it (``instance_problems``: no lone surrogate,
no integer beyond the interpreter's digit limit, no nesting deeper than its bound, exact types) and
hold no NUL (``nul_character``: PostgreSQL text cannot). Counts are JSON integers held as Python
``int``: a binary float, even an integral one such as ``1.0``, is refused (the one codec seals no
float), which is the composition's one deliberate difference from JSON Schema's ``integer``.

``read_allocation`` refuses with ``CommitRefusal``: a reference of another kind or a body of
another shape (``allocation_manifest``, with the details the transaction's tests pin), a body not
retained inline or a partition that does not resolve exactly in a readable scope
(``allocation_unavailable``), and more partitions or rows than the validator admits
(``allocation_deferred_oversize``, checked before any partition is resolved: an overflow defers the
change, never a first-N reading). Each partition's count and first and last key must equal its
entry's and its rows' ends; the partitions' rows concatenate in order and ``total_count`` is their
number. Row order and uniqueness are the transaction's own check against the validator's result.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.codec import MAX_NESTING_DEPTH, VersionRef
from engine.schemas import D201, InstanceError, SchemaDocument, instance_problems, schema_validator

from . import artifacts
from .refusals import CommitRefusal
from .subtypes import StoredArtifact

Connection = psycopg.Connection[Any]
ALLOCATION_KIND: Final = "EffectAllocationManifest"
ALLOCATION_PARTITION_KIND: Final = "AllocationPartition"
MAX_LISTED: Final = 100_000  # the D201 list bound of allocations and partitions
DEFAULT_MAX_PARTITIONS: Final = 1_024
DEFAULT_MAX_ROWS: Final = 100_000
_INLINE: Final = frozenset({"artifact", "form", "allocations", "complete"})
_PARTITIONED: Final = frozenset({"artifact", "form", "partitions", "total_count", "complete"})
_ENTRY: Final = frozenset({"partition_ref", "first_effect_key", "last_effect_key", "count"})
_PARTITION: Final = frozenset(
    {"artifact", "allocations", "first_effect_key", "last_effect_key", "count"}
)
_ROW: Final = frozenset({"effect_key", "owning_scope_id"})
CODE: Final = "allocation_manifest"


def plain_copy(body: object, code: str) -> dict[str, Any]:
    """A fresh plain-JSON copy of the object ``body`` (every mapping a ``dict``, every list or
    tuple a ``list``), walked iteratively; refused with ``code`` unless the copy is plain JSON as
    the one validator defines it, and with ``nul_character`` if any text holds a NUL.

    A JSON value is a tree, as ``instance_problems`` defines it: each container is entered once,
    so one met again on its own path (a cycle) or on another path (shared) is refused with
    ``code`` while walking, before anything is copied twice (ADR-194 §3). The walk keeps every
    container it entered alive (so an identity is never recycled by a mapping that builds its
    children on access), refuses nesting deeper than ``MAX_NESTING_DEPTH`` containers as it goes
    (so a lazily unbounded one ends) and a sequence that yields more members than its length
    (re-review NIT-4, ADR-197 §8)."""
    if not isinstance(body, Mapping):
        raise CommitRefusal(code, "invalid", "not an object")
    root: dict[str, Any] = {}
    on_path: set[int] = set()  # the containers enclosing the current node
    walked: set[int] = {id(body)}  # every container entered
    kept: list[object] = [body]  # ... kept alive until the walk ends, so no id is reused
    # (source, target, depth) enters a container; (source, None, depth) leaves it.
    stack: list[tuple[Any, Any, int]] = [(body, root, 0)]
    while stack:
        source, target, depth = stack.pop()
        if target is None:
            on_path.discard(id(source))
            continue
        on_path.add(id(source))
        stack.append((source, None, depth))
        pairs = source.items() if isinstance(target, dict) else enumerate(source)
        for key, value in pairs:
            if isinstance(target, dict):
                if not isinstance(key, str):
                    raise CommitRefusal(code, "invalid", "not plain JSON")
                _no_nul(key)
            elif key >= len(target):
                raise CommitRefusal(code, "invalid", "not plain JSON: a sequence past its length")
            if isinstance(value, Mapping | list | tuple):
                if type(value) is tuple and not value:
                    child: Any = []  # the interned empty tuple: a value, never a cycle
                elif id(value) in walked:
                    where = "a cycle" if id(value) in on_path else "a container on two paths"
                    raise CommitRefusal(code, "invalid", f"not plain JSON: {where}")
                elif depth + 1 >= MAX_NESTING_DEPTH:
                    raise CommitRefusal(
                        code, "invalid", f"not plain JSON: deeper than {MAX_NESTING_DEPTH}"
                    )
                else:
                    walked.add(id(value))
                    kept.append(value)
                    child = {} if isinstance(value, Mapping) else [None] * len(value)
                    stack.append((value, child, depth + 1))
            elif isinstance(value, str):
                _no_nul(value)
                child = str(value)
            elif value is None or isinstance(value, bool | int | float):
                child = value
            else:
                raise CommitRefusal(code, "invalid", "not plain JSON")
            if isinstance(target, dict):
                target[str(key)] = child
            else:
                target[key] = child
    if instance_problems(root):
        raise CommitRefusal(code, "invalid", "not plain JSON")
    return root


def _no_nul(text: str) -> None:
    if "\x00" in text:
        raise CommitRefusal("nul_character", "invalid", "text holds a NUL")


def conforms(instance: Any, document: SchemaDocument, definition: str) -> bool:
    """Whether the one validator accepts ``instance`` against a registered definition (a value
    that is not plain JSON does not conform)."""
    try:
        result = schema_validator().validate(
            instance, document.uri, f"/$defs/{definition}", version=document.version,
            digest=document.sha256,
        )  # fmt: skip
    except InstanceError:
        return False
    return result.valid


@dataclass(frozen=True, slots=True)
class AllocationEntry:
    """One partition entry of a partitioned ``EffectAllocationManifest``."""

    partition_ref: VersionRef
    first_effect_key: str
    last_effect_key: str
    count: int


@dataclass(frozen=True, slots=True)
class AllocationDocument:
    """A decoded ``EffectAllocationManifest``: ``rows`` for an inline one, ``entries`` and
    ``total_count`` for a partitioned one."""

    artifact: VersionRef
    form: str
    rows: tuple[tuple[str, str], ...]
    entries: tuple[AllocationEntry, ...]
    total_count: int


@dataclass(frozen=True, slots=True)
class AllocationPartitionBody:
    """A decoded ``AllocationPartition``."""

    artifact: VersionRef
    rows: tuple[tuple[str, str], ...]
    first_effect_key: str
    last_effect_key: str
    count: int


def decode_allocation(body: object, code: str = CODE) -> AllocationDocument:
    """A D201 ``EffectAllocationManifest`` by the composition of the module docstring."""
    copy = plain_copy(body, code)
    form = copy.get("form")
    if form == "inline":
        _members(copy, _INLINE, code, "inline EffectAllocationManifest")
        rows = _rows(copy["allocations"], code, "inline")
        entries: tuple[AllocationEntry, ...] = ()
        total = len(rows)
    elif form == "partitioned":
        _members(copy, _PARTITIONED, code, "partitioned EffectAllocationManifest")
        listed = copy["partitions"]
        if type(listed) is not list or not 1 <= len(listed) <= MAX_LISTED:
            raise _refuse(code, "no partition")
        entries = tuple(_entry(e, code) for e in listed)
        rows = ()
        total = _count(copy["total_count"], code, "total_count")
    else:
        raise _refuse(code, "not a closed EffectAllocationManifest")
    if copy["complete"] is not True:
        raise _refuse(code, "not complete")
    return AllocationDocument(_ref(copy["artifact"], code), form, rows, entries, total)


def decode_allocation_partition(
    body: object, code: str = CODE, what: str = "partition"
) -> AllocationPartitionBody:
    """A D201 ``AllocationPartition``: its artifact, rows, first and last key and count."""
    copy = plain_copy(body, code)
    _members(copy, _PARTITION, code, "AllocationPartition")
    rows = _rows(copy["allocations"], code, what)
    first, last = copy["first_effect_key"], copy["last_effect_key"]
    if not _is_id(first) or not _is_id(last):
        raise _refuse(code, f"{what}: bounds are not identifiers")
    return AllocationPartitionBody(
        _ref(copy["artifact"], code), rows, first, last, _count(copy["count"], code, what)
    )


def read_allocation(
    conn: Connection,
    found: StoredArtifact,
    readable: Sequence[str],
    *,
    max_partitions: int = DEFAULT_MAX_PARTITIONS,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> tuple[tuple[str, str], ...]:
    """The complete allocation the stored ``EffectAllocationManifest`` seals, in order (module
    docstring)."""
    if found.ref.kind != ALLOCATION_KIND:
        raise _refuse(CODE, "not an EffectAllocationManifest")
    if found.body is None:
        raise CommitRefusal("allocation_unavailable", "unavailable", "not retained inline")
    document = decode_allocation(found.body)
    if document.artifact != found.ref:
        raise _refuse(CODE, "manifest: names another artifact")
    if document.form == "inline":
        if len(document.rows) > max_rows:
            raise _oversize("more allocations than the validator admits")
        return document.rows
    if len(document.entries) > max_partitions:
        raise _oversize("more allocation partitions than the validator admits")
    if sum(e.count for e in document.entries) > max_rows:
        raise _oversize("more allocations than the validator admits")
    rows: list[tuple[str, str]] = []
    for index, entry in enumerate(document.entries):
        what = f"partition {index}"
        ref = entry.partition_ref
        if ref.kind != ALLOCATION_PARTITION_KIND:
            raise _refuse(CODE, f"{what}: not an AllocationPartition")
        stored = artifacts.resolve(conn, ref, scopes=readable)
        if stored is None or stored.body is None:
            raise CommitRefusal("allocation_unavailable", "unavailable", what)
        part = decode_allocation_partition(stored.body, CODE, what)
        if part.artifact != ref:
            raise _refuse(CODE, f"{what}: names another artifact")
        held = part.rows
        if (
            len({part.count, entry.count, len(held)}) != 1
            or len({part.first_effect_key, entry.first_effect_key, held[0][0]}) != 1
            or len({part.last_effect_key, entry.last_effect_key, held[-1][0]}) != 1
        ):
            raise _refuse(CODE, f"{what}: count or bounds differ")
        rows += held
    if document.total_count != len(rows):
        raise _refuse(CODE, "not the sealed partition count")
    return tuple(rows)


def _refuse(code: str, detail: str) -> CommitRefusal:
    return CommitRefusal(code, "invalid", detail)


def _oversize(detail: str) -> CommitRefusal:
    return CommitRefusal("allocation_deferred_oversize", "unavailable", detail)


def _members(value: Mapping[str, Any], members: frozenset[str], code: str, what: str) -> None:
    if set(value) != members:
        raise _refuse(code, f"not a closed {what}")


def _is_id(value: object) -> bool:
    return conforms(value, D201, "Id")


def _ref(value: object, code: str) -> VersionRef:
    if not conforms(value, D201, "VersionRef"):
        raise _refuse(code, "not a D201 VersionRef")
    assert isinstance(value, dict)
    return VersionRef.from_json(value)


def _count(value: object, code: str, what: str) -> int:
    if type(value) is not int or value < 1:
        raise _refuse(code, f"{what}: not a positive count")
    return value


def _rows(listed: object, code: str, what: str) -> tuple[tuple[str, str], ...]:
    if type(listed) is not list or not 1 <= len(listed) <= MAX_LISTED:
        raise _refuse(code, f"{what}: no allocation")
    rows = []
    for row in listed:
        if type(row) is not dict or set(row) != _ROW:
            raise _refuse(code, "not a closed EffectAllocation")
        key, owner = row["effect_key"], row["owning_scope_id"]
        if not _is_id(key) or not _is_id(owner):
            raise _refuse(code, f"{what}: not an EffectAllocation")
        rows.append((key, owner))
    return tuple(rows)


def _entry(value: object, code: str) -> AllocationEntry:
    if type(value) is not dict or set(value) != _ENTRY:
        raise _refuse(code, "not a closed partition entry")
    first, last = value["first_effect_key"], value["last_effect_key"]
    if not _is_id(first) or not _is_id(last):
        raise _refuse(code, "partition entry bounds are not identifiers")
    return AllocationEntry(
        _ref(value["partition_ref"], code), first, last, _count(value["count"], code, "count")
    )
