"""The streamed content union: one complete, structurally verified set of content items from an
inline ``ContentManifest`` or a partitioned one and every sealed ``PartitionContent`` it pins.

``assemble(manifest, resolve, limits)`` checks, refusing with ``CommitRefusal`` (D202
x_required_semantic_checks/15 and /16, x-semantic-rules/14 and /27):

* the manifest is a schema-valid D202 ``ContentManifest`` and declares itself ``complete``;
* bounds before work: the partition list, the declared bytes and items (checked before any
  partition is resolved; each partition's actual bytes and counts must then equal its declared
  ones), each partition's bytes and an inline manifest's items stay within ``ContentLimits``; an
  overflow defers the whole change (``content_deferred_oversize``), never a first-N acceptance;
* each partition entry, in list order, is ordinal ``index`` (``partition_order``) and resolves
  exactly through the caller's ``resolve`` (the kernel's exact artifact resolution in the
  change's readable scopes; absent or held in an object: ``partition_unavailable``); its body is
  a schema-valid inline-only ``PartitionContent`` (``partition_shape``), names exactly the
  pinned reference (``partition_identity``), hashes to it under ``logical-artifact/1``
  (``partition_digest``), is exactly ``byte_count`` canonical-JSON bytes (``partition_bytes``),
  shares the manifest's base snapshot (``partition_base``) and dependency manifest, as does its
  entry (``partition_dependency``: every pinned partition metadata member is checked), is
  complete (``partition_incomplete``), holds at least one item (``partition_empty``), and its
  per-kind counts are the counts of its actual body
  (``partition_counts``); its first and last keys are the least and greatest key of its actual
  items, and ranges ascend without overlap in byte order (``partition_range``); a partition is
  pinned once (``partition_repeated``);
* ``partition_count`` is the list's length (``partition_count``) and ``total_counts`` are the
  sums of the verified partition bodies, not the caller's claim (``content_counts``);
* every item's exact allocation key is unique across the whole union, whatever the ranges say
  (``effect_key_duplicate``).

Structural validity is never semantic acceptance: the union carries no verdict about evidence,
ownership, authority or meaning; the registered category handlers judge those
(``engine.canonical_content.handlers``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from types import MappingProxyType
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import CodecError, VersionRef, encode, owner_digest

from .categories import CATEGORIES, COUNT_NAMES, effect_key
from .documents import PARTITION_KIND, decode_manifest, decode_partition, refuse

ARTIFACT_PROFILE: Final = "logical-artifact/1"
PARTITION_BODY_LIMIT: Final = 1_048_576  # engine_p2.artifact_version body bound


@dataclass(frozen=True, slots=True)
class ContentLimits:
    """The finite bounds one validation may consume (ADR-191 §4, ADR-193 §1 and §8): partitions
    pinned (content and allocation partitions alike), bytes of every partition body together,
    bytes of one partition, content items in the union (and allocation rows), and cross-item
    references resolved."""

    max_partitions: int = 1_024
    max_bytes: int = 64 * 1_048_576
    max_partition_bytes: int = PARTITION_BODY_LIMIT
    max_items: int = 100_000
    max_references: int = 100_000

    def __post_init__(self) -> None:
        for name in (
            "max_partitions", "max_bytes", "max_partition_bytes", "max_items", "max_references",
        ):  # fmt: skip
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.max_partition_bytes > PARTITION_BODY_LIMIT:
            raise ValueError("a partition body cannot exceed the artifact body bound")


@dataclass(frozen=True, slots=True)
class ContentItem:
    """One content item: its category, exact allocation key, body and the ordinal of the
    partition that holds it (``None``: the inline manifest)."""

    category: str
    key: str
    body: Mapping[str, Any] = field(repr=False)
    ordinal: int | None


@dataclass(frozen=True, slots=True)
class PartitionView:
    """One verified partition: its pinned reference, the scope it is stored in, ordinal, key
    range, verified counts and bytes."""

    ref: VersionRef
    scope_id: str
    ordinal: int
    partition_id: str
    first_effect_key: str
    last_effect_key: str
    counts: Mapping[str, int]
    byte_count: int


@dataclass(frozen=True, slots=True)
class ContentUnion:
    """The complete verified union of one manifest (module docstring)."""

    manifest: VersionRef
    storage_form: str
    base_snapshot: tuple[tuple[str, int], ...]
    dependency_manifest: VersionRef
    items: tuple[ContentItem, ...]
    partitions: tuple[PartitionView, ...]
    counts: Mapping[str, int]

    def allocation_keys(self) -> tuple[str, ...]:
        """Every allocation key, ascending in byte order."""
        return tuple(sorted((i.key for i in self.items), key=lambda k: k.encode("utf-8")))

    def of(self, category: str) -> tuple[ContentItem, ...]:
        return tuple(i for i in self.items if i.category == category)


@dataclass(frozen=True, slots=True)
class Resolved:
    """What ``resolve`` answers for an exact reference: the scope it is stored in and its body
    retained inline (``None``: held in an object)."""

    scope_id: str
    body: Mapping[str, Any] | None = field(repr=False)


Resolve = Callable[[VersionRef], Resolved | None]


def _vector(listed: list[dict[str, Any]]) -> tuple[tuple[str, int], ...]:
    return tuple((str(c["scope_id"]), int(c["sequence"])) for c in listed)


def _items(body: Mapping[str, Any], ordinal: int | None) -> list[ContentItem]:
    return [
        ContentItem(category, effect_key(category, item), MappingProxyType(item), ordinal)
        for category in CATEGORIES
        for item in body[category]
    ]


def _counts(items: list[ContentItem]) -> dict[str, int]:
    counts = dict.fromkeys(COUNT_NAMES.values(), 0)
    for item in items:
        counts[COUNT_NAMES[item.category]] += 1
    return counts


def _byte_order(key: str) -> bytes:
    return key.encode("utf-8")


def assemble(manifest: object, resolve: Resolve, limits: ContentLimits) -> ContentUnion:
    """The verified union of ``manifest`` (module docstring)."""
    body = decode_manifest(manifest)
    if body["complete"] is not True:
        raise refuse("content_incomplete", "the manifest is not complete")
    ref = VersionRef.from_json(body["artifact"])
    base = _vector(body["base_snapshot"])
    dependency = VersionRef.from_json(body["dependency_manifest_ref"])
    if body["storage_form"] == "inline":
        items = _items(body, None)
        partitions: list[PartitionView] = []
    else:
        items, partitions = _partitioned(body, resolve, limits)
        if body["partition_count"] != len(partitions):
            raise refuse("partition_count", "partition_count is not the number of partitions")
        if body["total_counts"] != _counts(items):
            raise refuse("content_counts", "total_counts are not the verified partition counts")
    if len(items) > limits.max_items:
        raise _oversize("more content items than the admitted bound")
    keys = [_byte_order(i.key) for i in items]
    if len(set(keys)) != len(keys):
        raise refuse("effect_key_duplicate", "an allocation key appears twice in the union")
    return ContentUnion(
        ref, body["storage_form"], base, dependency, tuple(items), tuple(partitions),
        MappingProxyType(_counts(items)),
    )  # fmt: skip


def _oversize(detail: str) -> CommitRefusal:
    return refuse("content_deferred_oversize", detail, "unavailable")


def _require_bounded(entries: Sequence[Mapping[str, Any]], limits: ContentLimits) -> None:
    if len(entries) > limits.max_partitions:
        raise _oversize("more partitions than the admitted bound")
    declared = sum(int(e["byte_count"]) for e in entries)
    if declared > limits.max_bytes:
        raise _oversize("declared partition bytes exceed the admitted bound")
    if sum(sum(e["counts"].values()) for e in entries) > limits.max_items:
        raise _oversize("declared content items exceed the admitted bound")


def _entry_ref(entry: Mapping[str, Any], index: int) -> VersionRef:
    if entry["ordinal"] != index:
        raise refuse("partition_order", f"partition {index} is not ordinal {index}")
    ref = VersionRef.from_json(entry["partition_ref"])
    if ref.kind != PARTITION_KIND:
        raise refuse("partition_shape", f"partition {index} is not a PartitionContent")
    return ref


def _partitioned(
    body: Mapping[str, Any], resolve: Resolve, limits: ContentLimits
) -> tuple[list[ContentItem], list[PartitionView]]:
    entries = body["partitions"]
    _require_bounded(entries, limits)
    items: list[ContentItem] = []
    views: list[PartitionView] = []
    seen: set[tuple[str, str, str]] = set()
    previous_last: bytes | None = None
    for index, entry in enumerate(entries):
        ref = _entry_ref(entry, index)
        if (ref.kind, ref.id, ref.version) in seen:
            raise refuse("partition_repeated", f"partition {index} is pinned twice")
        seen.add((ref.kind, ref.id, ref.version))
        if entry["byte_count"] > limits.max_partition_bytes:
            raise _oversize(f"partition {index} exceeds the admitted partition bound")
        found = resolve(ref)
        if found is None or found.body is None:
            raise refuse("partition_unavailable", f"partition {index}", "unavailable")
        view, held = _partition(entry, index, ref, found, body)
        first = _byte_order(view.first_effect_key)
        if previous_last is not None and not previous_last < first:
            raise refuse("partition_range", f"partition {index} overlaps or precedes the last")
        previous_last = _byte_order(view.last_effect_key)
        items += held
        views.append(view)
    return items, views


def verify_partition(
    manifest: object, ref: VersionRef, resolve: Resolve, limits: ContentLimits
) -> PartitionView:
    """The one partition ``ref`` of ``manifest``, compared with its entry as ``assemble`` compares
    each, in a manifest that agrees with itself (``_require_listed``). It says nothing of what the
    other partitions hold."""
    body = decode_manifest(manifest)
    entries = body["partitions"] if body["storage_form"] == "partitioned" else []
    named = [i for i, e in enumerate(entries) if e["partition_ref"] == ref.to_json()]
    if len(named) != 1 or entries[named[0]]["ordinal"] != named[0]:
        raise refuse("partition_unpinned", "the manifest does not pin it once at its ordinal")
    _require_listed(body, entries)
    found = _found(entries[named[0]], named[0], ref, body, resolve, limits)
    if found is None:
        raise refuse("partition_unavailable", f"partition {named[0]}", "unavailable")
    _require_total(body, entries)
    return found


def kept_partitions(manifest: object, resolve: Resolve, limits: ContentLimits) -> tuple[bool, ...]:
    """Of each partition of ``manifest``, in its order, whether its exact body is there. One that is
    there is compared as ``verify_partition`` compares it, and refused if it differs. What no one
    compares then: what the missing ones hold, and whether a key is theirs and another's too."""
    body = decode_manifest(manifest)
    entries = body["partitions"] if body["storage_form"] == "partitioned" else []
    _require_bounded(entries, limits)
    refs = _require_listed(body, entries)
    kept = tuple(
        _found(entry, index, ref, body, resolve, limits) is not None
        for index, (entry, ref) in enumerate(zip(entries, refs, strict=True))
    )
    _require_total(body, entries)
    return kept


def _require_listed(
    manifest: Mapping[str, Any], entries: Sequence[Mapping[str, Any]]
) -> list[VersionRef]:
    """The references of ``entries``, once all that ``assemble`` asks of them without a body holds:
    complete, as many as stated, in order, each once, and in ascending ranges that do not meet."""
    if manifest["complete"] is not True:
        raise refuse("content_incomplete", "the manifest is not complete")
    refs = [_entry_ref(entry, index) for index, entry in enumerate(entries)]
    if len({(ref.kind, ref.id, ref.version) for ref in refs}) != len(refs):
        raise refuse("partition_repeated", "a partition is pinned twice")
    if manifest["storage_form"] == "partitioned" and manifest["partition_count"] != len(refs):
        raise refuse("partition_count", "partition_count is not the number of partitions")
    for index, (one, later) in enumerate(pairwise(entries), 1):
        if not _byte_order(one["last_effect_key"]) < _byte_order(later["first_effect_key"]):
            raise refuse("partition_range", f"partition {index} overlaps or precedes the last")
    return refs


def _require_total(manifest: Mapping[str, Any], entries: Sequence[Mapping[str, Any]]) -> None:
    """``total_counts`` are the sums of what the entries state."""
    stated = {name: sum(e["counts"][name] for e in entries) for name in COUNT_NAMES.values()}
    if manifest["storage_form"] == "partitioned" and manifest["total_counts"] != stated:
        raise refuse("content_counts", "total_counts are not the sums of the entries")


def _found(
    entry: Mapping[str, Any], index: int, ref: VersionRef, manifest: Mapping[str, Any],
    resolve: Resolve, limits: ContentLimits,
) -> PartitionView | None:  # fmt: skip
    if entry["byte_count"] > limits.max_partition_bytes:
        raise _oversize(f"partition {index} exceeds the admitted partition bound")
    found = resolve(ref)
    if found is None or found.body is None:
        return None
    return _partition(entry, index, ref, found, manifest)[0]


def _partition(
    entry: Mapping[str, Any],
    index: int,
    ref: VersionRef,
    found: Resolved,
    manifest: Mapping[str, Any],
) -> tuple[PartitionView, list[ContentItem]]:
    what = f"partition {index}"
    body = decode_partition(found.body)
    try:
        named = VersionRef.from_json(body["artifact"])
    except (CodecError, TypeError, ValueError):  # pragma: no cover - schema-valid
        raise refuse("partition_identity", what) from None
    if named != ref:
        raise refuse("partition_identity", f"{what} names another artifact")
    if owner_digest(ARTIFACT_PROFILE, body).hex != ref.digest:
        raise refuse("partition_digest", f"{what} does not hash to its pinned digest")
    size = len(encode(body))
    if size != entry["byte_count"]:
        raise refuse("partition_bytes", f"{what} is not byte_count bytes")
    if body["base_snapshot"] != manifest["base_snapshot"]:
        raise refuse("partition_base", f"{what} has another base snapshot")
    if (
        body["dependency_manifest_ref"] != manifest["dependency_manifest_ref"]
        or entry["dependency_manifest_ref"] != manifest["dependency_manifest_ref"]
    ):
        raise refuse("partition_dependency", f"{what} has another dependency manifest")
    if body["complete"] is not True:
        raise refuse("partition_incomplete", f"{what} is not complete")
    held = _items(body, index)
    if not held:
        raise refuse("partition_empty", f"{what} holds no content item")
    if _counts(held) != entry["counts"]:
        raise refuse("partition_counts", f"{what} counts are not its body's")
    ordered = sorted((i.key for i in held), key=_byte_order)
    if (ordered[0], ordered[-1]) != (entry["first_effect_key"], entry["last_effect_key"]):
        raise refuse("partition_range", f"{what} bounds are not its least and greatest key")
    view = PartitionView(
        ref, found.scope_id, index, body["partition_id"], ordered[0], ordered[-1],
        MappingProxyType(dict(entry["counts"])), size,
    )  # fmt: skip
    return view, held
