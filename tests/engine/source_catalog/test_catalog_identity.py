"""Catalog identities stay distinct across equal names, URLs, native identifiers and bytes.

The catalog assigns each publisher, publishing system (deployment), catalog, catalog entry,
dataset, distribution and data service an opaque identifier of its own: two submissions that are
byte-for-byte equal become two objects, and no identifier is derived from a name, URL or digest.
A version's identity is the codec's ``logical-artifact/1`` digest of the recorded document
without its ``ref``. A revision names the exact head; kind, readiness and health are not changed
here; a retirement appends a version and keeps every earlier one. C201 I02, §4; AC1; ADR-136.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.codec import owner_digest
from engine.source_catalog import (
    CATALOG_OBJECT_SCHEMA,
    OBJECT_KINDS,
    CatalogRef,
    CatalogRefusal,
    SourceCatalog,
)
from tests.support.source_catalog import (
    c201_ref,
    catalog_object,
    native,
    revision,
    source_group,
)

T0 = datetime(2030, 1, 1, tzinfo=UTC)
REALM = "synthetic"
TENANT = "tenant-a"
URL = "https://data.example.invalid/permits"


def _create(catalog: SourceCatalog, body: dict[str, Any], actor: str = "alice") -> Any:
    return catalog.create_object(REALM, body, actor, "cmd", T0, tenant_id=TENANT)


@pytest.mark.parametrize("kind", OBJECT_KINDS)
def test_equal_bytes_never_collapse_two_objects(kind: str) -> None:
    """The same submission twice is two objects with different identifiers and digests."""
    catalog = SourceCatalog()
    body = catalog_object(kind, [URL], identities=[native("portal", "abcd-1234")])
    first, second = _create(catalog, body), _create(catalog, body)
    assert first.ref.id != second.ref.id and first.ref.digest != second.ref.digest
    assert {s.record_id for s in catalog.objects(REALM)} == {first.ref.id, second.ref.id}


def test_identifiers_are_never_derived_from_names_urls_or_digests() -> None:
    catalog = SourceCatalog()
    version = _create(catalog, catalog_object("distribution", [URL, "Permits"]))
    for derived in (URL, "Permits", "permits", "data.example.invalid", version.ref.digest[:12]):
        assert derived not in version.ref.id


def test_distinct_kinds_with_equal_names_stay_distinct_records() -> None:
    """A publisher, its deployment, a dataset and its distribution sharing one name and URL are
    four records of four kinds; equality of names is never a relation."""
    catalog = SourceCatalog()
    made = [_create(catalog, catalog_object(k, [URL])) for k in OBJECT_KINDS]
    assert len({v.ref.id for v in made}) == len(OBJECT_KINDS)
    assert [v.ref.kind for v in made] == list(OBJECT_KINDS)
    assert all(catalog.dependents(REALM, v.ref.id, tenant_id=TENANT) == () for v in made)


def test_a_version_identity_is_logical_artifact_over_the_document_without_its_ref() -> None:
    version = _create(SourceCatalog(), catalog_object())
    body = version.body()
    record = {
        "artifact": {"kind": "dataset", "id": version.ref.id, "version": "1"},
        "schema_uri": CATALOG_OBJECT_SCHEMA,
        "document": {k: v for k, v in body.items() if k != "ref"},
    }
    assert owner_digest("logical-artifact/1", record).hex == version.ref.digest
    assert body["ref"] == version.ref.document()
    assert body["ref"]["digest"]["subject"] == "selected_projection"


def test_server_owned_members_are_recorded_by_the_server() -> None:
    """The envelope identity, schema version, time and producer and the ref are the server's;
    the client's retention class, inputs and every descriptive member are kept as submitted."""
    submitted = catalog_object()
    version = _create(SourceCatalog(), submitted, actor="alice")
    body = version.body()
    assert body["envelope"]["id"] == f"{version.ref.id}@1"
    producer = body["envelope"]["producer_id"]
    assert producer.startswith("producer-") and "alice" not in producer
    assert body["envelope"]["recorded_at"] == "2030-01-01T00:00:00Z"
    assert body["envelope"]["schema_version"] == "1"
    assert body["envelope"]["retention_ref"] == submitted["envelope"]["retention_ref"]
    keep = ("names", "native_identities", "metadata_observation_refs", "readiness", "health")
    assert {k: body[k] for k in keep} == {k: submitted[k] for k in keep}


@pytest.mark.parametrize(
    ("changes", "pointer", "code"),
    [
        pytest.param({"readiness": "qualified"}, "/readiness", "readiness_transition_unowned",
                     id="readiness"),
        pytest.param({"health": "healthy"}, "/health", "health_observation_unowned", id="health"),
        pytest.param({"expected_prior_ref": c201_ref("dataset", "x", "1")}, "/expected_prior_ref",
                     "expected_prior_on_create", id="prior-on-create"),
        pytest.param({"parent_refs": [c201_ref("publisher", "absent", "1")]}, "/parent_refs/0",
                     "parent_unresolved", id="unresolved-parent"),
    ],
)  # fmt: skip
def test_a_create_never_sets_server_or_later_owner_state(
    changes: dict[str, Any], pointer: str, code: str
) -> None:
    catalog = SourceCatalog()
    with pytest.raises(CatalogRefusal) as raised:
        _create(catalog, {**catalog_object(), **changes})
    assert raised.value.kind == "invalid"
    assert (pointer, code) in {(p.pointer, p.code) for p in raised.value.problems}
    assert catalog.objects(REALM) == ()


def test_a_parent_must_be_an_exact_recorded_version() -> None:
    catalog = SourceCatalog()
    publisher = _create(catalog, catalog_object("publisher", ["City"]))
    exact = publisher.body()["ref"]
    child = _create(catalog, catalog_object("publishing_system", ["Portal"], parents=[exact]))
    assert catalog.dependents(REALM, publisher.ref.id, tenant_id=TENANT) == (child.ref,)
    wrong = {**exact, "digest": {**exact["digest"], "hex": "f" * 64}}
    with pytest.raises(CatalogRefusal, match="invalid"):
        _create(catalog, catalog_object("publishing_system", ["Portal"], parents=[wrong]))


def test_a_revision_names_the_exact_head_and_appends() -> None:
    catalog = SourceCatalog()
    first = _create(catalog, catalog_object())
    second = catalog.revise_object(
        REALM,
        first.ref.id,
        revision(first.body(), names=["Renamed"]),
        "bob",
        "c2",
        T0,
        tenant_id=TENANT,
    )
    assert second.ref == CatalogRef("dataset", first.ref.id, "2", second.ref.digest)
    with pytest.raises(CatalogRefusal) as stale:
        catalog.revise_object(
            REALM, first.ref.id, revision(first.body()), "bob", "c3", T0, tenant_id=TENANT
        )
    assert (stale.value.kind, stale.value.code) == ("conflict", "expected_prior_stale")
    state = catalog.record(REALM, first.ref.id)
    assert state is not None and [v.ref for v in state.versions] == [first.ref, second.ref]
    assert [e.action for e in state.events] == ["create", "revise"]


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        pytest.param({"kind": "distribution"}, "kind_changed", id="kind"),
        pytest.param({"readiness": "qualified"}, "readiness_transition_unowned", id="readiness"),
        pytest.param({"health": "failed"}, "health_observation_unowned", id="health"),
    ],
)
def test_a_revision_keeps_kind_readiness_and_health(changes: dict[str, Any], code: str) -> None:
    catalog = SourceCatalog()
    first = _create(catalog, catalog_object())
    with pytest.raises(CatalogRefusal) as raised:
        catalog.revise_object(
            REALM, first.ref.id, revision(first.body(), **changes), "b", "c", T0, tenant_id=TENANT
        )
    assert code in {p.code for p in raised.value.problems}


def test_retirement_appends_a_retired_version_and_keeps_the_history() -> None:
    catalog = SourceCatalog()
    first = _create(catalog, catalog_object())
    basis = ({"schema_uri": "urn:x", "kind": "Disposition", "id": "d"},)
    with pytest.raises(CatalogRefusal, match="retirement_basis_missing"):
        catalog.retire_object(REALM, first.ref.id, first.ref, (), "a", "c", T0, tenant_id=TENANT)
    retired = catalog.retire_object(
        REALM, first.ref.id, first.ref, basis, "a", "c", T0, tenant_id=TENANT
    )
    assert retired.body()["readiness"] == "retired"
    assert retired.body()["expected_prior_ref"] == first.body()["ref"]
    state = catalog.record(REALM, first.ref.id)
    assert state is not None and state.retired and state.versions[0] == first
    for act in (
        lambda: catalog.retire_object(
            REALM, first.ref.id, retired.ref, basis, "a", "c", T0, tenant_id=TENANT
        ),
        lambda: catalog.revise_object(
            REALM, first.ref.id, revision(retired.body()), "a", "c", T0, tenant_id=TENANT
        ),
    ):
        with pytest.raises(CatalogRefusal, match="record_retired"):
            act()


def test_a_retirement_must_name_the_exact_head() -> None:
    catalog = SourceCatalog()
    first = _create(catalog, catalog_object())
    catalog.revise_object(
        REALM, first.ref.id, revision(first.body()), "b", "c", T0, tenant_id=TENANT
    )
    with pytest.raises(CatalogRefusal, match="target_not_head"):
        catalog.retire_object(
            REALM, first.ref.id, first.ref, ({"id": "b"},), "a", "c", T0, tenant_id=TENANT
        )


def test_realms_are_separate_catalogs() -> None:
    catalog = SourceCatalog()
    version = _create(catalog, catalog_object())
    assert catalog.record("production", version.ref.id) is None
    assert catalog.objects("production") == ()


def test_the_producer_is_a_stable_pseudonym_never_the_principal() -> None:
    """Catalog records are read across tenants: one principal's records share one producer
    pseudonym, another principal's differ, and no principal identifier is recorded."""
    catalog = SourceCatalog()
    first = _create(catalog, catalog_object(), actor="principal-a")
    again = _create(catalog, catalog_object(), actor="principal-a")
    other = _create(catalog, catalog_object(), actor="principal-b")
    producers = [v.body()["envelope"]["producer_id"] for v in (first, again, other)]
    assert producers[0] == producers[1] != producers[2]
    assert not any("principal" in p.removeprefix("producer-") for p in producers)


def test_a_returned_record_is_a_snapshot_the_caller_cannot_change() -> None:
    catalog = SourceCatalog()
    version = _create(catalog, catalog_object())
    state = catalog.record(REALM, version.ref.id)
    assert state is not None
    with pytest.raises(AttributeError):
        state.retired = True  # type: ignore[misc]
    with pytest.raises(TypeError):
        state.head.document["names"] = ["changed"]  # type: ignore[index]
    body = state.head.body()
    body["names"].append("changed")
    again = catalog.record(REALM, version.ref.id)
    assert again is not None and not again.retired
    assert again.head.body()["names"] == ["Building permits"]


def test_a_parent_must_be_a_catalog_object_and_never_a_cycle() -> None:
    catalog = SourceCatalog()
    a = _create(catalog, catalog_object("publisher", ["A"]))
    b = _create(catalog, catalog_object("publishing_system", ["B"], parents=[a.body()["ref"]]))
    group = catalog.create_group(
        REALM, source_group([a.body()["ref"]]), "alice", "g", T0, tenant_id=TENANT
    )
    with pytest.raises(CatalogRefusal) as raised:
        _create(catalog, catalog_object("dataset", parents=[group.body()["ref"]]))
    assert {p.code for p in raised.value.problems} == {"parent_unresolved"}
    with pytest.raises(CatalogRefusal) as cycle:
        catalog.revise_object(
            REALM,
            a.ref.id,
            revision(a.body(), parent_refs=[b.body()["ref"]]),
            "x",
            "c",
            T0,
            tenant_id=TENANT,
        )
    assert [(p.pointer, p.code) for p in cycle.value.problems] == [
        ("/parent_refs/0", "parent_cycle")
    ]
