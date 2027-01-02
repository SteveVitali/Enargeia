"""AC3, 07 §6.1 ("Schema-valid output still requires evidence and semantic checks"; "a matching
string or existing ID is insufficient"): every ``EvidenceRef`` a trusted draft can hold is the
task packet's own evidence, not only the envelope's. A profile claim's and a mapping edge's
``support`` and ``contrary`` are resolved against the packet exactly as top-level evidence is,
their ``evidence_class`` is derived, a claim's or edge's own ``scope`` lies within the task's,
and unverifiable nested evidence keeps ``needs_evidence`` (ADR-244 §2). Each cited item is one
packet evidence item as a whole: capture, its own representation, a locator of its role, the
schema version and a SHA-256 digest (ADR-244 §5). Regressions of the SEM03B re-review probes
R1-R4 (they passed while the defect was present)."""

from __future__ import annotations

import copy
import dataclasses
from typing import Any

import pytest

from engine.semantic_tasks import Broker, packet_evidence, resolve_evidence, scope_within
from engine.semantic_tasks.documents import receipt_artifact
from tests.support.semantic_tasks import (
    SemanticTaskWorld,
    attempt_context,
    c202_ref,
    envelope,
    mapping_draft,
    o207_valid,
    profile_draft,
)
from tests.support.task_configuration import REALM, artifact_ref


def produced(world: SemanticTaskWorld) -> Any:
    task = world.invoke(world.invocation(world.policy()))
    world.run(task)
    return world.current(task)


def _packet(world: SemanticTaskWorld) -> Any:
    view = world.packets.inner.packet(REALM, world.tenant, world.packet_ref, world.configs.clock)
    assert not isinstance(view, str), view
    return view


def _captures(world: SemanticTaskWorld) -> set[str]:
    packet = _packet(world).packet
    return {r["id"] for r in packet["catalog_refs"] + packet["extraction_refs"]}


INVENTED = {
    "capture_ref": artifact_ref("Capture", "invented"),
    "representation_ref": artifact_ref("Representation", "invented"),
    "locator": "/x",
    "coordinate_system": "json_pointer",
    "extraction_version": "1",
    "evidence_class": "human_adjudication",
    "uncertainties": [],
    "current_use_ref": artifact_ref("UseEvaluation", "u"),
}


# --- R1: the default fixture and mapping edges ------------------------------------------------


def test_the_default_fixture_cites_only_packet_evidence(world: SemanticTaskWorld) -> None:
    """R1: the default envelope's edges cite the packet's own evidence and the task's scope."""
    task = produced(world)
    assert task.status == "proposed"
    [mapping] = task.draft()["mapping_outputs"]
    captures = _captures(world)
    for edge in mapping["edges"]:
        assert edge["scope"] == world.scope
        for evidence in edge["support"] + edge["contrary"]:
            assert evidence["capture_ref"]["id"] in captures
            assert evidence["evidence_class"] == "publisher_documentation"
    assert o207_valid(task.draft())


def test_a_journey_edge_citing_evidence_outside_the_packet_needs_evidence(
    world: SemanticTaskWorld,
) -> None:
    """R1: the journey's own edge support (``permit-codebook-capture``) is not this packet's."""
    mapping = mapping_draft(world.scope)
    mapping["edges"][0]["support"][0]["evidence_class"] = "human_adjudication"
    world.procedures.output = envelope(world, mapping_outputs=[mapping])
    task = produced(world)
    result = task.result()
    assert (task.status, result["error_code"]) == ("needs_evidence", "evidence_unverified")
    assert result["unresolveds"] == [
        "evidence_unverified:/mapping_outputs/0/edges/0/support/0:capture_not_in_packet"
    ]
    assert result["output_refs"] == [] and task.draft()["mapping_outputs"] == []
    assert o207_valid(task.draft())


@pytest.mark.parametrize("role", ["support", "contrary"])
def test_an_edges_evidence_class_is_derived(world: SemanticTaskWorld, role: str) -> None:
    mapping = mapping_draft(world.scope, world.evidence())
    edge = mapping["edges"][0]
    edge["support"], edge["contrary"] = [], []
    edge[role] = [world.evidence(evidence_class="human_adjudication")]
    world.procedures.output = envelope(world, mapping_outputs=[mapping])
    task = produced(world)
    assert task.status == "proposed"
    [sealed] = task.draft()["mapping_outputs"]
    assert [e["evidence_class"] for e in sealed["edges"][0][role]] == ["publisher_documentation"]


def test_an_edge_in_another_scope_is_refused(world: SemanticTaskWorld) -> None:
    mapping = mapping_draft(world.scope, world.evidence())
    mapping["edges"][0]["scope"] = world.scope | {"jurisdictions": ["somewhere-else"]}
    world.procedures.output = envelope(world, mapping_outputs=[mapping])
    task = produced(world)
    assert task.status == "failed_contract"
    assert task.result()["error_code"] == "scope_not_task:/mapping_outputs/0/edges/0"


# --- R2/R3: profile claims --------------------------------------------------------------------


def test_a_claims_invented_support_needs_evidence(world: SemanticTaskWorld) -> None:
    """R2: a documented claim with invented support of a chosen class is never proposed."""
    profile = profile_draft(world)
    profile["claims"][0]["support"] = [copy.deepcopy(INVENTED)]
    profile["claims"][0]["basis"] = "documented"
    world.procedures.output = envelope(world, profile_outputs=[profile], mapping_outputs=[])
    task = produced(world)
    result = task.result()
    assert (task.status, result["error_code"]) == ("needs_evidence", "evidence_unverified")
    assert result["unresolveds"] == [
        "evidence_unverified:/profile_outputs/0/claims/0/support/0:capture_not_in_packet"
    ]
    assert task.draft()["profile_outputs"] == [] and o207_valid(task.draft())


def test_a_claims_unverified_contrary_is_never_hidden(world: SemanticTaskWorld) -> None:
    profile = profile_draft(world)
    profile["claims"][0]["contrary"] = [copy.deepcopy(INVENTED)]
    world.procedures.output = envelope(world, profile_outputs=[profile], mapping_outputs=[])
    task = produced(world)
    assert task.status == "needs_evidence"
    assert task.result()["unresolveds"][0].startswith(
        "evidence_unverified:/profile_outputs/0/claims/0/contrary/0:"
    )


def test_a_claims_resolved_support_takes_the_derived_class(world: SemanticTaskWorld) -> None:
    profile = profile_draft(world)
    profile["claims"][0]["support"] = [world.evidence(evidence_class="human_adjudication")]
    world.procedures.output = envelope(world, profile_outputs=[profile], mapping_outputs=[])
    task = produced(world)
    assert task.status == "proposed"
    [sealed] = task.draft()["profile_outputs"]
    assert sealed["claims"][0]["support"][0]["evidence_class"] == "publisher_documentation"
    assert o207_valid(task.draft())


def test_a_claim_in_another_scope_is_refused(world: SemanticTaskWorld) -> None:
    """R3: a claim's own scope in another jurisdiction is not the task's."""
    profile = profile_draft(world)
    other = copy.deepcopy(world.scope)
    other["jurisdictions"] = ["synthetic-jurisdiction-elsewhere"]
    profile["claims"][0]["scope"] = other
    world.procedures.output = envelope(world, profile_outputs=[profile], mapping_outputs=[])
    task = produced(world)
    assert (task.status, task.result()["error_code"]) == (
        "failed_contract",
        "scope_not_task:/profile_outputs/0/claims/0",
    )
    assert task.draft()["profile_outputs"] == []


@pytest.mark.parametrize(
    ("change", "within"),
    [
        ({}, True),
        ({"family_ids": ["H3"]}, True),
        ({"family_ids": ["H3", "H9"]}, False),
        ({"jurisdictions": []}, True),
        ({"jurisdictions": ["elsewhere"]}, False),
        ({"task_kind": "other"}, False),
        ({"relation_class": "other"}, False),
        ({"consequence_class": "other"}, False),
        ({"population_ref": artifact_ref("ArtifactDescriptor", "other-population")}, False),
        ({"source_refs": [artifact_ref("source_resource", "s")]}, False),
        ({"representation_versions": ["2"]}, False),
    ],
)
def test_a_part_scope_lies_within_the_tasks(
    world: SemanticTaskWorld, change: dict[str, Any], within: bool
) -> None:
    assert scope_within(world.scope | change, world.scope) is within


# --- R4: one packet evidence item as a whole --------------------------------------------------


def _resolve(world: SemanticTaskWorld, item: Any, role: str = "support") -> tuple[Any, str]:
    view = _packet(world)
    return resolve_evidence(item, view.packet, receipt_artifact(view.receipt), role)


def test_the_schema_is_not_a_catalog_captures_representation(world: SemanticTaskWorld) -> None:
    """R4: the packet's schema_ref cited as a catalog capture's representation is refused."""
    schema = c202_ref(_packet(world).packet["schema_ref"])
    item = world.evidence(representation_ref=schema)
    assert _resolve(world, item) == (None, "representation_not_the_captures")
    world.procedures.output = envelope(world, support=[item])
    assert produced(world).status == "needs_evidence"


def test_a_schema_capture_is_read_through_the_schema(world: SemanticTaskWorld) -> None:
    view = _packet(world)
    schema = view.packet["schema_ref"]
    packet = dict(view.packet) | {"catalog_refs": [schema]}
    item = world.evidence(capture_ref=c202_ref(schema), representation_ref=c202_ref(schema))
    resolved, reason = resolve_evidence(item, packet, receipt_artifact(view.receipt))
    assert reason == "resolved" and resolved is not None
    projection = world.evidence(capture_ref=c202_ref(schema))
    assert resolve_evidence(projection, packet, receipt_artifact(view.receipt))[1] == (
        "representation_not_the_captures"
    )


@pytest.mark.parametrize("member", ["capture_ref", "representation_ref"])
def test_another_schema_version_is_not_the_packets(world: SemanticTaskWorld, member: str) -> None:
    item = world.evidence()
    item[member] = item[member] | {"schema_version": "2"}
    resolved, _ = _resolve(world, item)
    assert resolved is None


def test_the_current_use_ref_is_the_receipt_in_every_member(world: SemanticTaskWorld) -> None:
    item = world.evidence()
    item["current_use_ref"] = item["current_use_ref"] | {"schema_version": "2"}
    assert _resolve(world, item) == (None, "current_use_not_receipt")


def test_a_capture_without_a_sha256_digest_is_not_citable(world: SemanticTaskWorld) -> None:
    view = _packet(world)
    [catalog] = view.packet["catalog_refs"]
    other = catalog | {"digest": catalog["digest"] | {"algorithm": "sha512"}}
    packet = dict(view.packet) | {"catalog_refs": [other]}
    assert packet_evidence(packet, "support") == []
    assert resolve_evidence(world.evidence(), packet, receipt_artifact(view.receipt))[1] == (
        "capture_not_in_packet"
    )


def _with_lists(world: SemanticTaskWorld, **lists: Any) -> Any:
    view = _packet(world)
    return dict(view.packet) | {"locator_ids": []} | lists, receipt_artifact(view.receipt)


def test_a_packet_contrary_item_is_never_cited_as_support(world: SemanticTaskWorld) -> None:
    contrary = [{"kind": "metadata_observation", "id": "obs-c", "locator_id": "against-1"}]
    packet, receipt = _with_lists(world, contrary=contrary)
    item = world.evidence(locator="against-1")
    assert resolve_evidence(item, packet, receipt, "support") == (None, "locator_not_support")
    resolved, reason = resolve_evidence(item, packet, receipt, "contrary")
    assert reason == "resolved" and resolved is not None


def test_a_packet_support_item_is_never_cited_as_contrary(world: SemanticTaskWorld) -> None:
    support = [{"kind": "metadata_observation", "id": "obs-s", "locator_id": "for-1"}]
    packet, receipt = _with_lists(world, support=support)
    item = world.evidence(locator="for-1")
    assert resolve_evidence(item, packet, receipt, "contrary") == (None, "locator_not_contrary")
    assert resolve_evidence(item, packet, receipt, "support")[1] == "resolved"


def test_a_contrary_locator_cited_as_envelope_support_needs_evidence(
    world: SemanticTaskWorld,
) -> None:
    """Through the broker: the envelope's support role is judged as a whole item."""
    view = _packet(world)
    contrary = [{"kind": "metadata_observation", "id": "obs-c", "locator_id": "against-1"}]
    packet = dict(view.packet) | {"contrary": contrary}
    reservation = {"tool_calls": 4, "input_bytes": 10**5, "records": 10}
    context = attempt_context(world, None, None, method="deterministic", reservation=reservation)
    context = dataclasses.replace(context, packet=packet)
    world.procedures.output = envelope(world, support=[world.evidence(locator="against-1")])
    broker = Broker(world.configs.configurations, None, world.procedures, None)
    report = broker.run_method(context, clock=world.tick, cancelled=lambda: False,
                               command_id="c")  # fmt: skip
    assert (report.status, report.error_code) == ("needs_evidence", "evidence_unverified")
    assert report.output is not None
    assert report.output["unresolveds"] == ["evidence_unverified:/support/0:locator_not_support"]


# --- re-review 2: the opposed list wins over ``locator_ids``; nested roles (ADR-245 §§2, 3) ----


@pytest.mark.parametrize(("listed", "role"), [("contrary", "support"), ("support", "contrary")])
def test_an_opposed_locator_also_in_locator_ids_is_never_this_roles(
    world: SemanticTaskWorld, listed: str, role: str
) -> None:
    """Q1 with ``locator_ids`` filled, not emptied: a locator the packet lists as ``contrary``
    is never support even when ``locator_ids`` lists it too, and the reverse."""
    view = _packet(world)
    entry = [{"kind": "metadata_observation", "id": "obs-x", "locator_id": "both-1"}]
    packet = dict(view.packet) | {
        listed: entry,
        "locator_ids": [*view.packet["locator_ids"], "both-1"],
    }
    assert view.packet["locator_ids"]  # the fixture's own locators stay listed
    item = world.evidence(locator="both-1")
    receipt = receipt_artifact(view.receipt)
    assert resolve_evidence(item, packet, receipt, role) == (None, f"locator_not_{role}")
    assert resolve_evidence(item, packet, receipt, listed)[1] == "resolved"
    assert all("both-1" not in e["locators"] for e in packet_evidence(packet, role))


def _nested_run(world: SemanticTaskWorld, kind: str, role: str, locator: str) -> Any:
    """Run the broker over a packet with a ``contrary`` locator and a ``support`` locator, with
    one claim's or edge's ``role`` evidence citing ``locator``."""
    view = _packet(world)
    packet = dict(view.packet) | {
        "support": [{"kind": "metadata_observation", "id": "obs-s", "locator_id": "for-1"}],
        "contrary": [{"kind": "metadata_observation", "id": "obs-c", "locator_id": "against-1"}],
    }
    cited = [world.evidence(locator=locator)]
    if kind == "claims":
        profile = profile_draft(world)
        part = profile["claims"][0]
        outputs = {"profile_outputs": [profile], "mapping_outputs": []}
        where = "/profile_outputs/0/claims/0"
    else:
        mapping = mapping_draft(world.scope, world.evidence())
        part = mapping["edges"][0]
        outputs = {"mapping_outputs": [mapping]}
        where = "/mapping_outputs/0/edges/0"
    part["support"] = cited if role == "support" else [world.evidence()]
    part["contrary"] = cited if role == "contrary" else []
    reservation = {"tool_calls": 4, "input_bytes": 10**5, "records": 10}
    context = attempt_context(world, None, None, method="deterministic", reservation=reservation)
    context = dataclasses.replace(context, packet=packet)
    world.procedures.output = envelope(world, **outputs)
    broker = Broker(world.configs.configurations, None, world.procedures, None)
    report = broker.run_method(context, clock=world.tick, cancelled=lambda: False,
                               command_id="c")  # fmt: skip
    return report, where


@pytest.mark.parametrize("kind", ["claims", "edges"])
def test_nested_contrary_is_judged_as_contrary(world: SemanticTaskWorld, kind: str) -> None:
    """Mutant N8: a nested ``contrary`` is resolved in role ``contrary``, never ``support``: a
    packet support locator cited as nested contrary is refused, a packet contrary locator cited
    as nested contrary is kept."""
    report, where = _nested_run(world, kind, "contrary", "for-1")
    assert (report.status, report.error_code) == ("needs_evidence", "evidence_unverified")
    assert report.output["unresolveds"] == [
        f"evidence_unverified:{where}/contrary/0:locator_not_contrary"
    ]
    report, _ = _nested_run(world, kind, "contrary", "against-1")
    assert report.status == "proposed", report.error_code


@pytest.mark.parametrize("kind", ["claims", "edges"])
def test_nested_support_is_judged_as_support(world: SemanticTaskWorld, kind: str) -> None:
    report, where = _nested_run(world, kind, "support", "against-1")
    assert (report.status, report.error_code) == ("needs_evidence", "evidence_unverified")
    assert report.output["unresolveds"] == [
        f"evidence_unverified:{where}/support/0:locator_not_support"
    ]
    report, _ = _nested_run(world, kind, "support", "for-1")
    assert report.status == "proposed", report.error_code
