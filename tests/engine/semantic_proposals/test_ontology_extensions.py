"""Ontology extension drafts and the ontology owner's adjudication (``sem_c12_4``-``6``; 07 §4.2):
a source-local extension stays distinct from global meaning; only an independently adjudicated
shared candidate reaches the one ontology registry, as a draft module version."""

from __future__ import annotations

from typing import Any

from engine.semantic_proposals import e201_ref
from engine.semantic_proposals.extensions import ExtensionTarget
from tests.support.ontology import module_document, type_row
from tests.support.semantic_knowledge import AUTHOR, REALM, TENANT
from tests.support.semantic_proposals import (
    ProposalsWorld,
    evidence_ref,
    extension_body,
    extension_request,
    signature,
)

from .support import refused

TWO_BASES = [evidence_ref("permit-codebook"), evidence_ref("licence-codebook")]


def _revise(world: ProposalsWorld, state: Any, body: Any) -> Any:
    return world.extensions.revise(REALM, state.record_id, body, tenant_id=TENANT, actor=AUTHOR,
                                   command_id=world.command(), now=world.tick())  # fmt: skip


def test_a_local_extension_is_adjudicated_local_and_never_registered(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_extension()
    assert (state.lifecycle, state.adjudication) == ("draft", None)
    decided, record = proposals.decide(state)
    assert (decided.lifecycle, decided.adjudication) == ("reviewed", "local_extension")
    assert record.document["independent_of_author"] is True
    assert proposals.knowledge.ontology.module(REALM, "permit-extensions") is None
    found = refused(lambda: proposals.extensions.register_candidate(
        REALM, state.record_id, actor="ontology-admin", command_id="reg", now=proposals.tick()
    ))  # fmt: skip
    assert found.code == "not_a_shared_candidate"


def test_a_shared_extension_needs_two_independent_bases(proposals: ProposalsWorld) -> None:
    single = extension_body(scope="shared")
    found = refused(lambda: proposals.create_extension(single))
    assert (found.code, found.pointer) == ("independent_support_required", "/evidence_refs")
    copy_ref = evidence_ref("permit-codebook-copy")
    proposals.references.add(copy_ref, basis="permit-codebook")
    copies = extension_body(scope="shared", evidence_refs=[TWO_BASES[0], copy_ref])
    assert refused(lambda: proposals.create_extension(copies)).code == (
        "independent_support_required"
    )
    state = proposals.create_extension(extension_body(scope="shared", evidence_refs=TWO_BASES))
    assert state.head.document()["scope"] == "shared"


def test_a_shared_candidate_is_handed_to_the_one_ontology_registry_as_a_draft(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_extension(extension_body(scope="shared", evidence_refs=TWO_BASES))
    decided, _ = proposals.decide(state)
    assert decided.adjudication == "shared_candidate"
    assert proposals.knowledge.ontology.module(REALM, "permit-extensions") is None
    record = proposals.extensions.register_candidate(
        REALM, state.record_id, actor="ontology-admin", command_id="reg-1", now=proposals.tick()
    )
    module = proposals.knowledge.ontology.module(REALM, "permit-extensions")
    assert module is not None and module.head.ref == record.ref
    assert module.lifecycle != "active"  # the registry's own review and activation remain
    after = proposals.extensions.extension(REALM, state.record_id, tenant_id=TENANT)
    assert after is not None and after.lifecycle == "registered"
    assert after.events[-1].evidence == (record.ref.to_json(),)
    again = refused(lambda: proposals.extensions.register_candidate(
        REALM, state.record_id, actor="ontology-admin", command_id="reg-2", now=proposals.tick()
    ))  # fmt: skip
    assert again.code == "not_a_shared_candidate"
    revised = extension_body(scope="shared", evidence_refs=TWO_BASES,
                             expected_previous=e201_ref(after.head.ref))  # fmt: skip
    assert refused(lambda: _revise(proposals, after, revised)).code == "extension_registered"


def test_create_takes_no_expected_previous(proposals: ProposalsWorld) -> None:
    body = extension_body(expected_previous=evidence_ref("anything"))
    assert refused(lambda: proposals.create_extension(body)).code == "expected_previous_on_create"


def test_a_revision_names_exactly_the_current_head(proposals: ProposalsWorld) -> None:
    state = proposals.create_extension()
    missing = refused(lambda: _revise(proposals, state, extension_body()))
    assert (missing.kind, missing.code) == ("conflict", "expected_previous_missing")
    exact = extension_body(expected_previous=e201_ref(state.head.ref), name="operating status")
    revised = _revise(proposals, state, exact)
    assert [v.version for v in revised.versions] == ["1", "2"]
    stale = refused(lambda: _revise(proposals, revised, exact))
    assert (stale.kind, stale.code) == ("conflict", "expected_previous_stale")


def test_the_signature_is_checked_by_the_ontology_owner(proposals: ProposalsWorld) -> None:
    dangling = signature()
    dangling["dependency_refs"] = [
        {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "OntologyVersion",
         "id": "absent-module", "version": "1", "digest": "9" * 64}
    ]  # fmt: skip
    found = refused(lambda: proposals.create_extension(extension_body(proposed_signature=dangling)))
    assert found.code == "signature_invalid"
    assert found.pointer is not None and found.pointer.startswith("/proposed_signature")
    beyond = extension_body(family_ids=["H4"])
    assert refused(lambda: proposals.create_extension(beyond)).code == "signature_beyond_families"
    broken = dict(extension_body(), proposed_signature={"module_id": "x"})
    assert refused(lambda: proposals.create_extension(broken)).code == "extension_schema_invalid"


def test_a_breaking_change_must_declare_its_migration(proposals: ProposalsWorld) -> None:
    head = proposals.knowledge.ontology.module(REALM, "permits")
    assert head is not None
    narrowed = module_document(
        "permits", "2", ("H3",), [type_row("permit", "permit")], [],
        parent=head.head.ref.to_json(),
    )  # fmt: skip
    body = extension_body(proposed_signature=narrowed)
    assert refused(lambda: proposals.create_extension(body)).code == "compatibility_understated"
    declared = extension_body(proposed_signature=narrowed,
                              backward_compatibility="migration_required")  # fmt: skip
    assert refused(lambda: proposals.create_extension(declared)).code == "migration_plan_required"
    plan = evidence_ref("permits-migration")
    proposals.references.add(plan)
    planned = extension_body(
        proposed_signature=narrowed,
        backward_compatibility="migration_required",
        migration_plan_ref=plan,
    )
    assert proposals.create_extension(planned).head.document()["migration_plan_ref"] == plan


def test_nearest_references_are_exact_registered_versions(proposals: ProposalsWorld) -> None:
    head = proposals.knowledge.ontology.module(REALM, "permits")
    assert head is not None
    exact = head.head.ref.to_json()
    state = proposals.create_extension(extension_body(nearest_existing_refs=[exact]))
    assert state.head.document()["nearest_existing_refs"] == [exact]
    as_type = dict(exact, kind="OntologyType", id="permits/permit")
    assert proposals.create_extension(extension_body(nearest_existing_refs=[as_type]))
    for wrong in (dict(exact, digest="8" * 64), dict(as_type, id="permits/vehicle")):
        found = refused(lambda w=wrong: proposals.create_extension(  # type: ignore[misc]
            extension_body(nearest_existing_refs=[w])
        ))  # fmt: skip
        assert found.code == "nearest_not_registered"


def test_every_cited_reference_resolves_exactly(proposals: ProposalsWorld) -> None:
    unknown = extension_body(evidence_refs=[evidence_ref("unadmitted")])
    assert refused(lambda: proposals.create_extension(unknown)).code == "reference_unresolved"
    proposals.references.unknown = True
    assert refused(lambda: proposals.create_extension()).kind == "unavailable"


def test_an_out_of_horizon_draft_is_never_approved(proposals: ProposalsWorld) -> None:
    state = proposals.create_extension(extension_body(family_ids=["H3", "H7"]))
    assert refused(lambda: proposals.decide(state)).code == "out_of_horizon"
    decided, _ = proposals.decide(state, "reject")
    assert (decided.lifecycle, decided.adjudication) == ("rejected", "out_of_horizon")


def test_rejection_and_requested_evidence_are_distinct_adjudications(
    proposals: ProposalsWorld,
) -> None:
    rejected, _ = proposals.decide(proposals.create_extension(), "reject")
    assert rejected.adjudication == "reject"
    needs, _ = proposals.decide(proposals.create_extension(), "request_changes")
    assert (needs.lifecycle, needs.adjudication) == ("needs_evidence", "needs_evidence")


def test_the_adjudication_is_independent_single_and_representable(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_extension()
    own = refused(lambda: proposals.decide(state, decider=AUTHOR))
    assert own.kind == "forbidden"
    abstained = refused(lambda: proposals.decide(state, "abstain"))
    assert abstained.code == "decision_unrepresentable"
    proposals.decide(state)
    second = refused(lambda: proposals.decide(state, decider="principal-other-owner"))
    assert second.kind in ("conflict", "invalid")


def test_readouts_are_the_drafts_own_evidence(proposals: ProposalsWorld) -> None:
    state = proposals.create_extension()
    found = refused(lambda: proposals.decide(state, readouts=[evidence_ref("licence-codebook")]))
    assert found.kind in ("invalid", "absent")


def test_the_target_itself_refuses_readouts_outside_the_drafts_evidence(
    proposals: ProposalsWorld,
) -> None:
    # The book's evidence check refuses such a readout first; the target's own check holds too,
    # so a decision through another path never cites evidence the draft does not carry.
    state = proposals.create_extension()
    target = ExtensionTarget(proposals.extensions)
    own = state.head.document()["evidence_refs"]
    subject = target.subject(REALM, TENANT, extension_request(state, "approve", own).candidate)
    assert subject is not None
    for readouts in ([evidence_ref("licence-codebook")], []):
        request = extension_request(state, "reviewed", readouts)
        assert target.check(subject, "reviewed", request) == ["readout_not_extension_evidence"]
    assert target.check(subject, "reviewed", extension_request(state, "reviewed", own)) == []


def test_another_tenant_never_sees_a_draft(proposals: ProposalsWorld) -> None:
    state = proposals.create_extension()
    assert proposals.extensions.extension(REALM, state.record_id, tenant_id="tenant-b") is None


# --- ontology and authorship integrity (ADR-189 §5, §6) -----------------------------------


def _shared_candidate(world: ProposalsWorld, body: Any = None) -> Any:
    state = world.create_extension(body or extension_body(scope="shared", evidence_refs=TWO_BASES))
    decided, _ = world.decide(state)
    assert decided.adjudication == "shared_candidate"
    return state


def _register(world: ProposalsWorld, state: Any) -> Any:
    return world.extensions.register_candidate(
        REALM, state.record_id, actor="ontology-admin", command_id=world.command(), now=world.tick()
    )


def test_a_registered_candidate_is_authored_by_the_extensions_author(
    proposals: ProposalsWorld,
) -> None:
    from engine.ontology import review_blockers

    state = _shared_candidate(proposals)
    _register(proposals, state)
    module = proposals.knowledge.ontology.module(REALM, "permit-extensions")
    assert module is not None and module.head.author_id == AUTHOR
    assert "independent_review_required" in review_blockers(module, AUTHOR)
    assert review_blockers(module, "ontology-reviewer") == []


def test_a_draft_of_several_authors_is_not_registered(proposals: ProposalsWorld) -> None:
    state = proposals.create_extension(extension_body(scope="shared", evidence_refs=TWO_BASES))
    body = extension_body(scope="shared", evidence_refs=TWO_BASES,
                          expected_previous=e201_ref(state.head.ref))  # fmt: skip
    revised = proposals.extensions.revise(REALM, state.record_id, body, tenant_id=TENANT,
                                          actor="principal-coauthor", command_id="co-1",
                                          now=proposals.tick())  # fmt: skip
    assert revised.author_ids == {AUTHOR, "principal-coauthor"}
    proposals.decide(revised)
    found = refused(lambda: _register(proposals, revised))
    assert (found.kind, found.code) == ("conflict", "extension_authors_not_single")
    assert proposals.knowledge.ontology.module(REALM, "permit-extensions") is None


def test_a_later_versions_author_never_adjudicates_it(proposals: ProposalsWorld) -> None:
    """Every version's author is an author (``author_ids``), not only the first one's."""
    from tests.support.semantic_proposals import DECIDER

    state = proposals.create_extension()
    body = extension_body(expected_previous=e201_ref(state.head.ref))
    revised = proposals.extensions.revise(REALM, state.record_id, body, tenant_id=TENANT,
                                          actor=DECIDER, command_id="by-decider",
                                          now=proposals.tick())  # fmt: skip
    assert refused(lambda: proposals.decide(revised)).kind == "forbidden"
    assert proposals.extensions.require(REALM, TENANT, state.record_id).adjudication is None


def test_a_shared_candidate_revising_a_registered_module_is_handed_as_a_revision(
    proposals: ProposalsWorld,
) -> None:
    from tests.support.ontology import permits

    ontology = proposals.knowledge.ontology
    active = ontology.module(REALM, "permits")
    assert active is not None and active.lifecycle == "active"
    revision = permits()
    revision["version"] = "2"
    revision["parent_ref"] = active.head.ref.to_json()
    revision["compatibility_plan_ref"] = dict(revision["compatibility_plan_ref"],
                                              kind="CompatibleAddition")  # fmt: skip
    revision["type_signatures"].append(
        type_row("permit_status", "permit_status", definition="The operating status of a permit.")
    )
    state = _shared_candidate(proposals, extension_body(
        scope="shared", evidence_refs=TWO_BASES, proposed_signature=revision))  # fmt: skip
    record = _register(proposals, state)
    module = ontology.module(REALM, "permits")
    assert module is not None and len(module.versions) == 2
    assert module.head.ref == record.ref and module.head.author_id == AUTHOR
    assert module.active is not None and module.active.version.version == "1"


def test_a_decision_on_another_draft_of_the_tenant_is_refused(proposals: ProposalsWorld) -> None:
    here = proposals.create_extension()
    other = proposals.create_extension()
    request = extension_request(other, "approve", other.head.document()["evidence_refs"])
    found = refused(lambda: proposals.extensions.decide(
        REALM, here.record_id, request, tenant_id=TENANT, reviewer_id="principal-ontology-owner",
        permissions=frozenset({"engine.meaning.decide"}),
        authority={"id": "g", "version": "1", "kind": "GrantAuthority", "schema_version": "1",
                   "digest": "c" * 64},
        command_id="decide-other", now=proposals.tick(),
    ))  # fmt: skip
    assert (found.code, found.pointer) == ("target_differs", "/input/candidate_ref")
    assert proposals.extensions.require(REALM, TENANT, other.record_id).adjudication is None


def test_a_decision_on_a_candidate_of_another_kind_is_invalid(proposals: ProposalsWorld) -> None:
    from dataclasses import replace

    from engine.review_decisions import Locator
    from engine.semantic_proposals import SCHEMA_URI

    state = proposals.create_extension()
    request = extension_request(state, "approve", state.head.document()["evidence_refs"])
    c = request.candidate
    wrong = Locator(SCHEMA_URI["MappingProposal"], "MappingProposal", c.id, c.version, c.digest)
    found = refused(lambda: proposals.extensions.decide(
        REALM, state.record_id, replace(request, candidate=wrong), tenant_id=TENANT,
        reviewer_id="principal-ontology-owner", permissions=frozenset({"engine.meaning.decide"}),
        authority={"id": "g", "version": "1", "kind": "GrantAuthority", "schema_version": "1",
                   "digest": "c" * 64},
        command_id="decide-wrong-kind", now=proposals.tick(),
    ))  # fmt: skip
    assert (found.kind, found.code) == ("invalid", "target_wrong_kind")


def test_dependencies_and_nearest_refs_are_active_versions(proposals: ProposalsWorld) -> None:
    from engine.ontology import decode_module_version

    ontology = proposals.knowledge.ontology
    ontology.create(REALM, decode_module_version(signature("unreviewed-draft")), "someone",
                    "draft-1", proposals.tick())  # fmt: skip
    found = ontology.module(REALM, "unreviewed-draft")
    assert found is not None and found.lifecycle == "draft"
    draft = found.head.ref.to_json()
    depending = signature()
    depending["dependency_refs"] = [draft]
    refusal = refused(lambda: proposals.create_extension(
        extension_body(proposed_signature=depending)))  # fmt: skip
    assert refusal.code == "signature_invalid"
    nearest = refused(lambda: proposals.create_extension(
        extension_body(nearest_existing_refs=[draft])))  # fmt: skip
    assert (nearest.code, nearest.pointer) == ("nearest_not_registered", "/nearest_existing_refs/0")
    as_type = dict(draft, kind="OntologyType", id="unreviewed-draft/permit")
    assert (
        refused(
            lambda: proposals.create_extension(extension_body(nearest_existing_refs=[as_type]))
        ).code
        == "nearest_not_registered"
    )


def test_a_shared_extension_never_duplicates_a_served_type(proposals: ProposalsWorld) -> None:
    from tests.support.ontology import permits

    shadow = signature("permits-shadow")
    shadow["type_signatures"] = [permits()["type_signatures"][0]]  # the active ``permit`` type
    shared = extension_body(scope="shared", evidence_refs=TWO_BASES, proposed_signature=shadow)
    found = refused(lambda: proposals.create_extension(shared))
    assert (found.code, found.pointer) == (
        "duplicates_served_type", "/proposed_signature/type_signatures/0"
    )  # fmt: skip
    local = extension_body(proposed_signature=shadow)  # a source-local meaning stays local
    assert proposals.create_extension(local).lifecycle == "draft"
