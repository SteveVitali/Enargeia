"""Every G4 contract case is either exercised by a named kernel test or routed to its later
owner, so no case obligation is silently dropped (the G4 contract is frozen; ADR-106 §6).

``kernel`` cases name the test that drives them on the isolated fixture; ``owner`` cases name
the owner and the reason the kernel cannot discharge them. Fixture results are not the cases'
mounted, runtime or live proof, which stays with each case's ``future_proof_owner``.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.support.execution import g4_contract

HERE = Path(__file__).parent
KERNEL = {
    "G4-JOB-01": (
        "test_leases_and_retry.py",
        "test_an_expired_holder_cannot_commit_after_a_new_claim",
    ),
    "G4-JOB-02": ("test_transactions_pg.py", "test_cancel_before_acceptance_rejects_the_effect"),
    "G4-JOB-03": ("test_transactions_pg.py", "test_accepted_work_survives_a_later_cancellation"),
    "G4-JOB-04": ("test_leases_and_retry.py", "test_a_heartbeat_cannot_pass_the_absolute_deadline"),
    "G4-JOB-05": (
        "test_root_ledger.py",
        "test_a_reservation_survives_a_restart_and_bounds_the_next",
    ),
    "G4-JOB-06": ("test_root_ledger.py", "test_hidden_retries_and_children_debit_the_same_root"),
    "G4-JOB-07": ("test_transactions_pg.py", "test_a_refused_transaction_changes_nothing"),
    "G4-JOB-08": (
        "test_transactions_pg.py",
        "test_an_unknown_outcome_holds_and_reconciles_under_the_same_key",
    ),
    "G4-JOB-09": (
        "test_dependencies_and_effects.py",
        "test_same_key_different_request_conflicts_even_after_acceptance",
    ),
    "G4-JOB-10": (
        "test_dependencies_and_effects.py",
        "test_readiness_needs_the_exact_result_predicate",
    ),
    "G4-JOB-25": ("test_root_ledger.py", "test_unknown_or_unauthorized_cash_blocks_a_paid_call"),
    "G4-JOB-27": (
        "test_transactions_pg.py",
        "test_an_exhausted_reconciliation_allowance_stays_an_owned_hold",
    ),
}
OWNER = {
    "G4-JOB-11": "F2 partition completeness: the acceptance owner (DATA)",
    "G4-JOB-12": "F2/F5 comparable frames and events: the acceptance and event owners",
    "G4-JOB-13": "F2/G3 fetch classification: the collector and fetch-validator owners",
    "G4-JOB-14": "F4/H5 representation vs meaning: repair owner; release-only (OPS04), D-FUND06-6",
    "G4-JOB-15": "G3/G4 agent tool capability: no agent dispatch exists; agent tasks are later",
    "G4-JOB-16": "F4/I1 agent evidence and abstention: later agent-task owner",
    "G4-JOB-17": "release guard (tested A deployed B): release-only (OPS04/G5), D-FUND06-6",
    "G4-JOB-18": "F2/F6 replay levels: the replay owner",
    "G4-JOB-19": "F6/G3 policy epoch after staging: the TX-A writer (staged expected epoch), OPS03",
    "G4-JOB-20": "G3 correction authority after cancellation: the correction-lane owner",
    "G4-JOB-21": "corrective reserve: duty owner (G6/H5); release-only (OPS04), D-FUND06-6",
    "G4-JOB-22": "provider dedup expiry: the billing reconciler (G2 ProviderCommand), D-FUND06-7",
    "G4-JOB-23": "sibling quota consumer: the release worker (G2 UsageConsumer), D-FUND06-7",
    "G4-JOB-24": "rollback with a newer barrier: G5 recovery (OPS01/OPS04), D-FUND06-6",
    "G4-JOB-26": "F5 occurrence identity through repair: the event owner",
    "G4-JOB-28": "clock ambiguity and skew suspension: measured by G5 (OPS01/OPS04), D-FUND06-2",
    "G4-JOB-29": "forbidden dedup selector: F6/G2 retention owners (OPS03), D-FUND06-7",
    "G4-JOB-30": "gateway compromise residual: G3/G5 security operations, D-FUND06-7",
}


DEFERRED = {
    "D-FUND06-6": ("G4-JOB-14", "G4-JOB-17", "G4-JOB-21", "G4-JOB-24"),
    "D-FUND06-7": ("G4-JOB-22", "G4-JOB-23", "G4-JOB-29", "G4-JOB-30"),
}


def test_routed_cases_without_an_earlier_row_name_their_deferral() -> None:
    """The release-only and other-owner cases name the DEFERRALS row that keeps them (the
    rows themselves are in the append-only deferral ledger, not pinned here)."""
    assert sorted(c for cases in DEFERRED.values() for c in cases) == sorted(
        c for c, text in OWNER.items() if "D-FUND06-6" in text or "D-FUND06-7" in text
    )
    for row, cases in DEFERRED.items():
        for case_id in cases:
            assert row in OWNER[case_id], case_id


def test_every_contract_case_is_dispositioned_once() -> None:
    """The kernel and owner tables partition exactly the pinned contract's case IDs."""
    ids = [case["id"] for case in g4_contract()["cases"]]
    assert len(ids) == len(set(ids)) == 30
    assert not set(KERNEL) & set(OWNER)
    assert set(KERNEL) | set(OWNER) == set(ids)


@pytest.mark.parametrize("case_id", sorted(KERNEL))
def test_each_kernel_case_names_an_existing_test(case_id: str) -> None:
    """The named kernel test exists in the named module (a rename cannot orphan a case)."""
    module, name = KERNEL[case_id]
    tree = ast.parse((HERE / module).read_text(encoding="utf-8"))
    names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert name in names, f"{case_id}: {module}::{name} is missing"
