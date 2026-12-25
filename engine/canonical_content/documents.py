"""The closed D202 content documents and the D201 allocation documents, decoded through the one
schema validator.

* ``ContentManifest`` (D202, registered): the one validator over the registered
  ``/$defs/ContentManifest`` (``InlineContentManifest`` or ``PartitionedContentManifest``).
* ``PartitionContent`` (D202, not registered): exactly an ``InlineContentManifest`` whose
  ``contract_type`` is ``PartitionContent`` plus a non-empty ``partition_id`` (the two definitions
  list the same members, bounds and constants otherwise), so the one validator judges the body as
  that registered inline manifest and this module checks only the two differing members.
* ``EffectAllocationManifest`` and ``AllocationPartition`` (D201, not registered,
  D-DATA00F1-2): the closed member sets, constants and counts of the definition's two ``oneOf``
  forms are checked here and every identifier and reference by the one validator over the
  registered D201 ``/$defs/Id`` and ``/$defs/VersionRef`` (ADR-191 §2).
* ``DependencyManifest`` (D202, registered): the one validator.

Tests check each composition against the one validator over a registry extended with the
original definitions (the same oracle pattern as the native handle plan). Nothing here keeps or
changes a caller's value: every result is a fresh plain copy.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, Disposition
from engine.codec import VersionRef
from engine.schemas import D201, D202, InstanceError, SchemaDocument, schema_validator

PARTITION_KIND: Final = "PartitionContent"
MANIFEST_KIND: Final = "ContentManifest"
ALLOCATION_KIND: Final = "EffectAllocationManifest"
ALLOCATION_PARTITION_KIND: Final = "AllocationPartition"
MAX_ITEMS: Final = 100_000
_INLINE_ALLOCATION: Final = frozenset({"artifact", "form", "allocations", "complete"})
_PARTITIONED_ALLOCATION: Final = frozenset(
    {"artifact", "form", "partitions", "total_count", "complete"}
)
_ALLOCATION_ENTRY: Final = frozenset(
    {"partition_ref", "first_effect_key", "last_effect_key", "count"}
)
_ALLOCATION_PARTITION: Final = frozenset(
    {"artifact", "allocations", "first_effect_key", "last_effect_key", "count"}
)
_ALLOCATION_ROW: Final = frozenset({"effect_key", "owning_scope_id"})


def refuse(code: str, detail: str, disposition: Disposition = "invalid") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def plain(value: Any) -> Any:
    """A fresh plain-JSON copy (every mapping a ``dict``, every list or tuple a ``list``)."""
    if isinstance(value, str | bool | int | float) or value is None:
        return value
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    raise TypeError(f"not a JSON value: {type(value).__name__}")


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


def decode_manifest(body: object, code: str = "content_shape") -> dict[str, Any]:
    """A D202 ``ContentManifest`` (inline or partitioned), schema-valid, as a fresh copy."""
    copy = _copy(body, code)
    if not conforms(copy, D202, MANIFEST_KIND):
        raise refuse(code, "not a D202 ContentManifest")
    return copy


def decode_partition(body: object, code: str = "partition_shape") -> dict[str, Any]:
    """A D202 ``PartitionContent``: the registered inline manifest with ``contract_type``
    ``PartitionContent`` and a non-empty ``partition_id`` (module docstring)."""
    copy = _copy(body, code)
    if copy.get("contract_type") != PARTITION_KIND or "partition_id" not in copy:
        raise refuse(code, "not a D202 PartitionContent")
    partition_id = copy["partition_id"]
    if type(partition_id) is not str or not partition_id:
        raise refuse(code, "partition_id is not a non-empty string")
    inline = {k: v for k, v in copy.items() if k != "partition_id"}
    inline["contract_type"] = MANIFEST_KIND
    if not conforms(inline, D202, "InlineContentManifest"):
        raise refuse(code, "not a D202 PartitionContent")
    return copy


def decode_dependencies(body: object, code: str = "dependency_shape") -> dict[str, Any]:
    """A D202 ``DependencyManifest``, schema-valid, as a fresh copy."""
    copy = _copy(body, code)
    if not conforms(copy, D202, "DependencyManifest"):
        raise refuse(code, "not a D202 DependencyManifest")
    return copy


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


def decode_allocation(body: object, code: str = "allocation_shape") -> AllocationDocument:
    """A D201 ``EffectAllocationManifest`` by the composition of module docstring."""
    copy = _copy(body, code)
    form = copy.get("form")
    if form == "inline":
        _members(copy, _INLINE_ALLOCATION, code, "inline EffectAllocationManifest")
        rows = _rows(copy["allocations"], code)
        entries: tuple[AllocationEntry, ...] = ()
        total = len(rows)
    elif form == "partitioned":
        _members(copy, _PARTITIONED_ALLOCATION, code, "partitioned EffectAllocationManifest")
        listed = copy["partitions"]
        if type(listed) is not list or not 1 <= len(listed) <= MAX_ITEMS:
            raise refuse(code, "partitions is not a bounded non-empty list")
        entries = tuple(_entry(e, code) for e in listed)
        rows = ()
        total = _count(copy["total_count"], code, "total_count")
    else:
        raise refuse(code, "not an EffectAllocationManifest form")
    if copy["complete"] is not True:
        raise refuse(code, "complete is not true")
    return AllocationDocument(_ref(copy["artifact"], code), form, rows, entries, total)


def decode_allocation_partition(
    body: object, code: str = "allocation_shape"
) -> tuple[VersionRef, tuple[tuple[str, str], ...], str, str, int]:
    """A D201 ``AllocationPartition``: its artifact, rows, first and last key and count."""
    copy = _copy(body, code)
    _members(copy, _ALLOCATION_PARTITION, code, "AllocationPartition")
    rows = _rows(copy["allocations"], code)
    first, last = copy["first_effect_key"], copy["last_effect_key"]
    if not _is_id(first) or not _is_id(last):
        raise refuse(code, "partition bounds are not identifiers")
    return (
        _ref(copy["artifact"], code), rows, first, last,
        _count(copy["count"], code, "count"),
    )  # fmt: skip


def _copy(body: object, code: str) -> dict[str, Any]:
    if not isinstance(body, Mapping):
        raise refuse(code, "not an object")
    try:
        copy = plain(body)
    except TypeError:
        raise refuse(code, "not plain JSON") from None
    assert isinstance(copy, dict)
    return copy


def _members(value: Mapping[str, Any], members: frozenset[str], code: str, what: str) -> None:
    if set(value) != members:
        raise refuse(code, f"not a closed {what}")


def _is_id(value: object) -> bool:
    return conforms(value, D201, "Id")


def _ref(value: object, code: str) -> VersionRef:
    if not conforms(value, D201, "VersionRef"):
        raise refuse(code, "not a D201 VersionRef")
    assert isinstance(value, dict)
    return VersionRef.from_json(value)


def _count(value: object, code: str, what: str) -> int:
    if type(value) is not int or value < 1:
        raise refuse(code, f"{what} is not a positive integer")
    return value


def _rows(listed: object, code: str) -> tuple[tuple[str, str], ...]:
    if type(listed) is not list or not 1 <= len(listed) <= MAX_ITEMS:
        raise refuse(code, "allocations is not a bounded non-empty list")
    rows = []
    for row in listed:
        if type(row) is not dict or set(row) != _ALLOCATION_ROW:
            raise refuse(code, "not a closed EffectAllocation")
        key, owner = row["effect_key"], row["owning_scope_id"]
        if not _is_id(key) or not _is_id(owner):
            raise refuse(code, "an EffectAllocation member is not an identifier")
        rows.append((key, owner))
    return tuple(rows)


def _entry(value: object, code: str) -> AllocationEntry:
    if type(value) is not dict or set(value) != _ALLOCATION_ENTRY:
        raise refuse(code, "not a closed allocation partition entry")
    first, last = value["first_effect_key"], value["last_effect_key"]
    if not _is_id(first) or not _is_id(last):
        raise refuse(code, "partition entry bounds are not identifiers")
    return AllocationEntry(
        _ref(value["partition_ref"], code), first, last, _count(value["count"], code, "count")
    )
