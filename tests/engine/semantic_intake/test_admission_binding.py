"""A packet's admission is bound to the packet's own sources, epoch and envelope, and every act
on a recorded packet judges its use again now (ADR-176 §§1-4; 07 §3.1; C201 policy-current).

* The admission review covers every catalog object the packet names and every object its stream
  acquires from, so a hold on any of the packet's real sources blocks it.
* A ``native_batch_ready`` packet's admission is exactly the stored batch's ``store`` evaluation
  at the batch's policy epoch, and that evaluation covers every observation's resource.
* An unsupported envelope schema version or policy epoch is rejected, never read as empty.
* A redelivery or a repeated delivery of an accepted packet whose use is withdrawn is refused:
  no completed shortcut after a current denial, no cached permit after withdrawal.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.native_contracts import STREAM_KIND
from engine.semantic_intake import STREAM_REF_KIND, IntakeRefusal
from tests.support.native_contracts import REALM, TENANT
from tests.support.semantic_intake import IntakeWorld
from tests.support.use_policy import R2


def _receipt(world: IntakeWorld, packet: dict[str, Any]) -> tuple[str, str]:
    state = world.deliver(packet)
    document = state.receipts[-1].document
    return str(document["status"]), str(document["reason"])


def _redeliver(world: IntakeWorld, packet_id: str = "packet-1") -> Any:
    return world.intake.redeliver(REALM, packet_id, tenant_id=TENANT, actor="operator",
                                  command_id=world.command(), now=world.tick())  # fmt: skip


# --- sources -----------------------------------------------------------------------------


def test_a_catalog_object_the_review_does_not_cover_is_rejected(world: IntakeWorld) -> None:
    """The metadata review covers the dataset (R1) only: a packet naming the publisher (R2) is
    rejected, and no view can be assembled over it."""
    packet = world.packet(catalog_refs=[world.cited("dataset"), world.cited("publisher")])
    assert _receipt(world, packet) == ("rejected", "admission_not_covering:/catalog_refs/1")
    with pytest.raises(IntakeRefusal):
        world.assemble(world.intake.packet(REALM, "packet-1", tenant_id=TENANT))  # type: ignore[arg-type]


def test_a_stream_acquiring_from_an_uncovered_object_is_rejected(world: IntakeWorld) -> None:
    dataset, publisher = world.cited("dataset")["id"], world.cited("publisher")["id"]
    packet = world.packet(stream_sources=(dataset, publisher))
    assert _receipt(world, packet) == ("rejected", "admission_not_covering:/stream_ref")


def test_a_stream_whose_sources_are_not_verified_blocks_the_packet(world: IntakeWorld) -> None:
    packet = world.packet()
    world.refs.sources.clear()  # the stream version is verified, its sources are not
    assert _receipt(world, packet) == ("blocked", "ref_unresolved:/stream_ref")


def test_a_hold_on_the_packets_own_source_blocks_it(world: IntakeWorld) -> None:
    """A native packet over a stream acquiring from the publisher: a hold on R2 (the publisher's
    resource, covered by the store review) blocks the packet, and its view is never valid."""
    sources = tuple(world.cited(n)["id"] for n in ("dataset", "publisher", "distribution"))
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1", stream_sources=sources,
                          catalog_refs=[world.cited("publisher")])  # fmt: skip
    world.store_batch(packet, "batch-1")
    state = world.deliver(packet)
    assert state.status == "accepted"
    view = world.assemble(state)
    world.hold(R2, "H-2")
    checked = world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v",
                                   now=world.tick())  # fmt: skip
    assert (checked.lifecycle, checked.validations[-1].reasons) == ("blocked", ("use_deny",))
    world.deliver(packet | {"envelope": packet["envelope"] | {"id": "packet-2"},
                            "effect_key": "semantic-packet:packet-2"})  # fmt: skip
    later = world.intake.packet(REALM, "packet-2", tenant_id=TENANT)
    assert later is not None and later.receipts[-1].document["reason"] == "use_deny"


# --- the batch's store evaluation ----------------------------------------------------------


@pytest.mark.parametrize(
    ("binding", "batch", "observations", "reason"),
    [
        pytest.param({"batch_id": "batch-other"}, {}, None, "batch_store_binding_differs",
                     id="sidecar-other-batch"),
        pytest.param({"acceptance_decision_ref": "decision-other"}, {}, None,
                     "batch_store_binding_differs", id="sidecar-other-decision"),
        pytest.param({"policy_binding": None}, {}, None, "batch_store_binding_differs",
                     id="sidecar-missing"),
        pytest.param({"policy_binding": {"gate_act": "store", "f1_evaluation": {"id": "eval-OTHER"},
                                         "current_policy_epoch_at_gate": 0}}, {}, None,
                     "admission_not_batch_store_evaluation", id="another-evaluation"),
        pytest.param({}, {"policy_epoch": 999}, None, "batch_policy_epoch_differs",
                     id="batch-epoch"),
        pytest.param({}, {"resource_epoch": "epoch-OTHER"}, None, "batch_epoch_mismatch",
                     id="source-epoch"),
        pytest.param({}, {}, [{"id": "o", "resource_ref": {"id": "R9", "version": "1"}}],
                     "batch_resource_not_covered:/observations/0", id="resource-uncovered"),
    ],
)  # fmt: skip
def test_a_batch_not_stored_under_the_packets_admission_is_rejected(
    world: IntakeWorld,
    binding: dict[str, Any],
    batch: dict[str, Any],
    observations: list[dict[str, Any]] | None,
    reason: str,
) -> None:
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    world.store_batch(packet, "batch-1", binding=binding, observations=observations, **batch)
    assert _receipt(world, packet) == ("rejected", reason)


def test_a_stored_evaluation_other_than_the_recorded_review_is_rejected(
    world: IntakeWorld,
) -> None:
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    document = world.store_batch(packet, "batch-1")
    evaluation = document["store_binding"]["policy_binding"]["f1_evaluation"]
    evaluation["reason_codes"] = ["rewritten"]
    assert _receipt(world, packet) == ("rejected", "batch_store_evaluation_differs")


def test_a_stream_ref_of_another_kind_never_matches_the_batch(world: IntakeWorld) -> None:
    """The batch names its stream by ``{id, version}`` only: the packet's ref must be an
    acquisition stream version (its digest is the resolver's: D-SEM01A-2)."""
    assert STREAM_REF_KIND == STREAM_KIND
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    world.store_batch(packet, "batch-1")
    other = copy.deepcopy(packet)
    other["stream_ref"]["kind"] = "StreamContract"
    world.refs.add(other["stream_ref"], sources=(world.cited("dataset")["id"],))
    assert _receipt(world, other) == ("rejected", "batch_stream_mismatch")


def test_a_batch_withdrawn_after_assembly_blocks_the_view(world: IntakeWorld) -> None:
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    world.store_batch(packet, "batch-1")
    state = world.deliver(packet)
    view = world.assemble(state)
    del world.batches.stored[TENANT, "batch-1"]
    checked = world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v",
                                   now=world.tick())  # fmt: skip
    assert checked.validations[-1].reasons == ("batch_unresolved",)
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(state)
    assert (refused.value.kind, refused.value.code) == ("stale", "batch_unresolved")


# --- epoch, envelope and locator -----------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        pytest.param({"policy_epoch": "not-an-epoch"}, "policy_epoch_unsupported", id="text"),
        pytest.param({"policy_epoch": "01"}, "policy_epoch_unsupported", id="leading-zero"),
        pytest.param({"policy_epoch": "9" * 21}, "policy_epoch_unsupported", id="too-long"),
        pytest.param({"policy_epoch": "999"}, "policy_epoch_mismatch", id="other-epoch"),
        pytest.param({"schema_version": "999"}, "envelope_schema_unsupported", id="envelope"),
        pytest.param({"evidence_locator": "use-evaluation:x"}, "admission_locator_mismatch",
                     id="locator"),
    ],
)  # fmt: skip
def test_an_unsupported_epoch_envelope_or_locator_is_rejected(
    world: IntakeWorld, change: dict[str, str], reason: str
) -> None:
    packet = world.packet()
    if "schema_version" in change:
        packet["envelope"]["schema_version"] = change["schema_version"]
    elif "evidence_locator" in change:
        packet["admission"]["evidence_locator"] = change["evidence_locator"]
    else:
        packet["policy_epoch"] = change["policy_epoch"]
    assert _receipt(world, packet) == ("rejected", reason)


def test_a_nul_in_any_packet_string_is_refused_and_nothing_is_recorded(
    world: IntakeWorld,
) -> None:
    for packet in (world.packet(packet_id="bad\x00id"), world.packet(locator_ids=["a", "b\x00"])):
        with pytest.raises(IntakeRefusal) as refused:
            world.deliver(packet)
        assert refused.value.kind == "invalid"
        assert refused.value.code.startswith("nul_character:/")
    assert world.intake.packets(REALM, tenant_id=TENANT) == ()


# --- every act judges current use ----------------------------------------------------------


def test_a_redelivery_after_withdrawal_is_refused_and_records_nothing(world: IntakeWorld) -> None:
    """Completed shortcut after current denial: an accepted packet's redelivery is refused once
    its use is withdrawn; nothing is appended."""
    state = world.deliver(world.packet())
    world.hold()
    with pytest.raises(IntakeRefusal) as refused:
        _redeliver(world)
    assert (refused.value.kind, refused.value.code) == ("forbidden", "use_deny")
    after = world.intake.packet(REALM, "packet-1", tenant_id=TENANT)
    assert after is not None and after.receipts == state.receipts
    assert after.events == state.events


def test_a_repeated_delivery_after_withdrawal_is_refused(world: IntakeWorld) -> None:
    """Cached permit after withdrawal: the producer's retry of an accepted packet is answered a
    duplicate only while its use is current."""
    packet = world.packet()
    world.deliver(packet)
    assert world.deliver(packet).receipts[-1].status == "duplicate"
    world.hold()
    with pytest.raises(IntakeRefusal) as refused:
        world.deliver(packet)
    assert refused.value.kind == "forbidden"
    after = world.intake.packet(REALM, "packet-1", tenant_id=TENANT)
    assert after is not None and [r.status for r in after.receipts] == ["accepted", "duplicate"]


def test_a_redelivery_of_a_packet_whose_ref_is_no_longer_verified_is_stale(
    world: IntakeWorld,
) -> None:
    packet = world.packet()
    world.deliver(packet)
    world.refs.drop(packet["schema_ref"])
    with pytest.raises(IntakeRefusal) as refused:
        _redeliver(world)
    assert (refused.value.kind, refused.value.code) == ("stale", "ref_unresolved:/schema_ref")


def test_a_redelivered_duplicate_names_its_previous_intake_receipt(world: IntakeWorld) -> None:
    """History ``before`` is the previous intake receipt, never a selection receipt."""
    state = world.deliver(world.packet())
    world.assemble(state)
    again = _redeliver(world)
    event = again.events[-1]
    assert event.action == "redelivered:duplicate"
    assert event.before == state.receipts[0].ref


def test_a_producer_retry_with_a_restamped_envelope_is_a_duplicate(world: IntakeWorld) -> None:
    """07 §3.1: the same effect key and fingerprint is a duplicate naming the original receipt,
    even when the producer re-stamped its envelope; nothing of the retry is recorded."""
    packet = world.packet()
    first = world.deliver(packet)
    retry = copy.deepcopy(packet)
    retry["envelope"]["recorded_at"] = "2030-01-01T00:00:01Z"
    state = world.deliver(retry)
    assert [r.status for r in state.receipts] == ["accepted", "duplicate"]
    assert state.document() == first.document()
