"""Every kernel refusal answers its own Problem status, never a guessed 409 (ADR-127 §6a)."""

from __future__ import annotations

import re

import pytest

from engine.execution import ExecutionRefusal
from engine.workbench.jobs import store
from tests.support.paths import REPO_ROOT

_RAISED = re.compile(r'ExecutionRefusal\(\s*"([a-z_]+)"')


def kernel_codes() -> set[str]:
    """Every refusal code ``engine.execution`` raises, read from its source."""
    found: set[str] = set()
    for path in sorted((REPO_ROOT / "engine/execution").glob("*.py")):
        found |= set(_RAISED.findall(path.read_text(encoding="utf-8")))
    return found


def test_every_kernel_refusal_code_is_mapped_explicitly() -> None:
    codes = kernel_codes()
    assert len(codes) > 40, "the scan found the kernel's refusals"
    assert sorted(codes - set(store._REFUSALS)) == []


@pytest.mark.parametrize(
    ("code", "problem"),
    [
        pytest.param("invalid_budget", ("current_authority_unknown", 503)),
        pytest.param("invalid_outcome", ("current_authority_unknown", 503)),
        pytest.param("lease_missing", ("current_authority_unknown", 503)),
        pytest.param("transaction_required", ("current_authority_unknown", 503)),
        pytest.param("attempt_missing", ("current_authority_unknown", 503)),
        pytest.param("budget_inconsistent", ("current_authority_unknown", 503)),
        pytest.param("cash_unbounded", ("invalid_semantics", 422)),
        pytest.param("cash_cap_unset", ("invalid_semantics", 422)),
        pytest.param("cash_unset", ("invalid_semantics", 422)),
        pytest.param("invalid_identifier", ("invalid_request", 400)),
        pytest.param("budget_root_scope", ("absent", 404)),
        pytest.param("budget_expired", ("budget_exhausted", 429)),
        pytest.param("reconciliation_exhausted", ("budget_exhausted", 429)),
        pytest.param("policy_epoch_changed", ("stale_version", 412)),
        pytest.param("attempt_changed", ("conflict", 409)),
        pytest.param("stale_fence", ("conflict", 409)),
        # ADR-128 §5: the owner's own tenantless plan is not the client's to resolve; the
        # job's deadline is a state the caller sees (approval expiry never reaches this owner).
        pytest.param("tenant_required", ("current_authority_unknown", 503)),
        pytest.param("deadline", ("conflict", 409)),
        pytest.param("a_code_the_kernel_never_raised", ("current_authority_unknown", 503)),
    ],
)
def test_a_kernel_refusal_answers_its_own_status(code: str, problem: tuple[str, int]) -> None:
    refusal = store.refused(ExecutionRefusal(code, "fixture"))
    assert ((refusal.code, refusal.status), refusal.guard) == (problem, code)
