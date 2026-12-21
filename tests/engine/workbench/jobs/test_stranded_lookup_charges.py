"""Stranded lookup charges: what a refused first charge leaves, how a reconcile's recovery pass is
bounded, and which store failures count as contention (ADR-128 §4, D-OPS02-16 (p)-(r)).

Offline: the job store is a fake that runs each act on a placeholder connection, and the
kernel's ``charge_lookup`` is replaced by a scripted one, so only the owner's bookkeeping is
under test (the database legs are ``test_reconciliation_charges_pg.py``).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.execution import ChargedLookup, ExecutionRefusal
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import owner as owner_module
from engine.workbench.jobs.owner import JobsOwner, StrandedLookup, UnchargeableLookup
from engine.workbench.jobs.store import LOCK_WAIT, JobStore


class _Store:
    """Runs each act at once on a placeholder connection; every scope is visible."""

    def __init__(self) -> None:
        self.visible_scopes = frozenset({"scope-a"})

    def act(self, tenant_id: str, act: Any) -> Any:
        return act(object())

    def visible(self, grant: Any) -> frozenset[str]:
        return self.visible_scopes


class _Charges:
    """The scripted kernel charge: ``answers[lookup_id]`` is raised (a list: one per call)."""

    def __init__(self) -> None:
        self.answers: dict[str, list[BaseException]] = {}
        self.calls: list[str] = []

    def __call__(self, conn: Any, job_id: str, lookup_id: str, context: Any) -> ChargedLookup:
        self.calls.append(lookup_id)
        pending = self.answers.get(lookup_id)
        if pending:
            raise pending.pop(0)
        return ChargedLookup(job_id, lookup_id)


@pytest.fixture
def charges(monkeypatch: pytest.MonkeyPatch) -> _Charges:
    scripted = _Charges()
    monkeypatch.setattr(owner_module, "charge_lookup", scripted)
    return scripted


@pytest.fixture
def owner(charges: _Charges) -> JobsOwner:
    return JobsOwner(_Store(), catalog(), charge_patience=0)  # type: ignore[arg-type]


def _lookup(lookup_id: str, tenant: str = "t1", scope: str = "scope-a") -> StrandedLookup:
    return StrandedLookup(tenant, scope, f"job-{lookup_id}", lookup_id, 1)


def _strand(owner: JobsOwner, *lookups: StrandedLookup) -> None:
    """Seed stranded lookups the way a charge whose write failed leaves them."""
    for lookup in lookups:
        owner._strand(lookup)


def _ids(found: tuple[Any, ...]) -> list[str]:
    return [getattr(item, "lookup", item).lookup_id for item in found]


# --- (p) a refused first charge is kept as charge_stranded_lookups keeps it --------------------


def test_a_first_charge_refused_for_a_transient_reason_is_stranded(owner, charges):
    charges.answers["l1"] = [ExecutionRefusal("clock_unavailable", "fixture")]
    with pytest.raises(ExecutionRefusal):
        owner._charge(_lookup("l1"))
    assert _ids(owner.stranded_lookups()) == ["l1"] and owner.unchargeable_lookups() == ()
    assert owner.charge_stranded_lookups("t1") == 1
    assert owner.stranded_lookups() == () and charges.calls == ["l1", "l1"]


@pytest.mark.parametrize("code", ["budget_inconsistent", "job_missing", "invalid_budget"])
def test_a_first_charge_refused_for_a_permanent_reason_is_recorded_and_never_retried(
    owner, charges, code
):
    charges.answers["l2"] = [ExecutionRefusal(code, "fixture")]
    with pytest.raises(ExecutionRefusal):
        owner._charge(_lookup("l2"))
    assert owner.stranded_lookups() == ()
    assert owner.unchargeable_lookups() == (UnchargeableLookup(_lookup("l2"), code),)
    assert owner.charge_stranded_lookups() == 0 and charges.calls == ["l2"]


def test_a_first_charge_whose_reservation_is_gone_is_neither_stranded_nor_unchargeable(
    owner, charges
):
    charges.answers["l3"] = [ExecutionRefusal("reservation_missing", "fixture")]
    with pytest.raises(ExecutionRefusal):
        owner._charge(_lookup("l3"))
    assert owner.stranded_lookups() == () and owner.unchargeable_lookups() == ()


# --- (q) the recovery pass is bounded; permanent refusals stop retrying -------------------------


def test_a_pass_starts_at_most_its_limit_of_charges(owner, charges):
    _strand(owner, *(_lookup(f"s{i}") for i in range(10)))
    assert owner.charge_stranded_lookups("t1", limit=3) == 3
    assert charges.calls == ["s0", "s1", "s2"] and len(owner.stranded_lookups()) == 7


def test_a_pass_whose_time_is_spent_starts_no_charge(owner, charges):
    _strand(owner, _lookup("s1"))
    assert owner.charge_stranded_lookups("t1", seconds=0) == 0
    assert charges.calls == [] and _ids(owner.stranded_lookups()) == ["s1"]


def test_a_lookup_that_keeps_failing_goes_behind_the_others(owner, charges):
    _strand(owner, _lookup("a"), _lookup("b"))
    charges.answers["a"] = [CommandRefusal("current_authority_unknown", 503, LOCK_WAIT)]
    assert owner.charge_stranded_lookups("t1", limit=1) == 0
    assert _ids(owner.stranded_lookups()) == ["b", "a"]
    assert owner.charge_stranded_lookups("t1", limit=1) == 1
    assert charges.calls == ["a", "b"] and _ids(owner.stranded_lookups()) == ["a"]


def test_a_stranded_lookup_refused_for_a_permanent_reason_is_tried_once(owner, charges):
    _strand(owner, _lookup("p"))
    charges.answers["p"] = [ExecutionRefusal("budget_inconsistent", "fixture")]
    assert owner.charge_stranded_lookups() == 0
    assert owner.charge_stranded_lookups() == 0
    assert charges.calls == ["p"] and owner.stranded_lookups() == ()
    assert _ids(owner.unchargeable_lookups()) == ["p"]


def test_a_reconcile_runs_one_bounded_pass_over_the_callers_visible_scopes(owner, monkeypatch):
    seen: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    class Stop(Exception):
        pass

    def recorded(*args: Any, **kwargs: Any) -> int:
        seen.append((args, kwargs))
        raise Stop

    monkeypatch.setattr(owner, "charge_stranded_lookups", recorded)
    with pytest.raises(Stop):
        owner.reconcile(SimpleNamespace(scope=SimpleNamespace(tenant_id="t1")))  # type: ignore[arg-type]
    assert seen == [
        (
            ("t1",),
            {
                "scopes": frozenset({"scope-a"}),
                "limit": owner_module.STRANDED_PER_RECONCILE,
                "seconds": owner_module.STRANDED_SECONDS,
            },
        )
    ]


# --- (r) the tenant and scope filters; contention classification -------------------------------


def test_a_pass_for_one_tenant_charges_only_that_tenants_lookups(owner, charges):
    _strand(owner, _lookup("t1-a"), _lookup("t2-a", tenant="t2"), _lookup("t1-b"))
    assert owner.charge_stranded_lookups("t1") == 2
    assert charges.calls == ["t1-a", "t1-b"] and _ids(owner.stranded_lookups()) == ["t2-a"]


def test_a_pass_for_some_scopes_charges_only_their_lookups(owner, charges):
    _strand(owner, _lookup("seen"), _lookup("hidden", scope="scope-b"))
    assert owner.charge_stranded_lookups("t1", scopes=frozenset({"scope-a"})) == 1
    assert charges.calls == ["seen"] and _ids(owner.stranded_lookups()) == ["hidden"]


class _Connection:
    def execute(self, *args: Any) -> None:
        return None

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None

    def close(self) -> None:
        return None


@pytest.mark.parametrize(
    ("error", "guard"),
    [
        pytest.param(psycopg.errors.LockNotAvailable("fixture"), LOCK_WAIT, id="lock-timeout"),
        pytest.param(psycopg.errors.DeadlockDetected("fixture"), LOCK_WAIT, id="deadlock"),
        pytest.param(psycopg.errors.SerializationFailure("fixture"), LOCK_WAIT, id="serialization"),
        pytest.param(psycopg.errors.QueryCanceled("fixture"), "jobs_database", id="other"),
    ],
)
def test_contention_is_told_apart_from_other_database_errors(error, guard):
    store = JobStore(_Connection, lambda conn, scope: None, lambda grant: frozenset())  # type: ignore[arg-type,return-value]

    def act(conn: Any) -> None:
        raise error

    with pytest.raises(CommandRefusal) as refused:
        store.act("t1", act)
    assert (refused.value.status, refused.value.code, refused.value.guard) == (
        503,
        "current_authority_unknown",
        guard,
    )
