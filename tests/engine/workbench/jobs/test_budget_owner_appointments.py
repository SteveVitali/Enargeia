"""Budget owners are appointed for one tenant: a bare set of principals is refused everywhere the
mount takes its appointments (ADR-127 §4)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.execution import Appointment, appointments
from engine.scheduling import JobWorker
from engine.workbench.jobs import JobsOwner


@pytest.mark.parametrize(
    "values",
    [
        pytest.param(("principal-1",), id="a-bare-principal"),
        pytest.param((("t1", "principal-1"),), id="a-pair"),
        pytest.param((Appointment("", "principal-1"),), id="an-empty-tenant"),
        pytest.param((Appointment("t1", "p" * 257),), id="an-oversized-principal"),
        pytest.param((Appointment("t1", 7),), id="a-number"),  # type: ignore[arg-type]
    ],
)
def test_only_appointments_of_one_tenant_are_taken(values: Any) -> None:
    with pytest.raises(TypeError):
        appointments(values)
    with pytest.raises(TypeError):
        JobsOwner(None, None, budget_owners=values)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        JobWorker(None, None, "s", "t1", {}, budget_owners=values)  # type: ignore[arg-type]


def test_a_mount_cannot_replace_its_appointments_with_a_bare_set() -> None:
    appointed = Appointment("t1", "principal-1")
    owner = JobsOwner(None, None, budget_owners=(appointed,))  # type: ignore[arg-type]
    worker = JobWorker(None, None, "s", "t1", {}, budget_owners=(appointed,))  # type: ignore[arg-type]
    assert owner.budget_owners == worker.budget_owners == frozenset({appointed})
    for mounted in (owner, worker):
        with pytest.raises(TypeError):
            mounted.budget_owners = frozenset({"principal-1"})  # type: ignore[arg-type]
        assert mounted.budget_owners == frozenset({appointed})


def test_nothing_is_appointed_by_default() -> None:
    assert JobsOwner(None, None).budget_owners == frozenset()  # type: ignore[arg-type]
    assert JobWorker(None, None, "s", "t1", {}).budget_owners == frozenset()  # type: ignore[arg-type]
