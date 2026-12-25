"""Mapping proposal versions, the declared propose transition, the shared review decision and the
join diagnostics guard (``sem_c04_4``-``7``; no mapping or join is executed)."""

from __future__ import annotations

import pytest

from engine.review_decisions import ReviewRefusal
from tests.support.semantic_knowledge import AUTHOR, REALM, REVIEWER, TENANT
from tests.support.semantic_proposals import ProposalsWorld

from .support import refused


def test_a_revision_appends_an_immutable_version(proposals: ProposalsWorld) -> None:
    first = proposals.create_mapping()
    revised = proposals.mappings.revise(
        REALM, first.record_id,
        proposals.mapping_body(unmapped_selectors=["physical_operating_state", "inspection_note"]),
        tenant_id=TENANT,
        actor=AUTHOR, command_id="revise-1", now=proposals.tick(),
    )  # fmt: skip
    assert [v.version for v in revised.versions] == ["1", "2"]
    assert revised.versions[0].document() == first.head.document()
    assert revised.head.ref["digest"] != first.head.ref["digest"]
    assert [e.action for e in revised.events] == ["created", "revised"]


def test_propose_is_the_declared_transition_of_exactly_the_head(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_mapping()
    proposed = proposals.propose(state)
    assert proposed.lifecycle == "proposed"
    again = refused(lambda: proposals.propose(proposed))
    assert (again.kind, again.code) == ("conflict", "transition_not_declared")
    other = dict(state.head.ref, digest="1" * 64)
    found = refused(lambda: proposals.mappings.propose(
        REALM, state.record_id, other, tenant_id=TENANT, actor=AUTHOR, now=proposals.tick()
    ))  # fmt: skip
    assert (found.kind, found.code) == ("invalid", "target_differs")


def test_an_older_version_is_a_conflict(proposals: ProposalsWorld) -> None:
    first = proposals.create_mapping()
    proposals.mappings.revise(REALM, first.record_id, proposals.mapping_body(), tenant_id=TENANT,
                              actor=AUTHOR, command_id="r", now=proposals.tick())  # fmt: skip
    found = refused(lambda: proposals.propose(first))
    assert (found.kind, found.code) == ("conflict", "proposal_head_changed")


def test_review_needs_a_proposed_head_and_an_independent_reviewer(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_mapping()
    with pytest.raises(ReviewRefusal) as draft:
        proposals.review(state)
    assert draft.value.code == "proposal_not_proposed"
    proposed = proposals.propose(state)
    with pytest.raises(ReviewRefusal) as own:
        proposals.review(proposed, reviewer=AUTHOR)
    assert own.value.kind == "forbidden"
    decided = proposals.review(proposed)
    assert decided.document["decision"] == "reviewed"
    after = proposals.mappings.proposal(REALM, state.record_id, tenant_id=TENANT)
    assert after is not None and after.lifecycle == "reviewed"


def test_a_request_for_changes_is_needs_evidence(proposals: ProposalsWorld) -> None:
    proposed = proposals.propose(proposals.create_mapping())
    proposals.review(proposed, "request_changes")
    after = proposals.mappings.proposal(REALM, proposed.record_id, tenant_id=TENANT)
    assert after is not None and after.lifecycle == "needs_evidence"


def test_review_readouts_are_the_proposals_own_evidence_view(proposals: ProposalsWorld) -> None:
    proposed = proposals.propose(proposals.create_mapping())
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(proposed, readouts=[proposals.views["licence"]])
    assert caught.value.kind in ("invalid", "absent")


def test_an_approval_rejudges_every_reference_now(proposals: ProposalsWorld) -> None:
    proposed = proposals.propose(proposals.create_mapping())
    target = proposed.head.document()["edges"][0]["target_predicate_ref"]
    proposals.references.drop(target)
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(proposed)
    assert caught.value.code == "reference_unresolved"


def test_join_diagnostics_guards_then_refuses_as_unavailable(proposals: ProposalsWorld) -> None:
    no_join = proposals.create_mapping()
    target = dict(no_join.head.ref)
    snapshot = {"id": "admitted-snapshot", "version": "1", "kind": "ArtifactDescriptor",
                "schema_version": "1", "digest": "5" * 64}  # fmt: skip

    def diagnose(state_id: str, head: dict[str, object], snapshots: list[dict[str, object]]):
        return proposals.mappings.join_diagnostics(
            REALM, state_id, head, snapshots, tenant_id=TENANT, now=proposals.tick()
        )

    assert refused(lambda: diagnose(no_join.record_id, target, [snapshot])).code == (
        "no_joinability_proposal"
    )
    joined = proposals.create_mapping(proposals.mapping_body(proposals.create_join()))
    head = dict(joined.head.ref)
    assert refused(lambda: diagnose(joined.record_id, head, [])).code == (
        "admitted_snapshot_required"
    )
    unadmitted = refused(lambda: diagnose(joined.record_id, head, [snapshot]))
    assert unadmitted.code == "reference_unresolved"
    proposals.references.add(snapshot)
    found = refused(lambda: diagnose(joined.record_id, head, [snapshot]))
    assert (found.kind, found.code) == ("unavailable", "join_diagnostics_unavailable")
    after = proposals.mappings.proposal(REALM, joined.record_id, tenant_id=TENANT)
    assert after is not None and after.events == joined.events  # nothing recorded


def test_another_tenant_never_sees_a_proposal(proposals: ProposalsWorld) -> None:
    state = proposals.create_mapping()
    assert proposals.mappings.proposal(REALM, state.record_id, tenant_id="tenant-b") is None
    assert proposals.mappings.proposals(REALM, tenant_id="tenant-b") == ()


def test_a_later_versions_author_never_reviews_it(proposals: ProposalsWorld) -> None:
    """Every version's author is an author of the record, not only the first one's."""
    state = proposals.create_mapping()
    revised = proposals.mappings.revise(
        REALM,
        state.record_id,
        proposals.mapping_body(),
        tenant_id=TENANT,
        actor=REVIEWER,
        command_id=proposals.command(),
        now=proposals.tick(),
    )
    assert revised.author_ids == {AUTHOR, REVIEWER}
    proposed = proposals.propose(revised)
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(proposed, reviewer=REVIEWER)
    assert caught.value.kind == "forbidden"
    assert proposals.mappings.require(REALM, TENANT, state.record_id).lifecycle == "proposed"
