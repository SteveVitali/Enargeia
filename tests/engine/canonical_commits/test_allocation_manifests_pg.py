"""The transaction reads the stored allocation itself, whatever its shape: an inline manifest's
list or a partitioned manifest's resolved partitions (counts and bounds checked) must equal the
validator's allocation; any other body is refused and one not retained inline is unavailable
(ADR-164 §4; D201 EffectAllocationManifest, AllocationPartition)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.canonical_commits import (
    Allocation,
    CommitRefusal,
    ValidatedChange,
    accept_change,
)
from tests.support.canonical_commits import (
    RETENTION,
    STATUS_KEY,
    TENANT,
    CommitWorld,
    decoded,
    gates,
    kernel_writes_unguarded,
    only_a,
    refingerprint,
    single_owner_proposal,
    trusted_handler,
    validators,
)

pytestmark = pytest.mark.pg

OTHER = '["assertion_effects","other-status"]'
ROW = {"effect_key": STATUS_KEY, "owning_scope_id": "A"}


def accept(world: CommitWorld, body: dict[str, Any], shape: Any = only_a) -> Any:
    return accept_change(
        world.conn, decoded(body), tenant_id=TENANT,
        validators=validators(trusted_handler(shape=shape)), gates=gates(),
        retention_ref=RETENTION,
    )  # fmt: skip


def refused(world: CommitWorld, body: dict[str, Any], shape: Any = only_a) -> CommitRefusal:
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(world, body, shape)
    assert world.written() == before
    return caught.value


def with_allocation(world: CommitWorld, ref: dict[str, Any]) -> dict[str, Any]:
    body = single_owner_proposal(world, [])
    body["attempt"]["read_policy_bindings"] = []
    body["effect"]["allocation_manifest_ref"] = ref
    return refingerprint(body)


def partition(world: CommitWorld, name: str, rows: list[dict[str, str]], **changes: Any) -> Any:
    body = {
        "allocations": rows,
        "first_effect_key": rows[0]["effect_key"],
        "last_effect_key": rows[-1]["effect_key"],
        "count": len(rows),
    }
    body.update(changes)
    return world.stage_sealed("AllocationPartition", name, body)


def partitioned(world: CommitWorld, parts: list[Any], total: int, **changes: Any) -> Any:
    entries = [
        {"partition_ref": ref, "first_effect_key": STATUS_KEY, "last_effect_key": STATUS_KEY,
         "count": 1}
        for ref in parts
    ]  # fmt: skip
    body = {"form": "partitioned", "partitions": entries, "total_count": total, "complete": True}
    body.update(changes)
    return world.stage_sealed("EffectAllocationManifest", "allocation-partitioned", body)


def test_a_partitioned_allocation_equal_to_the_validators_is_accepted(
    commit_world: CommitWorld,
) -> None:
    ref = partitioned(commit_world, [partition(commit_world, "part-1", [ROW])], 1)
    accepted = accept(commit_world, with_allocation(commit_world, ref))
    assert accepted.members == (("A", 2),)


def test_a_partitioned_allocation_with_another_total_count_is_refused(
    commit_world: CommitWorld,
) -> None:
    """Review mutant R02: the sealed total count is checked."""
    ref = partitioned(commit_world, [partition(commit_world, "part-1", [ROW])], 2)
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert refusal.code == "allocation_manifest"
    assert refusal.detail == "not the sealed partition count"


def test_a_partition_whose_rows_differ_from_the_validators_is_refused(
    commit_world: CommitWorld,
) -> None:
    rows = [{"effect_key": OTHER, "owning_scope_id": "A"}]
    part = partition(commit_world, "part-1", rows)
    ref = partitioned(commit_world, [part], 1)
    ref_body = with_allocation(commit_world, ref)
    refusal = refused(commit_world, ref_body)
    assert refusal.code == "allocation_manifest"


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        pytest.param({"count": 2}, "partition 0: count or bounds differ", id="count"),
        pytest.param({"last_effect_key": OTHER}, "partition 0: count or bounds differ",
                     id="bounds"),
    ],
)  # fmt: skip
def test_a_partition_whose_count_or_bounds_disagree_is_refused(
    commit_world: CommitWorld, changes: dict[str, Any], detail: str
) -> None:
    ref = partitioned(commit_world, [partition(commit_world, "part-1", [ROW], **changes)], 1)
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert (refusal.code, refusal.detail) == ("allocation_manifest", detail)


def test_a_partition_that_does_not_resolve_is_unavailable(commit_world: CommitWorld) -> None:
    missing = {"kind": "AllocationPartition", "id": "nowhere", "version": "1", "digest": "a" * 64}
    ref = partitioned(commit_world, [missing], 1)
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert (refusal.code, refusal.disposition) == ("allocation_unavailable", "unavailable")


def test_a_partition_held_only_in_an_object_is_unavailable(commit_world: CommitWorld) -> None:
    held = commit_world.stage_in_object("AllocationPartition", "part-object", "object-part")
    ref = partitioned(commit_world, [held], 1)
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert (refusal.code, refusal.detail) == ("allocation_unavailable", "partition 0")


def test_an_allocation_manifest_held_only_in_an_object_is_unavailable(
    commit_world: CommitWorld,
) -> None:
    """Audit F4 / review MINOR-2: a body in an (erased) object was never compared."""
    held = commit_world.stage_in_object("EffectAllocationManifest", "alloc-object", "object-alloc")
    refusal = refused(commit_world, with_allocation(commit_world, held))
    assert (refusal.code, refusal.disposition) == ("allocation_unavailable", "unavailable")


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"total_count": 1}, id="no-form"),
        pytest.param({"form": "inline", "complete": False, "allocations": [ROW]},
                     id="inline-incomplete"),
        pytest.param({"form": "inline", "complete": True, "allocations": [ROW], "extra": 1},
                     id="inline-open"),
        pytest.param({"form": "inline", "complete": True, "allocations": []}, id="inline-empty"),
        pytest.param({"form": "partitioned", "complete": True, "partitions": [],
                      "total_count": 1}, id="partitioned-empty"),
    ],
)  # fmt: skip
def test_an_allocation_manifest_of_another_shape_is_refused(
    commit_world: CommitWorld, body: dict[str, Any]
) -> None:
    ref = commit_world.stage_sealed("EffectAllocationManifest", "alloc-shaped", body)
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert refusal.code == "allocation_manifest"


def test_an_allocation_reference_of_another_kind_is_refused(commit_world: CommitWorld) -> None:
    ref = commit_world.stage_sealed(
        "AllocationPartition", "alloc-kind", {"form": "inline", "complete": True,
                                              "allocations": [ROW]},
    )  # fmt: skip
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert refusal.code == "allocation_manifest"
    assert refusal.detail == "not an EffectAllocationManifest"


def test_the_validators_allocation_must_still_equal_the_inline_manifest(
    commit_world: CommitWorld,
) -> None:
    def other(change: Any, result: ValidatedChange) -> ValidatedChange:
        return ValidatedChange((Allocation(OTHER, "A"),), result.head_changes)

    body = single_owner_proposal(commit_world, ["B"])
    refusal = refused(commit_world, body, shape=other)
    assert (refusal.code, refusal.detail) == ("allocation_manifest", "not the stored allocation")


# --- ADR-165 §5 (re-review MINOR-C): partitions only in readable scopes, identity, bounds -----


def test_a_partition_in_a_scope_the_change_does_not_read_is_unavailable(
    commit_world: CommitWorld,
) -> None:
    """Mutant M09: a partition was found in any scope."""
    ref = partitioned(commit_world, [partition(commit_world, "part-1", [ROW])], 1)
    commit_world.scope("C")
    commit_world.move_artifact("AllocationPartition", "C")
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert (refusal.code, refusal.detail) == ("allocation_unavailable", "partition 0")


def test_a_partition_in_a_read_only_scope_is_read(commit_world: CommitWorld) -> None:
    """Mutant M32: partitions are resolved in every readable scope, read-only ones too."""
    part = commit_world.stage_sealed(
        "AllocationPartition", "part-B",
        {"allocations": [ROW], "first_effect_key": STATUS_KEY, "last_effect_key": STATUS_KEY,
         "count": 1},
        scope="B",
    )  # fmt: skip
    ref = partitioned(commit_world, [part], 1)
    body = single_owner_proposal(commit_world, ["B"])
    body["effect"]["allocation_manifest_ref"] = ref
    assert accept(commit_world, refingerprint(body)).members == (("A", 2),)


def test_a_partition_whose_body_names_another_artifact_is_refused(
    commit_world: CommitWorld,
) -> None:
    """Mutant M10: the partition's own ``artifact`` identity is checked."""
    ref = partitioned(commit_world, [partition(commit_world, "part-1", [ROW])], 1)
    commit_world.x(
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{artifact,id}',"
        " '\"part-elsewhere\"') WHERE artifact_id = 'part-1'"
    )
    refusal = refused(commit_world, with_allocation(commit_world, ref))
    assert (refusal.code, refusal.detail) == (
        "allocation_manifest",
        "partition 0: names another artifact",
    )


def test_a_partition_whose_first_bound_disagrees_is_refused(commit_world: CommitWorld) -> None:
    """Mutant M11: the first bound, not only the count and the last bound."""
    part = partition(commit_world, "part-1", [ROW], first_effect_key=OTHER)
    refusal = refused(
        commit_world, with_allocation(commit_world, partitioned(commit_world, [part], 1))
    )
    assert (refusal.code, refusal.detail) == (
        "allocation_manifest",
        "partition 0: count or bounds differ",
    )


def test_the_stored_allocation_is_read_before_the_validator_runs(
    commit_world: CommitWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Re-review NIT-1 (probe Q3): a validator that rewrote a staged partition row and returned
    the rewritten allocation was accepted; the transaction now compares the allocation it read
    before calling the validator. (The phase guard would refuse the rewrite itself,
    ``subtype_kernel_write``; it is switched off here so the read-before check stays pinned.)"""
    kernel_writes_unguarded(monkeypatch)
    ref = partitioned(commit_world, [partition(commit_world, "part-1", [ROW])], 1)

    def rewrite(change: Any, result: ValidatedChange) -> ValidatedChange:
        commit_world.x(
            "UPDATE engine_p2.artifact_version SET body = jsonb_set(jsonb_set(jsonb_set(body,"
            " '{allocations}', %s::jsonb), '{first_effect_key}', to_jsonb(%s::text)),"
            " '{last_effect_key}', to_jsonb(%s::text)) WHERE artifact_id = 'part-1'",
            json.dumps([{"effect_key": OTHER, "owning_scope_id": "A"}]), OTHER, OTHER,
        )  # fmt: skip
        return ValidatedChange((Allocation(OTHER, "A"),), result.head_changes)

    refusal = refused(commit_world, with_allocation(commit_world, ref), shape=rewrite)
    assert (refusal.code, refusal.detail) == ("allocation_manifest", "not the stored allocation")
