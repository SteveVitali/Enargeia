"""An owner that raises has said nothing (ADR-256 §5): every question a lock, an invalidation, a
read or a run admission asks another owner is then unknown authority, and nothing is recorded."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.evaluation_runs import RunRefusal
from engine.evaluation_runs.records import answered
from tests.support.evaluation_design import REALM, ext_ref
from tests.support.evaluation_runs import RunWorld, run_world

Break = Callable[[RunWorld], None]


def _evidence(world: RunWorld) -> None:
    world.evidence.fails.add("impact")


def _appointment(world: RunWorld) -> None:
    world.design.authorities.fails = True


def _arm(world: RunWorld) -> None:
    world.artifacts.fails.add("arm")


def _artifact(world: RunWorld) -> None:
    world.artifacts.fails.add("current")


def _producer(world: RunWorld) -> None:
    world.observations.fails = True


def _garbled(world: RunWorld) -> None:
    world.evidence.resolves = lambda *a: True  # type: ignore[method-assign,assignment,return-value]


OWNERS = [
    pytest.param(_evidence, "impact_authority_unknown", id="evidence"),
    pytest.param(_garbled, "impact_authority_unknown", id="no-standing"),
    pytest.param(_appointment, "reviewer_authority_unknown", id="appointment"),
    pytest.param(_arm, "arm_identity_unknown:", id="arm"),
    pytest.param(_artifact, "artifact_authority_unknown", id="artifact"),
    pytest.param(_producer, "observation_authority_unknown", id="producer"),
]


def _refusal(call: Any) -> RunRefusal:
    with pytest.raises(RunRefusal) as caught:
        call()
    return caught.value


@pytest.mark.parametrize(("break_", "code"), OWNERS)
def test_a_raising_owner_is_unknown_authority(world: RunWorld, break_: Break, code: str) -> None:
    run = world.reviewed()
    world.lock(run, index=1)
    before = world.runs.runs(REALM, tenant_id=world.design.tenant)
    break_(world)
    for call in (lambda: world.lock(run), lambda: world.current(run, 1)):
        refused = _refusal(call)
        assert refused.kind == "unavailable" and refused.code.startswith(code)
    assert world.runs.runs(REALM, tenant_id=world.design.tenant) == before


def test_a_raising_basis_owner_never_records_an_invalidation(world: RunWorld) -> None:
    run = world.reviewed()
    basis = world.evidence.hold("basis", ext_ref("Incident", "incident-1"))
    world.evidence.fails.add("basis")
    assert _refusal(lambda: world.invalidate(run, basis_refs=[basis])).kind == "unavailable"
    world.evidence.fails.clear()
    _, outcome = world.invalidate(run, basis_refs=[basis])
    assert outcome.invalidation is not None


@pytest.mark.parametrize(("break_", "code"), [
    pytest.param(_arm, "arm_identity_unknown:", id="arm"),
    pytest.param(_artifact, "artifact_authority_unknown", id="artifact"),
])  # fmt: skip
def test_a_raising_owner_admits_no_run(break_: Break, code: str) -> None:
    world = run_world("A")
    charter = world.charter()
    break_(world)
    refused = _refusal(lambda: world.admit(charter))
    assert refused.kind == "unavailable" and refused.code.startswith(code)
    assert world.jobs.admitted == []


def test_a_raising_budget_owner_admits_no_run(monkeypatch: pytest.MonkeyPatch) -> None:
    world = run_world("A")
    charter = world.charter()

    def unreachable(*_: Any) -> str:
        raise TimeoutError("synthetic")

    monkeypatch.setattr(world.jobs, "root_state", unreachable)
    assert _refusal(lambda: world.admit(charter)).code == "budget_root_unknown"


def test_only_an_owners_own_unknown_keeps_its_code() -> None:
    def refuse(kind: Any) -> Callable[[], None]:
        def ask() -> None:
            raise RunRefusal(kind, "owner_said_so")

        return ask

    assert _refusal(lambda: answered(refuse("unavailable"), "x_unknown")).code == "owner_said_so"
    other = _refusal(lambda: answered(refuse("conflict"), "x_unknown", "/x"))
    assert (other.kind, other.code, other.pointer) == ("unavailable", "x_unknown", "/x")
