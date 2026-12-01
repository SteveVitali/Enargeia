"""Module versions are immutable and move only through the guarded lifecycle.

draft -> reviewed (an independent reviewer, the published rubric, the exact computed impact) ->
active (an activator who is not the author, citing exactly the approving review; dependencies
active; no held family; a breaking change declared) <-> suspended; any state -> retired (final).
Every refusal happens before any change. ONT-C01; REQ-P2-ONT-0002 (AC4); ADR-122 §3.
"""

from __future__ import annotations

import pytest

from engine.ontology import (
    REVIEW_RUBRIC,
    ContractRef,
    OntologyRegistry,
    RegistryRefusal,
    activation_target,
    decode_module_version,
    impact,
)
from tests.engine.ontology.support import (
    AUTHOR,
    OPERATOR,
    REALM,
    REVIEWER,
    activate,
    activated,
    approve,
    at,
    registered,
    state,
)
from tests.support.ontology import organizations, permits, predicate_row, ref, type_ref, type_row


def _refusal(call, *args):
    with pytest.raises(RegistryRefusal) as refused:
        call(*args)
    return refused.value.kind, refused.value.code


def _revision(registry, version, **changes):
    head = state(registry, "permits").head
    return permits(version, parent=head.ref.to_json(), **changes)


def _compatible(registry, version):
    document = _revision(registry, version, plan=ref("CompatibleAddition", f"add-{version}"))
    document["predicate_signatures"].append(
        predicate_row(f"issued_{version}", type_ref("permits", "permit"), literal="temporal")
    )
    return document


def test_the_whole_lifecycle_keeps_every_version_and_event():
    registry = OntologyRegistry()
    first = activated(registry, permits())
    assert state(registry, "permits").active == first
    second = registered(registry, _compatible(registry, "2"), seconds=30)
    current = state(registry, "permits")
    assert current.lifecycle == "draft" and current.active == first  # v1 keeps serving
    approve(registry, "permits")
    activate(registry, "permits")
    current = state(registry, "permits")
    assert current.active == second
    assert current.state_of(first) == "superseded"
    suspended_ref = current.active.ref
    registry.suspend(
        REALM,
        "permits",
        suspended_ref,
        OPERATOR,
        (REVIEW_RUBRIC, impact(current, current.active, "suspend")[0]),
        "s",
        at(40),
    )
    assert state(registry, "permits").lifecycle == "suspended"
    activate(registry, "permits")  # reactivation of the suspended version
    assert state(registry, "permits").active == second
    current = state(registry, "permits")
    registry.retire(
        REALM,
        "permits",
        current.head.ref,
        OPERATOR,
        (REVIEW_RUBRIC, impact(current, current.head, "retire")[0]),
        "r",
        at(50),
    )
    final = state(registry, "permits")
    assert set(final.states.values()) == {"retired"}
    assert [v.version.version for v in final.versions] == ["1", "2"]
    assert [e.action for e in final.events] == [
        "created",
        "review: approve",
        "activate",
        "revised",
        "review: approve",
        "activate",
        "suspend",
        "activate",
        "retire",
    ]
    assert [e.sequence for e in final.events] == list(range(9))


def test_a_registered_version_is_immutable_and_its_document_exact():
    registry = OntologyRegistry()
    record = registered(registry, permits())
    copy = record.version.document()
    copy["module_id"] = "changed"
    assert state(registry, "permits").head.version.document() == permits()
    assert state(registry, "permits").head.digest == record.digest


def test_a_module_id_is_created_once_and_a_revision_names_the_exact_head():
    registry = OntologyRegistry()
    registered(registry, permits())
    assert _refusal(registered, registry, permits()) == ("conflict", "module_exists")
    stale = permits(
        "2",
        parent=ref("OntologyVersion", "permits", "1", "0" * 64),
        plan=ref("CompatibleAddition", "c"),
    )
    assert _refusal(registered, registry, stale) == ("conflict", "head_differs")
    again = _revision(registry, "1", plan=ref("CompatibleAddition", "c"))
    assert _refusal(registered, registry, again) == ("conflict", "version_exists")
    orphan = decode_module_version(permits("9", parent=ref("OntologyVersion", "zoning", "1")))
    assert _refusal(registry.revise, REALM, "zoning", orphan, AUTHOR, "c", at(1)) == (
        "absent",
        "module_absent",
    )
    other = decode_module_version(_revision(registry, "2", plan=ref("CompatibleAddition", "c")))
    assert _refusal(registry.revise, REALM, "organizations", other, AUTHOR, "c", at(1)) == (
        "absent",
        "module_absent",
    )
    assert len(state(registry, "permits").versions) == 1


def test_a_first_version_has_no_parent_and_declares_itself_initial():
    registry = OntologyRegistry()
    with_parent = decode_module_version(
        permits(parent=ref("OntologyVersion", "permits", "0", "0" * 64))
    )
    assert _refusal(registry.create, REALM, with_parent, AUTHOR, "c", at(1)) == (
        "invalid",
        "parent_not_allowed",
    )
    compatible = permits(plan=ref("CompatibleAddition", "c"))
    assert _refusal(registered, registry, compatible) == ("invalid", "initial_declaration")
    assert registry.module(REALM, "permits") is None


def test_the_author_can_neither_review_nor_activate_their_own_version():
    registry = OntologyRegistry()
    registered(registry, permits())
    assert _refusal(approve, registry, "permits", AUTHOR) == (
        "forbidden",
        "independent_review_required",
    )
    approve(registry, "permits")
    assert _refusal(activate, registry, "permits", AUTHOR) == (
        "forbidden",
        "independent_activation_required",
    )
    assert state(registry, "permits").active is None


def test_activation_needs_the_approval_in_force_cited_exactly():
    registry = OntologyRegistry()
    registered(registry, permits())
    assert _refusal(activate, registry, "permits") == ("conflict", "review_required")
    approve(registry, "permits")
    approve(registry, "permits", decision="request_changes")
    assert state(registry, "permits").lifecycle == "draft"
    assert _refusal(activate, registry, "permits") == ("conflict", "review_required")
    approve(registry, "permits")
    current = state(registry, "permits")
    target = activation_target(current)
    impact_ref, _ = impact(current, target, "activate")
    stale_review = ContractRef(
        REVIEW_RUBRIC.schema_uri, "OntologyReview", "review-1", "1", "0" * 64
    )
    assert _refusal(
        registry.activate,
        REALM,
        "permits",
        target.ref,
        OPERATOR,
        (REVIEW_RUBRIC, impact_ref, (stale_review,)),
        "a",
        at(9),
    ) == ("conflict", "review_differs")


@pytest.mark.parametrize("cited", ["rubric", "impact"])
def test_a_review_cites_the_published_rubric_and_the_exact_impact(cited):
    registry = OntologyRegistry()
    registered(registry, permits())
    current = state(registry, "permits")
    impact_ref, _ = impact(current, current.head, "activate")
    other = ContractRef(REVIEW_RUBRIC.schema_uri, "OntologyImpact", "other", "1", "1" * 64)
    evidence = (other, impact_ref) if cited == "rubric" else (REVIEW_RUBRIC, other)
    assert _refusal(
        registry.review,
        REALM,
        "permits",
        current.head.ref,
        "approve",
        REVIEWER,
        (*evidence, (), ()),
        "r",
        at(1),
    ) == ("conflict", f"{cited}_differs")
    assert state(registry, "permits").reviews == ()


def test_activation_needs_every_dependency_active():
    registry = OntologyRegistry()
    orgs = registered(registry, organizations())
    party = type_ref("organizations", "party", ("1", orgs.digest))
    document = permits(dependencies=(orgs.ref.to_json(),))
    document["predicate_signatures"].append(
        predicate_row("applicant", type_ref("permits", "permit"), object_type=party)
    )
    registered(registry, document)
    approve(registry, "permits")
    assert _refusal(activate, registry, "permits") == ("conflict", "dependency_not_active")
    approve(registry, "organizations")
    activate(registry, "organizations")
    activate(registry, "permits")
    assert state(registry, "permits").lifecycle == "active"


def test_a_breaking_change_is_declared_or_refused():
    """A grain change (permit row -> revision grain) is breaking: refused unless the revision
    carries an exact BreakingMigration; with one it registers and activates explicitly."""
    registry = OntologyRegistry()
    activated(registry, permits())
    silent = _revision(registry, "2", plan=ref("CompatibleAddition", "c"))
    silent["type_signatures"][0] = type_row("permit", "permit_revision")
    assert _refusal(registered, registry, silent) == ("invalid", "undeclared_breaking_change")
    declared = _revision(registry, "2", plan=ref("BreakingMigration", "permit-grain", "1"))
    declared["type_signatures"][0] = type_row("permit", "permit_revision")
    registered(registry, declared)
    approve(registry, "permits")
    current = state(registry, "permits")
    _, compatibility = impact(current, current.head, "activate")
    assert compatibility.classification == "breaking"
    assert [c.change for c in compatibility.changes] == ["grain_changed"]
    activate(registry, "permits")
    assert state(registry, "permits").active.version.version == "2"


def test_suspend_and_retire_name_their_exact_targets():
    registry = OntologyRegistry()
    registered(registry, permits())
    current = state(registry, "permits")
    suspend_impact = ContractRef(REVIEW_RUBRIC.schema_uri, "OntologyImpact", "x", "1", "2" * 64)
    assert _refusal(
        registry.suspend,
        REALM,
        "permits",
        current.head.ref,
        OPERATOR,
        (REVIEW_RUBRIC, suspend_impact),
        "s",
        at(1),
    ) == ("conflict", "no_active_version")
    retire_impact, _ = impact(current, current.head, "retire")
    registry.retire(
        REALM, "permits", current.head.ref, OPERATOR, (REVIEW_RUBRIC, retire_impact), "r", at(2)
    )
    assert _refusal(
        registered, registry, _revision(registry, "2", plan=ref("CompatibleAddition", "c"))
    ) == ("conflict", "module_retired")
    assert _refusal(approve, registry, "permits") == ("conflict", "module_retired")
    assert _refusal(activate, registry, "permits") == ("conflict", "module_retired")


def test_realms_are_separate_registries():
    registry = OntologyRegistry()
    registered(registry, permits())
    assert registry.module("evaluation", "permits") is None
    assert registry.modules("evaluation") == ()


def test_a_reviewed_revision_supersedes_a_suspended_version_against_it():
    """With v1 suspended, a reviewed v2 is the activation target, compared with v1 (the version
    consumers were last served): a breaking v2 needs its declaration, and activating it
    supersedes v1 rather than leaving two serving versions."""
    registry = OntologyRegistry()
    first = activated(registry, permits())
    current = state(registry, "permits")
    registry.suspend(
        REALM,
        "permits",
        current.active.ref,
        OPERATOR,
        (REVIEW_RUBRIC, impact(current, current.active, "suspend")[0]),
        "s",
        at(30),
    )
    silent = _revision(registry, "2", plan=ref("CompatibleAddition", "c"))
    silent["type_signatures"][0] = type_row("permit", "permit_revision")
    assert _refusal(registered, registry, silent) == ("invalid", "undeclared_breaking_change")
    registered(registry, _compatible(registry, "2"), seconds=31)
    approve(registry, "permits")
    current = state(registry, "permits")
    assert activation_target(current).version.version == "2"
    _, compatibility = impact(current, current.head, "activate")
    assert compatibility.classification == "compatible"
    activate(registry, "permits")
    final = state(registry, "permits")
    assert final.state_of(first) == "superseded"
    assert final.active.version.version == "2"
    assert [
        v.version.version for v in final.versions if final.state_of(v) in ("active", "suspended")
    ] == ["2"]
