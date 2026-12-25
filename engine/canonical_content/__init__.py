"""The canonical content subtype: the sole complete streamed content, allocation, key and
reference union validator of the canonical transaction, its staging path and its exact content
and partition inspection (D202 §4.3; canonical §11.1, §11.3 and §11.4; ADR-191).

Modules by responsibility:

* ``categories``: the D202 content categories and their exact allocation keys;
* ``documents``: the closed D202 content and D201 allocation documents, decoded through the one
  schema validator (``PartitionContent`` and ``EffectAllocationManifest`` by composition over
  registered definitions);
* ``union``: the streamed, bounded union of an inline or partitioned manifest and every sealed
  partition it pins (structure only, never meaning);
* ``handlers``: the registered content-category semantic handlers (a category with items and no
  handler refuses the change);
* ``validator``: ``ContentValidator``, the ``ContentManifest`` subtype validator installed in the
  kernel's registry, with its post-assignment phase binding partitions to their real commits;
* ``staging``: ``stage_content``, the one path that registers content bodies before acceptance;
* ``inspection``: read-only exact content and partition inspection (internal foundation).

Library only and Django-free: it takes the caller's connection and transaction, consumes the
canonical-commit kernel, the execution kernel's effect guard, the one codec and the one schema
validator, and grants nothing. No validator is installed and no handler registered in the shipped
runtime, so every content change stays refused; no route serves the inspection (DATA02E owns the
operational content inspection).
"""

from .categories import CATEGORIES, COUNT_NAMES, effect_key, identity_of
from .documents import (
    ALLOCATION_KIND,
    ALLOCATION_PARTITION_KIND,
    MANIFEST_KIND,
    PARTITION_KIND,
    AllocationDocument,
    AllocationEntry,
    decode_allocation,
    decode_allocation_partition,
    decode_dependencies,
    decode_manifest,
    decode_partition,
)
from .handlers import NO_HANDLERS, ContentContext, ContentHandler, ContentHandlers, Judgement
from .inspection import ContentInspection, PartitionInspection, inspect_content, inspect_staged
from .staging import PRODUCER, stage_content
from .union import ContentItem, ContentLimits, ContentUnion, PartitionView, Resolved, assemble
from .validator import (
    HEAD_KIND,
    OPERATIONS,
    REQUIRED_ACTS,
    ContentValidator,
    head_version,
    install_validator,
    require_bijection,
    stored_allocation,
)

__all__ = [
    "ALLOCATION_KIND",
    "ALLOCATION_PARTITION_KIND",
    "CATEGORIES",
    "COUNT_NAMES",
    "HEAD_KIND",
    "MANIFEST_KIND",
    "NO_HANDLERS",
    "OPERATIONS",
    "PARTITION_KIND",
    "PRODUCER",
    "REQUIRED_ACTS",
    "AllocationDocument",
    "AllocationEntry",
    "ContentContext",
    "ContentHandler",
    "ContentHandlers",
    "ContentInspection",
    "ContentItem",
    "ContentLimits",
    "ContentUnion",
    "ContentValidator",
    "Judgement",
    "PartitionInspection",
    "PartitionView",
    "Resolved",
    "assemble",
    "decode_allocation",
    "decode_allocation_partition",
    "decode_dependencies",
    "decode_manifest",
    "decode_partition",
    "effect_key",
    "head_version",
    "identity_of",
    "inspect_content",
    "inspect_staged",
    "install_validator",
    "require_bijection",
    "stage_content",
    "stored_allocation",
]
