"""Every observation is admitted by its exact accepted batch, its registered handle and its own
extraction, inside the request's base; one the use or approved scope does not cover is withheld."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.native_handles import HandleView
from engine.normalization import NormalizationRefusal
from engine.semantic_rules import plain
from tests.support.normalization import (
    LICENCE,
    LICENCE_BATCH,
    PERMIT,
    PERMIT_BATCH,
    PERMIT_RECORD,
    NormalizationWorld,
)
from tests.support.semantic_eligibility import evidence_scope

Edit = Callable[[NormalizationWorld], Any]


def batch(edit: Callable[[Any], Any]) -> Edit:
    return lambda w: edit(w.native.batches[PERMIT_BATCH])


def observed(**changes: Any) -> Edit:
    return lambda w: w.native.observation(PERMIT).update(changes)


def handle(edit: Callable[[Any], Any]) -> Edit:
    return lambda w: edit(w.native.handles[PERMIT_RECORD])


def body(**changes: Any) -> Edit:
    return handle(lambda h: h["body"].update(changes))


def bound(**changes: Any) -> Edit:
    """The request's and the registered binding agree with each other and not with the record."""

    def edit(w: NormalizationWorld) -> None:
        w.execution["native_subject_bindings"][0].update(changes)
        w.native.bindings[PERMIT].update(changes)

    return edit


def answered(question: str, answer: Any) -> Edit:
    return lambda w: w.native.answers.update({question: answer})


def down(question: str) -> Edit:
    return lambda w: w.native.fails.add(question)


def permission(which: str, act: str) -> Callable[[Any], Any]:
    def edit(held: Any) -> None:
        binding = (held["store_binding"] if which == "store" else held["observations"][0])[
            "policy_binding"
        ]
        if act == "deny":
            binding["f1_evaluation"]["result"] = "deny"
        elif act == "scope":
            binding["f1_evaluation"]["request_scope"]["act"] = "derive"
        else:
            binding["gate_act"] = "derive"

    return edit


def clocked(**changes: Any) -> Edit:
    return lambda w: w.native.observation(PERMIT)["observation_clock"].update(changes)


def twice(w: NormalizationWorld) -> None:
    held = w.native.batches
    held[LICENCE_BATCH]["observations"].append(w.native.observation(PERMIT))


REFUSED: dict[str, tuple[Edit, str, str]] = {
    # --- the batch
    "no such batch": (lambda w: w.native.batches.pop(PERMIT_BATCH), "absent",
                      "native_batch_absent"),
    "a batch owner that is down": (down("batch"), "unavailable", "native_batch_unknown"),
    "a batch of another kind": (batch(lambda b: b["batch"].update(kind="NativeAcceptedBatch")),
                                "invalid", "native_batch_differs"),
    "a batch of another id": (batch(lambda b: b["batch"].update(id="other")), "invalid",
                              "native_batch_differs"),
    "a batch scope outside the base": (batch(lambda b: b.update(scope_id="C")), "stale",
                                       "batch_scope_not_in_base"),
    "a batch accepted after the inference": (
        batch(lambda b: b["batch"].update(accepted_at="2026-11-12T12:16:01Z")), "invalid",
        "inference_precedes_acceptance"),
    "an acceptance binding of another batch": (
        batch(lambda b: b["store_binding"].update(batch_id="other")), "invalid",
        "acceptance_binding_differs"),
    "an acceptance binding of another decision": (
        batch(lambda b: b["store_binding"].update(acceptance_decision_ref="other")), "invalid",
        "acceptance_binding_differs"),
    "a denied acceptance": (batch(permission("store", "deny")), "forbidden", "store_not_permitted"),
    "an acceptance evaluated for another act": (batch(permission("store", "scope")), "forbidden",
                                                "store_not_permitted"),
    "an acceptance gated for another act": (batch(permission("store", "gate")), "forbidden",
                                            "store_not_permitted"),
    # --- the observation
    "an observation of two named batches": (twice, "invalid", "observation_in_two_batches"),
    "an observation of no named batch": (
        lambda w: w.execution["native_batch_refs"].pop(), "absent",
        "observation_not_in_batch"),
    "an observation of another epoch": (observed(resource_epoch="epoch-b"), "invalid",
                                        "resource_epoch_differs"),
    "a record that is no native observation": (observed(kind="NativeObservation"), "invalid",
                                               "native_observation_differs"),
    "a native layer that asserts meaning": (observed(canonical_semantics_status="asserted"),
                                            "invalid", "native_layer_asserts_meaning"),
    "a denied extraction": (batch(permission("extract", "deny")), "forbidden",
                            "extract_not_permitted"),
    "an extraction evaluated for another act": (batch(permission("extract", "scope")), "forbidden",
                                                "extract_not_permitted"),
    "an extraction gated for another act": (batch(permission("extract", "gate")), "forbidden",
                                            "extract_not_permitted"),
    "an observation interpreted after the inference": (
        observed(interpretation_created_at="2026-11-12T12:16:01Z"), "invalid",
        "inference_precedes_extraction"),
    "an observation captured after the inference": (clocked(upper="2026-11-12T12:16:01Z"),
                                                    "invalid", "inference_precedes_capture"),
    "a clock bound that is no text": (clocked(lower=""), "invalid", "not_an_instant"),
    # --- the handle
    "a handle owner that is down": (down("handle"), "unavailable", "native_handle_unknown"),
    "a handle that is not its body": (handle(lambda h: h.update(verified=False)), "unavailable",
                                      "native_handle_not_exact"),
    "a handle that is a legacy record": (body(kind="SourceRecordHandle"), "invalid",
                                         "native_handle_differs"),
    "a handle body of another record": (body(id="other"), "invalid", "native_handle_differs"),
    "a handle body of another commit": (body(created_commit={"scope_id": "A", "sequence": 2}),
                                        "invalid", "created_commit_differs"),
    "a registration after the base": (
        lambda w: (w.native.handles[PERMIT_RECORD].update(sequence=2),
                   w.native.handles[PERMIT_RECORD]["body"]["created_commit"].update(sequence=2)),
        "stale", "registration_not_in_base"),
    "no attachment of the observation": (handle(lambda h: h.update(attachments=[])), "absent",
                                         "observation_not_attached"),
    "an attachment of another batch": (
        handle(lambda h: h.update(attachments=[(PERMIT, LICENCE_BATCH, "A", 1)])), "absent",
        "observation_not_attached"),
    "an attachment after the base": (
        handle(lambda h: h.update(attachments=[(PERMIT, PERMIT_BATCH, "A", 2)])), "stale",
        "attachment_not_in_base"),
    "an attachment in another scope": (
        handle(lambda h: h.update(attachments=[(PERMIT, PERMIT_BATCH, "C", 1)])), "stale",
        "attachment_not_in_base"),
    # --- the binding
    "a binding owner that is down": (down("binding"), "unavailable", "subject_binding_unknown"),
    "a binding nobody registered": (answered("binding", None), "unavailable",
                                    "subject_binding_unknown"),
    "a binding that is not the registered one": (
        lambda w: w.execution["native_subject_bindings"][0].update(registered_type="License"),
        "invalid", "subject_binding_differs"),
    "a registered binding the records do not bear out": (
        answered("binding", {"registered_type": "License"}), "invalid",
        "subject_binding_differs"),
    "a record of another resource": (body(resource_ref={"id": "other", "version": "1"}), "invalid",
                                     "subject_of_another_record"),
    "a record with other key fields": (body(native_key_fields=["other"]), "invalid",
                                       "subject_of_another_record"),
    # --- the base
    "a base that is no retained vector": (answered("coherent", False), "stale",
                                          "base_snapshot_not_coherent"),
    "a base nobody can judge": (answered("coherent", None), "unavailable", "base_snapshot_unknown"),
    "a base owner that is down": (down("coherent"), "unavailable", "base_snapshot_unknown"),
}  # fmt: skip


@pytest.mark.parametrize("case", REFUSED)
def test_a_native_link_that_does_not_hold_refuses_the_run(
    world: NormalizationWorld, case: str
) -> None:
    edit, kind, code = REFUSED[case]
    edit(world)
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == (kind, code), str(refused.value)
    assert world.runs.rows == {}


OTHER: dict[str, Any] = {
    "resource_epoch": "epoch-b", "namespace": "other", "ordered_key_values": ["0008"],
    "registered_type": "License", "native_grain": "another grain",
}  # fmt: skip


@pytest.mark.parametrize("member", OTHER)
def test_each_member_of_a_binding_is_the_records(world: NormalizationWorld, member: str) -> None:
    bound(**{member: OTHER[member]})(world)
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert refused.value.code == "subject_binding_differs"
    assert refused.value.pointer.endswith(member)


MINE: dict[str, tuple[str, Any]] = {
    "namespace": ("namespace", "other"), "native_key_values": ("ordered_key_values", ["0008"]),
}  # fmt: skip


@pytest.mark.parametrize("member", MINE)
def test_the_observation_is_of_the_handles_record(world: NormalizationWorld, member: str) -> None:
    """The binding and the handle agree; the observation is of another record."""
    named, value = MINE[member]
    observed(**{member: value})(world)
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.code, refused.value.pointer.rsplit("/", 1)[1]) == (
        "subject_binding_differs", named,
    )  # fmt: skip


def test_an_observation_and_the_one_it_supersedes_are_not_both_mapped(
    world: NormalizationWorld,
) -> None:
    world.native.add("permit-repaired", PERMIT)["supersedes_native_observation_id"] = PERMIT
    world.include("permit-repaired")
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == ("invalid", "observation_superseded")


def test_one_attachment_inside_the_base_is_enough(world: NormalizationWorld) -> None:
    """The record was attached again after the base was cut: the first attachment stands."""
    attached = world.native.handles[PERMIT_RECORD]["attachments"]
    attached.append((*attached[0][:3], 99))
    assert len(world.run().result["emission_batch"]["proposals"]) == 2
    attached.pop(0)
    world.runs.rows.clear()
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == ("stale", "attachment_not_in_base")


def test_the_run_reads_only_its_tenants_records(world: NormalizationWorld) -> None:
    seen: list[tuple[str, str]] = []
    ours = world.native.handle

    def handle_of(conn: Any, tenant_id: str, record_id: str) -> HandleView | None:
        seen.append((tenant_id, record_id))
        found: HandleView | None = ours(conn, tenant_id, record_id)
        return found

    world.native.handle = handle_of
    world.run()
    assert {t for t, _ in seen} == {"tenant-eligibility"}


# --- withheld, never a wider permission --------------------------------------------------------


def uncovered(member: str) -> Edit:
    def edit(w: NormalizationWorld) -> None:
        scope = w.execution["current_policy_binding"]["f1_evaluation"]["request_scope"]
        if member == "resource":
            scope["resource_versions"] = [
                r for r in scope["resource_versions"] if r["id"] != "synthetic-licence-resource"
            ]
        elif member == "field policy":
            w.native.observation(LICENCE)["fields"]["licence_id"]["policy_ref"]["id"] = "other"
        elif member == "no jurisdiction":  # one that names none is covered by none
            came = w.native.observation(LICENCE)["policy_binding"]["f1_evaluation"]
            came["request_scope"]["source_jurisdictions"] = []
        elif member == "jurisdiction":
            came = w.native.observation(LICENCE)["policy_binding"]["f1_evaluation"]
            came["request_scope"]["source_jurisdictions"].append("another-jurisdiction")
        else:
            w.facts.outside.add(LICENCE)

    return edit


@pytest.mark.parametrize(
    "member",
    ["resource", "field policy", "jurisdiction", "no jurisdiction", "approved scope"],
)
def test_an_observation_beyond_the_use_or_scope_is_withheld_alone(
    world: NormalizationWorld, member: str
) -> None:
    """The licence is not processed, the permit's status is, and the join that would have needed
    the whole frame abstains."""
    uncovered(member)(world)
    result = plain(world.run().result)
    batch = result["emission_batch"]
    assert [p["predicate"]["id"] for p in batch["proposals"]] == ["predicate.source_permit_status"]
    assert (batch["processed_observations"], batch["withheld_observations"]) == (1, 1)
    assert batch["complete_in_declared_frame"] is False and batch["status"] == "partial"
    assert {"observation_id": PERMIT, "selector": "/fields/record_id",
            "reason": "join_frame_incomplete"} in batch["abstentions"]  # fmt: skip
    (noted,) = result["diagnostics"]
    assert (noted["code"], noted["input_refs"][0]["id"]) == ("observation_withheld", LICENCE)
    assert result["input_count"] == 2


def test_a_run_that_may_read_nothing_is_blocked(world: NormalizationWorld) -> None:
    world.facts.outside.update({PERMIT, LICENCE})
    batch = world.run().result["emission_batch"]
    assert (batch["status"], batch["processed_observations"], len(batch["proposals"])) == (
        "blocked", 0, 0,
    )  # fmt: skip


def test_the_journeys_own_evidence_lies_outside_its_approval(world: NormalizationWorld) -> None:
    """What the pinned evidence views say of these observations is wider than the scope the
    activation was approved for (D-SEM04E-5 (18)), so an honest owner's answer withholds them."""
    world.facts.scope = evidence_scope()
    assert world.run().result["emission_batch"]["status"] == "blocked"


SCOPES: dict[str, Any] = {
    "nobody can say": None,
    "a member is missing": {"jurisdictions": []},
    "no scope at all": "everywhere",
}


@pytest.mark.parametrize("case", SCOPES)
def test_an_observation_nobody_can_place_refuses(world: NormalizationWorld, case: str) -> None:
    world.facts.answers["placed"] = SCOPES[case]
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == ("unavailable", "observation_scope_unknown")
