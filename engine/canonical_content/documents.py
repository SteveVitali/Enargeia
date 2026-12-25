"""The closed D202 content documents, decoded through the one schema validator.

* ``ContentManifest`` (D202, registered): the one validator over the registered
  ``/$defs/ContentManifest`` (``InlineContentManifest`` or ``PartitionedContentManifest``).
* ``PartitionContent`` (D202, not registered): exactly an ``InlineContentManifest`` whose
  ``contract_type`` is ``PartitionContent`` plus a non-empty ``partition_id`` (the two definitions
  list the same members, bounds and constants otherwise), so the one validator judges the body as
  that registered inline manifest and this module checks only the two differing members.
* ``DependencyManifest`` (D202, registered): the one validator.

The D201 ``EffectAllocationManifest`` and ``AllocationPartition`` are read once, by the
transaction (``engine.canonical_commits.allocations``, ADR-193 §8). Every body is first copied by
the transaction's ``plain_copy``: plain JSON as the one validator defines it (a lone surrogate, an
over-limit integer or over-deep nesting is refused with the decoder's code) and no NUL
(``nul_character``), so the composition never answers with a raw error. Tests check each
composition against the one validator over a registry extended with the original definitions (the
same oracle pattern as the native handle plan). Nothing here keeps or changes a caller's value:
every result is a fresh plain copy.
"""

from __future__ import annotations

from typing import Any, Final

from engine.canonical_commits import CommitRefusal, Disposition, conforms, plain_copy
from engine.schemas import D202

PARTITION_KIND: Final = "PartitionContent"
MANIFEST_KIND: Final = "ContentManifest"


def refuse(code: str, detail: str, disposition: Disposition = "invalid") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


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


def _copy(body: object, code: str) -> dict[str, Any]:
    return plain_copy(body, code)
