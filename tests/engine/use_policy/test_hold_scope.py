"""A source hold binds every recorded version of each resource id it names, for its acts.

Recording a new resource version never routes around a hold: the version may be recorded before
or after the hold, and it still cannot support a held act. A hold scoped to some acts leaves the
others alone, a hold on one resource id never blocks another, and an unprotected hold, once the
operator releases it, stops blocking every version. These are the use-policy authority's
provisional readings (F1 §5: an agent "cannot ... waive a hold"; founder risk acceptance cannot
"waive a protected-file hold"). See ADR-108 §1.
"""

from __future__ import annotations

from collections.abc import Iterable

import pytest

from engine.use_policy import AuthorityError, Evaluation, SourceHold, evaluate_use
from tests.support.use_policy import (
    R1,
    R2,
    T0,
    T1,
    World,
    field_policy_json,
    ref,
    resource_json,
    value_input,
)

R1_V2 = ref("R1", "2")
FP_V2 = ref("FP-v2")


def _hold(
    resources: Iterable[object] = (R1,), acts: Iterable[str] = (), *, protected: bool = True
) -> SourceHold:
    return SourceHold(
        "H1", frozenset(resources), frozenset(acts), "protected file", protected, "collector", T0
    )  # type: ignore[arg-type]


def _record_r1_v2(world: World, *, with_v1: bool = False) -> None:
    """An agent records R1@2; the assessor records its field policy and a decision for it; the
    operator activates it and entitles it (the audit's re-versioning route, probe P1). With
    ``with_v1`` the baseline decision on R1@1/R2 is recorded first and entitled too."""
    if with_v1:
        world.decide()
    world.registry.record_resource(resource_json("R1", "2"), actor="agent", now=T0)
    world.registry.record_field_policy(
        field_policy_json(FP_V2.id, [R1_V2], ["PERMIT_NUM"]), actor="assessor", now=T0
    )
    world.decide("D2", [R1_V2], [FP_V2])
    world.entitle(resources=frozenset({R1, R2, R1_V2} if with_v1 else {R1_V2}))


def _serve(world: World, resource: object = R1_V2, now: object = T1) -> Evaluation:
    outcome = evaluate_use(
        world.request([value_input(resource, ["PERMIT_NUM"])]),  # type: ignore[arg-type]
        world.registry,
        world.control,
        now,  # type: ignore[arg-type]
    )
    assert isinstance(outcome, Evaluation), outcome
    return outcome


def _reasons(outcome: Evaluation) -> set[str]:
    return set(outcome.to_json()["reason_codes"])


def test_a_new_version_permits_without_a_hold(policy_world: World) -> None:
    """Control: the re-versioned resource is fully admitted, so only a hold can deny it."""
    _record_r1_v2(policy_world)
    assert _serve(policy_world).result == "permit"


def test_a_hold_blocks_a_version_recorded_after_it(policy_world: World) -> None:
    """A protected hold on R1@1 blocks R1@2, recorded, admitted, activated and entitled after
    the hold (audit probe P1, finding E1-01-001)."""
    policy_world.registry.install_hold(_hold(), now=T0)
    _record_r1_v2(policy_world)
    outcome = _serve(policy_world)
    assert outcome.result == "deny"
    assert _reasons(outcome) == {"source_hold"}
    with pytest.raises(AuthorityError):  # and the protected hold is not released
        policy_world.registry.release_hold("H1", actor="operator", now=T1)


def test_a_hold_blocks_a_version_recorded_before_it(policy_world: World) -> None:
    """A hold naming R1@1 blocks R1@2 that was recorded before the hold."""
    _record_r1_v2(policy_world)
    policy_world.registry.install_hold(_hold(), now=T0)
    assert _reasons(_serve(policy_world)) == {"source_hold"}


@pytest.mark.parametrize(
    ("acts", "blocked"),
    [
        pytest.param(("serve",), True, id="the-held-act"),
        pytest.param(("download",), False, id="another-act"),
    ],
)
def test_an_act_scoped_hold_blocks_only_its_acts(
    policy_world: World, acts: tuple[str, ...], blocked: bool
) -> None:
    """A hold scoped to some acts blocks those acts on every version, and no other act."""
    _record_r1_v2(policy_world)
    policy_world.registry.install_hold(_hold(acts=acts), now=T0)
    outcome = _serve(policy_world)
    assert (outcome.result, _reasons(outcome)) == (
        ("deny", {"source_hold"}) if blocked else ("permit", {"permitted"})
    )


def test_a_released_unprotected_hold_stops_blocking_every_version(policy_world: World) -> None:
    """Once the operator releases an unprotected hold, neither the named version nor a later
    version is blocked."""
    _record_r1_v2(policy_world, with_v1=True)
    policy_world.registry.install_hold(_hold(protected=False), now=T0)
    for resource in (R1, R1_V2):
        assert _reasons(_serve(policy_world, resource)) == {"source_hold"}
    policy_world.registry.release_hold("H1", actor="operator", now=T1)
    for resource in (R1, R1_V2):
        assert _serve(policy_world, resource).result == "permit"


def test_a_hold_on_another_resource_does_not_block(policy_world: World) -> None:
    """A hold on R2 blocks neither version of R1."""
    _record_r1_v2(policy_world, with_v1=True)
    policy_world.registry.install_hold(_hold(resources=(R2,)), now=T0)
    for resource in (R1, R1_V2):
        assert _serve(policy_world, resource).result == "permit"
    assert _reasons(_serve(policy_world, R2)) == {"source_hold"}
