"""A source hold follows the source, not only its recorded resource ids.

When the source catalog identifies two policy resource ids as recordings of one catalog object, it
records that once in the sole policy registry (``record_source_identity``, through
``SourceCatalog.bind_source``); every hold naming either id then binds the other. Without that
identity a resource recorded again under a new id is a different resource (the control). The
binding only ever restricts: any appointed worker may record it, a resource id recorded as two
sources joins them (never splits), it advances the policy epoch, and nothing here stores a second
hold. D-REPAIR01A-2; ADR-136.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from engine.source_catalog import SourceCatalog
from engine.use_policy import AuthorityError, Evaluation, HistoryError, SourceHold, evaluate_use
from tests.support.source_catalog import catalog_object
from tests.support.use_policy import (
    R1,
    T0,
    T1,
    World,
    field_policy_json,
    ref,
    resource_json,
    value_input,
)

R1_AGAIN = ref("R1-again")  # the same source recorded again under a new resource id
FP_AGAIN = ref("FP-again")
REALM = "synthetic"
TENANT = "tenant-a"


def _record_again(world: World) -> None:
    """Record R1-again, its field policy, a permitting decision, activation and entitlement."""
    world.registry.record_resource(resource_json(R1_AGAIN.id), actor="agent", now=T0)
    world.registry.record_field_policy(
        field_policy_json(FP_AGAIN.id, [R1_AGAIN], ["PERMIT_NUM"]), actor="assessor", now=T0
    )
    world.decide("D-again", [R1_AGAIN], [FP_AGAIN])
    world.entitle(resources=frozenset({R1_AGAIN}))


def _hold(protected: bool = True) -> SourceHold:
    return SourceHold(
        "H1", frozenset({R1}), frozenset(), "protected file", protected, "collector", T0
    )


def _serve(world: World, now: datetime = T1) -> Evaluation:
    outcome = evaluate_use(
        world.request([value_input(R1_AGAIN, ["PERMIT_NUM"])]), world.registry, world.control, now
    )
    assert isinstance(outcome, Evaluation), outcome
    return outcome


def _one_source(world: World) -> SourceCatalog:
    """The catalog identifies R1 and R1-again as recordings of one distribution."""
    catalog = SourceCatalog()
    version = catalog.create_object(
        REALM, catalog_object("distribution"), "agent", "c1", T0, tenant_id=TENANT
    )
    for resource in (R1, R1_AGAIN):
        catalog.bind_source(
            REALM, version.ref.id, resource.id, world.registry, actor="collector", now=T0
        )
    return catalog


def test_without_catalog_identity_a_new_id_escapes_the_hold(policy_world: World) -> None:
    """Control: a hold on R1 does not name R1-again, so R1-again is permitted."""
    _record_again(policy_world)
    policy_world.registry.install_hold(_hold(), now=T0)
    assert _serve(policy_world).result == "permit"


def test_a_protected_hold_on_r1_blocks_the_catalog_identical_r1_again(policy_world: World) -> None:
    """Once the catalog identifies both ids as one source, the hold on R1 blocks R1-again."""
    _record_again(policy_world)
    policy_world.registry.install_hold(_hold(), now=T0)
    _one_source(policy_world)
    outcome = _serve(policy_world)
    assert outcome.result == "deny"
    assert "source_hold" in outcome.to_json()["reason_codes"]


def test_identity_recorded_before_the_hold_binds_too(policy_world: World) -> None:
    """Order does not matter: identity first, hold later, the same denial."""
    _record_again(policy_world)
    _one_source(policy_world)
    assert _serve(policy_world).result == "permit"
    policy_world.registry.install_hold(_hold(), now=T0)
    assert "source_hold" in _serve(policy_world).to_json()["reason_codes"]


def test_a_released_unprotected_hold_stops_blocking_every_recording(policy_world: World) -> None:
    """The identity extends the hold; it never outlives the hold's own release."""
    _record_again(policy_world)
    _one_source(policy_world)
    policy_world.registry.install_hold(_hold(protected=False), now=T0)
    policy_world.registry.release_hold("H1", actor="operator", now=T0)
    assert _serve(policy_world).result == "permit"


def test_recording_identity_advances_the_epoch_and_is_in_the_snapshot(policy_world: World) -> None:
    """A restrictive change is a registry write: the epoch advances and the snapshot names it."""
    before = policy_world.registry.snapshot()
    assert before is not None
    catalog = _one_source(policy_world)
    after = policy_world.registry.snapshot()
    assert after is not None and after.epoch == before.epoch + 2
    source = catalog.source_id(REALM, catalog.objects(REALM)[0].record_id)
    assert after.source_identity == {R1.id: {source}, R1_AGAIN.id: {source}}
    assert after.same_source(R1.id) == {R1.id, R1_AGAIN.id}
    assert after.same_source("R2") == {"R2"}


def test_a_second_source_joins_never_splits(policy_world: World) -> None:
    """A resource first recorded as the wrong source X and later as Y is joined to both: a hold
    on a recording of Y still binds it (a wrong record can over-restrict, never let a hold
    escape). Recording the same pair again is refused."""
    _record_again(policy_world)
    registry = policy_world.registry
    registry.record_source_identity(R1_AGAIN.id, "source-x", actor="collector", now=T0)
    registry.record_source_identity(R1_AGAIN.id, "source-y", actor="collector", now=T0)
    registry.record_source_identity(R1.id, "source-y", actor="collector", now=T0)
    registry.install_hold(_hold(), now=T0)
    assert "source_hold" in _serve(policy_world).to_json()["reason_codes"]
    snapshot = registry.snapshot()
    assert snapshot is not None
    assert snapshot.same_source(R1.id) == {R1.id, R1_AGAIN.id}
    with pytest.raises(HistoryError, match="already recorded"):
        registry.record_source_identity(R1.id, "source-y", actor="collector", now=T0)


def test_joining_is_transitive_through_shared_resources(policy_world: World) -> None:
    """A, B and C recorded as sources s1 (A, B) and s2 (B, C) are one component."""
    registry = policy_world.registry
    for resource, source in (("A", "s1"), ("B", "s1"), ("B", "s2"), ("C", "s2")):
        registry.record_source_identity(resource, source, actor="collector", now=T0)
    snapshot = registry.snapshot()
    assert snapshot is not None
    assert snapshot.same_source("A") == snapshot.same_source("C") == {"A", "B", "C"}
    assert snapshot.same_source("D") == {"D"}


@pytest.mark.parametrize(
    ("resource_id", "source_id"),
    [pytest.param("", "s", id="empty-resource"), pytest.param("R1", "", id="empty-source")],
)
def test_an_identity_names_a_resource_and_a_source(
    policy_world: World, resource_id: str, source_id: str
) -> None:
    with pytest.raises(HistoryError):
        policy_world.registry.record_source_identity(
            resource_id, source_id, actor="collector", now=T0
        )


def test_only_an_appointed_worker_records_an_identity(policy_world: World) -> None:
    """The registry never infers an appointment: an unappointed actor records nothing."""
    with pytest.raises(AuthorityError):
        policy_world.registry.record_source_identity("R1", "source-a", actor="stranger", now=T0)
    snapshot = policy_world.registry.snapshot()
    assert snapshot is not None and dict(snapshot.source_identity) == {}


def test_binding_an_absent_catalog_object_is_refused(policy_world: World) -> None:
    """The catalog binds only an object it identifies; nothing reaches the registry otherwise."""
    from engine.source_catalog import CatalogRefusal

    with pytest.raises(CatalogRefusal, match="catalog_object_absent"):
        SourceCatalog().bind_source(
            REALM, "missing", "R1", policy_world.registry, actor="collector", now=T0
        )
    snapshot = policy_world.registry.snapshot()
    assert snapshot is not None and dict(snapshot.source_identity) == {}
