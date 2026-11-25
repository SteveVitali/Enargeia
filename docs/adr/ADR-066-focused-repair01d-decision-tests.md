# ADR-066 — Focused REPAIR01D decision tests for the AC1–5 comparisons

- **Date:** 2026-11-25
- **Status:** Proposed
- **Ticket:** REPAIR01D, AC1, AC2 and AC4 (verification.md item 2)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Verification item 2 requires each new check to fail on the predecessor, fail again when only that decision is removed from a copy of the corrected code, and pass on an intact valid neighbor. The existing regression tests mask three corrected decisions behind a neighboring guard. A single removal therefore leaves them green.

1. The restricted activation owner precheck runs before out-of-lock password hashing. The commit-lock recheck still refuses, so `test_activation_requires_pending_owner_at_commit` stays green without the precheck.
2. The fresh validity interval is applied at two points. `_wire_challenge` handles the public entry and `_redeemable` the restricted one. `test_redemption_interval_and_boundaries` redeems verification and reset only through the public entry. It does not assert the public status for an invalid interval. Its `inverted` case also fixes the event before moving issuance, so the pre-issue edge decides that case.
3. A historical reset copy checks its own recorded consumption event, proof reference and proof kind. For verification, `verified_mailbox` re-checks the same challenge. No existing test exercises the reset copy.

## Decision

Add `tests/engine/foundation/fund03/test_repair01d_decisions.py`. Existing tests, assertions, fixtures, expected values and digests are unchanged. The new module only imports `MAILBOX`, `PASSWORD` and `stores` from `test_challenge_transitions.py`.

| New test | Original intent (ticket 115d) | Exact difference from existing tests |
|---|---|---|
| `test_restricted_verify_refuses_inconsistent_owner_before_hashing` | Criterion 1 requires resolution of the owner under the lock, followed by a recheck after hashing. | Counts `_hash` calls. An inconsistent owner must refuse with zero hashes. The valid neighbor hashes once and activates. |
| `test_fresh_interval_decides_each_entry_form` | Criterion 2 checks fresh redemption at both entry forms. Criterion 4 defines the public and restricted wire classifiers. | Covers restricted `verify_mailbox`/`complete_password_reset` and public token entries. Checks pre-issue, overlong, inverted (event after the moved issuance) and exact expiry cases. Valid lower/upper edges are neighbors. Asserts public 403 `proof_required`, public 410 `expired` and restricted 400 `invalid_code`. Store snapshots must stay unchanged, apart from the existing elapsed bookkeeping. |
| `test_historical_reset_copy_requires_its_exact_recorded_proof` | Criteria 2 and 4 require an exact consumed proof with a valid recorded event before a historical copy. | A genuine same-key reset replay after two days is the neighbor. Corrupting `consumed_at` (pre-issue, exact expiry or naive), `proof_ref` or `proof_kind` must give 403 `proof_required` at both entries, with no store change. |

## Consequences

These tests fail on predecessor `aaeb1491`. Each also fails when the corresponding single decision is removed from a copy of `5f680797`. The receipts are in `docs/build/reports/REPAIR01D-ac1-5-proof/`. The tests run in the normal suite and add no product code. They do not replace the original tests' observations.

## Alternatives

Editing the existing tests' parameters or assertions would change accepted evidence. Removing two layered guards at once would not satisfy the single-decision rule. Those joint removals are recorded separately and are not counted as single-decision proof.

## Revisit trigger

Reopen if `_pending_owner`, `_proof_event`, `_redeemable`, `_wire_challenge` or the reset replay path changes. Also reopen if a later test makes one of these tests redundant.
