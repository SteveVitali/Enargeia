"""The content subtype through the one canonical transaction (TX-A) over the D201 two-scope world:
the inline and partitioned two-scope content accepted with the fixture assertion handler, the
partitions bound to their real commits by the validator's post-assignment phase, and every refusal
leaving the caller's transaction unchanged. Synthetic fixture state only."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import (
    CommitRefusal,
    StoredArtifact,
    accept_change,
    read_allocation,
    resolve,
)
from engine.canonical_content import (
    NO_HANDLERS,
    ContentHandlers,
    ContentLimits,
    ContentValidator,
    head_version,
)
from engine.codec import VersionRef
from tests.support.canonical_commits import (
    D202_SCHEMA_ID,
    RETENTION,
    TENANT,
    CommitWorld,
    FixtureUse,
    accepted_proposal,
    decoded,
    gates,
    refingerprint,
    single_owner_proposal,
    validator_ref,
)
from tests.support.canonical_content import (
    RuleOwners,
    content_validator,
    content_validators,
    sealed,
    staged_manifest,
    trace_rule,
    two_partitions,
    with_manifest,
)

pytestmark = pytest.mark.pg

RELATION = '["assertion_effects","expected-scoped-relation"]'
STATUS = '["assertion_effects","expected-status"]'
INLINE = VersionRef.from_json(accepted_proposal()["effect"]["proposed_content_manifest"])


def accept(
    world: CommitWorld,
    body: dict[str, Any],
    validator: ContentValidator | None = None,
    use: FixtureUse | None = None,
) -> Any:
    return accept_change(
        world.conn, decoded(body), tenant_id=TENANT, validators=content_validators(validator),
        gates=gates(use), retention_ref=RETENTION,
    )  # fmt: skip


def refusal(world: CommitWorld, body: dict[str, Any], **options: Any) -> CommitRefusal:
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept(world, body, **options)
    assert world.written() == before  # one savepoint: nothing of the call remains
    return caught.value


def variant(world: CommitWorld, **changes: Any) -> dict[str, Any]:
    """The accepted proposal naming a resealed copy of the inline manifest with ``changes``."""
    body = {k: v for k, v in staged_manifest(world).items() if k != "artifact"}
    body.update(copy.deepcopy(changes))
    record = sealed("ContentManifest", "dcore-variant", body)
    world.stage(record, "A", D202_SCHEMA_ID)
    return with_manifest(record["artifact"])


def accepted_rows(world: CommitWorld) -> list[tuple[Any, ...]]:
    return [
        tuple(r)
        for r in world.conn.execute(
            "SELECT scope_id, kind, artifact_id, knowledge_sequence"
            " FROM engine_p2.accepted_artifact ORDER BY 2, 3"
        ).fetchall()
    ]


def test_the_inline_two_scope_content_is_accepted_through_the_kernel(
    content_world: CommitWorld,
) -> None:
    handler = RuleOwners(trace_rule())
    acceptance = accept(content_world, accepted_proposal(), content_validator(
        ContentHandlers().with_handler(handler)))  # fmt: skip
    assert acceptance.members == (("A", 2), ("B", 2))
    assert handler.seen == [(STATUS, RELATION)]  # every item, judged once, in manifest order
    version = head_version(INLINE)
    assert version == '["dcore-two-scope-content","1"]'
    assert content_world.head("A") == (version, 2)
    assert content_world.head("B") == (version, 2)
    assert accepted_rows(content_world) == [("A", "ContentManifest", INLINE.id, 2)]


def test_a_category_without_a_registered_handler_refuses_and_writes_nothing(
    content_world: CommitWorld,
) -> None:
    found = refusal(content_world, accepted_proposal(), validator=content_validator(NO_HANDLERS))
    assert (found.code, found.disposition) == ("semantic_handler_missing", "unavailable")


def test_a_handler_registered_for_another_category_does_not_stand_in(
    content_world: CommitWorld,
) -> None:
    other = RuleOwners(trace_rule(), category="relation_plans")
    found = refusal(content_world, accepted_proposal(), validator=content_validator(
        ContentHandlers().with_handler(other)))  # fmt: skip
    assert found.code == "semantic_handler_missing"
    assert other.seen == []


def test_a_registered_owner_other_than_the_stored_allocations_refuses_the_group(
    content_world: CommitWorld,
) -> None:
    rule = dict.fromkeys(trace_rule(), "A")
    found = refusal(content_world, accepted_proposal(), validator=content_validator(
        ContentHandlers().with_handler(RuleOwners(rule))))  # fmt: skip
    assert found.code == "allocation_owner_mismatch"


def test_a_handler_refusal_propagates_unchanged(content_world: CommitWorld) -> None:
    raised = CommitRefusal("evidence_insufficient", "invalid", "fixture")
    handler = RuleOwners(trace_rule(), refusal=raised)
    with pytest.raises(CommitRefusal) as caught:
        accept(content_world, accepted_proposal(), content_validator(
            ContentHandlers().with_handler(handler)))  # fmt: skip
    assert caught.value is raised


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        ({"x": "A"}, "semantic_handler_result"),
        ({STATUS: "A", RELATION: "C"}, "semantic_handler_result"),
    ],
)
def test_a_handler_result_must_name_exactly_its_items_and_owning_scopes(
    content_world: CommitWorld, answer: dict[str, str], code: str
) -> None:
    class Inexact(RuleOwners):
        def judge(self, conn: Any, context: Any, items: Any) -> Any:
            from engine.canonical_content import Judgement

            return Judgement(answer)

    found = refusal(content_world, accepted_proposal(), validator=content_validator(
        ContentHandlers().with_handler(Inexact(trace_rule()))))  # fmt: skip
    assert found.code == code


def test_a_base_snapshot_that_is_not_the_input_vector_is_stale(content_world: CommitWorld) -> None:
    body = variant(content_world, base_snapshot=[{"scope_id": "A", "sequence": 1}])
    found = refusal(content_world, body)
    assert (found.code, found.disposition) == ("content_base_stale", "stale")


def test_a_dependency_manifest_other_than_the_effects_lineage_is_refused(
    content_world: CommitWorld,
) -> None:
    other = {"kind": "DependencyManifest", "id": "lineage-other", "version": "1",
             "digest": "1" * 64}  # fmt: skip
    found = refusal(content_world, variant(content_world, dependency_manifest_ref=other))
    assert found.code == "content_dependency"


def test_an_incomplete_lineage_is_refused(content_world: CommitWorld) -> None:
    content_world.x(
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{complete}', 'false')"
        " WHERE kind = 'DependencyManifest'"
    )
    assert refusal(content_world, accepted_proposal()).code == "dependency_incomplete"


def test_the_partitioned_content_is_accepted_with_each_partition_at_its_scopes_commit(
    content_world: CommitWorld,
) -> None:
    manifest, _ = two_partitions(content_world)
    handler = RuleOwners(trace_rule())
    acceptance = accept(content_world, with_manifest(manifest["artifact"]), content_validator(
        ContentHandlers().with_handler(handler)))  # fmt: skip
    assert acceptance.members == (("A", 2), ("B", 2))
    assert handler.seen == [(RELATION, STATUS)]  # partition order: the relation partition first
    assert accepted_rows(content_world) == [
        ("A", "ContentManifest", "dcore-two-scope-partitioned", 2),
        ("B", "PartitionContent", "partition-rel", 2),
        ("A", "PartitionContent", "partition-status", 2),
    ]


def test_a_partition_staged_in_a_read_only_scope_cannot_be_accepted(
    content_world: CommitWorld,
) -> None:
    manifest, _ = two_partitions(content_world)
    body = single_owner_proposal(content_world, ["B"])  # owns A, reads B (partition-rel is in B)
    body["effect"]["proposed_content_manifest"] = dict(manifest["artifact"])
    found = refusal(content_world, refingerprint(body))
    assert found.code == "partition_scope"


def test_a_partition_body_changed_after_staging_is_refused(content_world: CommitWorld) -> None:
    manifest, _ = two_partitions(content_world)
    content_world.x(
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{partition_id}', '\"x\"')"
        " WHERE artifact_id = 'partition-status'"
    )
    found = refusal(content_world, with_manifest(manifest["artifact"]))
    assert found.code == "partition_digest"


def test_an_already_accepted_partition_is_refused_before_any_handler_runs(
    content_world: CommitWorld,
) -> None:
    """Review MINOR-3, audit 5 (ADR-193 §7): typed and early, like the transaction's own
    ``manifest_accepted``. This test formerly pinned the phase's raw ``UniqueViolation``."""
    manifest, _ = two_partitions(content_world)
    content_world.x(  # an earlier generation accepted the partition
        "INSERT INTO engine_p2.accepted_artifact VALUES ('B', 'PartitionContent', 'partition-rel',"
        " '1', 1)"
    )
    handler = RuleOwners(trace_rule())
    validator = content_validator(ContentHandlers().with_handler(handler))
    found = refusal(content_world, with_manifest(manifest["artifact"]), validator=validator)
    assert (found.code, found.disposition) == ("partition_accepted", "conflict")
    assert handler.seen == []


def test_the_apply_phases_bindings_go_back_with_the_acceptance(content_world: CommitWorld) -> None:
    """The validator's post-assignment phase shares the kernel's savepoint (ADR-191 §3): a later
    phase that raises takes the partition bindings back with every kernel row."""
    manifest, _ = two_partitions(content_world)

    def raises(conn: Any, acceptance: Any) -> None:
        bound = conn.execute(
            "SELECT count(*) FROM engine_p2.accepted_artifact WHERE kind = 'PartitionContent'"
        ).fetchone()
        assert bound == (2,)
        raise RuntimeError("after the apply phase")

    before = content_world.written()
    with pytest.raises(RuntimeError, match="after the apply phase"):
        accept_change(
            content_world.conn, decoded(with_manifest(manifest["artifact"])), tenant_id=TENANT,
            validators=content_validators(), gates=gates(), retention_ref=RETENTION, then=raises,
        )  # fmt: skip
    assert content_world.written() == before


def test_an_entrys_dependency_manifest_must_be_the_manifests(content_world: CommitWorld) -> None:
    """Review MAJOR-2, audit 2: partition metadata naming another lineage is refused."""
    manifest, _ = two_partitions(content_world)
    body = {k: v for k, v in manifest.items() if k != "artifact"}
    for entry in body["partitions"]:
        entry["dependency_manifest_ref"] = {
            "kind": "DependencyManifest", "id": "not-the-lineage", "version": "7",
            "digest": "e" * 64,
        }  # fmt: skip
    other = sealed("ContentManifest", "dcore-other-lineage", body)
    content_world.stage(other, "A", D202_SCHEMA_ID)
    found = refusal(content_world, with_manifest(other["artifact"]))
    assert found.code == "partition_dependency"


def test_each_partition_is_bound_to_its_own_scopes_commit_when_the_cuts_differ(
    content_world: CommitWorld,
) -> None:
    """Review M13: B already has a later commit, so its new commit (3) differs from A's (2)."""
    manifest, _ = two_partitions(content_world)
    content_world.base_commit("B", 2)
    acceptance = accept(content_world, with_manifest(manifest["artifact"]))
    assert acceptance.members == (("A", 2), ("B", 3))
    assert accepted_rows(content_world) == [
        ("A", "ContentManifest", "dcore-two-scope-partitioned", 2),
        ("B", "PartitionContent", "partition-rel", 3),
        ("A", "PartitionContent", "partition-status", 2),
    ]


def test_a_replay_returns_the_original_receipt_and_binds_nothing_again(
    content_world: CommitWorld,
) -> None:
    manifest, _ = two_partitions(content_world)
    body = with_manifest(manifest["artifact"])
    first = accept(content_world, body)
    rows = accepted_rows(content_world)
    again = accept(content_world, body)
    assert (again.replayed, again.receipt_ref) == (True, first.receipt_ref)
    assert accepted_rows(content_world) == rows


def stale_head(world: CommitWorld) -> None:
    world.x("UPDATE engine_p2.canonical_head SET revision = 2 WHERE scope_id = 'B'")


def new_epoch(world: CommitWorld) -> None:
    world.x("UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'")


def refenced(world: CommitWorld) -> None:
    world.refence("job-B")


def control_lost(world: CommitWorld) -> None:
    world.x("UPDATE g2_contract.control_scope SET control_available = false WHERE scope_id = 'B'")


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (stale_head, "stale_head"),
        (new_epoch, "policy_epoch_changed"),
        (refenced, "stale_fence"),
        (control_lost, "control_unavailable"),
    ],
    ids=lambda v: v.__name__ if callable(v) else v,
)
def test_current_authority_is_checked_before_the_content_is_judged(
    content_world: CommitWorld, change: Callable[[CommitWorld], None], code: str
) -> None:
    manifest, _ = two_partitions(content_world)
    change(content_world)
    handler = RuleOwners(trace_rule())
    found = refusal(content_world, with_manifest(manifest["artifact"]), validator=content_validator(
        ContentHandlers().with_handler(handler)))  # fmt: skip
    assert found.code == code
    assert handler.seen == []  # no content judgement under stale or unavailable authority


@pytest.mark.parametrize(
    ("use", "code"),
    [
        (FixtureUse(denied={"correction-fixture-use-store"}), "use_denied"),
        (FixtureUse(unknown={"correction-fixture-use-derive"}), "current_use_unknown"),
        (
            FixtureUse(raising={"correction-fixture-use-derive": TimeoutError()}),
            "current_use_unknown",
        ),
    ],
    ids=["denied", "unknown", "timeout"],
)
def test_current_use_is_judged_before_the_content(
    content_world: CommitWorld, use: FixtureUse, code: str
) -> None:
    handler = RuleOwners(trace_rule())
    found = refusal(content_world, accepted_proposal(), use=use, validator=content_validator(
        ContentHandlers().with_handler(handler)))  # fmt: skip
    assert found.code == code
    assert handler.seen == []


def test_a_changed_manifest_digest_does_not_resolve(content_world: CommitWorld) -> None:
    body = accepted_proposal()
    body["effect"]["proposed_content_manifest"]["digest"] = "e" * 64
    found = refusal(content_world, refingerprint(body))
    assert (found.code, found.detail) == ("reference_unresolved", "proposed_content_manifest")


def test_the_validator_is_installed_once_per_identity() -> None:
    from engine.canonical_content import install_validator

    installed = content_validators()
    with pytest.raises(ValueError):
        install_validator(installed, ContentValidator(validator_ref(), NO_HANDLERS))
    with pytest.raises(TypeError):
        install_validator(installed, object())  # type: ignore[arg-type]


def allocation_partition(world: CommitWorld, name: str, key: str, owner: str) -> dict[str, Any]:
    row = {"effect_key": key, "owning_scope_id": owner}
    body = {"allocations": [row], "first_effect_key": key, "last_effect_key": key, "count": 1}
    return dict(world.stage_sealed("AllocationPartition", name, body))


def partitioned_allocation(world: CommitWorld, parts: list[dict[str, Any]], **changes: Any) -> Any:
    keys = [RELATION, STATUS]
    entries = [
        {"partition_ref": ref, "first_effect_key": key, "last_effect_key": key, "count": 1}
        for ref, key in zip(parts, keys, strict=True)
    ]
    body = {"form": "partitioned", "partitions": entries, "total_count": 2, "complete": True}
    body.update(changes)
    return world.stage_sealed("EffectAllocationManifest", "content-allocation-partitioned", body)


def test_a_partitioned_allocation_is_read_whole_before_the_bijection(
    content_world: CommitWorld,
) -> None:
    parts = [
        allocation_partition(content_world, "alloc-rel", RELATION, "B"),
        allocation_partition(content_world, "alloc-status", STATUS, "A"),
    ]
    ref = partitioned_allocation(content_world, parts)
    body = accepted_proposal()
    body["effect"]["allocation_manifest_ref"] = dict(ref)
    acceptance = accept(content_world, refingerprint(body))
    assert acceptance.members == (("A", 2), ("B", 2))


@pytest.mark.parametrize("changes", [{"total_count": 3}, {"form": "inline"}])
def test_a_stored_allocation_of_another_shape_is_refused_by_the_one_reading(
    content_world: CommitWorld, changes: dict[str, Any]
) -> None:
    """ADR-193 §8: the transaction's one reading (formerly the content validator's second reader,
    whose code was ``allocation_shape``)."""
    parts = [
        allocation_partition(content_world, "alloc-rel", RELATION, "B"),
        allocation_partition(content_world, "alloc-status", STATUS, "A"),
    ]
    found = stored(content_world, partitioned_allocation(content_world, parts))
    body = dict(found.body or {}, **changes)
    with pytest.raises(CommitRefusal) as caught:
        read_allocation(content_world.conn, replace(found, body=body), ["A", "B"])
    assert caught.value.code == "allocation_manifest"


def stored(world: CommitWorld, ref: Mapping[str, Any]) -> StoredArtifact:
    found = resolve(world.conn, VersionRef.from_json(dict(ref)), scopes=["A", "B"])
    assert found is not None
    return found


def test_a_stored_allocation_partition_whose_bounds_differ_is_refused(
    content_world: CommitWorld,
) -> None:
    parts = [
        allocation_partition(content_world, "alloc-rel", RELATION, "B"),
        allocation_partition(content_world, "alloc-status", STATUS, "A"),
    ]
    found = stored(content_world, partitioned_allocation(content_world, parts))
    assert read_allocation(content_world.conn, found, ["A", "B"]) == (
        (RELATION, "B"),
        (STATUS, "A"),
    )
    body = copy.deepcopy(dict(found.body or {}))
    body["partitions"][1]["first_effect_key"] = RELATION
    with pytest.raises(CommitRefusal) as caught:
        read_allocation(content_world.conn, replace(found, body=body), ["A", "B"])
    assert caught.value.code == "allocation_manifest"
    with pytest.raises(CommitRefusal) as unread:
        read_allocation(content_world.conn, found, ["B"])
    assert (unread.value.code, unread.value.disposition) == (
        "allocation_unavailable",
        "unavailable",
    )


def test_a_partition_whose_first_row_is_not_its_declared_first_key_is_refused(
    content_world: CommitWorld,
) -> None:
    """Review M09: the entry and the partition agree on the first key, the rows do not."""
    row = {"effect_key": STATUS, "owning_scope_id": "A"}
    body = {"allocations": [{"effect_key": RELATION, "owning_scope_id": "B"}, row],
            "first_effect_key": STATUS, "last_effect_key": STATUS, "count": 2}  # fmt: skip
    part = dict(content_world.stage_sealed("AllocationPartition", "alloc-first", body))
    entry = {"partition_ref": part, "first_effect_key": STATUS, "last_effect_key": STATUS,
             "count": 2}  # fmt: skip
    ref = content_world.stage_sealed(
        "EffectAllocationManifest", "alloc-first-manifest",
        {"form": "partitioned", "partitions": [entry], "total_count": 2, "complete": True},
    )  # fmt: skip
    with pytest.raises(CommitRefusal) as caught:
        read_allocation(content_world.conn, stored(content_world, ref), ["A", "B"])
    assert (caught.value.code, caught.value.detail) == (
        "allocation_manifest", "partition 0: count or bounds differ",
    )  # fmt: skip


def test_allocation_partitions_beyond_the_validators_bound_defer_before_any_is_read(
    content_world: CommitWorld,
) -> None:
    """Audit 7 / review MINOR-4: the content validator's ContentLimits bound the transaction's
    reading of the allocation partitions."""
    parts = [
        allocation_partition(content_world, "alloc-rel", RELATION, "B"),
        allocation_partition(content_world, "alloc-status", STATUS, "A"),
    ]
    ref = partitioned_allocation(content_world, parts)
    body = accepted_proposal()
    body["effect"]["allocation_manifest_ref"] = dict(ref)
    content_world.x("DELETE FROM engine_p2.artifact_version WHERE artifact_id = 'alloc-status'")
    tight = content_validator(limits=ContentLimits(max_partitions=1))
    found = refusal(content_world, refingerprint(body), validator=tight)
    assert (found.code, found.disposition) == ("allocation_deferred_oversize", "unavailable")
    rows = content_validator(limits=ContentLimits(max_items=1))
    found = refusal(content_world, refingerprint(body), validator=rows)
    assert found.code == "allocation_deferred_oversize"
