"""Evidence views: a task-scoped C202 view of exactly one accepted packet, its selective receipt
and the evidence needs it proposes (07 §3.1; AC1, AC2; SEAM-FINGERPRINT-MISMATCH,
SEAM-STALE-PERMISSION)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.semantic_intake import IntakeRefusal, problems, view_digest
from tests.support.native_contracts import REALM, TENANT
from tests.support.semantic_intake import IntakeWorld, c201_ref, c202_problems, fingerprint


def _accepted(world: IntakeWorld, **changes: Any) -> Any:
    state = world.deliver(world.packet(**changes))
    assert state.status == "accepted"
    return state


def test_the_view_names_its_parent_packet_and_selected_receipt_exactly(world: IntakeWorld) -> None:
    """AC1: the view's parent packet ref, kind and fingerprint are the recorded packet's exactly;
    its consumer receipt ref is the selection receipt recorded on the packet, whose fingerprint,
    kind (C201 ``ConsumerReceipt``) and digest match; both are closed by the one validator."""
    state = _accepted(world)
    view = world.assemble(state)
    document = view.document()
    assert c202_problems(document, "SemanticEvidenceView") == []
    assert document["parent_packet_ref"] == state.ref
    assert document["parent_packet_kind"] == "source_understanding"
    assert document["parent_packet_fingerprint"] == state.document()["fingerprint"]
    packet = world.intake.packet(REALM, "packet-1", tenant_id=TENANT)
    assert packet is not None
    selection = packet.receipts[-1]
    assert (selection.purpose, selection.status) == ("selection", "accepted")
    assert document["consumer_receipt_ref"] == selection.ref
    assert selection.ref["kind"] == "ConsumerReceipt"
    assert problems(selection.document, "ConsumerReceipt") == []
    assert selection.document["packet_fingerprint"] == document["parent_packet_fingerprint"]
    assert document["artifact"]["digest"] == view_digest(document)
    assert [e.action for e in packet.events] == ["delivered:accepted", "selected"]
    assert packet.status == "accepted"


def test_the_view_upgrades_no_denominator_or_authority(world: IntakeWorld) -> None:
    """AC1: no sample count, population, relation or consequence is claimed; no capture is
    interpreted; the current-use ref is the exact recorded F1 evaluation."""
    view = world.assemble(_accepted(world)).document()
    sample = view["sample"]
    assert (sample["selected_count"], sample["population_count"], sample["seed"]) == (None,) * 3
    assert (view["scope"]["relation_class"], view["scope"]["consequence_class"]) == (
        "unassessed", "unassessed",
    )  # fmt: skip
    assert view["evidence"] == []
    review = world.contracts.desk.review(REALM, world.metadata_review)
    assert review is not None
    (use,) = view["current_use_refs"]
    assert (use["id"], use["kind"]) == (review.evaluation.id, "UseEvaluation")


def test_a_metadata_only_packet_proposes_bounded_needs_and_never_fetches(
    world: IntakeWorld,
) -> None:
    """AC2: a metadata-only packet has no admitted sample; the view proposes one closed
    ``EvidenceNeed`` per missing section, scoped to the exact packet with a budget proposal, no
    plan and no fetch authority, handed to the admission inbox; nothing is fetched (the batch
    store and references are the only seams the intake has)."""
    state = _accepted(world, extraction_refs=[])
    view = world.assemble(
        state, requested_sections=("sample", "codebook", "extraction", "admission")
    )
    document = view.document()
    assert document["sample"]["availability"] == "not_admitted"
    needs = world.views.needs(REALM, tenant_id=TENANT)
    assert sorted(n["proposed_act"] for n in needs) == [
        "bounded_sample", "codebook_lookup", "document_region_extraction",
    ]  # fmt: skip
    for need in needs:
        assert problems(need, "EvidenceNeed") == []
        assert need["state"] == "proposed"
        assert need["auto_fetch_authority"] is False
        assert need["result_plan_ref"] is None
        assert need["requested_scope_ref"] == state.ref
        assert 1 <= len(need["selectors"]) <= 64
        budget = world.views.budget(REALM, need["proposed_budget_ref"]["id"], tenant_id=TENANT)
        assert budget is not None and budget["auto_fetch_authority"] is False
    assert sorted(n["envelope"]["id"] for _, _, n in world.inbox.received) == sorted(view.need_ids)
    receipt = world.intake.packet(REALM, "packet-1", tenant_id=TENANT).receipts[-1]  # type: ignore[union-attr]
    assert len(receipt.document["evidence_need_refs"]) == 3
    assert world.batches.calls == []


def test_a_native_batch_packet_proposes_no_sample_need(world: IntakeWorld) -> None:
    packet = world.packet(kind="native_batch_ready", batch_id="batch-1")
    world.store_batch(packet, "batch-1")
    state = world.deliver(packet)
    document = world.assemble(state).document()
    assert document["sample"]["availability"] == "unavailable"
    assert "unavailable:sample:batch_not_sampled_by_intake" in document["excluded_scope_reasons"]
    assert world.views.needs(REALM, tenant_id=TENANT) == ()


def test_the_selection_receipt_names_exactly_the_requested_parts(world: IntakeWorld) -> None:
    """Selective: an unrequested section is excluded by name and its refs are not consumed."""
    packet = world.packet()
    state = world.deliver(packet)
    view = world.assemble(state, requested_sections=("coverage",)).document()
    receipt = world.intake.packet(REALM, "packet-1", tenant_id=TENANT).receipts[-1]  # type: ignore[union-attr]
    assert receipt.document["consumed_refs"] == [
        packet["envelope"]["retention_ref"], packet["stream_ref"], packet["coverage_ref"],
    ]  # fmt: skip
    assert view["scope"]["source_refs"] == []
    assert len(view["source_contracts"]) == 1
    assert {f"not_requested:{s}" for s in ("metadata", "native_schema", "sample")} <= set(
        view["excluded_scope_reasons"]
    )


def test_a_fingerprint_mismatch_is_refused_before_authoring(world: IntakeWorld) -> None:
    """SEAM-FINGERPRINT-MISMATCH: a source ref whose digest differs from the recorded packet's
    fingerprint is refused; no view, receipt or need is authored."""
    state = _accepted(world)
    wrong = copy.deepcopy(dict(state.ref)) | {"digest": fingerprint("222")}
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(wrong)
    assert (refused.value.kind, refused.value.code) == ("invalid", "packet_fingerprint_mismatch")
    assert world.views.views(REALM, tenant_id=TENANT) == ()
    assert len(world.intake.packet(REALM, "packet-1", tenant_id=TENANT).receipts) == 1  # type: ignore[union-attr]
    assert world.inbox.received == []


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param({"kind": "native_batch_ready"}, "packet_kind_mismatch", id="kind"),
        pytest.param({"version": "2"}, "packet_version_mismatch", id="version"),
    ],
)
def test_a_wrong_kind_or_version_is_refused(
    world: IntakeWorld, change: dict[str, str], code: str
) -> None:
    state = _accepted(world)
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(dict(state.ref) | change)
    assert refused.value.code == code


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param({"profile_ref": {"id": "p"}}, "profile_not_supported", id="profile"),
        pytest.param(
            {"knowledge_package_refs": ({"id": "k"},)},
            "knowledge_packages_not_supported",
            id="knowledge",
        ),
        pytest.param({"requested_sections": ()}, "requested_sections_invalid", id="none"),
        pytest.param(
            {"requested_sections": ("sample", "sample")},
            "requested_sections_invalid",
            id="repeated",
        ),
        pytest.param({"requested_sections": ("rows",)}, "requested_sections_invalid", id="other"),
        pytest.param({"max_bytes": 0}, "max_bytes_invalid", id="zero-bytes"),
        pytest.param({"max_bytes": 2048}, "max_bytes_exceeded", id="too-small"),
    ],
)
def test_an_unsupported_request_is_refused_and_records_nothing(
    world: IntakeWorld, change: dict[str, Any], code: str
) -> None:
    state = _accepted(world)
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(state, **change)
    assert (refused.value.kind, refused.value.code) == ("invalid", code)
    assert world.views.views(REALM, tenant_id=TENANT) == ()
    assert world.views.needs(REALM, tenant_id=TENANT) == ()


def test_one_source_packet_per_view(world: IntakeWorld) -> None:
    state = _accepted(world)
    request = world.request(state, source_packet_refs=(state.ref, state.ref))
    with pytest.raises(IntakeRefusal) as refused:
        world.views.assemble(REALM, request, tenant_id=TENANT, actor="a", command_id="c",
                             now=world.tick())  # fmt: skip
    assert refused.value.code == "single_source_packet_only"


def test_a_packet_that_is_not_accepted_has_no_view(world: IntakeWorld) -> None:
    packet = world.packet()
    world.refs.drop(packet["schema_ref"])
    state = world.deliver(packet)
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(state)
    assert (refused.value.kind, refused.value.code) == ("conflict", "packet_not_accepted:blocked")


def test_another_tenant_cannot_assemble_over_a_packet(world: IntakeWorld) -> None:
    state = _accepted(world)
    with pytest.raises(IntakeRefusal) as refused:
        world.views.assemble(REALM, world.request(state), tenant_id="tenant-b", actor="a",
                             command_id="c", now=world.tick())  # fmt: skip
    assert refused.value.kind == "absent"


def test_a_ref_no_longer_verified_is_stale(world: IntakeWorld) -> None:
    packet = world.packet()
    state = world.deliver(packet)
    world.refs.drop(packet["projection_ref"])
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(state)
    assert (refused.value.kind, refused.value.code) == ("stale", "ref_unresolved:/projection_ref")


def test_a_view_is_validated_and_a_withdrawn_use_blocks_it(world: IntakeWorld) -> None:
    """SEAM-STALE-PERMISSION: a view valid while its use is current is recorded ``blocked`` once
    the use is withdrawn, and no new view can be assembled; history keeps both validations."""
    state = _accepted(world)
    view = world.assemble(state)
    valid = world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v", now=world.tick())
    assert (valid.lifecycle, valid.validations[-1].reasons) == ("valid", ())
    world.hold()
    blocked = world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v",
                                   now=world.tick())  # fmt: skip
    assert (blocked.lifecycle, blocked.validations[-1].reasons) == ("blocked", ("use_deny",))
    assert [e.action for e in blocked.events] == [
        "assembled", "validated:valid", "validated:blocked",
    ]  # fmt: skip
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(state)
    assert (refused.value.kind, refused.value.code) == ("forbidden", "use_deny")


def test_validation_reports_every_ref_no_longer_verified(world: IntakeWorld) -> None:
    packet = world.packet()
    view = world.assemble(world.deliver(packet))
    world.refs.drop(packet["stream_ref"])
    world.refs.drop(packet["catalog_refs"][0])
    result = world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v",
                                  now=world.tick())  # fmt: skip
    assert result.validations[-1].reasons == (
        "ref_unresolved:/stream_ref", "ref_unresolved:/catalog_refs/0",
    )  # fmt: skip


def test_validation_with_unknown_control_records_nothing(
    world: IntakeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    view = world.assemble(_accepted(world))
    monkeypatch.setattr(world.contracts.desk, "control", CONTROL_UNAVAILABLE)
    with pytest.raises(IntakeRefusal) as refused:
        world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v", now=world.tick())
    assert refused.value.kind == "unavailable"
    assert world.views.view(REALM, view.view_id, tenant_id=TENANT).validations == ()  # type: ignore[union-attr]


def test_an_unavailable_inbox_refuses_the_whole_assembly(world: IntakeWorld) -> None:
    world.inbox.down = True
    state = _accepted(world)
    with pytest.raises(IntakeRefusal) as refused:
        world.assemble(state)
    assert refused.value.kind == "unavailable"
    assert world.views.views(REALM, tenant_id=TENANT) == ()
    assert world.views.needs(REALM, tenant_id=TENANT) == ()


def test_family_scope_falls_back_to_the_workload_horizons(world: IntakeWorld) -> None:
    view = world.assemble(_accepted(world)).document()
    assert view["scope"]["family_ids"] == ["H3"]
    other = world.packet(packet_id="packet-2", candidate_family_ids=["permit"])
    assert world.assemble(world.deliver(other)).document()["scope"]["family_ids"] == ["permit"]


def test_an_unknown_view_is_absent(world: IntakeWorld) -> None:
    with pytest.raises(IntakeRefusal) as refused:
        world.views.validate(REALM, "evidence-view-x", tenant_id=TENANT, actor="v",
                             now=world.tick())  # fmt: skip
    assert refused.value.kind == "absent"
    assert c201_ref("a", "b")["digest"]["hex"] != "0" * 64
