"""Packet consumption: only a closed C201 packet is consumed, into a receipt that names exactly
what it consumed and never claims semantic activation (07 §3.1, AC1, AC2)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.semantic_intake import IntakeRefusal, packet_ref, problems, versioned_refs
from tests.support.native_contracts import REALM, TENANT
from tests.support.semantic_intake import IntakeWorld, c201_ref, fingerprint


def _receipt(world: IntakeWorld, packet: dict[str, Any]) -> dict[str, Any]:
    state = world.deliver(packet)
    document: dict[str, Any] = dict(state.receipts[-1].document)
    return document


def test_an_accepted_metadata_packet_names_exactly_what_it_consumed(world: IntakeWorld) -> None:
    """A metadata-only packet under a permitting ``access_document`` review is accepted: the
    receipt is a closed C201 receipt naming the packet's exact fingerprint, exactly its verified
    versioned refs and its evaluation import, hands it to the view owner and claims no activation.
    No native batch is consulted (AC2)."""
    packet = world.packet()
    state = world.deliver(packet)
    receipt = state.receipts[-1]
    document = receipt.document
    assert problems(document, "ConsumerReceipt") == []
    assert receipt.status == state.status == "accepted"
    assert document["packet_id"] == "packet-1"
    assert document["packet_fingerprint"] == packet["fingerprint"]
    assert document["consumed_refs"] == [ref for _, ref in versioned_refs(packet)]
    assert document["consumed_imports"] == [packet["admission"]]
    assert document["semantic_activation_claim"] is False
    assert document["next_owner_id"] == "C202.semantic_evidence_view"
    assert state.ref == {"kind": "source_understanding", "id": "packet-1", "version": "1",
                         "digest": packet["fingerprint"]}  # fmt: skip
    assert state.document() == packet
    assert world.batches.calls == []


def test_a_native_batch_ready_packet_resolves_its_batch_by_exact_identity(
    world: IntakeWorld,
) -> None:
    """A ``native_batch_ready`` packet is accepted only for a stored batch of the caller's tenant
    under its exact ID and locator, for its own stream and coverage; the receipt imports the batch
    and the ``store`` evaluation."""
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    world.store_batch(packet, "batch-1")
    document = _receipt(world, packet)
    assert document["status"] == "accepted"
    assert document["consumed_imports"] == [packet["admission"], packet["accepted_batch"]]
    assert world.batches.calls == [(TENANT, "batch-1")]


@pytest.mark.parametrize(
    ("change", "status", "reason"),
    [
        pytest.param({}, "blocked", "batch_unresolved", id="batch-not-stored"),
        pytest.param(
            {"locator": "native-batch:other"},
            "rejected",
            "batch_locator_mismatch",
            id="locator-differs",
        ),
        pytest.param(
            {"contract_ref": {"id": "stream-1", "version": "2"}},
            "rejected",
            "batch_stream_mismatch",
            id="another-stream",
        ),
        pytest.param(
            {"coverage_ref": "coverage-2"},
            "rejected",
            "batch_coverage_mismatch",
            id="another-coverage",
        ),
        pytest.param(
            {"id": "batch-2"}, "rejected", "batch_identity_mismatch", id="answered-another-batch"
        ),
    ],
)
def test_a_batch_that_is_not_exactly_the_packets_is_never_consumed(
    world: IntakeWorld, change: dict[str, Any], status: str, reason: str
) -> None:
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    locator = change.pop("locator", None)
    if locator is not None:
        packet["accepted_batch"]["evidence_locator"] = locator
    if change or locator is not None:
        world.store_batch(packet, "batch-1", **change)
    document = _receipt(world, packet)
    assert (document["status"], document["reason"]) == (status, reason)
    assert document["consumed_refs"] == document["consumed_imports"] == []
    assert document["next_owner_id"] is None


def test_a_metadata_packet_that_names_a_batch_is_rejected(world: IntakeWorld) -> None:
    """AC2: a metadata-only packet has no native batch; one naming a batch is rejected and the
    batch store is never asked."""
    packet = world.packet(batch_id="batch-1")
    document = _receipt(world, packet)
    assert (document["status"], document["reason"]) == ("rejected", "metadata_packet_names_batch")
    assert world.batches.calls == []


@pytest.mark.parametrize(
    ("change", "pointer"),
    [
        pytest.param(
            {"kind": "native_batch_ready", "accepted_batch": None},
            "/accepted_batch",
            id="SEAM-BATCH-NEG",
        ),
        pytest.param({"semantic_truth_claim": True}, "/semantic_truth_claim", id="truth-claim"),
        pytest.param({"packet_schema_version": "2"}, "/packet_schema_version", id="version"),
        pytest.param({"surplus": 1}, "/", id="unknown-member"),
    ],
)
def test_a_packet_that_is_not_closed_is_refused_and_nothing_is_recorded(
    world: IntakeWorld, change: dict[str, Any], pointer: str
) -> None:
    packet = world.packet() | change
    with pytest.raises(IntakeRefusal) as refused:
        world.deliver(packet)
    assert (refused.value.kind, refused.value.code) == (
        "invalid", f"packet_schema_invalid:{pointer}",
    )  # fmt: skip
    assert world.intake.packets(REALM, tenant_id=TENANT) == ()


def test_a_value_that_is_no_packet_is_refused(world: IntakeWorld) -> None:
    with pytest.raises(IntakeRefusal) as refused:
        world.intake.deliver(REALM, ["packet"], tenant_id=TENANT, actor="p", command_id="c",
                             now=world.tick())  # fmt: skip
    assert refused.value.code == "packet_unidentified"


@pytest.mark.parametrize(
    ("admission", "status", "reason"),
    [
        pytest.param("store", "rejected", "admission_act_mismatch", id="store-review"),
        pytest.param("unknown", "blocked", "admission_unknown", id="unrecorded-review"),
    ],
)
def test_the_admission_must_be_the_packet_kinds_recorded_review(
    world: IntakeWorld, admission: str, status: str, reason: str
) -> None:
    review = world.store_review if admission == "store" else "use-eval-none"
    packet = world.packet()
    packet["admission"]["id"] = review
    document = _receipt(world, packet)
    assert (document["status"], document["reason"]) == (status, reason)


def test_a_packet_for_another_purpose_is_rejected(world: IntakeWorld) -> None:
    document = _receipt(world, world.packet(allowed_evidence_purpose="marketing"))
    assert (document["status"], document["reason"]) == ("rejected", "purpose_mismatch")


def test_another_tenants_review_never_admits_a_packet(world: IntakeWorld) -> None:
    state = world.deliver(world.packet(), tenant_id="tenant-b")
    reason = state.receipts[-1].document["reason"]
    assert (state.status, reason) == ("blocked", "admission_unknown")
    assert world.intake.packet(REALM, "packet-1", tenant_id=TENANT) is None


def test_a_use_withdrawn_before_delivery_blocks_the_packet(world: IntakeWorld) -> None:
    world.hold()
    document = _receipt(world, world.packet())
    assert (document["status"], document["reason"]) == ("blocked", "use_deny")


def test_unknown_current_control_refuses_and_records_nothing(
    world: IntakeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.contracts.desk, "control", CONTROL_UNAVAILABLE)
    with pytest.raises(IntakeRefusal) as refused:
        world.deliver(world.packet())
    assert (refused.value.kind, refused.value.code) == ("unavailable", "policy_service_unavailable")
    assert world.intake.packets(REALM, tenant_id=TENANT) == ()


def test_an_unavailable_batch_store_refuses_and_records_nothing(world: IntakeWorld) -> None:
    world.batches.down = True
    with pytest.raises(IntakeRefusal) as refused:
        world.deliver(world.packet(kind="native_batch_ready", batch_id="batch-1"))
    assert refused.value.kind == "unavailable"
    assert world.intake.packets(REALM, tenant_id=TENANT) == ()


@pytest.mark.parametrize("pointer", ["/schema_ref", "/catalog_refs/0", "/envelope/retention_ref"])
def test_a_ref_the_resolver_does_not_verify_blocks_the_packet(
    world: IntakeWorld, pointer: str
) -> None:
    packet = world.packet()
    target: Any = packet
    for part in pointer.strip("/").split("/"):
        target = target[int(part)] if isinstance(target, list) else target[part]
    world.refs.drop(target)
    document = _receipt(world, packet)
    assert (document["status"], document["reason"]) == ("blocked", f"ref_unresolved:{pointer}")


def test_a_changed_digest_is_a_different_record(world: IntakeWorld) -> None:
    """The resolver verifies the exact digest: the same ID and version with another digest (or
    another digest subject) does not resolve."""
    packet = world.packet()
    packet["stream_ref"]["digest"]["subject"] = "schema"
    document = _receipt(world, packet)
    assert document["reason"] == "ref_unresolved:/stream_ref"


def test_a_placeholder_digest_never_resolves(world: IntakeWorld) -> None:
    packet = world.packet()
    packet["coverage_ref"]["digest"]["hex"] = "0" * 64
    world.refs.add(packet["coverage_ref"])
    document = _receipt(world, packet)
    assert document["reason"] == "ref_placeholder:/coverage_ref"


def test_incompatible_native_continuity_blocks_the_packet(world: IntakeWorld) -> None:
    packet = world.packet()
    packet["native_continuity"]["state"] = "incompatible"
    assert _receipt(world, packet)["reason"] == "continuity_incompatible"


def test_the_same_packet_again_is_a_duplicate_naming_the_first(world: IntakeWorld) -> None:
    packet = world.packet()
    first = world.deliver(packet).receipts[0]
    state = world.deliver(packet)
    assert [r.status for r in state.receipts] == ["accepted", "duplicate"]
    assert state.receipts[1].document["reason"] == f"duplicate_of:{first.receipt_id}"
    assert state.receipts[1].document["consumed_refs"] == []
    assert state.status == "accepted"
    assert [e.action for e in state.events] == ["delivered:accepted", "delivered:duplicate"]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"fingerprint": fingerprint("other")}, id="effect-key-other-fingerprint"),
        pytest.param({"effect_key": "semantic-packet:other"}, id="packet-id-other-effect"),
        pytest.param(
            {"packet_id": "packet-2", "effect_key": "semantic-packet:packet-1"},
            id="effect-key-other-packet",
        ),
    ],
)
def test_another_packet_under_a_known_identity_is_a_conflict(
    world: IntakeWorld, change: dict[str, Any]
) -> None:
    world.deliver(world.packet())
    packet_id = change.pop("packet_id", "packet-1")
    other = world.packet(packet_id=packet_id, **change)
    with pytest.raises(IntakeRefusal) as refused:
        world.deliver(other)
    assert (refused.value.kind, refused.value.code) == ("conflict", "packet_identity_reused")
    (state,) = world.intake.packets(REALM, tenant_id=TENANT)
    assert len(state.receipts) == 1


def test_redelivery_judges_a_blocked_packet_again(world: IntakeWorld) -> None:
    packet = world.packet()
    world.refs.drop(packet["schema_ref"])
    assert world.deliver(packet).status == "blocked"
    world.refs.add(packet["schema_ref"])
    state = world.intake.redeliver(REALM, "packet-1", tenant_id=TENANT, actor="operator",
                                   command_id="redeliver-1", now=world.tick())  # fmt: skip
    assert [r.status for r in state.receipts] == ["blocked", "accepted"]
    assert state.events[-1].action == "redelivered:accepted"
    assert state.events[-1].before == state.receipts[0].ref
    again = world.intake.redeliver(REALM, "packet-1", tenant_id=TENANT, actor="operator",
                                   command_id="redeliver-2", now=world.tick())  # fmt: skip
    assert again.receipts[-1].status == "duplicate"


def test_a_rejected_packet_is_final(world: IntakeWorld) -> None:
    world.deliver(world.packet(allowed_evidence_purpose="marketing"))
    with pytest.raises(IntakeRefusal) as refused:
        world.intake.redeliver(REALM, "packet-1", tenant_id=TENANT, actor="operator",
                               command_id="redeliver-1", now=world.tick())  # fmt: skip
    assert (refused.value.kind, refused.value.code) == ("conflict", "packet_rejected")


def test_redelivery_of_an_unknown_packet_is_absent(world: IntakeWorld) -> None:
    with pytest.raises(IntakeRefusal) as refused:
        world.intake.redeliver(REALM, "packet-1", tenant_id=TENANT, actor="operator",
                               command_id="redeliver-1", now=world.tick())  # fmt: skip
    assert refused.value.kind == "absent"


def test_recorded_state_is_never_shared_with_the_caller(world: IntakeWorld) -> None:
    packet = world.packet()
    state = world.deliver(packet)
    packet["kind"] = "native_batch_ready"
    state.document()["kind"] = "changed"
    assert world.intake.packet(REALM, "packet-1", tenant_id=TENANT).document()["kind"] == (  # type: ignore[union-attr]
        "source_understanding"
    )


def test_the_packet_ref_is_its_exact_c201_identity() -> None:
    """The view's ``parent_packet_ref`` reading of SEAM-VIEW-POS: kind, envelope ID, packet
    schema version and the fingerprint as digest, nothing recomputed."""
    packet = {"kind": "source_understanding", "envelope": {"id": "synthetic-packet-1"},
              "packet_schema_version": "1", "fingerprint": fingerprint("x")}  # fmt: skip
    assert packet_ref(copy.deepcopy(packet)) == {
        "kind": "source_understanding", "id": "synthetic-packet-1", "version": "1",
        "digest": fingerprint("x"),
    }  # fmt: skip
    assert c201_ref("a", "b") != c201_ref("a", "b", version="2")
