"""``ProposalProfileReferences`` resolves a profile's proposal refs only to a reviewable or
approved head (ADR-189 §5): never a draft, a rejected or superseded version, or an opportunity."""

from __future__ import annotations

from engine.semantic_proposals import ProposalProfileReferences
from tests.support.semantic_knowledge import AUTHOR, REALM, TENANT
from tests.support.semantic_proposals import ProposalsWorld

MAPPINGS, JOINS = "mapping_proposal_refs", "joinability_proposal_refs"


def _resolves(world: ProposalsWorld, member: str, ref: object) -> bool:
    adapter = ProposalProfileReferences(world.mappings, world.joins)
    return adapter.resolves(REALM, TENANT, member, dict(ref))  # type: ignore[call-overload]


def test_a_mapping_resolves_only_while_reviewable_or_approved(proposals: ProposalsWorld) -> None:
    draft = proposals.create_mapping()
    assert not _resolves(proposals, MAPPINGS, draft.head.ref)
    proposed = proposals.propose(draft)
    assert _resolves(proposals, MAPPINGS, proposed.head.ref)
    proposals.review(proposed)
    assert _resolves(proposals, MAPPINGS, proposed.head.ref)
    revised = proposals.mappings.revise(
        REALM,
        draft.record_id,
        proposals.mapping_body(),
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=proposals.command(),
        now=proposals.tick(),
    )
    assert not _resolves(proposals, MAPPINGS, proposed.head.ref)  # superseded
    assert not _resolves(proposals, MAPPINGS, revised.head.ref)  # a draft again


def test_a_rejected_mapping_never_resolves(proposals: ProposalsWorld) -> None:
    proposed = proposals.propose(proposals.create_mapping())
    proposals.review(proposed, "reject")
    assert not _resolves(proposals, MAPPINGS, proposed.head.ref)


def test_an_opportunity_never_resolves_and_a_proposed_join_does(proposals: ProposalsWorld) -> None:
    opportunity = proposals.create_join(proposals.join_body(status="opportunity_only",
                                                            cardinality="unknown"))  # fmt: skip
    assert not _resolves(proposals, JOINS, opportunity.head.ref)
    proposed = proposals.create_join()
    assert _resolves(proposals, JOINS, proposed.head.ref)
    proposals.review(proposed, "request_changes")
    assert not _resolves(proposals, JOINS, proposed.head.ref)
