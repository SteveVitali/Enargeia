"""Current use (ADR-189 §2): a stale rule, a superseded profile or a withdrawn view is refused at
create, at review and at contract binding, and a record is served only while what it cites is
current (``current_use``, the read-side judgement SEM01B makes for a profile)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.review_decisions import ReviewRefusal
from engine.semantic_proposals import ProposalRefusal, e201_ref
from engine.semantic_rules import RULE_KIND
from tests.support.semantic_knowledge import AUTHOR, REALM, TENANT
from tests.support.semantic_proposals import (
    ProposalsWorld,
    change_profile_meaning,
    contract_statements,
    evidence_ref,
    extension_body,
    journey_instance,
    unshared,
)

from .support import refused

MEASURE = {"id": "measure-rule", "version": "1", "kind": "ArtifactDescriptor",
           "schema_version": "1", "digest": "4" * 64}  # fmt: skip


def _withdrawable_rule(world: ProposalsWorld) -> dict[str, Any]:
    """A recorded multiplicity rule pinning ``MEASURE`` (current until the measure is unpinned)."""
    world.artifacts.pin(TENANT, MEASURE)
    body = copy.deepcopy(journey_instance(13))
    body["body"]["measure_rule_ref"] = MEASURE
    body["body"]["aggregate"] = "declared_measure"
    recorded = world.resolver.rules.create(
        REALM, RULE_KIND, unshared(body), tenant_id=TENANT, actor="rule-author",
        command_id=f"rule-withdrawable-{world.command()}", operation_id="fixture",
        now=world.knowledge.clock,
    )  # fmt: skip
    assert world.resolver.rules.currentness(REALM, recorded).omissions == ()
    return dict(recorded.ref)


def _revise_profile(world: ProposalsWorld, name: str) -> None:
    """A later profile version that changes its meaning (ADR-190 §1: a same-content version
    no longer supersedes; ADR-190 §8 lists this setup change)."""
    change_profile_meaning(world, name)


def _record(world: ProposalsWorld, body: Any) -> Any:
    return world.contracts.record(REALM, body, tenant_id=TENANT, actor="contract-writer",
                                  command_id=world.command(), now=world.tick())  # fmt: skip


def test_a_stale_rule_is_refused_at_create(proposals: ProposalsWorld) -> None:
    rule = _withdrawable_rule(proposals)
    proposals.artifacts.unpin(TENANT, MEASURE)
    body = proposals.join_body(multiplicity_aggregation_rule_ref=rule)
    found = refused(lambda: proposals.create_join(body))
    assert (found.code, found.pointer) == ("cited_stale", "/multiplicity_aggregation_rule_ref")


def test_a_rule_withdrawn_after_create_refuses_the_review_and_the_contract(
    proposals: ProposalsWorld,
) -> None:
    rule = _withdrawable_rule(proposals)
    join = proposals.create_join(proposals.join_body(multiplicity_aggregation_rule_ref=rule))
    review = proposals.review(join).document["artifact"]
    proposals.artifacts.unpin(TENANT, MEASURE)
    body = proposals.contract_body(join, review, multiplicity_rule_ref=rule)
    found = refused(lambda: _record(proposals, body))
    assert (found.code, found.pointer) == ("cited_stale", "/proposal_ref")
    with pytest.raises(ProposalRefusal) as caught:
        proposals.joins.current_use(REALM, TENANT, join.head.document(), proposals.tick())
    assert (caught.value.kind, caught.value.code) == ("forbidden", "cited_stale")
    second = proposals.join_body(multiplicity_aggregation_rule_ref=rule, status="opportunity_only")
    assert refused(lambda: proposals.create_join(second)).code == "cited_stale"


def test_a_stale_rule_refuses_a_review_approval(proposals: ProposalsWorld) -> None:
    rule = _withdrawable_rule(proposals)
    join = proposals.create_join(proposals.join_body(multiplicity_aggregation_rule_ref=rule))
    proposals.artifacts.unpin(TENANT, MEASURE)
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(join)
    assert caught.value.code == "cited_stale"


def test_a_superseded_profile_version_is_refused_at_create_and_review(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.propose(proposals.create_mapping())
    _revise_profile(proposals, "permit")
    found = refused(lambda: proposals.create_mapping())
    assert (found.code, found.pointer) == ("profile_superseded", "/profile_ref")
    with pytest.raises(ReviewRefusal) as review:
        proposals.review(state)
    assert review.value.code == "profile_superseded"
    assert proposals.mappings.require(REALM, TENANT, state.record_id).lifecycle == "proposed"
    with pytest.raises(ProposalRefusal) as caught:
        proposals.mappings.current_use(REALM, TENANT, state, proposals.tick())
    assert (caught.value.kind, caught.value.code) == ("forbidden", "profile_superseded")


def test_a_contract_is_refused_over_a_withdrawn_view_or_superseded_profile(
    proposals: ProposalsWorld,
) -> None:
    join = proposals.create_join()
    review = proposals.review(join).document["artifact"]
    proposals.knowledge.evidence.set(proposals.views["licence"], current=False)
    body = proposals.contract_body(join, review)
    assert refused(lambda: _record(proposals, body)).code == "use_not_current"
    proposals.knowledge.evidence.set(proposals.views["licence"], current=True)
    _revise_profile(proposals, "permit")
    assert refused(lambda: _record(proposals, body)).code == "profile_superseded"


def test_a_recorded_contract_is_served_only_while_current(proposals: ProposalsWorld) -> None:
    join = proposals.create_join()
    review = proposals.review(join).document["artifact"]
    contract = _record(proposals, proposals.contract_body(join, review))
    proposals.contracts.current_use(REALM, TENANT, contract, proposals.tick())
    proposals.knowledge.evidence.set(proposals.views["permit"], current=False)
    with pytest.raises(ProposalRefusal) as caught:
        proposals.contracts.current_use(REALM, TENANT, contract, proposals.tick())
    assert (caught.value.kind, caught.value.code) == ("forbidden", "use_not_current")


def test_unknown_control_stays_unknown_on_a_read(proposals: ProposalsWorld) -> None:
    state = proposals.create_mapping()
    proposals.knowledge.evidence.unavailable = True
    with pytest.raises(ProposalRefusal) as caught:
        proposals.mappings.current_use(REALM, TENANT, state, proposals.tick())
    assert caught.value.kind == "unavailable"


def test_an_extension_is_served_only_while_its_evidence_may_be_cited(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_extension()
    proposals.extensions.current_use(REALM, TENANT, state)
    proposals.references.drop(state.head.document()["evidence_refs"][0])
    with pytest.raises(ProposalRefusal) as caught:
        proposals.extensions.current_use(REALM, TENANT, state)
    assert (caught.value.kind, caught.value.code) == ("forbidden", "reference_unresolved")


def _forbidden(act: Any) -> str:
    with pytest.raises(ProposalRefusal) as caught:
        act()
    assert caught.value.kind == "forbidden", caught.value
    return caught.value.code


def test_an_item_command_judges_use_as_a_read_does(proposals: ProposalsWorld) -> None:
    """ADR-190 §2, as amended by ADR-192 §1: propose and the join diagnostic, which rely on the
    head, refuse a mapping its reads withhold; a revision is a repair, refused only by its own
    body's check (here it still cites the superseded profile version: ``invalid``)."""
    join = proposals.create_join()
    state = proposals.create_mapping(proposals.mapping_body(join))
    _revise_profile(proposals, "permit")
    m = proposals.mappings
    assert _forbidden(lambda: proposals.propose(state)) == "profile_superseded"
    found = refused(lambda: m.revise(
        REALM, state.record_id, proposals.mapping_body(), tenant_id=TENANT, actor=AUTHOR,
        command_id=proposals.command(), now=proposals.tick(),
    ))  # fmt: skip
    assert (found.kind, found.code) == ("invalid", "profile_superseded")
    snapshot = {"id": "s", "version": "1", "kind": "AdmittedSnapshot", "schema_version": "1",
                "digest": "5" * 64}  # fmt: skip
    assert _forbidden(lambda: m.join_diagnostics(
        REALM, state.record_id, state.head.ref, [snapshot], tenant_id=TENANT,
        now=proposals.tick(),
    )) == "profile_superseded"  # fmt: skip
    assert m.require(REALM, TENANT, state.record_id).lifecycle == "draft"


def test_an_extension_command_judges_use_as_a_read_does(proposals: ProposalsWorld) -> None:
    """ADR-192 §1: an approval of a withheld draft is refused with the reason; a revision whose
    own body still cites the dropped evidence is refused by its own check (``invalid``)."""
    state = proposals.create_extension()
    proposals.references.drop(state.head.document()["evidence_refs"][0])
    body = extension_body(proposals, expected_previous=_e201(state))
    found = refused(lambda: proposals.extensions.revise(
        REALM, state.record_id, body, tenant_id=TENANT, actor=AUTHOR,
        command_id=proposals.command(), now=proposals.tick(),
    ))  # fmt: skip
    assert (found.kind, found.code) == ("invalid", "reference_unresolved")
    assert _forbidden(lambda: proposals.decide(state)) == "reference_unresolved"


def test_a_withheld_mapping_is_repaired_by_a_revision_onto_the_new_meaning(
    proposals: ProposalsWorld,
) -> None:
    """ADR-192 §1 (re-review MINOR-1): the revision citing the profile's new meaning is recorded
    on the withheld record, which is then served again; unknown control still refuses it."""
    state = proposals.create_mapping()
    changed = change_profile_meaning(proposals, "permit")
    m = proposals.mappings
    assert _forbidden(lambda: m.current_use(REALM, TENANT, state, proposals.tick())) == (
        "profile_superseded"
    )
    body = proposals.mapping_body(profile_ref=dict(changed.head.ref))
    proposals.knowledge.evidence.unavailable = True
    found = refused(lambda: m.revise(
        REALM, state.record_id, body, tenant_id=TENANT, actor=AUTHOR,
        command_id=proposals.command(), now=proposals.tick(),
    ))  # fmt: skip
    assert found.kind == "unavailable"
    proposals.knowledge.evidence.unavailable = False
    repaired = m.revise(REALM, state.record_id, body, tenant_id=TENANT, actor=AUTHOR,
                        command_id=proposals.command(), now=proposals.tick())  # fmt: skip
    assert (repaired.record_id, repaired.head.version, repaired.lifecycle) == (
        state.record_id, "2", "draft"
    )  # fmt: skip
    m.current_use(REALM, TENANT, repaired, proposals.tick())


def test_a_withheld_extension_is_repaired_rejected_or_returned_but_never_approved(
    proposals: ProposalsWorld,
) -> None:
    """ADR-192 §1 (re-review MINOR-1): a withheld draft may be revised onto evidence that may
    be cited, rejected (closed) or returned (``request_changes``); an approval stays refused
    and unknown control refuses every act."""
    state, other = proposals.create_extension(), proposals.create_extension()
    proposals.references.drop(state.head.document()["evidence_refs"][0])
    assert _forbidden(lambda: proposals.decide(state)) == "reference_unresolved"
    proposals.references.unknown = True
    assert refused(lambda: proposals.decide(state, "reject")).kind == "unavailable"
    assert refused(lambda: proposals.decide(state, "approve")).kind == "unavailable"
    proposals.references.unknown = False
    decided, record = proposals.decide(state, "reject")
    assert record.document["decision"] == "reject"
    assert decided.adjudication == "reject"

    returned, record = proposals.decide(other, "request_changes")
    assert record.document["decision"] == "needs_evidence"
    body = extension_body(proposals, expected_previous=_e201(returned),
                          evidence_refs=[evidence_ref("licence-codebook")])  # fmt: skip
    repaired = proposals.extensions.revise(
        REALM,
        other.record_id,
        body,
        tenant_id=TENANT,
        actor=AUTHOR,
        command_id=proposals.command(),
        now=proposals.tick(),
    )
    assert repaired.head.version == "2"
    proposals.extensions.current_use(REALM, TENANT, repaired)


def _e201(state: Any) -> Any:
    return e201_ref(state.head.ref)


def test_a_mapping_read_judges_the_emission_rule_as_its_review_does(
    proposals: ProposalsWorld,
) -> None:
    """ADR-190 §4: one check serves the read and the review: an emission rule no longer
    answering withholds the mapping."""
    state = proposals.create_mapping()
    proposals.mappings.current_use(REALM, TENANT, state, proposals.tick())
    proposals.emissions.rules.clear()
    with pytest.raises(ProposalRefusal) as caught:
        proposals.mappings.current_use(REALM, TENANT, state, proposals.tick())
    assert (caught.value.kind, caught.value.code) == ("forbidden", "emission_rule_unresolved")


def test_a_mapping_read_judges_its_ontology_refs(proposals: ProposalsWorld) -> None:
    state = proposals.create_mapping()
    module = proposals.knowledge.module
    stale = proposals.mapping_body()
    stale["ontology_refs"] = [dict(module, digest="f" * 64)]
    with pytest.raises(ProposalRefusal) as caught:
        proposals.mappings.check(REALM, TENANT, stale, proposals.tick())
    assert caught.value.code == "ontology_version_not_current"
    original = proposals.resolver.active_ontology
    proposals.resolver.active_ontology = lambda realm, ref: False  # type: ignore[method-assign]
    try:
        assert (
            _forbidden(
                lambda: proposals.mappings.current_use(REALM, TENANT, state, proposals.tick())
            )
            == "ontology_version_not_current"
        )
    finally:
        proposals.resolver.active_ontology = original  # type: ignore[method-assign]


def test_unknown_rule_currentness_is_unavailable(proposals: ProposalsWorld) -> None:
    """R2: a cited rule whose currentness the rule owner cannot judge refuses 503, never
    accepts."""
    rule = _withdrawable_rule(proposals)
    proposals.artifacts.unknown = True
    body = proposals.join_body(multiplicity_aggregation_rule_ref=rule)
    found = refused(lambda: proposals.create_join(body))
    assert (found.kind, found.code) == ("unavailable", "current_authority_unknown")


def test_a_contract_is_withheld_when_its_own_rule_goes_stale(proposals: ProposalsWorld) -> None:
    """R22: the contract's own key, extent, condition and evidence-selector rules are judged at
    read, beside its proposal's."""
    rule = _withdrawable_rule(proposals)
    join = proposals.create_join()
    review = proposals.review(join).document["artifact"]
    body = proposals.contract_body(join, review)
    body["key_pairs"][0]["key_rule_ref"] = rule
    contract = _record(proposals, body)
    proposals.contracts.current_use(REALM, TENANT, contract, proposals.tick())
    proposals.artifacts.unpin(TENANT, MEASURE)
    proposals.joins.current_use(REALM, TENANT, join.head.document(), proposals.tick())
    with pytest.raises(ProposalRefusal) as caught:
        proposals.contracts.current_use(REALM, TENANT, contract, proposals.tick())
    assert (caught.value.kind, caught.value.code, caught.value.pointer) == (
        "forbidden", "cited_stale", "/key_pairs/0/key_rule_ref"
    )  # fmt: skip


@pytest.mark.parametrize(
    ("which", "code", "pointer"),
    [
        (0, "key_authority_not_evidenced", "/key_pairs/0/namespace"),
        (-3, "grain_not_proposed", "/left_grain"),
        (-2, "grain_not_proposed", "/right_grain"),
        (-1, "endpoint_types_not_declared", "/allowed_subject_types"),
    ],
)
def test_a_contract_read_rejudges_its_own_seam_statements(
    proposals: ProposalsWorld, which: int, code: str, pointer: str
) -> None:
    """ADR-192 §2 (re-review MINOR-3): a contract's read judges the statements its recording
    asked the references seam to vouch for (each pair's key authority, each side's grain, the
    relation endpoints) through the same function: one the seam no longer vouches for withholds
    the contract with the reason; an unknown seam answer is ``unavailable``."""
    join = proposals.create_join()
    review = proposals.review(join).document["artifact"]
    contract = _record(proposals, proposals.contract_body(join, review))
    statements = contract_statements(contract.head.document(), join.head.document())
    proposals.contracts.current_use(REALM, TENANT, contract, proposals.tick())
    proposals.references.unknown = True
    found = refused(lambda: proposals.contracts.current_use(REALM, TENANT, contract,
                                                            proposals.tick()))  # fmt: skip
    assert found.kind == "unavailable"
    proposals.references.unknown = False
    proposals.references.drop(statements[which])
    found = refused(lambda: proposals.contracts.current_use(REALM, TENANT, contract,
                                                            proposals.tick()))  # fmt: skip
    assert (found.kind, found.code, found.pointer) == ("forbidden", code, pointer)
