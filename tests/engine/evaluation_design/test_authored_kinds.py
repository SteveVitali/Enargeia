"""The six closed authored kinds: server identity, ``expected_previous`` compare-and-set on the
only mutable head, unique version labels, immutable history and tenant privacy."""

from __future__ import annotations

from engine.evaluation_design import AUTHORED_KINDS, MANIFEST_KIND, STRATA_KIND, same
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import OTHER, REALM, DesignWorld, manifest_body, strata_body


def test_a_created_artifact_has_a_server_identity_and_its_body_as_written(
    world: DesignWorld,
) -> None:
    state = world.author(MANIFEST_KIND, manifest_body())
    assert state.record_id.startswith("opportunity-manifest-")
    assert state.head.ref["kind"] == MANIFEST_KIND
    assert state.head.ref["version"] == "1"
    assert state.head.body() == manifest_body()
    assert [e.action for e in state.events] == ["created"]
    again = world.author(MANIFEST_KIND, manifest_body())
    assert again.record_id != state.record_id


def test_a_revision_names_the_current_head_and_keeps_the_earlier_version(
    world: DesignWorld,
) -> None:
    first = world.author(STRATA_KIND, strata_body())
    revised = world.author(
        STRATA_KIND, strata_body(version="2", expected_previous=world.ref_of(first))
    )
    assert revised.record_id == first.record_id
    assert [v.version for v in revised.versions] == ["1", "2"]
    assert same(revised.versions[0].ref, first.head.ref)
    assert revised.versions[0].body() == strata_body()
    assert same(revised.head.previous, first.head.ref)


def test_a_stale_expected_previous_is_a_conflict_and_records_nothing(world: DesignWorld) -> None:
    first = world.author(STRATA_KIND, strata_body())
    world.author(STRATA_KIND, strata_body(version="2", expected_previous=world.ref_of(first)))
    stale = refusal(
        lambda: world.author(
            STRATA_KIND, strata_body(version="3", expected_previous=world.ref_of(first))
        )
    )
    assert (stale.kind, stale.code, stale.pointer) == (
        "conflict",
        "expected_previous_stale",
        "/expected_previous",
    )
    state = world.designs.record(REALM, first.record_id, tenant_id=world.tenant)
    assert state is not None and [v.version for v in state.versions] == ["1", "2"]


def test_a_reused_version_label_is_refused(world: DesignWorld) -> None:
    first = world.author(STRATA_KIND, strata_body())
    reused = refusal(
        lambda: world.author(
            STRATA_KIND, strata_body(version="1", expected_previous=world.ref_of(first))
        )
    )
    assert (reused.kind, reused.code) == ("conflict", "version_exists")


def test_an_expected_previous_of_another_kind_or_unknown_is_absent(world: DesignWorld) -> None:
    manifest = world.author(MANIFEST_KIND, manifest_body())
    wrong_kind = refusal(
        lambda: world.author(STRATA_KIND, strata_body(expected_previous=world.ref_of(manifest)))
    )
    assert (wrong_kind.kind, wrong_kind.code) == ("absent", "expected_previous_absent")


def test_another_tenant_neither_sees_nor_revises_an_artifact(world: DesignWorld) -> None:
    first = world.author(STRATA_KIND, strata_body())
    world.tenant = OTHER
    assert world.designs.record(REALM, first.record_id, tenant_id=OTHER) is None
    assert world.designs.records(REALM, STRATA_KIND, tenant_id=OTHER) == ()
    hidden = refusal(
        lambda: world.author(
            STRATA_KIND, strata_body(version="2", expected_previous=world.ref_of(first))
        )
    )
    assert hidden.kind == "absent"


def test_only_the_six_closed_kinds_are_authored(world: DesignWorld) -> None:
    assert len(AUTHORED_KINDS) == 6
    other = refusal(lambda: world.author("FrameDraft", {}))
    assert other.code == "kind_not_owned"
