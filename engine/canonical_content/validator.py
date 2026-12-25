"""The ``ContentManifest`` subtype validator of the canonical transaction: the sole complete
streamed content, allocation, key and reference union validator (D202 §4.3, canonical §11.3 and
§11.4).

``ContentValidator`` is installed in the kernel's one subtype-validator registry
(``install_validator``) for the ``ContentManifest`` manifest kind and the content operations. The
kernel calls it inside its locked TX-A after checking the scopes, root, participants (job, fence,
cancellation, current-use bindings judged now), the effect identity, the input vector, the exact
references and the expected heads, and before any write. In this order it refuses with
``CommitRefusal``:

1. a manifest not retained inline (``content_unavailable``);
2. the streamed union (``engine.canonical_content.union.assemble``): every partition resolved
   exactly in the change's readable scopes and verified, bounds before work, keys unique;
3. a manifest that names another artifact (``content_identity``); a base snapshot that is not
   exactly the change's input vector (``content_base_stale``: stale base rejects TX-A); a
   dependency manifest that is not the effect's lineage manifest (``content_dependency``), not a
   schema-valid D202 ``DependencyManifest`` or not complete (``dependency_incomplete``); a
   partition stored outside the owning scopes, where it could not be accepted at a real commit
   (``partition_scope``);
4. the registered category handlers (``engine.canonical_content.handlers``): a category with
   items and no handler refuses the change (``semantic_handler_missing``); each handler judges
   its items semantically and answers their registered owners;
5. the stored ``EffectAllocationManifest`` (inline, or partitioned with every
   ``AllocationPartition`` resolved), decoded by the composition of ADR-191 §2, must be bijective
   with the union: no key unallocated (``allocation_unallocated``), none extra
   (``allocation_extra``) or repeated (``allocation_duplicate``), and each key owned by exactly
   the scope its handler registered (``allocation_owner_mismatch``: the whole group is refused).

It returns the allocation in ascending key order and the head changes: each expected
``scope_manifest`` head of an owning scope moves to the manifest's identity (the codec's
canonical ``[id, version]`` text), plus the handlers' own head changes. The kernel then compares
the allocation with the stored manifest itself.

After the kernel's writes (its post-assignment phase, ``apply``, ADR-191 §3), every verified
partition is bound to the real commit of the owning scope it is stored in
(``engine_p2.accepted_artifact``), in the same transaction: a staged chunk is never accepted
alone, and a partition is never accepted without its manifest.

Nothing is installed in the shipped runtime, and no handler is registered: every content change
stays refused until the semantic owners register their handlers and an owner installs this
validator with a connected current-use gate (D-DATA02A-2).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    Acceptance,
    Allocation,
    HeadChange,
    PendingChange,
    SubtypeValidators,
    ValidatedChange,
    ValidatorIdentity,
    resolve,
)
from engine.codec import VersionRef, encode

from .documents import (
    ALLOCATION_KIND,
    ALLOCATION_PARTITION_KIND,
    decode_allocation,
    decode_allocation_partition,
    decode_dependencies,
    refuse,
)
from .handlers import ContentContext, ContentHandlers, judge_union
from .union import ContentLimits, ContentUnion, Resolved, assemble

Connection = psycopg.Connection[Any]
MANIFEST_KINDS: Final = frozenset({"ContentManifest"})
OPERATIONS: Final = frozenset(
    {"initial_accept", "append", "correction", "retraction", "resolution"}
)
REQUIRED_ACTS: Final = frozenset({"derive", "store"})
HEAD_KIND: Final = "scope_manifest"
_ID_OCTETS: Final = 512


def resolver(conn: Connection, scopes: Sequence[str]) -> Any:
    """Exact artifact resolution in ``scopes`` through the kernel, as the union's ``Resolve``."""

    def found(ref: VersionRef) -> Resolved | None:
        stored = resolve(conn, ref, scopes=scopes)
        return None if stored is None else Resolved(stored.scope_id, stored.body)

    return found


def head_version(manifest: VersionRef) -> str:
    """The ``scope_manifest`` head version of an accepted manifest: ``["<id>","<version>"]``."""
    value = encode([manifest.id, manifest.version]).decode("utf-8")
    if len(value.encode("utf-8")) > _ID_OCTETS:
        raise refuse("identifier_too_long", "the manifest identity cannot name a head")
    return value


class ContentValidator:
    """The ``ContentManifest`` subtype validator (module docstring)."""

    __slots__ = ("handlers", "identity", "limits")

    def __init__(
        self,
        validator: VersionRef,
        handlers: ContentHandlers,
        limits: ContentLimits | None = None,
    ) -> None:
        if type(handlers) is not ContentHandlers:
            raise TypeError("content handlers are a ContentHandlers registry")
        self.identity = ValidatorIdentity(validator, MANIFEST_KINDS, OPERATIONS, REQUIRED_ACTS)
        self.handlers = handlers
        self.limits = ContentLimits() if limits is None else limits

    def validate(self, conn: Connection, change: PendingChange) -> ValidatedChange:
        union = self.verify(conn, change)
        context = ContentContext(change.proposal, union, change.tenant_id, change.now)
        owners, handler_heads = judge_union(conn, context, self.handlers)
        stored = stored_allocation(
            conn, change.references["allocation_manifest_ref"].body,
            change.proposal.readable_scopes,
        )  # fmt: skip
        require_bijection(union, owners, stored)
        allocations = tuple(Allocation(key, owners[key]) for key in union.allocation_keys())
        return ValidatedChange(allocations, _heads(change, union, handler_heads))

    def verify(self, conn: Connection, change: PendingChange) -> ContentUnion:
        """Steps 1-3 of the module docstring: the verified union of the change's manifest."""
        manifest = change.references["proposed_content_manifest"]
        if manifest.body is None:
            raise refuse("content_unavailable", "the manifest is not retained", "unavailable")
        proposal = change.proposal
        union = assemble(manifest.body, resolver(conn, proposal.readable_scopes), self.limits)
        if union.manifest != manifest.ref:
            raise refuse("content_identity", "the manifest names another artifact")
        if union.base_snapshot != proposal.input_vector:
            raise refuse("content_base_stale", "the base snapshot is not the input", "stale")
        lineage = change.references["lineage_manifest"]
        if union.dependency_manifest != lineage.ref:
            raise refuse("content_dependency", "not the effect's lineage manifest")
        if lineage.body is None:
            raise refuse("dependency_incomplete", "the lineage is not retained", "unavailable")
        dependencies = decode_dependencies(lineage.body, "dependency_incomplete")
        if dependencies["complete"] is not True:
            raise refuse("dependency_incomplete", "the dependency manifest is not complete")
        owning = set(proposal.owning_scopes)
        for view in union.partitions:
            if view.scope_id not in owning:
                raise refuse("partition_scope", f"partition {view.ordinal} is in no owning scope")
        return union

    def apply(self, conn: Connection, change: PendingChange, acceptance: Acceptance) -> None:
        """The post-assignment phase: bind every verified partition to its scope's new commit."""
        manifest = change.references["proposed_content_manifest"].body or {}
        if manifest.get("storage_form") != "partitioned":
            return
        cuts = dict(acceptance.members)
        found = resolver(conn, change.proposal.readable_scopes)
        for entry in manifest["partitions"]:
            ref = VersionRef.from_json(entry["partition_ref"])
            stored = found(ref)
            if stored is None or stored.scope_id not in cuts:  # verified above, same transaction
                raise refuse("partition_unavailable", ref.id, "unavailable")
            conn.execute(
                b"INSERT INTO engine_p2.accepted_artifact (scope_id, kind, artifact_id, version,"
                b" knowledge_sequence) VALUES (%s, %s, %s, %s, %s)",
                (stored.scope_id, ref.kind, ref.id, ref.version, cuts[stored.scope_id]),
            )


def install_validator(
    validators: SubtypeValidators, validator: ContentValidator
) -> SubtypeValidators:
    """``validators`` with the content validator installed (content operations are shared with
    no other content owner: one current revision of this validator identity)."""
    if type(validator) is not ContentValidator:
        raise TypeError("install exactly a ContentValidator")
    return validators.with_validator(validator)


def stored_allocation(
    conn: Connection, body: Mapping[str, Any] | None, scopes: Sequence[str]
) -> tuple[tuple[str, str], ...]:
    """The complete allocation the stored ``EffectAllocationManifest`` seals: an inline list, or
    every ``AllocationPartition`` resolved in ``scopes`` and concatenated, counts and bounds
    checked (``allocation_shape``; a partition absent or held in an object:
    ``allocation_unavailable``)."""
    if body is None:
        raise refuse("allocation_unavailable", "not retained inline", "unavailable")
    document = decode_allocation(body)
    if document.artifact.kind != ALLOCATION_KIND:
        raise refuse("allocation_shape", "not an EffectAllocationManifest")
    if document.form == "inline":
        return document.rows
    rows: list[tuple[str, str]] = []
    for index, entry in enumerate(document.entries):
        ref = entry.partition_ref
        if ref.kind != ALLOCATION_PARTITION_KIND:
            raise refuse("allocation_shape", f"partition {index} is not an AllocationPartition")
        stored = resolve(conn, ref, scopes=scopes)
        if stored is None or stored.body is None:
            raise refuse("allocation_unavailable", f"partition {index}", "unavailable")
        named, held, first, last, count = decode_allocation_partition(stored.body)
        if named != ref:
            raise refuse("allocation_shape", f"partition {index} names another artifact")
        if (
            len({count, entry.count, len(held)}) != 1
            or {first, entry.first_effect_key, held[0][0]} != {first}
            or {last, entry.last_effect_key, held[-1][0]} != {last}
        ):
            raise refuse("allocation_shape", f"partition {index} count or bounds differ")
        rows += held
    if document.total_count != len(rows):
        raise refuse("allocation_shape", "total_count is not the sealed partitions' count")
    return tuple(rows)


def require_bijection(
    union: ContentUnion, owners: Mapping[str, str], stored: Sequence[tuple[str, str]]
) -> None:
    """Refuse unless ``stored`` allocates every union key exactly once to its registered owner."""
    keys = [key for key, _ in stored]
    if len(set(keys)) != len(keys):
        raise refuse("allocation_duplicate", "an effect key is allocated twice")
    expected = set(union.allocation_keys())
    if expected - set(keys):
        raise refuse("allocation_unallocated", "a content item has no allocation")
    if set(keys) - expected:
        raise refuse("allocation_extra", "an allocation names no content item")
    for key, owner in stored:
        if owners[key] != owner:
            raise refuse("allocation_owner_mismatch", "an allocation names another owner")


def _heads(
    change: PendingChange, union: ContentUnion, handler_heads: tuple[HeadChange, ...]
) -> tuple[HeadChange, ...]:
    owning = set(change.proposal.owning_scopes)
    claimed = {(h.scope_id, h.kind, h.object_id) for h in handler_heads}
    version = head_version(union.manifest)
    moved = tuple(
        HeadChange(h.scope_id, h.kind, h.object_id, version)
        for h in change.heads
        if h.kind == HEAD_KIND
        and h.scope_id in owning
        and (h.scope_id, h.kind, h.object_id) not in claimed
    )
    return moved + handler_heads
