"""The catalog's readiness seam for its admission owner (D-DISC01A-6): one metadata-review step
at a time, at the exact head, by the record's own tenant, with a cited basis; nothing else
changes and every earlier version stays."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from engine.source_catalog import METADATA_REVIEW_STEPS, CatalogRefusal, SourceCatalog
from tests.support.source_catalog import catalog_object

T0 = datetime(2030, 1, 1, tzinfo=UTC)  # synthetic, illustrative
REALM = "synthetic"
BASIS = ({"kind": "Rubric", "id": "triage"},)


@pytest.fixture
def catalog() -> SourceCatalog:
    return SourceCatalog()


def _new(catalog: SourceCatalog, tenant: str | None = "t1") -> tuple[str, object]:
    created = catalog.create_object(REALM, catalog_object(), "a", "c", T0, tenant_id=tenant)
    return created.ref.id, created.ref


def _advance(catalog: SourceCatalog, record_id: str, to: str, **kw: object) -> object:
    state = catalog.record(REALM, record_id)
    assert state is not None
    args = {"target": state.head.ref, "basis": BASIS, "tenant_id": "t1"} | kw
    return catalog.advance_readiness(
        REALM,
        record_id,
        args["target"],
        to,
        args["basis"],
        "a",
        "c",
        T0,  # type: ignore[arg-type]
        tenant_id=args["tenant_id"],  # type: ignore[arg-type]
    )


def test_the_steps_follow_metadata_review_and_stop_at_rights_review(catalog) -> None:
    record_id, _ = _new(catalog)
    for to in METADATA_REVIEW_STEPS.values():
        version = _advance(catalog, record_id, to)
        assert version.document["readiness"] == to  # type: ignore[attr-defined]
        assert version.document["health"] == "unknown"  # type: ignore[attr-defined]
    for to in ("sampled", "qualified", "retired", "rights_reviewed"):
        with pytest.raises(CatalogRefusal, match="readiness_step_unsupported"):
            _advance(catalog, record_id, to)
    state = catalog.record(REALM, record_id)
    assert state is not None and len(state.versions) == 4
    assert [e.action for e in state.events] == ["create", "readiness", "readiness", "readiness"]


def test_a_skipped_step_is_refused(catalog) -> None:
    record_id, _ = _new(catalog)
    with pytest.raises(CatalogRefusal, match="readiness_step_unsupported"):
        _advance(catalog, record_id, "access_reviewed")


def test_the_head_tenant_and_basis_are_exact(catalog) -> None:
    record_id, first = _new(catalog)
    _advance(catalog, record_id, "provenance_checked")
    with pytest.raises(CatalogRefusal, match="target_not_head"):
        _advance(catalog, record_id, "access_reviewed", target=first)
    with pytest.raises(CatalogRefusal, match="record_of_another_tenant"):
        _advance(catalog, record_id, "access_reviewed", tenant_id="t2")
    with pytest.raises(CatalogRefusal, match="readiness_basis_missing"):
        _advance(catalog, record_id, "access_reviewed", basis=())
    shared, _ = _new(catalog, None)
    with pytest.raises(CatalogRefusal, match="platform_scope_required"):
        _advance(catalog, shared, "provenance_checked")


def test_a_revision_still_cannot_change_readiness(catalog) -> None:
    record_id, _ = _new(catalog)
    head = catalog.record(REALM, record_id).head.body()  # type: ignore[union-attr]
    with pytest.raises(CatalogRefusal):
        catalog.revise_object(
            REALM, record_id, {**head, "expected_prior_ref": head["ref"],
                               "readiness": "provenance_checked"},
            "a", "c", T0, tenant_id="t1",
        )  # fmt: skip
