"""Content staging under the staging job's current authority, the kernel's reservation of content
kinds to their producer (ADR-191 §5) and read-only exact content and partition inspection."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, accept_change, store_artifact
from engine.canonical_content import (
    PRODUCER,
    inspect_content,
    inspect_staged,
    stage_content,
)
from engine.codec import VersionRef
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    context,
    decoded,
    gates,
    validator_ref,
)
from tests.support.canonical_content import (
    content_validators,
    partition_of,
    partitioned_of,
    sealed,
    staged_manifest,
    two_partitions,
    with_manifest,
)

pytestmark = pytest.mark.pg


def stage(world: CommitWorld, body: dict[str, Any], scope: str = "A", **changes: Any) -> Any:
    job = "job-A" if scope == "A" else "job-B"
    options: dict[str, Any] = {
        "job_id": job, "fence": world.claims[job].fence, "context": context(scope),
        "producer_ref": validator_ref().to_json(), "retention_ref": RETENTION,
        "recorded_at": world.now(),
    }  # fmt: skip
    options.update(changes)
    return stage_content(world.conn, scope, body, **options)


def content_parts(world: CommitWorld) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    inline = staged_manifest(world)
    by_id = {e["effect_id"]: e for e in inline["assertion_effects"]}
    parts = [
        partition_of(inline, by_id["expected-scoped-relation"], "p-relation", "staged-rel"),
        partition_of(inline, by_id["expected-status"], "p-status", "staged-status"),
    ]
    return partitioned_of(inline, parts, "staged-partitioned"), parts


def test_the_stager_registers_content_with_its_provenance(content_world: CommitWorld) -> None:
    manifest, parts = content_parts(content_world)
    refs = [stage(content_world, parts[0], "B"), stage(content_world, parts[1]),
            stage(content_world, manifest)]  # fmt: skip
    assert [r.id for r in refs] == ["staged-rel", "staged-status", "staged-partitioned"]
    rows = content_world.conn.execute(
        "SELECT scope_id, artifact_id, schema_uri, producer, producer_ref"
        " FROM engine_p2.artifact_version WHERE producer = %s ORDER BY artifact_id",
        (PRODUCER,),
    ).fetchall()
    assert [tuple(r[:4]) for r in rows] == [
        ("A", "staged-partitioned", "urn:enargeia:engine-phase2:D202:contracts:1", PRODUCER),
        ("B", "staged-rel", "urn:enargeia:engine-phase2:D202:contracts:1", PRODUCER),
        ("A", "staged-status", "urn:enargeia:engine-phase2:D202:contracts:1", PRODUCER),
    ]
    assert all(r[4] == validator_ref().to_json() for r in rows)
    assert content_world.count("engine_p2.accepted_artifact") == 0  # staging is not acceptance


def test_staged_content_is_inspected_structurally_and_never_judged(
    content_world: CommitWorld,
) -> None:
    manifest, parts = content_parts(content_world)
    for part, scope in zip(parts, ("B", "A"), strict=True):
        stage(content_world, part, scope)
    ref = stage(content_world, manifest)
    seen = inspect_staged(content_world.conn, ref, scopes=["A", "B"])
    assert seen is not None
    assert (seen.state, seen.schema_valid, seen.structural, seen.semantic) == (
        "staged", True, "verified", "not_judged",
    )  # fmt: skip
    assert [(p.partition_id, p.scope_id, p.accepted_sequence) for p in seen.partitions] == [
        ("p-relation", "B", None),
        ("p-status", "A", None),
    ]
    assert inspect_staged(content_world.conn, ref, scopes=["B"]) is None  # not in those scopes
    hidden = inspect_staged(content_world.conn, ref, scopes=["A"])  # a partition out of view
    assert hidden is not None and hidden.structural == "partition_unavailable"


def test_the_stager_needs_the_jobs_current_fence_and_scope(content_world: CommitWorld) -> None:
    manifest, _ = content_parts(content_world)
    with pytest.raises(CommitRefusal) as stale:
        stage(content_world, manifest, fence=content_world.claims["job-A"].fence + 1)
    assert (stale.value.code, stale.value.disposition) == ("stale_fence", "stale")
    with pytest.raises(CommitRefusal) as other:
        stage(content_world, manifest, context=context("B"))
    assert other.value.code == "staging_scope"
    assert (
        content_world.value(
            "SELECT count(*) FROM engine_p2.artifact_version WHERE producer = %s", PRODUCER
        )
        == 0
    )


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"contract_type": "PartitionContent"}, "partition_shape"),
        ({"contract_type": "Other"}, "content_shape"),
    ],
)
def test_the_stager_stages_only_schema_valid_content(
    content_world: CommitWorld, change: dict[str, Any], code: str
) -> None:
    body = dict(content_parts(content_world)[0], **change)
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, body)
    assert caught.value.code == code


def test_an_unsealed_or_mislabelled_body_is_refused(content_world: CommitWorld) -> None:
    manifest, _ = content_parts(content_world)
    tampered = copy.deepcopy(manifest)
    tampered["complete"] = False
    with pytest.raises(CommitRefusal) as unsealed:
        stage(content_world, tampered)
    assert unsealed.value.code == "artifact_digest"
    wrong = sealed("PartitionContent", "x", {k: v for k, v in manifest.items() if k != "artifact"})
    with pytest.raises(CommitRefusal) as kind:
        stage(content_world, wrong)
    assert kind.value.code == "content_identity"


def test_a_held_identity_is_refused_as_held(content_world: CommitWorld) -> None:
    manifest, _ = content_parts(content_world)
    stage(content_world, manifest)
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, manifest)
    assert (caught.value.code, caught.value.disposition) == ("content_identity_held", "conflict")


@pytest.mark.parametrize("kind", ["PartitionContent", "ContentManifest", "NativeHandleAttachment",
                                  "CommitGroupReceipt"])  # fmt: skip
def test_no_other_producer_can_store_a_reserved_kind(content_world: CommitWorld, kind: str) -> None:
    """D-DATA02B-9: a foreign producer cannot pre-stage an identity a reserved producer derives."""
    record = sealed(kind, "pre-staged", {"note": "foreign"})
    with pytest.raises(CommitRefusal) as caught:
        store_artifact(
            content_world.conn, "A", record, producer="another producer",
            producer_ref=validator_ref().to_json(), retention_ref=RETENTION,
            recorded_at=content_world.now(),
        )  # fmt: skip
    assert (caught.value.code, caught.value.disposition) == ("artifact_kind_owned", "forbidden")
    assert (
        content_world.value(
            "SELECT count(*) FROM engine_p2.artifact_version WHERE artifact_id = 'pre-staged'"
        )
        == 0
    )


def test_accepted_content_is_inspected_for_its_tenant_only(content_world: CommitWorld) -> None:
    manifest, _ = two_partitions(content_world)
    ref = VersionRef.from_json(manifest["artifact"])
    assert inspect_content(content_world.conn, ref, tenant_id=TENANT) is None  # staged only
    accept_change(
        content_world.conn, decoded(with_manifest(manifest["artifact"])), tenant_id=TENANT,
        validators=content_validators(), gates=gates(), retention_ref=RETENTION,
    )  # fmt: skip
    seen = inspect_content(content_world.conn, ref, tenant_id=TENANT)
    assert seen is not None
    assert (seen.state, seen.group_id, seen.scope_id, seen.accepted_sequence) == (
        "accepted", "G2", "A", 2,
    )  # fmt: skip
    assert (seen.structural, seen.semantic, dict(seen.counts or {})["assertions"]) == (
        "verified", "not_judged", 2,
    )  # fmt: skip
    assert [(p.ref.id, p.scope_id, p.accepted_sequence) for p in seen.partitions] == [
        ("partition-rel", "B", 2),
        ("partition-status", "A", 2),
    ]
    assert inspect_content(content_world.conn, ref, tenant_id="t2") is None
    wrong_kind = VersionRef("PartitionContent", ref.id, ref.version, ref.digest)
    assert inspect_content(content_world.conn, wrong_kind, tenant_id=TENANT) is None


def test_inspection_reports_a_body_that_no_longer_verifies(content_world: CommitWorld) -> None:
    manifest, _ = two_partitions(content_world)
    ref = VersionRef.from_json(manifest["artifact"])
    content_world.x(
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{partition_id}', '\"x\"')"
        " WHERE artifact_id = 'partition-status'"
    )
    seen = inspect_staged(content_world.conn, ref, scopes=["A", "B"])
    assert seen is not None
    assert (seen.schema_valid, seen.structural, seen.partitions) == (True, "partition_digest", ())
