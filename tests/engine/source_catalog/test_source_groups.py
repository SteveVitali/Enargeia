"""Source groups freeze exact membership and never union authority.

A group version is a frozen manifest: exact current member versions, their digest and when they
were checked. Resolving freezes the same members again with each member's eligibility now
(superseded, retired, absent) and never upgrades, drops or adds a member. A member kind without a
resolver (an acquisition stream before its owner lands) is refused, a selection expression is not
evaluated here, and nothing a group does reaches the policy registry: ``authority_union`` is always
false. C201 I11, §4; AC2; ADR-136.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.codec import owner_digest
from engine.source_catalog import CatalogRef, CatalogRefusal, MemberState, SourceCatalog
from tests.support.source_catalog import c201_ref, catalog_object, revision, source_group

T0 = datetime(2030, 1, 1, tzinfo=UTC)
REALM = "synthetic"
TENANT = "tenant-a"


class Spy:
    """A source-identity recorder that fails the test if anything reaches it."""

    def record_source_identity(self, *args: Any, **kwargs: Any) -> int:
        raise AssertionError("a group reached the policy registry")


def _world() -> tuple[SourceCatalog, Any, Any]:
    catalog = SourceCatalog()
    a = catalog.create_object(
        REALM, catalog_object("distribution", ["A"]), "alice", "c", T0, tenant_id=TENANT
    )
    b = catalog.create_object(
        REALM, catalog_object("data_service", ["B"]), "alice", "c", T0, tenant_id=TENANT
    )
    return catalog, a, b


def _group(catalog: SourceCatalog, *members: Any) -> Any:
    body = source_group([m.body()["ref"] for m in members])
    return catalog.create_group(REALM, body, "alice", "g", T0, tenant_id=TENANT)


def test_a_group_version_freezes_exact_members_and_their_digest() -> None:
    catalog, a, b = _world()
    group = _group(catalog, a, b)
    body = group.body()
    assert body["members"] == [a.body()["ref"], b.body()["ref"]]
    assert body["authority_union"] is False
    assert body["resolved_at"] == "2030-01-01T00:00:00Z"
    record = {
        "artifact": {"kind": "SourceGroupMembership", "id": group.ref.id},
        "members": body["members"],
    }
    assert body["membership_digest"] == {
        "algorithm": "sha256",
        "hex": owner_digest("logical-artifact/1", record).hex,
        "subject": "manifest",
    }
    assert group.members == (MemberState(a.ref, "current"), MemberState(b.ref, "current"))


def test_resolving_never_upgrades_a_member_and_reports_its_eligibility() -> None:
    """After A is revised and B retired, the frozen group still names A@1 and B@1; resolving
    reports A superseded and B retired, with the same membership digest."""
    catalog, a, b = _world()
    group = _group(catalog, a, b)
    catalog.revise_object(REALM, a.ref.id, revision(a.body()), "bob", "r", T0, tenant_id=TENANT)
    catalog.retire_object(
        REALM, b.ref.id, b.ref, ({"id": "basis"},), "bob", "r", T0, tenant_id=TENANT
    )
    resolved = catalog.resolve_group(
        REALM, group.ref.id, group.ref, (), "carol", "x", T0, tenant_id=TENANT
    )
    assert resolved.body()["members"] == group.body()["members"]
    assert resolved.body()["membership_digest"] == group.body()["membership_digest"]
    assert resolved.members == (MemberState(a.ref, "superseded"), MemberState(b.ref, "retired"))
    assert resolved.ref.version == "2"
    state = catalog.record(REALM, group.ref.id)
    assert state is not None and [e.action for e in state.events] == ["create", "resolve_members"]


@pytest.mark.parametrize(
    ("member", "code"),
    [
        pytest.param(c201_ref("acquisition_stream", "s-1", "1"), "member_kind_unavailable",
                     id="unlanded-kind"),
        pytest.param(c201_ref("source_group", "g-1", "1"), "member_kind_unavailable",
                     id="nested-group"),
        pytest.param(c201_ref("dataset", "absent", "1"), "member_absent", id="absent"),
    ],
)  # fmt: skip
def test_a_member_must_be_an_exact_current_version_of_a_resolvable_kind(
    member: dict[str, Any], code: str
) -> None:
    catalog, _, _ = _world()
    with pytest.raises(CatalogRefusal) as raised:
        catalog.create_group(REALM, source_group([member]), "alice", "g", T0, tenant_id=TENANT)
    assert [(p.pointer, p.code) for p in raised.value.problems] == [("/members/0", code)]
    assert catalog.groups(REALM, tenant_id=TENANT) == ()


def test_a_superseded_or_duplicated_member_is_refused_on_record() -> None:
    catalog, a, b = _world()
    catalog.revise_object(REALM, a.ref.id, revision(a.body()), "bob", "r", T0, tenant_id=TENANT)
    with pytest.raises(CatalogRefusal) as raised:
        catalog.create_group(
            REALM,
            source_group([a.body()["ref"], b.body()["ref"], b.body()["ref"]]),
            "x",
            "g",
            T0,
            tenant_id=TENANT,
        )
    assert {(p.pointer, p.code) for p in raised.value.problems} == {
        ("/members/0", "member_superseded"),
        ("/members/2", "member_duplicate"),
    }


def test_a_selection_expression_is_not_evaluated_here() -> None:
    catalog, a, _ = _world()
    body = source_group([a.body()["ref"]])
    body["selection_expression_ref"] = c201_ref("FilterDraft", "f-1", "1")
    with pytest.raises(CatalogRefusal) as raised:
        catalog.create_group(REALM, body, "alice", "g", T0, tenant_id=TENANT)
    assert ("/selection_expression_ref", "selection_expression_unavailable") in {
        (p.pointer, p.code) for p in raised.value.problems
    }


def test_a_registered_member_kind_is_resolved_by_its_owner_only() -> None:
    catalog, _, _ = _world()
    stream = c201_ref("acquisition_stream", "s-1", "1")
    seen: list[tuple[str | None, CatalogRef]] = []

    def resolver(realm: str, tenant_id: str | None, ref: CatalogRef) -> str:
        seen.append((tenant_id, ref))
        return "current"

    catalog.register_member_kind("acquisition_stream", resolver)
    group = catalog.create_group(REALM, source_group([stream]), "alice", "g", T0, tenant_id=TENANT)
    assert group.members[0].state == "current" and seen == [(TENANT, CatalogRef.of(stream))]
    with pytest.raises(ValueError):
        catalog.register_member_kind("acquisition_stream", resolver)
    with pytest.raises(ValueError):
        catalog.register_member_kind("dataset", resolver)


def test_a_group_revision_names_its_head_and_a_retired_group_is_final() -> None:
    catalog, a, b = _world()
    group = _group(catalog, a)
    revised = catalog.revise_group(
        REALM,
        group.ref.id,
        {**group.body(), "members": [b.body()["ref"]]},
        "bob",
        "r",
        T0,
        tenant_id=TENANT,
    )
    assert revised.body()["members"] == [b.body()["ref"]]
    with pytest.raises(CatalogRefusal, match="expected_prior_stale"):
        catalog.revise_group(REALM, group.ref.id, group.body(), "bob", "r", T0, tenant_id=TENANT)
    with pytest.raises(CatalogRefusal, match="target_not_head"):
        catalog.retire_group(
            REALM, group.ref.id, group.ref, ({"id": "b"},), "bob", "r", T0, tenant_id=TENANT
        )
    catalog.retire_group(
        REALM, group.ref.id, revised.ref, ({"id": "b"},), "bob", "r", T0, tenant_id=TENANT
    )
    with pytest.raises(CatalogRefusal, match="record_retired"):
        catalog.resolve_group(
            REALM, group.ref.id, revised.ref, (), "bob", "r", T0, tenant_id=TENANT
        )
    state = catalog.record(REALM, group.ref.id)
    assert state is not None and len(state.versions) == 2 and state.events[-1].action == "retire"


def test_group_and_object_identifiers_are_not_interchangeable() -> None:
    catalog, a, _ = _world()
    group = _group(catalog, a)
    with pytest.raises(CatalogRefusal, match="source_group_absent"):
        catalog.resolve_group(REALM, a.ref.id, a.ref, (), "x", "r", T0, tenant_id=TENANT)
    with pytest.raises(CatalogRefusal, match="catalog_object_absent"):
        catalog.retire_object(
            REALM, group.ref.id, group.ref, ({"id": "b"},), "x", "r", T0, tenant_id=TENANT
        )


def test_nothing_a_group_does_reaches_the_policy_registry() -> None:
    """No union grant: groups record no source identity, hold or permission; binding a group
    as a source is refused."""
    catalog, a, b = _world()
    group = _group(catalog, a, b)
    catalog.resolve_group(REALM, group.ref.id, group.ref, (), "carol", "x", T0, tenant_id=TENANT)
    with pytest.raises(CatalogRefusal, match="catalog_object_absent"):
        catalog.bind_source(REALM, group.ref.id, "R1", Spy(), actor="collector", now=T0)
    assert catalog.dependents(REALM, a.ref.id, tenant_id=TENANT) == (
        catalog.groups(REALM, tenant_id=TENANT)[0].head.ref,
    )
