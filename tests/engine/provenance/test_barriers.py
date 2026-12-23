"""Serving barriers: installed only under available current control, never backdated, enforced."""

from __future__ import annotations

from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.provenance import BarrierBook, Refused, artifact_key, barrier_problems
from engine.use_policy import UNAVAILABLE_POLICY, format_time
from tests.support.provenance import HOUR, assertion, barrier, rv
from tests.support.use_policy import T0, Available, World, evidence


@pytest.mark.parametrize(
    ("raw", "problem"),
    [
        pytest.param(
            barrier("B", precision="artifact_set"),
            "artifact_set_needs_artifacts",
            id="empty-artifact-set",
        ),
        pytest.param(
            barrier("B", resources=()), "resource_use_needs_resources", id="empty-resource-use"
        ),
        pytest.param(
            barrier("B", precision="tenant_use"),
            "tenant_use_needs_tenant_and_use_profile",
            id="tenant-use-without-tenant",
        ),
        pytest.param(
            barrier("B", precision="product"),
            "product_needs_product_scope",
            id="product-without-product",
        ),
        pytest.param(
            barrier("B", precision="artifact_set", artifacts=[assertion("x")], unknown_extent=True),
            "unknown_extent_needs_containing_scope",
            id="unknown-extent-as-exact-set",
        ),
        pytest.param(
            barrier("B") | {"asserted_effective_at": format_time(T0)},
            "asserted_effective_time_needs_basis",
            id="effective-time-without-basis",
        ),
        pytest.param(
            barrier("B") | {"installed_at": format_time(T0)},
            "proposed_has_no_installation_time",
            id="proposed-with-installed-at",
        ),
        pytest.param(
            barrier("B") | {"state": "installed", "installed_at": format_time(T0)},
            "installed_needs_containment_evidence",
            id="installed-without-containment",
        ),
        pytest.param(
            barrier("B")
            | {"state": "containment_unverified", "installed_at": format_time(T0 - HOUR)},
            "installation_backdated_before_learning",
            id="backdated-installation",
        ),
    ],
)
def test_barrier_invariants(raw: dict[str, Any], problem: str) -> None:
    """The F6 barrier invariants the schema cannot state (each one alone)."""
    assert problem in barrier_problems(raw)


def test_installation_needs_available_current_control() -> None:
    """Without the current-control witness's exact ``True`` nothing is installed."""
    book = BarrierBook()
    book.propose(barrier("B"))
    with pytest.raises(Refused) as refused:
        book.install(
            "B",
            expected=rv("B"),
            control=CONTROL_UNAVAILABLE,
            policy=World().registry,
            containment_evidence=[evidence()],
            now=T0,
        )
    assert refused.value.code == "current_control_unavailable"
    current = book.current("B")
    assert current is not None and current.state == "proposed" and not current.effective


def test_installation_records_time_epoch_and_containment() -> None:
    world = World()
    book = BarrierBook()
    book.propose(barrier("B"))
    installed = book.install(
        "B",
        expected=rv("B"),
        control=Available(),
        policy=world.registry,
        containment_evidence=[evidence()],
        now=T0 + HOUR,
    )
    assert installed.state == "installed" and installed.ref == rv("B", "2")
    assert installed.record["installed_at"] == format_time(T0 + HOUR)
    assert installed.record["policy_epoch"] == world.registry.snapshot().epoch
    assert [b.state for b in book.history("B")] == ["proposed", "installed"]


def test_unknown_policy_epoch_stays_null_and_the_barrier_still_withholds() -> None:
    book = BarrierBook()
    book.propose(barrier("B"))
    installed = book.install(
        "B",
        expected=rv("B"),
        control=Available(),
        policy=UNAVAILABLE_POLICY,
        containment_evidence=[],
        now=T0,
    )
    assert installed.record["policy_epoch"] is None
    assert installed.state == "containment_unverified" and installed.effective
    assert book.covering("serve", frozenset(), frozenset({rv("R1")}), None) == (installed,)


def test_a_stale_head_is_refused() -> None:
    book = BarrierBook()
    book.propose(barrier("B"))
    book.install(
        "B",
        expected=rv("B"),
        control=Available(),
        policy=UNAVAILABLE_POLICY,
        containment_evidence=[evidence()],
        now=T0,
    )
    with pytest.raises(Refused) as refused:
        book.retire(
            "B",
            expected=rv("B"),
            superseding_basis=[evidence()],
            rechecks_passed=True,
            control=Available(),
            now=T0,
        )
    assert refused.value.code == "barrier_stale"


def test_retirement_needs_a_superseding_basis_and_passed_rechecks() -> None:
    book = BarrierBook()
    book.propose(barrier("B"))
    book.install(
        "B",
        expected=rv("B"),
        control=Available(),
        policy=UNAVAILABLE_POLICY,
        containment_evidence=[evidence()],
        now=T0,
    )
    for basis, rechecks in (([], True), ([evidence()], False)):
        with pytest.raises(Refused):
            book.retire(
                "B",
                expected=rv("B", "2"),
                superseding_basis=basis,
                rechecks_passed=rechecks,
                control=Available(),
                now=T0,
            )
    retired = book.retire(
        "B",
        expected=rv("B", "2"),
        superseding_basis=[evidence()],
        rechecks_passed=True,
        control=Available(),
        now=T0,
    )
    assert retired.state == "retired" and not retired.effective
    assert book.covering("serve", frozenset(), frozenset({rv("R1")}), None) == ()


@pytest.mark.parametrize(
    ("raw", "release", "covered"),
    [
        pytest.param(
            barrier("B", precision="artifact_set", artifacts=[assertion("x")]),
            {"artifacts": {artifact_key(assertion("x"))}},
            True,
            id="artifact-hit",
        ),
        pytest.param(
            barrier("B", precision="artifact_set", artifacts=[assertion("x")]),
            {"artifacts": {artifact_key(assertion("y"))}},
            False,
            id="artifact-miss",
        ),
        pytest.param(barrier("B"), {"resources": {rv("R1")}}, True, id="resource-hit"),
        pytest.param(barrier("B"), {"resources": {rv("R2")}}, False, id="independent-resource"),
        pytest.param(
            barrier("B"), {"resources": {rv("R1", "2")}}, True, id="another-resource-version"
        ),
        pytest.param(
            barrier("B", precision="tenant_use", tenant_id="t1"),
            {"tenant": "t1"},
            True,
            id="tenant-hit",
        ),
        pytest.param(
            barrier("B", precision="tenant_use", tenant_id="t1"),
            {"tenant": "t2"},
            False,
            id="other-tenant",
        ),
        pytest.param(
            barrier("B", precision="product", product="P"),
            {"product": None},
            True,
            id="product-unknown-release",
        ),
        pytest.param(
            barrier("B", gates=("publication",)), {"resources": {rv("R1")}}, False, id="other-gate"
        ),
    ],
)
def test_coverage_withholds_exactly_its_scope(
    raw: dict[str, Any], release: dict[str, Any], covered: bool
) -> None:
    """An effective barrier withholds its scope at its gates; provably independent paths go on."""
    book = BarrierBook()
    book.propose(raw)
    book.install(
        "B",
        expected=rv("B"),
        control=Available(),
        policy=UNAVAILABLE_POLICY,
        containment_evidence=[evidence()],
        now=T0,
    )
    found = book.covering(
        "serve",
        frozenset(release.get("artifacts", ())),
        frozenset(release.get("resources", ())),
        release.get("tenant"),
        release.get("product", "other"),
    )
    assert bool(found) is covered


def test_a_proposed_barrier_withholds_nothing_and_a_proposal_starts_at_version_one() -> None:
    book = BarrierBook()
    book.propose(barrier("B"))
    assert book.covering("serve", frozenset(), frozenset({rv("R1")}), None) == ()
    with pytest.raises(Refused) as refused:
        book.propose(barrier("C") | {"ref": {"id": "C", "version": "2"}})
    assert refused.value.code == "barrier_version"
