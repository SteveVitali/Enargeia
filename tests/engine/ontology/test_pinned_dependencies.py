"""A dependency's successor never changes what its active dependents pin.

An active module that pins another module's exact version keeps answering through that version:
a compatible successor of the dependency activates and supersedes it, and the superseded version
stays resolvable for the dependents that pin it (only through their predicates); a breaking
successor is refused (``dependents_active``) while any active module pins the version it would
supersede. Charter §4.1 row 3, B201 §7 ONT-C01 ("a new compatible module leaves existing answers
intact; an incompatible change cannot silently activate"); REQ-P2-ONT-0001/0002; ADR-124 §1.
"""

from __future__ import annotations

import pytest

from engine.ontology import (
    CANONICAL,
    REFUSED,
    OntologyRegistry,
    RegistryRefusal,
    check_proposal,
)
from tests.engine.ontology.support import (
    OPERATOR,
    REALM,
    activate,
    activated,
    approve,
    entity,
    registered,
    relation_proposal,
    state,
)
from tests.support.ontology import (
    c202_structure,
    module_document,
    organizations,
    permits,
    predicate_row,
    ref,
    type_ref,
    type_row,
)


def _dependent(registry):
    """A module ``sites`` whose predicate's object type is organizations/party at the exact
    active organizations v1 (a declared dependency)."""
    org = state(registry, "organizations").active
    dep = org.ref.to_json()
    party = type_ref("organizations", "party", (org.version.version, org.digest))
    return module_document(
        "sites",
        "1",
        ("H2",),
        [type_row("site", "site")],
        [predicate_row("operated_by", type_ref("sites", "site"), object_type=party)],
        dependencies=(dep,),
    )


def _org_revision(registry, version, *, breaking=False):
    head = state(registry, "organizations").head
    if breaking:
        doc = organizations(
            version,
            parent=head.ref.to_json(),
            plan=ref("BreakingMigration", f"org-{version}", "1"),
        )
        doc["type_signatures"] = [t for t in doc["type_signatures"] if t["type_id"] != "party"]
        doc["predicate_signatures"] = []
        return doc
    doc = organizations(
        version, parent=head.ref.to_json(), plan=ref("CompatibleAddition", f"org-{version}")
    )
    doc["type_signatures"].append(type_row("branch", "branch"))
    return doc


def _checker(registry):
    def check(proposal):
        return check_proposal(
            proposal,
            lambda i, v: registry.resolve_predicate(REALM, i, v),
            lambda i, v: registry.resolve_type(REALM, i, v),
            c202_structure,
        )

    return check


def _operated_by():
    return relation_proposal(
        entity("site-1", "sites/site", "site"),
        ("sites/operated_by", "1"),
        entity("party-1", "organizations/party", "source_party"),
        "site",
    )


@pytest.mark.parametrize("breaking", [False, True])
def test_P01_a_dependency_successor_never_strands_an_active_dependent(breaking):
    """Audit P01: activating a new organizations version superseded v1 without any dependents
    check, so the active ``sites`` module's object type stopped resolving. Now a compatible
    successor activates and sites keeps answering through the v1 it pins; a breaking successor is
    refused while sites pins v1."""
    registry = OntologyRegistry()
    activated(registry, organizations())
    org_v1 = state(registry, "organizations").active
    activated(registry, _dependent(registry))
    assert registry.dependents(REALM, "organizations") == ("sites",)
    check = _checker(registry)
    assert check(_operated_by()).outcome == CANONICAL
    registered(registry, _org_revision(registry, "2", breaking=breaking), seconds=40)
    approve(registry, "organizations")
    if breaking:
        with pytest.raises(RegistryRefusal) as refused:
            activate(registry, "organizations")
        assert (refused.value.kind, refused.value.code) == ("conflict", "dependents_active")
        assert state(registry, "organizations").active == org_v1  # nothing changed
        assert registry.is_active(REALM, org_v1.ref)
    else:
        activate(registry, "organizations")
        assert state(registry, "organizations").active.version.version == "2"
        assert not registry.is_active(REALM, org_v1.ref)
        assert registry.is_pinned(REALM, org_v1.ref) and registry.is_served(REALM, org_v1.ref)
    sites = state(registry, "sites").active
    assert sites is not None and sites.version.dependency_refs[0] == org_v1.ref
    # The dependent's object type still resolves for its predicate: its answers are intact.
    resolved = registry.resolve_predicate(REALM, "sites/operated_by", "1")
    assert resolved is not None and ("organizations/party", "1") in resolved.pinned_types
    assert check(_operated_by()).outcome == CANONICAL
    if not breaking:
        # Only for the dependent: on its own the superseded version types nothing canonical.
        assert registry.resolve_type(REALM, "organizations/party", "1") is None


def _inspections(dep_ref, version="1", **kw):
    return module_document(
        "inspections",
        version,
        ("H5",),
        [type_row("visit", "visit")],
        [
            predicate_row(
                "visit_permit",
                type_ref("inspections", "visit"),
                object_type=type_ref("permits", "permit", (dep_ref["version"], dep_ref["digest"])),
            )
        ],
        dependencies=(dep_ref,),
        **kw,
    )


def _visit_proposal():
    return relation_proposal(
        entity("visit-1", "inspections/visit", "visit"),
        ("inspections/visit_permit", "1"),
        entity("permit-0007", "permits/permit", "permit"),
        "visit",
    )


def test_p2_a_breaking_successor_is_refused_while_a_dependent_pins_the_version():
    """Review p2: a breaking successor of permits activated and superseded permits@1 while the
    active inspections module pinned it (suspension was refused, activation was not). Now the
    activation is refused like the suspension, before any change."""
    reg = OntologyRegistry()
    a1 = activated(reg, permits())
    dep = a1.ref.to_json()
    activated(reg, _inspections(dep))
    with pytest.raises(RegistryRefusal) as refused:
        reg.suspend(REALM, "permits", a1.ref, "principal-operator",
                    (None, None), "x", None)  # evidence never reached  # fmt: skip
    assert refused.value.code == "dependents_active"
    doc2 = permits("2", parent=a1.ref.to_json(),
                   plan=ref("BreakingMigration", "permits-2", "1", "d" * 64))  # fmt: skip
    doc2["type_signatures"][0]["identity_policy_ref"] = ref("IdentityPolicy", "permit_v2")
    registered(reg, doc2, author="principal-author", seconds=30)
    approve(reg, "permits")
    with pytest.raises(RegistryRefusal) as breaking:
        activate(reg, "permits")
    assert (breaking.value.kind, breaking.value.code) == ("conflict", "dependents_active")
    a = state(reg, "permits")
    assert a.state_of(a.versions[0]) == "active" and a.state_of(a.versions[1]) == "reviewed"
    assert state(reg, "inspections").lifecycle == "active"
    assert reg.is_active(REALM, a1.ref)
    assert reg.dependents(REALM, "permits") == ("inspections",)


def test_p6_a_compatible_dependency_successor_leaves_dependent_answers_canonical():
    """Review p6: a compatible addition to permits (one new type, declared CompatibleAddition)
    turned the inspections module's existing answer refused. It now stays canonical."""
    reg = OntologyRegistry()
    a1 = activated(reg, permits())
    activated(reg, _inspections(a1.ref.to_json()))
    check = _checker(reg)
    before = check(_visit_proposal())
    assert before.outcome == CANONICAL, before.problems
    doc2 = permits("2", parent=a1.ref.to_json(), plan=ref("CompatibleAddition", "permits-2"))
    doc2["type_signatures"].append(type_row("permit_address", "permit_address"))
    registered(reg, doc2, author="principal-author", seconds=30)
    approve(reg, "permits")
    activate(reg, "permits")
    assert state(reg, "permits").active.version.version == "2"
    after = check(_visit_proposal())
    assert after.outcome == CANONICAL, after.problems
    assert after == before  # the existing answer is intact, exactly


def test_a_superseded_version_answers_nothing_outside_its_pinning_dependents():
    """The pinned version serves only its dependents' predicates: its own predicates are
    inactive, and once no active module pins it, it is neither pinned nor served."""
    reg = OntologyRegistry()
    a1 = activated(reg, permits())
    inspections = activated(reg, _inspections(a1.ref.to_json()))
    doc2 = permits("2", parent=a1.ref.to_json(), plan=ref("CompatibleAddition", "permits-2"))
    doc2["type_signatures"].append(type_row("permit_address", "permit_address"))
    registered(reg, doc2, author="principal-author", seconds=30)
    approve(reg, "permits")
    activate(reg, "permits")
    old = relation_proposal(
        entity("revision-1", "permits/permit_revision", "permit_revision"),
        ("permits/revision_of", "1"),
        entity("permit-0007", "permits/permit", "permit"),
        "permit_revision",
    )
    result = _checker(reg)(old)
    assert result.outcome == REFUSED
    assert any(p.code == "module_not_active" for p in result.problems)
    # Suspending the only dependent ends the pin.
    current = state(reg, "inspections")
    from engine.ontology import REVIEW_RUBRIC, impact

    reg.suspend(REALM, "inspections", inspections.ref, OPERATOR,
                (REVIEW_RUBRIC, impact(current, current.active, "suspend")[0]),
                "suspend-1", current.active.recorded_at)  # fmt: skip
    assert not reg.is_pinned(REALM, a1.ref) and not reg.is_served(REALM, a1.ref)
    assert _checker(reg)(_visit_proposal()).outcome == REFUSED


def test_a_changed_dependency_set_is_a_breaking_change():
    """Moving a dependent to another exact dependency version changes its meaning: it needs a
    ``BreakingMigration`` declaration."""
    reg = OntologyRegistry()
    activated(reg, organizations())
    sites = activated(reg, _dependent(reg))
    registered(reg, _org_revision(reg, "2"), seconds=40)
    approve(reg, "organizations")
    activate(reg, "organizations")
    org_v2 = state(reg, "organizations").active
    party = type_ref("organizations", "party", (org_v2.version.version, org_v2.digest))
    moved = module_document(
        "sites",
        "2",
        ("H2",),
        [type_row("site", "site")],
        [predicate_row("operated_by", type_ref("sites", "site"), object_type=party)],
        parent=sites.ref.to_json(),
        dependencies=(org_v2.ref.to_json(),),
        plan=ref("CompatibleAddition", "sites-2"),
    )
    with pytest.raises(RegistryRefusal) as refused:
        registered(reg, moved, seconds=50)
    assert refused.value.code == "undeclared_breaking_change"
    moved["compatibility_plan_ref"] = ref("BreakingMigration", "sites-2", "1")
    assert registered(reg, moved, seconds=50).version.version == "2"


def test_a_retired_version_cannot_be_depended_on():
    """A dependency must name a registered, unretired exact version (review mutant
    ``retired-not-dependable``)."""
    reg = OntologyRegistry()
    a1 = activated(reg, permits())
    current = state(reg, "permits")
    from engine.ontology import REVIEW_RUBRIC, impact

    reg.retire(REALM, "permits", a1.ref, OPERATOR,
               (REVIEW_RUBRIC, impact(current, current.head, "retire")[0]),
               "retire-1", a1.recorded_at)  # fmt: skip
    with pytest.raises(RegistryRefusal) as refused:
        registered(reg, _inspections(a1.ref.to_json()))
    assert refused.value.code == "dependency_unregistered"


def test_a_dependency_added_with_no_other_change_is_breaking():
    """Only the dependency set changes (no type or predicate moves): still a meaning change that
    needs a ``BreakingMigration`` (kills the ``dependency-set-breaking`` mutant; the moved
    dependency above is refused through its changed endpoint too, so it cannot tell)."""
    reg = OntologyRegistry()
    p1 = activated(reg, permits())
    o1 = activated(reg, organizations())
    added = organizations(
        "2",
        parent=o1.ref.to_json(),
        dependencies=(p1.ref.to_json(),),
        plan=ref("CompatibleAddition", "org-2"),
    )
    with pytest.raises(RegistryRefusal) as refused:
        registered(reg, added, seconds=40)
    assert refused.value.code == "undeclared_breaking_change"
    added["compatibility_plan_ref"] = ref("BreakingMigration", "org-2", "1")
    assert registered(reg, added, seconds=40).version.version == "2"
