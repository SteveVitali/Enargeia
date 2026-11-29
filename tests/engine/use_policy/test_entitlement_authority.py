"""Customer entitlements: revocation always succeeds and is final; each gate clause decides alone.

An entitlement is necessary for a customer channel, never sufficient (F1 line 84). The operator
can always revoke one, whatever upstream policy has become since, because a revocation only
narrows; a revoked entitlement never permits again, and its id cannot be re-versioned (a re-grant
is a new id that passes the upstream bound). An entitlement the operator did not revoke permits
again once upstream supports the request again. An entitlement is also bounded in time by every
mandatory dimension of a supporting decision, not only by the decision. See ADR-108 §2 and §5.
"""

from __future__ import annotations

import dataclasses
from datetime import datetime
from typing import Any

import pytest

from engine.use_policy import (
    AuthorityError,
    CustomerEntitlement,
    Evaluation,
    HistoryError,
    RecordVersion,
    evaluate_use,
)
from tests.support.use_policy import (
    DAY,
    ENT,
    R1,
    R2,
    R3,
    T0,
    T1,
    World,
    dim,
    ref,
)

ENT_V2 = RecordVersion(ENT.id, "2")
WITHHELD = {"row_subset_redistribution": dim("row_subset_redistribution", "withheld")}


def _run(world: World, now: datetime = T1, **request: Any) -> Evaluation:
    outcome = evaluate_use(world.request(**request), world.registry, world.control, now)
    assert isinstance(outcome, Evaluation), outcome
    return outcome


def _reasons(outcome: Evaluation) -> set[str]:
    return set(outcome.to_json()["reason_codes"])


def _state(world: World) -> tuple[int, tuple[Any, ...]]:
    return world.registry.epoch, world.registry.history("entitlement", ENT.id)


def _narrow(world: World) -> None:
    """Upstream withholds a mandatory serve dimension (D1@2), audit probe P2."""
    world.decide("D1", version="2", supersedes=ref("D1"), dims=WITHHELD)


def _retire(world: World) -> None:
    """Upstream is superseded by a retired decision (D1@2), audit probe Q15."""
    world.decide("D1", version="2", supersedes=ref("D1"), record_state="retired")


def _re_expand(world: World) -> None:
    """Upstream again permits the same tuple (D1@3), audit probe P2b."""
    world.decide("D1", version="3", supersedes=ref("D1", "2"))


def _re_admit(world: World) -> None:
    """A new decision admits the same tuple again (D9), audit probe Q15b."""
    world.decide("D9")


@pytest.fixture
def entitled(policy_world: World) -> World:
    policy_world.decide()
    policy_world.entitle()
    return policy_world


# -- revocation (findings E1-01-002, E1-01-r2-001) ----------------------------------------


@pytest.mark.parametrize("change", [pytest.param(_narrow, id="narrowed"), pytest.param(_retire,
                         id="retired")])  # fmt: skip
def test_revocation_is_recorded_whatever_upstream_became(entitled: World, change: Any) -> None:
    """The operator revokes the current entitlement after upstream narrowed or retired: a new
    version supersedes it with ``revoked`` set and every other field equal; no upstream check
    runs (audit probes P2, Q15)."""
    change(entitled)
    epoch = entitled.registry.epoch
    assert entitled.registry.revoke_entitlement(ENT, "2", actor="operator", now=T1) == epoch + 1
    first, revoked = entitled.registry.history("entitlement", ENT.id)
    assert (first.revoked, revoked.revoked) == (False, True)
    assert revoked == dataclasses.replace(first, ref=ENT_V2, supersedes=ENT, revoked=True)
    assert set(entitled.registry.snapshot().entitlements) == {ENT_V2}


@pytest.mark.parametrize(
    ("change", "restore"),
    [
        pytest.param(_narrow, _re_expand, id="narrowed-then-re-expanded"),
        pytest.param(_retire, _re_admit, id="retired-then-re-admitted"),
    ],
)
@pytest.mark.parametrize("presented", [pytest.param(ENT, id="first-version"),
                         pytest.param(ENT_V2, id="revoked-version")])  # fmt: skip
def test_a_revoked_entitlement_never_permits_again(
    entitled: World, change: Any, restore: Any, presented: RecordVersion
) -> None:
    """After revocation, upstream support returning does not revive the entitlement: the
    request is denied with ``no_entitlement`` (audit probes P2b, Q15b)."""
    change(entitled)
    entitled.registry.revoke_entitlement(ENT, "2", actor="operator", now=T1)
    restore(entitled)
    assert _reasons(_run(entitled, entitlement=presented)) == {"no_entitlement"}


@pytest.mark.parametrize(
    ("change", "restore"),
    [
        pytest.param(_narrow, _re_expand, id="narrowed-then-re-expanded"),
        pytest.param(_retire, _re_admit, id="retired-then-re-admitted"),
    ],
)
def test_an_unrevoked_entitlement_permits_again_with_upstream(
    entitled: World, change: Any, restore: Any
) -> None:
    """An entitlement the operator did not revoke is necessary, never sufficient: it denies
    nothing itself while upstream withholds, and permits again once upstream supports the request
    (operator reading O1, B29)."""
    change(entitled)
    assert _run(entitled).result == "deny"
    assert "no_entitlement" not in _reasons(_run(entitled))
    restore(entitled)
    assert _run(entitled).result == "permit"


def test_record_entitlement_refuses_a_revoked_version(entitled: World) -> None:
    """A revocation is recorded only by ``revoke_entitlement``; ``record_entitlement`` refuses
    ``revoked=True`` and leaves no state."""
    before = _state(entitled)
    first = entitled.registry.history("entitlement", ENT.id)[0]
    revoked = dataclasses.replace(first, ref=ENT_V2, supersedes=ENT, revoked=True)
    with pytest.raises(HistoryError, match="revoke_entitlement"):
        entitled.registry.record_entitlement(revoked, actor="operator", now=T0)
    assert _state(entitled) == before


def test_a_revoked_entitlement_is_never_re_versioned(entitled: World) -> None:
    """Revocation is final for the entitlement id: a later version superseding the revoked one
    is refused even when upstream supports it, and leaves no state."""
    entitled.registry.revoke_entitlement(ENT, "2", actor="operator", now=T0)
    before = _state(entitled)
    first = entitled.registry.history("entitlement", ENT.id)[0]
    regrant = dataclasses.replace(first, ref=RecordVersion(ENT.id, "3"), supersedes=ENT_V2)
    with pytest.raises(HistoryError, match="final"):
        entitled.registry.record_entitlement(regrant, actor="operator", now=T0)
    assert _state(entitled) == before
    # A re-grant is a new id, held to the upstream bound like any entitlement.
    entitled.entitle(ref=ref("ENT-b"))


@pytest.mark.parametrize(
    ("actor", "target", "error"),
    [
        pytest.param("assessor", ENT, AuthorityError, id="not-an-operator"),
        pytest.param("researcher", ENT, AuthorityError, id="not-appointed-to-revoke"),
        pytest.param("operator", ref("ENT-none"), HistoryError, id="unknown-entitlement"),
    ],
)
def test_revocation_refusals_leave_no_state(
    entitled: World, actor: str, target: RecordVersion, error: type[Exception]
) -> None:
    """Only an appointed accountable operator revokes, and only a recorded entitlement."""
    before = _state(entitled)
    with pytest.raises(error):
        entitled.registry.revoke_entitlement(target, "2", actor=actor, now=T0)
    assert _state(entitled) == before


def test_only_the_current_version_is_revoked(entitled: World) -> None:
    """A version that a later one superseded cannot be revoked, nor can a revoked one again;
    each refusal leaves no state."""
    first = entitled.registry.history("entitlement", ENT.id)[0]
    narrower = dataclasses.replace(first, ref=ENT_V2, supersedes=ENT, resources=frozenset({R1}))
    entitled.registry.record_entitlement(narrower, actor="operator", now=T0)
    before = _state(entitled)
    # Refused by the revocation's own current-version clause, before the shared version rule.
    with pytest.raises(HistoryError, match="revoke the current entitlement version"):
        entitled.registry.revoke_entitlement(ENT, "3", actor="operator", now=T0)
    assert _state(entitled) == before
    entitled.registry.revoke_entitlement(ENT_V2, "3", actor="operator", now=T0)
    before = _state(entitled)
    with pytest.raises(HistoryError):
        entitled.registry.revoke_entitlement(RecordVersion(ENT.id, "3"), "4", actor="operator",
                                             now=T0)  # fmt: skip
    assert _state(entitled) == before


def test_a_revocation_version_is_never_recorded_twice(entitled: World) -> None:
    """The revocation is a new immutable version: reusing a recorded version string is refused."""
    before = _state(entitled)
    with pytest.raises(HistoryError, match="already recorded"):
        entitled.registry.revoke_entitlement(ENT, "1", actor="operator", now=T0)
    assert _state(entitled) == before


# -- the time bound of every mandatory dimension (finding E1-01-r2-006) -------------------


@pytest.mark.parametrize(
    ("valid_until", "accepted"),
    [
        pytest.param(T0 + 30 * DAY, False, id="outlasts-the-dimension"),
        pytest.param(T0 + 10 * DAY, True, id="within-the-dimension"),
    ],
)
def test_an_entitlement_is_bounded_by_its_mandatory_dimensions(
    policy_world: World, valid_until: datetime, accepted: bool
) -> None:
    """A mandatory serve dimension under review at T0+10d supports no entitlement beyond it,
    though the decision itself is valid for 90 days (audit probe P2, round 2)."""
    short = {"row_subset_redistribution": dim("row_subset_redistribution",
                                              review_by=T0 + 10 * DAY)}  # fmt: skip
    policy_world.decide(dims=short)
    before = policy_world.registry.epoch
    if accepted:
        policy_world.entitle(valid_until=valid_until)
        assert policy_world.registry.epoch == before + 1
    else:
        with pytest.raises(AuthorityError, match="broader than upstream"):
            policy_world.entitle(valid_until=valid_until)
        assert policy_world.registry.epoch == before


# -- each evaluator entitlement clause decides alone (finding E1-01-r2-002) ----------------

ENT_X = ref("ENT-x")


def _upstream(world: World) -> None:
    """Upstream supports the request and every variant entitlement below: serve on R1/R2 to
    tenant-a and tenant-c over pull_api and csv_download for reference-sync (D1), download (D2)
    and another purpose (D3)."""
    wide = {"recipients": ["tenant-a", "tenant-c"], "channels": ["pull_api", "csv_download"]}
    world.decide("D1", **wide)
    world.decide("D2", act="download", **wide)
    world.decide("D3", purpose="audit-sync", **wide)


VARIANTS = [
    pytest.param({"tenant_id": "tenant-b"}, T1, id="another-tenant"),
    pytest.param({"recipients": frozenset({"tenant-c"})}, T1, id="recipients-not-a-superset"),
    pytest.param({"acts": frozenset({"download"})}, T1, id="act-not-entitled"),
    pytest.param({"channels": frozenset({"csv_download"})}, T1, id="channel-not-entitled"),
    pytest.param({"purposes": frozenset({"audit-sync"})}, T1, id="purpose-not-entitled"),
    pytest.param({"resources": frozenset({R2})}, T1, id="resource-not-entitled"),
    pytest.param({"valid_from": T0 + DAY}, T1, id="not-yet-valid"),
    pytest.param({"valid_until": T0 + DAY}, T0 + 2 * DAY, id="expired"),
]


def _entitle(world: World, **change: Any) -> None:
    values: dict[str, Any] = {
        "ref": ENT_X, "supersedes": None, "tenant_id": "tenant-a",
        "recipients": frozenset({"tenant-a"}), "acts": frozenset({"serve"}),
        "channels": frozenset({"pull_api"}), "purposes": frozenset({"reference-sync"}),
        "resources": frozenset({R1, R2}), "valid_from": T0, "valid_until": T0 + 30 * DAY,
    }  # fmt: skip
    world.registry.record_entitlement(
        CustomerEntitlement(**{**values, **change}), actor="operator", now=T0
    )


def test_the_matching_entitlement_permits(policy_world: World) -> None:
    """Control: with nothing differing, the request permits."""
    _upstream(policy_world)
    _entitle(policy_world)
    assert _run(policy_world, entitlement=ENT_X).result == "permit"
    assert _run(policy_world, T0 + 2 * DAY, entitlement=ENT_X).result == "permit"


@pytest.mark.parametrize(("change", "now"), VARIANTS)
def test_each_entitlement_clause_decides_alone(
    policy_world: World, change: dict[str, Any], now: datetime
) -> None:
    """The entitlement differs from the request in exactly one respect while upstream fully
    supports the request: the result is ``no_entitlement`` and nothing else."""
    _upstream(policy_world)
    _entitle(policy_world, **change)
    assert _reasons(_run(policy_world, now, entitlement=ENT_X)) == {"no_entitlement"}


@pytest.mark.parametrize(
    "presented",
    [pytest.param(ENT_V2, id="revoked"), pytest.param(ref("ENT-none"), id="unrecorded"),
     pytest.param(None, id="none-presented")],
)  # fmt: skip
def test_a_revoked_unrecorded_or_missing_entitlement_decides_alone(
    entitled: World, presented: RecordVersion | None
) -> None:
    """A revoked, unrecorded or absent entitlement is ``no_entitlement`` and nothing else."""
    entitled.registry.revoke_entitlement(ENT, "2", actor="operator", now=T0)
    assert _reasons(_run(entitled, entitlement=presented)) == {"no_entitlement"}


def test_a_re_grant_under_a_new_id_passes_the_upstream_bound(policy_world: World) -> None:
    """A re-grant is a new entitlement, refused when broader than upstream (R3 is not admitted
    for serve here)."""
    policy_world.decide()
    with pytest.raises(AuthorityError, match="broader than upstream"):
        policy_world.entitle(ref=ref("ENT-b"), resources=frozenset({R1, R3}))
