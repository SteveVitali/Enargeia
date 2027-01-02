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
    D202_SCHEMA_ID,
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
from tests.support.database.contract_rows import CoreContractRows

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
    parts = [  # identities in their staging scope's namespace (ADR-193 §5)
        partition_of(inline, by_id["expected-scoped-relation"], "p-relation", "B/staged-rel"),
        partition_of(inline, by_id["expected-status"], "p-status", "A/staged-status"),
    ]
    return partitioned_of(inline, parts, "A/staged-partitioned"), parts


def test_the_stager_registers_content_with_its_provenance(content_world: CommitWorld) -> None:
    manifest, parts = content_parts(content_world)
    refs = [stage(content_world, parts[0], "B"), stage(content_world, parts[1]),
            stage(content_world, manifest)]  # fmt: skip
    assert [r.id for r in refs] == ["B/staged-rel", "A/staged-status", "A/staged-partitioned"]
    rows = content_world.conn.execute(
        "SELECT scope_id, artifact_id, schema_uri, producer, producer_ref"
        " FROM engine_p2.artifact_version WHERE producer = %s ORDER BY artifact_id",
        (PRODUCER,),
    ).fetchall()
    assert [tuple(r[:4]) for r in rows] == [
        ("A", "A/staged-partitioned", "urn:enargeia:engine-phase2:D202:contracts:1", PRODUCER),
        ("A", "A/staged-status", "urn:enargeia:engine-phase2:D202:contracts:1", PRODUCER),
        ("B", "B/staged-rel", "urn:enargeia:engine-phase2:D202:contracts:1", PRODUCER),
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
    wrong = sealed(
        "PartitionContent", "A/x", {k: v for k, v in manifest.items() if k != "artifact"}
    )
    with pytest.raises(CommitRefusal) as kind:
        stage(content_world, wrong)
    assert kind.value.code == "content_identity"


def test_restaging_the_identical_body_answers_the_staged_reference(
    content_world: CommitWorld,
) -> None:
    """Audit 9: after a lost acknowledgement the same body is already staged, not a conflict."""
    manifest, _ = content_parts(content_world)
    first = stage(content_world, manifest)
    rows = content_world.count("engine_p2.artifact_version")
    assert stage(content_world, copy.deepcopy(manifest)) == first
    assert content_world.count("engine_p2.artifact_version") == rows


def test_another_body_under_a_held_identity_is_a_conflict(content_world: CommitWorld) -> None:
    manifest, _ = content_parts(content_world)
    stage(content_world, manifest)
    body = {k: v for k, v in manifest.items() if k != "artifact"}
    body["complete"] = False
    other = sealed("ContentManifest", manifest["artifact"]["id"], body)
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, other)
    assert (caught.value.code, caught.value.disposition) == ("content_identity_held", "conflict")
    with pytest.raises(CommitRefusal) as provenance:  # the same body, another producer reference
        stage(content_world, manifest, producer_ref=dict(validator_ref().to_json(), id="other"))
    assert provenance.value.code == "content_identity_held"


def namespaced(world: CommitWorld, artifact_id: str) -> dict[str, Any]:
    inline = staged_manifest(world)
    return partition_of(inline, inline["assertion_effects"][0], "p", artifact_id)


@pytest.mark.parametrize("held", [True, False], ids=["held-elsewhere", "absent"])
def test_a_scope_cannot_claim_or_learn_another_scopes_identity(
    content_world: CommitWorld, held: bool
) -> None:
    """Audit 4: B's identity is refused to A identically whether B holds it or not."""
    if held:
        stage(content_world, namespaced(content_world, "B/squat"), "B")
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, namespaced(content_world, "B/squat"), "A")
    assert (caught.value.code, caught.value.disposition, caught.value.detail) == (
        "staging_identity_scope", "forbidden",
        "the identity is not in the staging scope's namespace",
    )  # fmt: skip


@pytest.mark.parametrize("artifact_id", ["squat", "A/", "AA/x", "A/x/y", "/x", "B/A/x"])
def test_only_an_identity_of_exactly_the_staging_scope_is_staged(
    content_world: CommitWorld, artifact_id: str
) -> None:
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, namespaced(content_world, artifact_id), "A")
    assert caught.value.code == "staging_identity_scope"


def test_another_tenants_identity_is_neither_claimed_nor_revealed(
    content_world: CommitWorld,
) -> None:
    """Tenancy: scope T2 belongs to another tenant and holds an identity; tenant 1's stager in A
    is refused exactly as for an identity nobody holds, and cannot stage into T2 at all."""
    rows = CoreContractRows(content_world.conn, integrated=True, seed=False)
    rows.tenant_context("t2")
    rows.tenant("t2")
    rows.scope("T2")
    rows.tenant_context(TENANT)
    content_world.stage(namespaced(content_world, "T2/held"), "T2", D202_SCHEMA_ID)
    answers = []
    for artifact_id in ("T2/held", "T2/absent"):
        with pytest.raises(CommitRefusal) as caught:
            stage(content_world, namespaced(content_world, artifact_id), "A")
        answers.append((caught.value.code, caught.value.disposition, caught.value.detail))
    assert answers[0] == answers[1]
    assert answers[0][0] == "staging_identity_scope"
    with pytest.raises(CommitRefusal) as into:
        stage(content_world, namespaced(content_world, "T2/mine"), "T2", context=context("A"))
    assert into.value.code == "staging_scope"


def test_a_nul_is_refused_typed_before_anything_is_written(content_world: CommitWorld) -> None:
    """Audit 8: never a raw database error."""
    body = namespaced(content_world, "A/nul")
    unsealed = {k: v for k, v in body.items() if k != "artifact"}
    unsealed["partition_id"] = "p\x00nul"
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, sealed("PartitionContent", "A/nul", unsealed))
    assert (caught.value.code, caught.value.disposition) == ("nul_character", "invalid")


def test_staging_needs_the_d202_revision_registered_with_its_pinned_digest(
    content_world: CommitWorld,
) -> None:
    """Review M08: the schema revision is checked by digest, not only by the foreign key."""
    content_world.x(
        "UPDATE engine_p2.schema_revision SET schema_digest = %s WHERE schema_uri = %s",
        "0" * 64, D202_SCHEMA_ID,
    )  # fmt: skip
    with pytest.raises(CommitRefusal) as caught:
        stage(content_world, namespaced(content_world, "A/revision"))
    assert (caught.value.code, caught.value.disposition) == (
        "schema_revision_unregistered", "unavailable",
    )  # fmt: skip


RESERVED = ["PartitionContent", "ContentManifest", "NativeHandleAttachment", "CommitGroupReceipt"]


@pytest.mark.parametrize("kind", RESERVED)
@pytest.mark.parametrize(
    "producer",
    ["another producer", "canonical content", "native handles", "canonical commits"],
)
def test_no_name_stores_a_reserved_kind(
    content_world: CommitWorld, kind: str, producer: str
) -> None:
    """D-DATA02B-9, review MINOR-2, audit 6 (ADR-193 §6): the reservation is the producer's seal,
    so even its own name is refused without it."""
    record = sealed(kind, "pre-staged", {"note": "foreign"})
    with pytest.raises(CommitRefusal) as caught:
        store_artifact(
            content_world.conn, "A", record, producer=producer,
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


def test_a_reserved_name_stores_nothing_without_its_seal(content_world: CommitWorld) -> None:
    """A seal of another producer storing a reserved kind is refused in a fresh interpreter
    (``tests/engine/canonical_commits/test_producer_seals.py``): no test borrows an owner's seal
    (ADR-194 §2)."""
    unreserved = sealed("FixtureRecord", "fixture", {"note": "own"})
    for body, producer in ((unreserved, "canonical content"),):
        with pytest.raises(CommitRefusal) as caught:
            store_artifact(
                content_world.conn, "A", body, producer=producer,
                producer_ref=validator_ref().to_json(), retention_ref=RETENTION,
                recorded_at=content_world.now(),
            )  # fmt: skip
        assert caught.value.code == "artifact_kind_owned"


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
