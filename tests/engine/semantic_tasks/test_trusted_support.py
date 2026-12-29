"""AC3, 07 §6.1 ("a matching string or existing ID is insufficient"): the support and contrary
evidence of a trusted draft cite only what the task's exact packet and its accepted consumer
receipt hold; the evidence class comes from where the capture came from, never from the method;
evidence that does not resolve is dropped, named and keeps ``needs_evidence``. A method's draft
claims no review, activation, trace or other scope: only the trusted owner sets them."""

from __future__ import annotations

from typing import Any

import pytest

from tests.support.semantic_tasks import (
    SemanticTaskWorld,
    artifact_ref,
    c202_ref,
    envelope,
    journey,
    mapping_draft,
    o207_valid,
    unverified_evidence,
)


def produced(world: SemanticTaskWorld) -> Any:
    task = world.invoke(world.invocation(world.policy()))
    world.run(task)
    return world.current(task)


def test_resolved_support_is_recorded_with_its_derived_class(world: SemanticTaskWorld) -> None:
    claimed = world.evidence(evidence_class="human_adjudication")
    world.procedures.output = envelope(world, support=[claimed])
    task = produced(world)
    assert task.status == "proposed"
    [support] = task.result()["support"]
    assert support["evidence_class"] == "publisher_documentation"  # from catalog_refs
    assert {k: v for k, v in support.items() if k != "evidence_class"} == {
        k: v for k, v in claimed.items() if k != "evidence_class"
    }
    assert o207_valid(task.draft())


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"capture_ref": artifact_ref("Capture", "invented-capture")}, "capture_not_in_packet"),
        ({"representation_ref": artifact_ref("Representation", "r")},
         "representation_not_in_packet"),
        ({"locator": "/nowhere/at/all"}, "locator_not_in_packet"),
        ({"current_use_ref": artifact_ref("UseEvaluation", "use-1")}, "current_use_not_receipt"),
    ],
)  # fmt: skip
def test_support_the_packet_does_not_hold_keeps_needs_evidence(
    world: SemanticTaskWorld, change: dict[str, Any], reason: str
) -> None:
    world.procedures.output = envelope(world, support=[world.evidence() | change])
    task = produced(world)
    result = task.result()
    assert (task.status, result["error_code"]) == ("needs_evidence", "evidence_unverified")
    assert result["support"] == [] and result["output_refs"] == []
    assert result["unresolveds"] == [f"evidence_unverified:/support/0:{reason}"]
    draft = task.draft()
    assert draft["mapping_outputs"] == [] and o207_valid(draft)


def test_a_matching_id_with_another_digest_is_not_the_packets(world: SemanticTaskWorld) -> None:
    good = world.evidence()
    forged = good | {"capture_ref": good["capture_ref"] | {"digest": "d" * 64}}
    world.procedures.output = envelope(world, support=[forged])
    assert produced(world).status == "needs_evidence"


def test_the_old_invented_fixture_support_never_counts(world: SemanticTaskWorld) -> None:
    world.procedures.output = envelope(world, support=[unverified_evidence()])
    assert produced(world).status == "needs_evidence"


def test_unverified_contrary_evidence_is_never_hidden(world: SemanticTaskWorld) -> None:
    world.procedures.output = envelope(world, contrary=[unverified_evidence()])
    task = produced(world)
    assert task.status == "needs_evidence"
    assert task.result()["unresolveds"][0].startswith("evidence_unverified:/contrary/0:")


def test_extraction_captures_are_publisher_observations(world: SemanticTaskWorld) -> None:
    packet = world.packet.document()
    catalog = packet["catalog_refs"][0]
    view = world.packets.inner.packet("synthetic", world.tenant, world.packet_ref,
                                      world.configs.clock)  # fmt: skip
    from engine.semantic_tasks import resolve_evidence
    from engine.semantic_tasks.documents import receipt_artifact

    receipt = receipt_artifact(view.receipt)  # type: ignore[union-attr]
    shifted = dict(view.packet) | {"catalog_refs": [], "extraction_refs": [catalog]}  # type: ignore[union-attr]
    resolved, _ = resolve_evidence(world.evidence(), shifted, receipt)
    assert resolved is not None and resolved["evidence_class"] == "publisher_observation"
    assert c202_ref(catalog) == world.evidence()["capture_ref"]


def _profile(world: SemanticTaskWorld, **changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = journey("/artifacts/3/instance") | {
        "packet_ref": world.packet_ref,
        "scope": world.scope,
    }
    return body | changes


@pytest.mark.parametrize(
    "change",
    [
        {"review_state": "reviewed"},
        {"review_state": "rejected"},
        {"review_decision_ref": artifact_ref("SemanticReviewDecision", "self-review")},
        {"activation_binding_ref": artifact_ref("ActivationBinding", "self-activation")},
    ],
)
def test_a_profile_never_claims_its_own_review_or_activation(
    world: SemanticTaskWorld, change: dict[str, Any]
) -> None:
    world.procedures.output = envelope(world, profile_outputs=[_profile(world, **change)],
                                       mapping_outputs=[])  # fmt: skip
    task = produced(world)
    assert task.status == "failed_contract"
    assert task.result()["error_code"] == "self_claimed_review:/profile_outputs/0"
    assert task.draft()["profile_outputs"] == []


@pytest.mark.parametrize("status", ["rejected", "superseded"])
def test_a_mapping_never_claims_its_own_decision(world: SemanticTaskWorld, status: str) -> None:
    item = mapping_draft(world.scope) | {"status": status}
    world.procedures.output = envelope(world, mapping_outputs=[item])
    assert produced(world).result()["error_code"] == "self_claimed_review:/mapping_outputs/0"


def test_a_draft_in_another_scope_is_refused(world: SemanticTaskWorld) -> None:
    item = mapping_draft(world.scope)
    item["scope"] = item["scope"] | {"jurisdictions": ["somewhere-else"]}
    world.procedures.output = envelope(world, mapping_outputs=[item])
    task = produced(world)
    assert task.result()["error_code"] == "scope_not_task:/mapping_outputs/0"


def test_the_production_trace_is_the_servers(world: SemanticTaskWorld) -> None:
    item = mapping_draft(world.scope, world.evidence())
    item["production_trace_refs"] = [artifact_ref("ArtifactDescriptor", "not-the-server-trace")]
    world.procedures.output = envelope(world, mapping_outputs=[item])
    task = produced(world)
    [sealed] = task.draft()["mapping_outputs"]
    assert sealed["production_trace_refs"] == [task.result()["trace_manifest_ref"]]
    assert sealed["scope"] == task.document()["scope"]


def test_a_joins_namespace_evidence_is_resolved_too(world: SemanticTaskWorld) -> None:
    join = journey("/artifacts/22/instance") | {"scope": world.scope}
    world.procedures.output = envelope(world, mapping_outputs=[], join_outputs=[join])
    task = produced(world)  # the journey's own namespace evidence is not this packet's
    assert task.status == "needs_evidence"
    assert task.result()["unresolveds"][0].startswith(
        "evidence_unverified:/join_outputs/0/namespace_evidence/0:"
    )
    resolved = join | {"namespace_evidence": [world.evidence(evidence_class="model_hypothesis")]}
    world.procedures.output = envelope(world, mapping_outputs=[], join_outputs=[resolved])
    task = produced(world)
    assert task.status == "proposed"
    [sealed] = task.draft()["join_outputs"]
    assert sealed["namespace_evidence"][0]["evidence_class"] == "publisher_documentation"
