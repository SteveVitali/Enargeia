"""A recorded evidence view and its needs are never replaced, need identities survive a refused
assembly, the selection receipt names every ref the view binds, selectors are bounded with the
rest named, and validation catches a tampered stored view (ADR-176 §§5-6, §9).
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_intake import EvidenceViews, IntakeRefusal
from engine.semantic_intake.vocabulary import MAX_SELECTORS
from tests.support.native_contracts import REALM, TENANT
from tests.support.semantic_intake import FixtureInbox, IntakeWorld


def _assemble(world: IntakeWorld, views: EvidenceViews, request: Any, command_id: str) -> Any:
    return views.assemble(REALM, request, tenant_id=TENANT, actor="author",
                          command_id=command_id, now=world.tick())  # fmt: skip


def test_the_same_command_and_request_answers_the_recorded_view(world: IntakeWorld) -> None:
    state = world.deliver(world.packet())
    request = world.request(state)
    first = _assemble(world, world.views, request, "same")
    again = _assemble(world, world.views, request, "same")
    assert again.document() == first.document()
    assert again.events == first.events
    selections = [r for r in world.intake.packet(REALM, "packet-1", tenant_id=TENANT).receipts  # type: ignore[union-attr]
                  if r.purpose == "selection"]  # fmt: skip
    assert len(selections) == 1


def test_another_request_under_a_recorded_command_is_a_conflict(world: IntakeWorld) -> None:
    """A reused command never replaces a recorded view or its needs."""
    state = world.deliver(world.packet())
    first = _assemble(world, world.views, world.request(state), "same")
    needs = world.views.needs(REALM, tenant_id=TENANT)
    with pytest.raises(IntakeRefusal) as refused:
        _assemble(world, world.views, world.request(state, requested_sections=("codebook",)),
                  "same")  # fmt: skip
    assert (refused.value.kind, refused.value.code) == ("conflict", "view_identity_reused")
    kept = world.views.view(REALM, first.view_id, tenant_id=TENANT)
    assert kept is not None and kept.document() == first.document()
    assert world.views.needs(REALM, tenant_id=TENANT) == needs


class _FailSecond(FixtureInbox):
    def propose(self, realm: str, tenant_id: str, need: Any) -> None:
        if len(self.received) == 1:
            raise IntakeRefusal("unavailable", "admission_inbox_unavailable")
        super().propose(realm, tenant_id, need)


def test_a_retry_after_a_partial_hand_over_proposes_the_same_needs(world: IntakeWorld) -> None:
    """The inbox takes the first need and fails on the second: nothing is recorded here, and the
    retry under a new command proposes the same need IDs (the inbox is idempotent by need ID),
    so no proposal is left without its recorded need."""
    inbox = _FailSecond()
    views = EvidenceViews(world.intake, inbox)
    state = world.deliver(world.packet(catalog_refs=[]))
    request = world.request(state, requested_sections=("metadata", "codebook"))
    with pytest.raises(IntakeRefusal):
        _assemble(world, views, request, "c1")
    assert views.views(REALM, tenant_id=TENANT) == () == views.needs(REALM, tenant_id=TENANT)
    handed = inbox.received[0][2]["envelope"]["id"]
    retry = _assemble(world, EvidenceViews(world.intake, FixtureInbox()), request, "c2")
    assert handed in retry.need_ids


def test_one_need_identity_is_recorded_once(world: IntakeWorld) -> None:
    """Two views over one packet with the same request share their needs: the recorded need is
    reused and handed over once."""
    state = world.deliver(world.packet())
    one = world.assemble(state)
    two = world.assemble(state)
    assert one.view_id != two.view_id and one.need_ids == two.need_ids
    assert len(world.views.needs(REALM, tenant_id=TENANT)) == len(one.need_ids)
    assert len(world.inbox.received) == len(one.need_ids)


def test_the_selection_receipt_names_the_coverage_bound_as_population(world: IntakeWorld) -> None:
    state = world.deliver(world.packet())
    view = world.assemble(state, requested_sections=("metadata",))
    coverage = state.document()["coverage_ref"]
    assert view.document()["scope"]["population_ref"]["id"] == coverage["id"]
    assert coverage in view.receipt.document["consumed_refs"]
    assert view.document()["coverage_refs"] == []  # bound as population, not a coverage section


def test_extraction_selectors_are_bounded_and_the_rest_named(world: IntakeWorld) -> None:
    locators = [f"loc-{i:03d}" for i in range(MAX_SELECTORS + 36)]
    state = world.deliver(world.packet(locator_ids=locators))
    view = world.assemble(state, requested_sections=("extraction",))
    need = world.inbox.received[-1][2]
    assert need["selectors"] == locators[:MAX_SELECTORS]
    assert (
        f"truncated:extraction:selectors:36_beyond_{MAX_SELECTORS}"
        in view.document()["excluded_scope_reasons"]
    )


def test_selectors_within_the_bound_are_all_proposed(world: IntakeWorld) -> None:
    locators = [f"loc-{i:03d}" for i in range(MAX_SELECTORS)]
    state = world.deliver(world.packet(locator_ids=locators))
    view = world.assemble(state, requested_sections=("extraction",))
    assert world.inbox.received[-1][2]["selectors"] == locators
    assert not [r for r in view.document()["excluded_scope_reasons"] if r.startswith("truncated")]


@pytest.mark.parametrize(
    ("member", "value", "reason"),
    [
        pytest.param("parent_packet_fingerprint", {"algorithm": "sha256", "hex": "b" * 64,
                     "subject": "manifest"}, "parent_fingerprint_differs", id="fingerprint"),
        pytest.param("parent_packet_kind", "native_batch_ready", "parent_kind_differs", id="kind"),
        pytest.param("consumer_receipt_ref", {"kind": "ConsumerReceipt", "id": "r", "version": "1",
                     "digest": {"algorithm": "sha256", "hex": "c" * 64,
                                "subject": "original_bytes"}}, "receipt_absent", id="receipt"),
    ],
)  # fmt: skip
@pytest.mark.parametrize("resealed", [True, False], ids=["resealed", "unsealed"])
def test_a_tampered_stored_view_is_never_valid(
    world: IntakeWorld, member: str, value: Any, reason: str, resealed: bool
) -> None:
    """A stored view rewritten after assembly (as a tampered durable row would be, D-SEM01A-1):
    validation names the rewritten member, and an unsealed rewrite its digest too."""
    from engine.semantic_intake.documents import view_digest

    view = world.assemble(world.deliver(world.packet()))
    stored = world.views._views[REALM, TENANT, view.view_id].document
    stored[member] = value
    if resealed:
        stored["artifact"]["digest"] = view_digest(stored)
    checked = world.views.validate(REALM, view.view_id, tenant_id=TENANT, actor="v",
                                   now=world.tick())  # fmt: skip
    reasons = checked.validations[-1].reasons
    assert reason in reasons
    assert ("view_digest_differs" in reasons) is not resealed
