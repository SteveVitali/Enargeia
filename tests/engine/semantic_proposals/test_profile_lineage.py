"""A cited profile version is current while its meaning is (ADR-190 §1): SEM01B's same-content
reviewed snapshot and a version that only lists the proposals over it never supersede it; its
review is its meaning lineage's latest decision; a later meaning change supersedes it and a
``reject`` of its lineage withdraws it."""

from __future__ import annotations

import pytest

from engine.review_decisions import ReviewRefusal
from engine.semantic_knowledge import KnowledgeRefusal
from engine.semantic_proposals import ProposalProfileReferences, ProposalRefusal
from tests.support.semantic_knowledge import REALM, TENANT
from tests.support.semantic_proposals import (
    ProposalsWorld,
    change_profile_meaning,
    decide_profile,
    revise_profile,
    snapshot_profile,
)

from .support import refused

MAPPINGS, JOINS = "mapping_proposal_refs", "joinability_proposal_refs"


def _served(world: ProposalsWorld, state: object) -> None:
    world.mappings.current_use(REALM, TENANT, state, world.tick())  # type: ignore[arg-type]


def test_a_reviewed_snapshot_keeps_every_mapping_over_the_profile(
    proposals: ProposalsWorld,
) -> None:
    approved = proposals.propose(proposals.create_mapping())
    proposals.review(approved)
    snap = snapshot_profile(proposals, "permit")
    assert snap.head.version == "2" and snap.head.document()["review_state"] == "reviewed"
    _served(proposals, approved)
    assert proposals.create_mapping().head.version == "1"  # still over v1
    over_snapshot = proposals.mapping_body(profile_ref=dict(snap.head.ref))
    state = proposals.propose(proposals.create_mapping(over_snapshot))
    proposals.review(state)  # the snapshot carries its lineage's approval
    assert proposals.mappings.require(REALM, TENANT, state.record_id).lifecycle == "reviewed"


def test_a_reviewed_snapshot_keeps_joins_and_contracts(proposals: ProposalsWorld) -> None:
    join = proposals.create_join()
    snapshot_profile(proposals, "permit")
    review = proposals.review(join).document["artifact"]
    contract = proposals.contracts.record(
        REALM, proposals.contract_body(join, review), tenant_id=TENANT, actor="contract-writer",
        command_id=proposals.command(), now=proposals.tick(),
    )  # fmt: skip
    proposals.contracts.current_use(REALM, TENANT, contract, proposals.tick())


def test_a_later_meaning_change_supersedes_even_after_a_snapshot(
    proposals: ProposalsWorld,
) -> None:
    approved = proposals.propose(proposals.create_mapping())
    snapshot_profile(proposals, "permit")
    changed = change_profile_meaning(proposals, "permit")
    with pytest.raises(ProposalRefusal) as caught:
        _served(proposals, approved)
    assert (caught.value.kind, caught.value.code) == ("forbidden", "profile_superseded")
    over_changed = proposals.mapping_body(profile_ref=dict(changed.head.ref))
    assert proposals.create_mapping(over_changed).head.version == "1"  # the new meaning's head


def test_a_rejected_lineage_withdraws_the_profile(proposals: ProposalsWorld) -> None:
    approved = proposals.propose(proposals.create_mapping())
    again = revise_profile(proposals, "permit")  # same meaning, a draft again
    decide_profile(proposals, again, "reject")
    found = refused(lambda: proposals.create_mapping())
    assert (found.code, found.pointer) == ("profile_withdrawn", "/profile_ref")
    with pytest.raises(ProposalRefusal) as read:
        _served(proposals, approved)
    assert (read.value.kind, read.value.code) == ("forbidden", "profile_withdrawn")
    with pytest.raises(ReviewRefusal) as review:
        proposals.review(approved)
    assert review.value.code == "profile_withdrawn"


def test_only_a_reviewed_lineage_approves_a_mapping(proposals: ProposalsWorld) -> None:
    again = revise_profile(proposals, "permit")
    decide_profile(proposals, again, "request_changes")  # needs_evidence: served, not approved
    state = proposals.propose(proposals.create_mapping())
    _served(proposals, state)
    with pytest.raises(ReviewRefusal) as review:
        proposals.review(state)
    assert review.value.code == "profile_not_reviewed"


def _cite_through_the_adapter(world: ProposalsWorld) -> ProposalProfileReferences:
    """SEM01B's profiles resolve their proposal refs through the production adapter."""
    k = world.knowledge
    adapter = ProposalProfileReferences(world.mappings, world.joins, others=k.references)
    k.profiles.references = adapter
    return adapter


def test_a_profile_lists_a_servable_mapping_without_withdrawing_it(
    proposals: ProposalsWorld,
) -> None:
    adapter = _cite_through_the_adapter(proposals)
    mapping = proposals.propose(proposals.create_mapping())
    join = proposals.create_join()
    listed = revise_profile(proposals, "permit", mapping_proposal_refs=[dict(mapping.head.ref)],
                            joinability_proposal_refs=[dict(join.head.ref)])  # fmt: skip
    assert listed.head.version == "2"
    _served(proposals, mapping)
    proposals.review(mapping)
    proposals.review(join)
    assert adapter.resolves(REALM, TENANT, MAPPINGS, dict(mapping.head.ref))
    assert adapter.resolves(REALM, TENANT, JOINS, dict(join.head.ref))
    # A later version of the listing profile may list them again (still servable).
    assert revise_profile(proposals, "permit").head.version == "3"


def test_the_adapter_cites_only_a_servable_head(proposals: ProposalsWorld) -> None:
    adapter = _cite_through_the_adapter(proposals)
    first = proposals.propose(proposals.create_mapping())
    second = proposals.mappings.revise(
        REALM, first.record_id, proposals.mapping_body(), tenant_id=TENANT, actor="author",
        command_id=proposals.command(), now=proposals.tick(),
    )  # fmt: skip
    second = proposals.propose(second)
    assert second.lifecycle == "proposed"
    assert not adapter.resolves(REALM, TENANT, MAPPINGS, dict(first.head.ref))  # superseded
    assert adapter.resolves(REALM, TENANT, MAPPINGS, dict(second.head.ref))
    proposals.knowledge.evidence.set(proposals.views["permit"], current=False)
    assert not adapter.resolves(REALM, TENANT, MAPPINGS, dict(second.head.ref))  # withheld
    proposals.knowledge.evidence.set(proposals.views["permit"], current=True)
    proposals.knowledge.evidence.unavailable = True
    with pytest.raises(KnowledgeRefusal) as caught:
        adapter.resolves(REALM, TENANT, MAPPINGS, dict(second.head.ref))
    assert caught.value.kind == "unavailable"


def test_a_listing_profile_never_lists_a_withheld_join(proposals: ProposalsWorld) -> None:
    adapter = _cite_through_the_adapter(proposals)
    join = proposals.create_join()
    assert adapter.resolves(REALM, TENANT, JOINS, dict(join.head.ref))
    proposals.knowledge.evidence.set(proposals.views["licence"], current=False)
    assert not adapter.resolves(REALM, TENANT, JOINS, dict(join.head.ref))


def test_an_old_approval_never_approves_a_new_meaning(proposals: ProposalsWorld) -> None:
    """ADR-190 §1 (re-review Q5): the lineage stops at a meaning change, so v1's approval does
    not review v2's new meaning and a mapping over v2 is not approvable."""
    changed = change_profile_meaning(proposals, "permit")
    state = proposals.propose(
        proposals.create_mapping(proposals.mapping_body(profile_ref=dict(changed.head.ref)))
    )
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(state)
    assert caught.value.code == "profile_not_reviewed"


def test_a_join_review_requires_its_profiles_meaning_reviewed(proposals: ProposalsWorld) -> None:
    """ADR-190 §1 (re-review Q7): a join over a source profile whose current meaning no decision
    reviewed is not approvable (``profile_not_reviewed``)."""
    old = dict(proposals.profiles["permit"].head.ref)
    changed = dict(change_profile_meaning(proposals, "permit").head.ref)
    body = proposals.join_body()
    assert old in body["source_profile_refs"]
    body["source_profile_refs"] = [changed if s == old else s for s in body["source_profile_refs"]]
    if body["left_grain_ref"] == old:
        body["left_grain_ref"] = changed
    join = proposals.create_join(body)
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(join)
    assert caught.value.code == "profile_not_reviewed"
