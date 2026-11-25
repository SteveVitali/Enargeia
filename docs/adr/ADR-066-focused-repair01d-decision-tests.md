# ADR-066 — Focused REPAIR01D decision tests for the AC1–5 comparisons

- **Date:** 2026-11-25
- **Status:** Proposed
- **Ticket:** REPAIR01D, AC1, AC2, AC4 and AC5 (verification.md item 2)
- **Updated:** 2026-11-25, second pass after the independent review; third pass for the release-time prepared grant; fourth pass after the independent recheck (unpushed, amended in place)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Verification item 2 requires each new check to fail on the predecessor, fail again when only that decision is removed from a copy of the corrected code, and pass on an intact valid neighbor. The existing regression tests mask three corrected decisions behind a neighboring guard. A single removal therefore leaves them green.

1. The restricted activation owner precheck runs before out-of-lock password hashing. The commit-lock recheck still refuses, so `test_activation_requires_pending_owner_at_commit` stays green without the precheck.
2. The fresh validity interval is applied at two points. `_wire_challenge` handles the public entry and `_redeemable` the restricted one. `test_redemption_interval_and_boundaries` redeems verification and reset only through the public entry. It does not assert the public status for an invalid interval. Its `inverted` case also fixes the event before moving issuance, so the pre-issue edge decides that case.
3. A historical reset copy checks its own recorded consumption event, proof reference and proof kind. For verification, `verified_mailbox` re-checks the same challenge. No existing test exercises the reset copy.

The independent review of the first pass found seven more decisions that no existing test reaches on its own:

4. the public principal-ID binding in `_wire_challenge` (403), which the restricted layers would otherwise answer with 400;
5. change-email's requirement that the old mailbox's reverse-index entry belongs to the same principal, a cross-account effect;
6. `verified_mailbox` refusing a principal row whose ID differs from its key;
7. the change-email replay's UTC event clock before it returns its copy;
8. owner clocks that are aware but not UTC. Existing cases use naive or wrong-typed clocks, so removing the UTC check only lets an exception escape;
9. the registration reader's callable control witness;
10. `_prior_account_effect` checking the historical copy without the public acknowledgement facts.

A third pass closes the reader's release-time `scope != prepared` comparison. All 866 non-PG fund03/admin01a1 tests passed with it removed:

11. the grant object the registration result was prepared from must still equal the prepared copy at release, even when the changed grant and the live answer are each individually valid.

The independent recheck found one more decision that no test reaches alone:

12. `_wire_challenge`'s UTC event-clock check before a consumed proof's historical copy. The copy's recorded consumption event is UTC, so `_proof_event` does not decide the replay clock. Without the check, a same-key verify or reset replay with a naive or +01:00 clock returns the stored result at both entries.

## Decision

Add `tests/engine/foundation/fund03/test_repair01d_decisions.py`. Existing tests, assertions, fixtures, expected values and digests are unchanged. The new module only imports `MAILBOX`, `PASSWORD` and `stores` from `test_challenge_transitions.py`.

| New test | Original intent (ticket 115d) | Exact difference from existing tests |
|---|---|---|
| `test_restricted_verify_refuses_inconsistent_owner_before_hashing` | Criterion 1 requires resolution of the owner under the lock, followed by a recheck after hashing. | Counts `_hash` calls. An inconsistent owner must refuse with zero hashes. The valid neighbor hashes once and activates. |
| `test_fresh_interval_decides_each_entry_form` | Criterion 2 checks fresh redemption at both entry forms. Criterion 4 defines the public and restricted wire classifiers. | Covers restricted `verify_mailbox`/`complete_password_reset` and public token entries. Checks pre-issue, overlong, inverted (event after the moved issuance) and exact expiry cases. Valid lower/upper edges are neighbors. Asserts public 403 `proof_required`, public 410 `expired` and restricted 400 `invalid_code`. Store snapshots must stay unchanged, apart from the existing elapsed bookkeeping. |
| `test_historical_reset_copy_requires_its_exact_recorded_proof` | Criteria 2 and 4 require an exact consumed proof with a valid recorded event before a historical copy. | A genuine same-key reset replay after two days is the neighbor. Corrupting `consumed_at` (pre-issue, exact expiry or naive), `proof_ref` or `proof_kind` must give 403 `proof_required` at both entries, with no store change. |

Second-pass additions to the same module:

| New test | Original intent (ticket 115d) | Exact difference from existing tests |
|---|---|---|
| `test_public_entry_refuses_a_rebound_principal_row` | Criterion 4's public wire classifier: unresolved exact proof/principal gives 403 `proof_required`. | Changes only the principal row's ID and redeems through both public entries. Expects 403 and an unchanged store. The `intact` parameter commits. |
| `test_email_change_never_retires_another_principals_index_entry` | Criterion 4's change-email row: distinct change-of-mailbox preconditions. Criterion 1's reverse-owner index. | Points the old mailbox's index entry at a real second principal. Expects 400 `invalid_code`, the other entry unchanged and an unchanged store. The `own` parameter moves the owner's own entry. |
| `test_verified_mailbox_needs_the_exact_principal_row` | Criterion 2: retained proof uses the exact original owner. | Changes only the principal row's ID. Expects `None`. The `own` parameter resolves the mailbox. |
| `test_email_change_replay_needs_a_utc_event_clock` | Criteria 2 and 4: comparable UTC clocks before ordering. Criterion 4: same-key change-email replay returns a copy. | Replays with a naive or +01:00 event clock. Expects 400 and an unchanged store. The `utc` parameter returns the copy after two days. |
| `test_fresh_interval_needs_utc_clocks_not_merely_aware_ones` | Criteria 2 and 4: comparable UTC owner times. | Re-expresses issuance, expiry or the event at +01:00, the same instant. Expects public 403 or restricted 400 and an unchanged store. Valid UTC neighbors are the `issued`/`last_instant` cases above. |
| `test_registration_reader_needs_a_callable_control_witness` | Criterion 5 row 2: absent provider or control is unknown authority (503). | Calls `reader._current` directly with a control that has no `available`, or a non-callable one. Expects 503 `control` before the provider is asked. The `callable` parameter reaches the provider. |
| `test_restricted_replay_does_not_need_public_acknowledgement_facts` | Criterion 4: the restricted caller receives its own safe result. Public acknowledgement fields are not imposed on it. | Makes `public_request_id` unrepresentable after a restricted commit. The public replay must refuse 403 (neighbor), and the restricted same-key replay must still return its copy. |

The direct reader test sits in the FUND03 module because this pass may extend only that module. It imports `engine.admin.admin01a1.reader` and needs no mounted fixture.

Fourth-pass addition to `test_repair01d_decisions.py`:

| New test | Original intent (ticket 115d) | Exact difference from existing tests |
|---|---|---|
| `test_same_key_replay_needs_a_utc_event_clock` | Criteria 2 and 4: comparable UTC clocks before ordering, and a same-key replay returns a copy only after the exact proof checks. | Existing replay tests use UTC clocks, and the +01:00 fresh-event nodes are already refused by `_proof_event`. This test replays a consumed verify or reset with the same key at both entries, with a naive or +01:00 event clock. It expects 403 `proof_required` and an unchanged store. The `utc` parameter returns the copy. |

`test_registration_reader_needs_a_callable_control_witness` calls the private `reader._current`. Its removal evidence is exception-class only, and the report says so.

Third-pass addition, appended to `tests/engine/admin/admin01a1/test_reader.py` because it needs that module's mounted `reader` fixture and `Scoped` provider:

| New test | Original intent (ticket 115d) | Exact difference from existing tests |
|---|---|---|
| `test_release_needs_the_prepared_grant_unchanged_even_when_still_valid` | Deliverable 5 row 8: a failed recheck refuses the whole prepared result before headers (typed no-store Problem). After headers, it stops before more bytes. This holds when the release-time scope no longer equals the prepared scope. | Existing release tests delete a member (caught first by `_checked_scope`) or change the live answer (caught by `live_scope != prepared`). This test changes the prepared-from grant in place to another valid grant: narrower operations, narrower permissions, a different epoch or an earlier unexpired expiry. Every live answer stays a distinct object equal to the prepared copy. Expects 503 `application/problem+json` with `private, no-store` and no items when buffered, and a normal empty iterator end at the first or a later chunk. A fresh read from the changed grant alone must release 200. The `intact` parameter writes back an equal value and must release the full original bytes. |

## Consequences

These tests fail on predecessor `aaeb1491`, except the third-pass test. Its 12 changed-grant cases pass there, because the predecessor compared the live answer with the original grant object itself, so it refused this state too. Some predecessor failures are escaped errors or neighbor assertions rather than comparisons, and the report lists them. Each also fails when the corresponding single decision is removed from a copy of `5f680797`. The receipts are in `docs/build/reports/REPAIR01D-ac1-5-proof/`. The tests run in the normal suite and add no product code. They do not replace the original tests' observations.

## Alternatives

Editing the existing tests' parameters or assertions would change accepted evidence. Removing two layered guards at once would not satisfy the single-decision rule. Those joint removals are recorded separately and are not counted as single-decision proof.

## Revisit trigger

Reopen if `_pending_owner`, `_proof_event`, `_redeemable`, `_wire_challenge` (including its event-clock check), `verified_mailbox`, `complete_email_change`, `_prior_account_effect`, the reader's `_current` or `recheck`, or the reset replay path changes. Also reopen if a later test makes one of these tests redundant.
