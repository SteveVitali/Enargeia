"""The complete D201 ``native_trace``: V2-only handles registered at real positive commits A:1/B:1
through the sole occurrence registry, before any semantic execution and with no activation, then
the later canonical group G2 at A:2/B:2 whose input vector includes the registration cuts.

Engineered and fixture evidence only (synthetic fixture state over a throwaway installation).
Writer-assigned identities differ from the fixture's authored ones by construction (the kernel's
``canonical-commit:G1:A`` commit IDs and ``receipt:G1`` receipt; this owner's
``source-record-handle:<id>`` storage IDs and attachment IDs; the actual acceptance clock), and
each test says which values it compares exactly.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_commits import accept_change, decode_proposal, stored_frontier
from engine.codec import D201_CONTRACTS_SHA256, digest
from engine.database.storage import D201_HANDLE_REGISTRATION
from engine.native_handles import HANDLE_RECORD_TYPE, handle_digest, read_handle
from tests.support.canonical_commits import (
    RETENTION as COMMIT_RETENTION,
)
from tests.support.canonical_commits import (
    TENANT,
    accepted_proposal,
    d201_registry,
    gates,
    validators,
)
from tests.support.native_handles import (
    NativeWorld,
    accept,
    d201_example,
    native_trace,
    oracle_valid,
)

pytestmark = pytest.mark.pg

FORBIDDEN_TABLES = (
    "engine_p2.assertion_version",
    "engine_p2.assertion_index",
    "engine_p2.activation_binding",
    "engine_p2.activation_head",
    "engine_p2.native_entity_link",
    "engine_p2.entity_anchor",
)


def rows(world: NativeWorld, query: str, *params: Any) -> list[tuple[Any, ...]]:
    return [tuple(r) for r in world.conn.execute(query.encode(), params or None).fetchall()]


def table_exists(world: NativeWorld, name: str) -> bool:
    return bool(world.value("SELECT to_regclass(%s) IS NOT NULL", name))


def test_the_native_trace_registers_both_v2_handles_at_a1_and_b1(native_world: NativeWorld) -> None:
    """native_trace: handles at A:1/B:1, each validated_record row exactly the trace's except the
    writer's storage ID and the actual registration clock; body hash ``native-handle/1``."""
    trace = native_trace()
    registration = accept(native_world)
    assert registration.handles == (
        ("source-record-permit-0007", "A", 1, "new"),
        ("source-record-licence-L001", "B", 1, "new"),
    )
    accepted_at = registration.acceptance.receipt["accepted_at"]
    for expected in trace["validated_record_rows"]:
        (row,) = rows(
            native_world,
            "SELECT record_type, object_id, version_key, storage_revision, tenant_id, scope_id,"
            " knowledge_sequence, body, body_sha256, validator_contract_sha256 FROM"
            " g2_contract.validated_record WHERE record_type = %s AND object_id = %s",
            HANDLE_RECORD_TYPE,
            expected["object_id"],
        )
        body = row[7]
        # The registration clock is the actual acceptance point, not the fixture's 12:14:45.
        assert body["created_at"] == accepted_at
        assert {**body, "created_at": expected["body"]["created_at"]} == expected["body"]
        assert row[:7] == (
            expected["record_type"], expected["object_id"], expected["version_key"],
            expected["storage_revision"], expected["tenant_id"], expected["scope_id"],
            expected["knowledge_sequence"],
        )  # fmt: skip
        assert row[8] == handle_digest(body) == digest("native-handle/1", body).hex
        assert row[9] == D201_CONTRACTS_SHA256
        # The codec reproduces the trace's own body hash over the trace's body.
        assert handle_digest(expected["body"]) == expected["body_sha256"]


def test_the_occurrence_subject_and_observation_rows_are_the_traces(
    native_world: NativeWorld,
) -> None:
    """The one occurrence registry, source_subject and observation_subject rows equal the trace's
    (the occurrence's storage link is the writer's handle storage row)."""
    trace = native_trace()
    accept(native_world)
    for expected in trace["native_occurrence_rows"]:
        (row,) = rows(
            native_world,
            "SELECT o.source_record_id, o.storage_id, o.resource_epoch, o.namespace,"
            " o.record_kind, o.native_key_fields, o.native_key_values, o.occurrence_discriminator,"
            " o.continuity, o.resource_id, h.storage_id, v.record_type"
            " FROM g2_contract.native_occurrence o"
            " JOIN engine_p2.native_handle_v2 h USING (source_record_id, storage_id)"
            " JOIN g2_contract.validated_record v ON v.storage_id = o.storage_id"
            " WHERE o.source_record_id = %s",
            expected["source_record_id"],
        )
        got = dict(zip(
            ("source_record_id", "storage_id", "resource_epoch", "namespace", "record_kind",
             "native_key_fields", "native_key_values", "occurrence_discriminator", "continuity",
             "resource_id"), row[:10], strict=True,
        ))  # fmt: skip
        assert {**got, "storage_id": expected["storage_id"]} == expected
        assert row[1] == row[10] and row[11] == HANDLE_RECORD_TYPE
    subjects = rows(
        native_world,
        "SELECT source_record_id, registered_type, type_version, identity_scope"
        " FROM engine_p2.source_subject ORDER BY source_record_id DESC",
    )
    assert [dict(zip(("source_record_id", "registered_type", "type_version", "identity_scope"),
                     r, strict=True)) for r in subjects] == trace["source_subject_rows"]  # fmt: skip
    bindings = rows(
        native_world,
        "SELECT binding_body FROM engine_p2.observation_subject ORDER BY observation_id DESC",
    )
    assert [b[0] for b in bindings] == trace["observation_subject_rows"]


def test_the_handle_group_is_the_traces_receipt_with_real_positive_commits(
    native_world: NativeWorld,
) -> None:
    """handle_group: members A:1/B:1 with native-job-A/B at fence 1, participant keys G1:A/G1:B,
    outboxes outbox-G1-A/B, input vector A:0/B:0, frontier A:1/B:1, the effect fingerprint; the
    commit rows' clock basis, unknown acknowledgement and unresolved visibility."""
    trace = native_trace()
    receipt = accept(native_world).acceptance.receipt
    expected = trace["handle_group"]
    for name in ("group_id", "root_budget_id", "effect_key", "effect_fingerprint", "members",
                 "input_vector", "dependency_frontier"):  # fmt: skip
        assert receipt[name] == expected[name], name
    commits = rows(
        native_world,
        "SELECT scope_id, sequence, clock_basis, transaction_acknowledged_at,"
        " visibility_observed_at, visibility_evidence, acknowledgement_state, effect_key"
        " FROM g2_contract.commit_point WHERE scope_id IN ('A', 'B') ORDER BY scope_id",
    )
    names = ("scope_id", "sequence", "clock_basis", "transaction_acknowledged_at",
             "visibility_observed_at", "visibility_evidence", "acknowledgement_state",
             "effect_key")  # fmt: skip
    for commit, want in zip(commits, trace["commit_rows"], strict=True):
        assert dict(zip(names, commit, strict=True)) == {k: want[k] for k in names}
    # No cut-zero handle: every created sequence is a real positive commit.
    created = rows(
        native_world, "SELECT scope_id, created_sequence FROM engine_p2.native_handle_v2"
    )
    assert sorted(created) == [("A", 1), ("B", 1)]
    for cut in (("A", 1), ("B", 1)):
        assert stored_frontier(native_world.conn, cut) == {"A": 1, "B": 1}


def test_the_attachments_are_the_schema_examples_at_the_registration_cuts(
    native_world: NativeWorld,
) -> None:
    """schema_examples/5 and /6: one immutable attachment per accepted (observation, batch), equal
    to the examples except the writer's own artifact identity, each a valid D201
    NativeHandleAttachment (oracle: the definition is not in the production registry)."""
    accept(native_world)
    stored = rows(
        native_world,
        "SELECT v.body, a.source_record_id, a.observation_id, a.batch_id, a.scope_id,"
        " a.accepted_sequence FROM engine_p2.native_handle_attachment a"
        " JOIN engine_p2.artifact_version v ON v.scope_id = a.scope_id"
        " AND v.kind = a.artifact_kind AND v.artifact_id = a.attachment_id AND v.version = a.version"
        " ORDER BY a.scope_id",
    )
    for (body, handle, observation, batch, scope, sequence), index in zip(
        stored, (5, 6), strict=True
    ):
        example = d201_example(index)["instance"]
        assert {k: v for k, v in body.items() if k != "artifact"} == {
            k: v for k, v in example.items() if k != "artifact"
        }
        assert (handle, observation, batch) == (
            example["handle_id"], example["observation_ref"]["id"], example["batch_ref"]["id"],
        )  # fmt: skip
        assert (scope, sequence) == ("A" if index == 5 else "B", 1)
        assert oracle_valid(body, "NativeHandleAttachment")


def test_registration_is_native_only_with_no_semantic_effect(native_world: NativeWorld) -> None:
    """No activation is needed or written; no assertion, entity anchor, entity link, F2 or F3
    record; exactly one owed outbox per member; the schema catalog row is the trace's with the
    exact installed D201 contracts digest; batches were accepted before the registration."""
    trace = native_trace()
    assert all(table_exists(native_world, t) for t in FORBIDDEN_TABLES)
    before = {t: native_world.count(t) for t in FORBIDDEN_TABLES}
    registration = accept(native_world)
    after = {t: native_world.count(t) for t in before}
    assert after == before
    assert (
        native_world.value(
            "SELECT count(*) FROM g2_contract.validated_record WHERE record_type LIKE 'F2.%%'"
            " OR record_type LIKE 'F3.%%'"
        )
        == 0
    )
    assert trace["new_source_has_legacy_F2"] is False
    assert registration.acceptance.receipt["members"][0]["outbox_id"] == "outbox-G1-A"
    owed = rows(
        native_world,
        "SELECT outbox_id, state FROM g2_contract.outbox WHERE outbox_id LIKE 'outbox-G1-%%'"
        " ORDER BY 1",
    )
    assert owed == [("outbox-G1-A", "pending"), ("outbox-G1-B", "pending")]
    catalog = trace["schema_catalog_row"]
    (row,) = rows(
        native_world,
        "SELECT record_type, semantic_owner, identity_shape, tenant_private, schema_uri,"
        " artifact_sha256 FROM g2_contract.schema_catalog WHERE record_type = %s",
        HANDLE_RECORD_TYPE,
    )
    assert row[:5] == (catalog["record_type"], catalog["semantic_owner"],
                       catalog["identity_shape"], catalog["tenant_private"],
                       catalog["schema_uri"])  # fmt: skip
    assert row[5] == D201_CONTRACTS_SHA256 == D201_HANDLE_REGISTRATION.artifact_sha256
    accepted_batches = native_world.value(
        "SELECT array_agg(accepted_at ORDER BY batch_id) FROM engine_p2.native_batch"
    )
    created = native_world.value("SELECT min(validated_at) FROM g2_contract.validated_record"
                                 " WHERE record_type = %s", HANDLE_RECORD_TYPE)  # fmt: skip
    assert [t.isoformat().replace("+00:00", "Z") for t in accepted_batches] == sorted(
        trace["native_batches_accepted_at"]
    )
    assert all(t < created for t in accepted_batches)


def test_the_later_canonical_group_lands_at_a2_b2_on_the_registration_cuts(
    native_world: NativeWorld,
) -> None:
    """canonical_group "G2 at A:2,B:2; no cut-zero handles": the D201 two-scope semantic change
    (its own jobs and DATA02A's trusted-handler validator) accepts after the registration, reading
    the registration cuts A:1/B:1 (its input vector) and the moved scope heads."""
    trace = native_trace()
    accept(native_world)
    for scope, (parent, cancellation) in (("A", ("native-job-A", "cancel-A")),
                                          ("B", ("native-job-B", "cancel-B"))):  # fmt: skip
        native_world.semantic_job(f"job-{scope}", scope, parent, cancellation)
    for index in (2, 3, 8):
        native_world.stage(d201_registry(index), "A", "urn:enargeia:phase2:D201:contracts:1")
    native_world.stage_content()
    accepted = accept_change(
        native_world.conn, decode_proposal(accepted_proposal()), tenant_id=TENANT,
        validators=validators(), gates=gates(), retention_ref=COMMIT_RETENTION,
    )  # fmt: skip
    assert accepted.members == (("A", 2), ("B", 2))
    assert trace["canonical_group"].startswith("G2 at A:2,B:2")
    assert accepted.receipt["input_vector"] == [
        {"scope_id": "A", "sequence": 1},
        {"scope_id": "B", "sequence": 1},
    ]
    assert stored_frontier(native_world.conn, ("A", 2)) == {"A": 2, "B": 2}
    assert native_world.value(
        "SELECT min(created_sequence) FROM engine_p2.native_handle_v2"
    ) == 1  # fmt: skip


def test_the_stored_handle_reads_back_for_its_registering_tenant_only(
    native_world: NativeWorld,
) -> None:
    accept(native_world)
    view = read_handle(native_world.conn, TENANT, "source-record-permit-0007")
    assert view is not None and view.verified
    assert (view.scope_id, view.created_sequence, view.group_id) == ("A", 1, "G1")
    assert [a.observation_id for a in view.attachments] == ["native-v2-1"]
    assert view.body()["created_commit"] == {"scope_id": "A", "sequence": 1}
    assert read_handle(native_world.conn, "t-other", "source-record-permit-0007") is None
    assert read_handle(native_world.conn, TENANT, "no-such-handle") is None
    first = view.body()
    first["kind"] = "mutated"
    assert view.body()["kind"] == "SourceRecordHandleV2"
    assert copy.deepcopy(first) is not first
