"""The closed dispatcher: only catalog mutations and closed authoring kinds can be installed,
every uninstalled owner is typed unavailable, and the milestone phase comes from the operation ID
and the stored purpose only (E201/O208 BR-PROOF), plus the receipt's presentation state."""

from __future__ import annotations

import pytest

from engine.execution.vocabulary import JOB_STATES
from engine.workbench import catalog
from engine.workbench.commands import (
    G4_PRESENTATION,
    OPERATION_STATES,
    CommandRefusal,
    CommandRegistry,
    KindOwner,
    Operation,
    Progress,
    Ref,
    presentation_state,
)

REGISTRY = CommandRegistry(catalog())


def _handler(invocation):  # never called: installation only
    raise AssertionError


def test_the_operation_domain_is_exactly_the_admitted_catalog_mutations():
    """Every operation with an x-precondition bootstrap, and nothing else, is dispatchable."""
    expected = {
        op
        for op in catalog().operation_ids
        if "x-precondition" in catalog().operation(op).http()["operation"]
    }
    assert REGISTRY.mutations == expected and expected
    assert "e201_ops_2" not in REGISTRY.mutations and "arch_c01_4" not in REGISTRY.mutations


@pytest.mark.parametrize(
    "operation",
    [
        pytest.param("e201_ops_2", id="read-only-post"),
        pytest.param("arch_c01_4", id="read"),
        pytest.param("not_an_operation", id="unknown"),
        pytest.param("e201_authoring_create", id="authoring-is-per-kind"),
    ],
)
def test_only_catalog_mutations_can_be_installed(operation):
    """No arbitrary or read operation can be given a handler."""
    with pytest.raises(ValueError):
        REGISTRY.with_handler(operation, _handler)


def test_each_mutation_is_typed_unavailable_until_its_owner_installs():
    """An uninstalled owner refuses with 503 dependency_unavailable; installing one is a new
    registry and the earlier registry is unchanged."""
    with pytest.raises(CommandRefusal) as refusal:
        REGISTRY.handler("e201_filters_create")
    assert (refusal.value.status, refusal.value.code) == (503, "dependency_unavailable")
    installed = REGISTRY.with_handler("e201_filters_create", _handler)
    assert installed.handler("e201_filters_create") is _handler
    with pytest.raises(CommandRefusal):
        REGISTRY.handler("e201_filters_create")
    with pytest.raises(ValueError):
        installed.with_handler("e201_filters_create", _handler)


def test_authoring_kinds_are_the_closed_table():
    """Only closed authoring kinds install; an arbitrary kind is a 400, an uninstalled one 503."""
    assert REGISTRY.kinds == tuple(catalog().kind_permissions())
    with pytest.raises(ValueError):
        REGISTRY.with_kind("ArbitraryJson", KindOwner(_handler, _handler), lambda *a: None)
    with pytest.raises(CommandRefusal) as arbitrary:
        REGISTRY.kind_owner("ArbitraryJson")
    with pytest.raises(CommandRefusal) as uninstalled:
        REGISTRY.kind_owner("KnowledgeDefinition")
    assert (arbitrary.value.status, uninstalled.value.status) == (400, 503)
    with pytest.raises(CommandRefusal) as store:
        REGISTRY.stored_kind("t", "synthetic", "a")
    assert store.value.status == 503


@pytest.mark.parametrize(
    ("operation", "phase"),
    [
        pytest.param("e201_authoring_create", "author", id="author"),
        pytest.param("e201_authoring_read", "read", id="read"),
        pytest.param("sem_c07_4", "run", id="run"),
        pytest.param("sem_c07_6", "descriptive_lock", id="lock"),
        pytest.param("e201_filters_create", None, id="not-milestone-bound"),
    ],
)
def test_phase_comes_from_the_operation_id(operation, phase):
    """Author, read, run and lock phases are selected by operation ID alone."""
    assert REGISTRY.phase(operation, lambda: pytest.fail("no stored purpose"), None) == phase


def test_claim_phase_comes_from_the_stored_purpose_only():
    """Promotion selects complete_claim only when the stored purpose relies on complete
    readiness (refused while no readiness provider exists), else ordinary_constituent; an
    unknown stored purpose refuses."""
    assert REGISTRY.phase("sem_c09_5", lambda: False, None) == "ordinary_constituent"
    with pytest.raises(CommandRefusal) as unavailable:
        REGISTRY.phase("sem_c09_5", lambda: True, None)
    assert unavailable.value.guard == "complete_readiness_unavailable"
    assert REGISTRY.phase("sem_c09_5", lambda: True, object()) == "complete_claim"
    with pytest.raises(CommandRefusal) as unknown:
        REGISTRY.phase("sem_c09_5", lambda: None, object())
    assert unknown.value.status == 503


@pytest.mark.parametrize(
    ("producer", "shown"),
    [
        *[pytest.param(s, s, id=s) for s in OPERATION_STATES],
        *[pytest.param(g, s, id=g) for g, s in G4_PRESENTATION.items()],
        pytest.param("compacting", None, id="no-presentation"),
    ],
)
def test_presentation_state(producer, shown):
    """G4 suspended/reconciliation_hold/blocked_dependency map to paused/outcome_unknown/
    blocked; any other unknown producer state has no presentation."""
    assert presentation_state(producer) == shown


def test_every_job_state_has_exactly_its_contracted_presentation():
    """The literal map over the kernel's whole state table (ADR-125 section 5): queued states are
    waiting, never running or succeeded; a dead letter failed; a quarantine blocked. A job
    state added without a presentation fails here."""
    assert {state: presentation_state(state) for state in JOB_STATES} == {
        "waiting": "waiting",
        "ready": "waiting",
        "retry_wait": "waiting",
        "running": "running",
        "cancel_requested": "cancel_requested",
        "cancelled": "cancelled",
        "succeeded": "succeeded",
        "reconciliation_hold": "outcome_unknown",
        "suspended": "paused",
        "blocked_dependency": "blocked",
        "quarantined": "blocked",
        "dead_letter": "failed",
    }


@pytest.mark.parametrize(
    ("producer", "shown"),
    [
        ("ready", "waiting"),
        ("retry_wait", "waiting"),
        ("dead_letter", "failed"),
        ("quarantined", "blocked"),
    ],
)
def test_a_receipt_in_an_added_state_keeps_the_exact_producer_state(producer, shown):
    """The four states the job owner's reading added: the receipt shows the presentation and
    keeps the owner's G4 state beside it."""
    ref = Ref("urn:test", "Record", "one")
    receipt = Operation(
        "arch_c11_7", "command", ref, "job", producer, Progress(0, 1, "attempt", None), "root",
        (), ref,
    )  # fmt: skip
    wire = receipt.wire()
    assert (wire["state"], wire["producer_state"], wire["failure"]) == (shown, producer, None)


def test_every_mutation_names_its_own_canonical_route_and_the_one_bootstrap():
    """Route successors (REQ-P2-ADMIN-0005): each dispatchable mutation has exactly one
    method+route, names itself as the precondition target and the one bootstrap read, and no
    two operations share a route."""
    seen = {}
    for op in sorted(REGISTRY.mutations):
        http = catalog().operation(op).http()
        rule = http["operation"]["x-precondition"]
        assert rule["target_operation_id"] == op
        assert rule["bootstrap_operation_id"] == "e201_precondition_read"
        assert rule["http_header"] == "If-Match"
        assert rule["rule"] in ("collection_admission", "resource_and_admission")
        route = (http["method"], http["path"])
        assert route not in seen, (op, seen.get(route))
        seen[route] = op
    assert len(seen) == len(REGISTRY.mutations)


def test_an_owner_may_declare_the_one_purpose_its_operation_runs_under():
    """``with_handler(..., purpose=...)`` (ADR-124 §3): another purpose is refused 403
    ``purpose_differs``; without a declaration any purpose stays the protocol's reading; the
    declaration survives later installations, including a kind owner's."""
    plain = REGISTRY.with_handler("e201_filters_create", _handler)
    assert plain.declared_purpose("e201_filters_create") is None
    plain.require_purpose("e201_filters_create", "anything")  # no declaration: unchanged
    bound = REGISTRY.with_handler("e201_filters_create", _handler, purpose="filters")
    assert bound.declared_purpose("e201_filters_create") == "filters"
    bound.require_purpose("e201_filters_create", "filters")
    with pytest.raises(CommandRefusal) as refusal:
        bound.require_purpose("e201_filters_create", "other")
    assert (refusal.value.status, refusal.value.code, refusal.value.guard) == (
        403,
        "forbidden",
        "purpose_differs",
    )
    kind = next(iter(catalog().kind_permissions()))
    later = bound.with_kind(kind, KindOwner(_handler, lambda *a: None), lambda *a: None)
    later = later.with_handler("arch_c02_6", _handler)
    assert later.declared_purpose("e201_filters_create") == "filters"
    for bad in ("", 7):
        with pytest.raises(ValueError):
            REGISTRY.with_handler("e201_filters_create", _handler, purpose=bad)  # type: ignore[arg-type]
