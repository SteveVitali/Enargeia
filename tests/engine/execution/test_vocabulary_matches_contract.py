"""The kernel's closed vocabulary is the pinned G4 contract's, value for value.

The G4 contract is a frozen design artifact (original SHA-256 pinned by the J1 schema catalog),
so these comparisons are invariants, not pins of a living record.
"""

from __future__ import annotations

import pytest

from engine import execution
from engine.execution import vocabulary
from tests.support.execution import g4_contract


def _defs() -> dict[str, object]:
    return g4_contract()["design_schema"]["$defs"]  # type: ignore[no-any-return]


def test_job_states_are_the_contract_states_in_order() -> None:
    """The twelve job states are exactly G4 ``/job_states`` and the JobSpec state enum."""
    assert list(execution.JOB_STATES) == g4_contract()["job_states"]
    assert list(execution.JOB_STATES) == _defs()["JobSpec"]["properties"]["state"]["enum"]  # type: ignore[index]


def test_budget_dimensions_are_the_contract_dimensions() -> None:
    """The counted dimensions are G4 ``/budget_dimensions``; with cash they are the ledger's."""
    assert list(execution.BUDGET_DIMENSIONS) == g4_contract()["budget_dimensions"]
    spent = _defs()["BudgetLedger"]["properties"]["spent"]["required"]  # type: ignore[index]
    assert [*execution.BUDGET_DIMENSIONS, execution.CASH_DIMENSION] == spent


def test_dependency_predicates_kinds_and_attempt_enums_are_the_contract_values() -> None:
    """Predicates, job kinds and every Attempt enum equal the G4 design schema."""
    defs = _defs()
    assert list(execution.DEPENDENCY_PREDICATES) == g4_contract()["dependency_predicates"]
    assert list(execution.JOB_KINDS) == defs["JobSpec"]["properties"]["kind"]["enum"]  # type: ignore[index]
    attempt = defs["Attempt"]["properties"]  # type: ignore[index]
    assert list(execution.EFFECT_STATES) == attempt["effect_state"]["enum"]
    assert list(execution.FAILURE_CLASSES) == attempt["failure_class"]["anyOf"][0]["enum"]
    assert list(vocabulary.CLOCK_BASES) == attempt["observed_clock_basis"]["enum"]


def test_g2_projections_are_the_bridge_projections() -> None:
    """Worker-lease and outbox projections equal the G4 persistence bridge for every state."""
    bridge = g4_contract()["g2_persistence_bridge"]
    assert dict(execution.WORKER_LEASE_PROJECTION) == bridge["worker_state_projection"]
    assert dict(execution.OUTBOX_PROJECTION) == bridge["outbox_state_projection"]


def test_every_proposed_limit_is_carried() -> None:
    """No G4 ``/proposed_limits`` entry is dropped (the agent limits and the cash-cap rule
    included); only the status note is not a limit."""
    assert set(vocabulary.PROPOSED_LIMITS) == set(g4_contract()["proposed_limits"]) - {"status"}


@pytest.mark.parametrize("name", sorted(vocabulary.PROPOSED_LIMITS))
def test_proposed_limits_are_the_unadopted_contract_defaults(name: str) -> None:
    """Each proposed default equals G4 ``/proposed_limits`` (unadopted; approved limits win)."""
    contract = g4_contract()["proposed_limits"]
    key = {"job_attempts_total": "job_attempts_total"}.get(name, name)
    assert vocabulary.PROPOSED_LIMITS[name] == contract[key]


def test_transitions_stay_inside_the_job_states() -> None:
    """Every permitted transition joins two declared states and no terminal state is left."""
    states = set(execution.JOB_STATES)
    for source, target in execution.TRANSITIONS:
        assert source in states and target in states
        assert source not in execution.TERMINAL_STATES
    assert {"waiting", "ready"} == execution.INITIAL_STATES
    assert {"ready", "retry_wait"} == execution.CLAIMABLE_STATES


@pytest.mark.parametrize(
    ("source", "target"),
    [
        pytest.param("succeeded", "ready", id="success-is-final"),
        pytest.param("cancelled", "ready", id="cancellation-is-final"),
        pytest.param("waiting", "running", id="no-claim-while-waiting"),
        pytest.param("quarantined", "ready", id="no-automatic-retry-of-meaning-failure"),
        pytest.param("reconciliation_hold", "running", id="hold-never-claims-directly"),
        pytest.param("running", "cancelled", id="running-cancels-through-cancel-requested"),
        # Operator decision B57: a completed cancellation succeeds only through a hold and a
        # currently authorized lookup.
        pytest.param("cancel_requested", "succeeded", id="b57-no-success-from-cancel-requested"),
    ],
)
def test_transitions_outside_the_table_are_refused(source: str, target: str) -> None:
    """A state change outside the G4 section 3 table is refused."""
    with pytest.raises(execution.ExecutionRefusal) as refused:
        execution.require_transition(source, target)
    assert refused.value.code == "invalid_transition"


def test_the_transition_table_is_section_3_plus_exactly_the_b57_amendment() -> None:
    """``TRANSITIONS`` is the G4 section 3 table plus the operator-approved amendment B57: the
    two reconciliation exits (a) dead letter and (b) cancelled, and nothing else (ADR-107)."""
    assert {
        ("reconciliation_hold", "dead_letter"),
        ("reconciliation_hold", "cancelled"),
    } == execution.B57_AMENDMENT
    assert not execution.B57_AMENDMENT & execution.SECTION_3_TRANSITIONS
    assert execution.TRANSITIONS == execution.SECTION_3_TRANSITIONS | execution.B57_AMENDMENT
    for pair in execution.B57_AMENDMENT:
        execution.require_transition(*pair)
    into_success = {s for s, t in execution.TRANSITIONS if t == "succeeded"}
    assert into_success == {"running", "reconciliation_hold"}
