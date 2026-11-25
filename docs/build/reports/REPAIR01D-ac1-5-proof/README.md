# REPAIR01D AC1–5 single-decision comparisons

- **When:** first pass 2026-11-25T16:53:39Z – 17:35Z; second pass (independent-review gaps) 18:52:53Z – 19:01:42Z; third pass (release-time prepared grant) 19:26:10Z – 19:30:26Z; fourth pass (recheck follow-ups) 20:11:19Z – 20:22:58Z. Each run's `date -u` stamps are in `receipts.json`.
- **Worker:** claude-code/claude-opus-5-5/subagent. The serving identity was not independently verified.
- **Branch:** local `repair01d-ac15-proof`, forked at `5f680797`. The worktree is `/Users/stevenvitali/Enargeia-wt/repair01d-ac15` with its own `.venv`.
- **Environment:** macOS 14.4 arm64, Python 3.13.18 (`uv sync --locked --offline`), Node 26.13.0 (nvm, per `.node-version`) and Docker 29.1.3 for the PG harness.
- **Rule:** verification.md item 2. Each new check must fail on the predecessor and fail again on a copy of the corrected code with only that decision removed. An intact valid neighbor must pass.

## Method

- **Predecessor.** `aaeb1491`. `git diff --quiet aaeb1491 <c> -- engine tests` exits 0 for `28c5fdad` (R6 review head), `c4855885` (R6 product commit) and `3a0ef1d9` (implementation start).
- **Corrected code.** `5f680797`. Its `engine/` is unchanged since `f1893806`.
- **Harness.** `harness.py` runs each entry of `specs.py`. It extracts `engine/` with `git archive <commit> engine` into `$SCRATCH/<id>/copy` and applies the listed edits, each of which must match exactly once. `docs/` and `frontend/` are symlinked into the copy, because the packages locate their pinned data through `parents[3]`. The harness then runs only the selected tests with `PYTHONPATH=<copy> .venv/bin/python -P -m pytest ...`. The `-P` flag stops the worktree from shadowing the copy. A collection-finish plugin records the realpaths of `engine`, `fund03.identity` and `admin01a1.reader`. Every mutation and predecessor receipt shows `$SCRATCH/<id>/copy/engine/...`, and every intact receipt shows the worktree's `engine/__init__.py`. Each copy was deleted after its run.
- **Scope.** All runs use synthetic in-process fixtures. Nothing touches the network, an external host or a real account. No product file, existing test, assertion, fixture, expected value or digest was edited.
- **Failure kinds.**
  - *Comparison:* an `assert`, an unmet `pytest.raises`, or an explicit `pytest.fail`.
  - *Exception-class:* the removed decision exists to turn a missing or malformed member into a typed refusal (SafeFailure / 503 Problem / clean stop). Removing it lets the raw `AttributeError`/`TypeError` escape, which is the R6 defect class. These are listed separately, so a reviewer can decline them under the "arbitrary error" clause.

## New tests (ADR-066)

`tests/engine/foundation/fund03/test_repair01d_decisions.py` contains 80 cases (40 first pass, 28 second pass, 12 fourth pass). They separate decisions that existing tests mask behind a neighboring guard, or that no existing test reaches:

- the restricted owner precheck before hashing;
- the fresh interval at each entry form, including the public 403/410 and restricted 400 classifications;
- the exact recorded proof behind a historical reset copy;
- second pass: the public principal-ID binding (403) at verify and reset; change-email never retiring another principal's reverse-index entry; `verified_mailbox` refusing a principal row with a different ID; the change-email replay's UTC event clock; owner clocks that are aware but not UTC (+01:00, same instant); the registration reader's callable control witness; a restricted historical copy that needs no public acknowledgement facts.

Each second-pass test has a valid neighbor parameter (`intact`, `own`, `utc`, `callable`, or the public-refusal neighbor inside the restricted-replay test).

Third pass: `tests/engine/admin/admin01a1/test_reader.py` gains one appended test, `test_release_needs_the_prepared_grant_unchanged_even_when_still_valid` (15 cases, commit `3de83592`). It covers the release-time prepared-grant comparison at the buffered, first-chunk and later-chunk release points, with an equal-value `intact` neighbor at each. It is appended after the last existing test, so earlier receipt line numbers in that module are unchanged.

Fourth pass (after the independent recheck): `test_same_key_replay_needs_a_utc_event_clock` (12 cases, commit `452199b4`) is appended to the same module. It replays a consumed verify or reset with the same key at both entries, with a naive or +01:00 event clock, and expects 403 `proof_required` with an unchanged store. The `utc` parameter is the valid neighbor and returns the copy.

`test_registration_reader_needs_a_callable_control_witness` calls the private `reader._current` directly. Its failures under removal are exception-class only (an escaped `TypeError`), and this is disclosed rather than counted as a comparison.

Line numbers in first-pass receipts refer to the module at `603cb40a`. The module has since gained four header lines, so those tests now sit four lines lower.

## Per-AC summary

Notation: "pre" = predecessor outcome on the same nodes (n/a = not run there). Exit = pytest exit on the mutated copy. Intact neighbors are the `ACn-intact` runs on the worktree, all exit 0: AC1 16/16, AC2 102/102, AC3 24/24, AC4 72/72, AC5 249/249 (whole `test_reader.py`, rerun after the third-pass test was added; 234 before it).

### AC1 / R6-01 — pending activation ownership (both entries)

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Reverse mailbox owner index | `test_activation_requires_pending_owner_at_commit` [index_missing/index_other × public/restricted], `…rechecks_the_index_after_hashing`, new precheck ×2 | 7/7 fail | `_pending_owner`: drop the `_by_mailbox` comparison | `Failed: DID NOT RAISE SafeFailure` (test_challenge_transitions.py:60), `assert hashed == []` | 1 | VERIFIED |
| Pending mailbox = proof mailbox | activation [pending_mailbox ×2], new precheck | 1 fail, 2 pass (commit guard pre-existing) | `_pending_owner`: drop the pending_mailbox_ref type and equality lines | `DID NOT RAISE` ×2, `assert ['…password'] == []` | 1 | VERIFIED |
| Recheck under the commit lock after hashing | `test_restricted_verify_rechecks_the_index_after_hashing` | fail | Commit lock uses the raw `_principals[...]` | `DID NOT RAISE SafeFailure` (:83) | 1 | VERIFIED |
| Precheck before out-of-lock hashing | new `…refuses_inconsistent_owner_before_hashing` ×3 | 3/3 fail | First lock calls `_redeemable` without `_pending_owner` | `assert ['a synthetic…password'] == []` (test_repair01d_decisions.py:60) | 1 | VERIFIED |
| Principal ID (`_pending_owner` layer) | activation [principal_id ×2] | 2/2 fail | Drop the equality in `_pending_owner` only | none: `_redeemable` decides the same fact | 0 | **UNVERIFIED** (redundant guard) |
| Principal ID (`_redeemable` layer) | same | 2/2 fail | Drop the equality in `_redeemable` only | none: `_pending_owner` (and the public `_wire_challenge`) decide it | 0 | **UNVERIFIED** (redundant guard) |
| Principal ID (public `_wire_challenge` layer) | see AC4-m-pid-wire below | | | `(400,'invalid_code') == (403,'proof_required')` | 1 | VERIFIED (AC4) |
| Principal ID, both layers (restricted) | activation [principal_id-False] | fail | Both removed (joint) | `DID NOT RAISE` (:60) | 1 | joint only, not single-decision |

### AC2 / R6-02 — evidence time at both fresh transitions and retained reliance

`_proof_event` classifier decisions:

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Comparable UTC clocks | `test_redemption_interval_and_boundaries` [no_issue/no_expiry/naive/wrong_type ×3], `…mailbox_evidence_uses_original_event_time` [naive/missing ×2] | 16/16 fail | `if not (_utc_clock…)` becomes `if False` | escaped `TypeError` in place of SafeFailure / `None` | 1 | VERIFIED (exception-class) |
| Positive interval | redemption [zero-change_email], new fresh-interval [inverted ×4] | 5/5 fail | Drop `0 <` | `assert (410,'expired') == (403,'proof_required')`, store snapshot `==` | 1 | VERIFIED |
| Ceiling | redemption [long ×3], evidence [long ×2], fresh [long ×4] | 9/9 fail | Drop `<= ceiling` | `DID NOT RAISE`, `assert 'holder@…' is None` | 1 | VERIFIED |
| Reset 900 s vs 86,400 s | redemption [long-reset], fresh [long-reset ×2] | 3/3 fail | One verification ceiling for all purposes | `DID NOT RAISE` | 1 | VERIFIED |
| Lower inclusive edge (issued ≤ event) | redemption/evidence/fresh/historical [preissue/before] ×11 | 11/11 fail | Drop `event < issued` | `DID NOT RAISE`, `is None` | 1 | VERIFIED |
| Upper exclusive edge (event < expiry) | [expiry] ×11 | 4 fail (evidence, replay), 7 n/a (the fresh `>=` pre-exists) | `>=` becomes `>` | `DID NOT RAISE`, `is None` | 1 | VERIFIED |

Where the classifier is applied:

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Restricted fresh transition (`_redeemable`) | redemption [preissue/long/inverted-change_email], fresh [× restricted verify/reset] | 9/9 fail | Restore predecessor `now >= expires_at` | `DID NOT RAISE`, store `==` | 1 | VERIFIED |
| Public fresh transition (`_wire_challenge`) | fresh [preissue/long/inverted × public] | 6/6 fail | Restore predecessor test; ignore invalid | `assert (400,'invalid_code') == (403,'proof_required')`, `(410,…) == (403,…)` | 1 | VERIFIED |
| Historical copy's recorded event | new historical [before/expiry/naive × 2 entries] | 6/6 fail | Drop the `_proof_event(consumed_at)` check | `DID NOT RAISE` (test_repair01d_decisions.py:124) | 1 | VERIFIED |
| Retained mailbox evidence (`verified_mailbox`) | evidence ×14 | 14/14 fail | Restore `isinstance(consumed_at, datetime)` | `assert 'holder@example.invalid' is None` (:192) | 1 | VERIFIED |
| UTC, not merely aware, owner clocks (AC2-m-clock-utc, same edit as AC2-m-clock) | new `…needs_utc_clocks_not_merely_aware_ones` [created_at/expires_at × 2 purposes × 2 entries, event × 2 purposes × restricted] ×10 | 8 fail on a comparison (`DID NOT RAISE`), 4 event nodes escape `ValueError` from the predecessor's `_utc(now)` | `if False:` | `Failed: DID NOT RAISE SafeFailure` (test_repair01d_decisions.py:221) ×10 | 1 | VERIFIED (clean comparison) |
| Retained evidence needs the exact principal row (AC2-m-resolver-row) | new `test_verified_mailbox_needs_the_exact_principal_row[other_id]` | fail | Drop `vars(p).get("principal_id") != principal_id` | `assert 'mbx_…' is None` (:184) | 1 | VERIFIED |
| Change-email replay needs a UTC event clock before its copy (AC2-m-email-clock) | new `test_email_change_replay_needs_a_utc_event_clock` [naive, plus_one] | 2/2 fail (escaped `ValueError` from `_utc(now)`) | Drop the `_utc_clock(now)` refusal in `complete_email_change` | `DID NOT RAISE` (:199) ×2 | 1 | VERIFIED |

| Same-key replay needs a UTC event clock before a consumed proof's historical copy (AC2-m-replay-clock, `_wire_challenge`) | new `test_same_key_replay_needs_a_utc_event_clock` [naive/plus_one × verify/reset × restricted/public] ×8 | 8/8 fail (escaped `ValueError: times are timezone-aware UTC` from the predecessor's `_utc(now)`) | Drop the `_utc_clock(now)` refusal in `_wire_challenge` | `Failed: DID NOT RAISE SafeFailure` (test_repair01d_decisions.py:292) ×8: the stored historical result is returned | 1 | VERIFIED |

The public-entry event nodes `[event-*-True]` are decided first by the `_utc_clock(now)` check in `_wire_challenge` when `_proof_event`'s clock check is removed, so they are intact neighbors of AC2-m-clock-utc rather than its selected nodes. They do not depend on the `_wire_challenge` check alone: with only that check removed they still pass, because `_proof_event` refuses the +01:00 event (AC2-m-replay-clock-event-neighbors, 2/2 pass). AC2-replay-clock-intact (12/12) is the replay test's intact run.

Valid lower/upper neighbors (`issued`, `last_instant`), the genuine replay after two days and the surviving change proof are in AC2-intact.

### AC3 / R6-05 — restricted password replacement ordering

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Replacement session prepared before the first shared write | `test_password_change_prepares_replacement_before_any_account_effect` [_prepare_credential, _metadata] | 2/2 fail (`assert unchanged`) | Move the `password_hash` write before `_prepare_session` | `assert False` (unchanged store, :254) | 1 | VERIFIED |
| Late return metadata before the first write | same [_metadata] | fail | Build `Grant(…_metadata…)` after the index write | `assert False` (:254) | 1 | VERIFIED |
| Replacement bound to committed generations | same ×2 | fail | Drop `replacement.*_generation` bindings | escaped `SafeFailure: unauthenticated` when authenticating the replacement | 1 | VERIFIED (exception-class) |
| Action record/replay prepared before `_mutate` | same + 11 neighbors | n/a | Predecessor order (mutate, then record live generations) | none: all 13 pass | 0 | **UNVERIFIED** (not distinguishable: the record/replay steps are non-fallible and give equal values) |
| Exact nonnegative expected generations (AC3-m-action-gen-auth, AC3-m-action-gen-principal; one removal per field) | `test_stale_conflict_requires_well_typed_expected_generations` [True/-1/10.5/10] ×4 per field | n/a (existing test) | Drop only `_generation(expected_auth_generation)`, or only `_generation(expected_principal_generation)` | `assert ('conflict','bool') == (400,'invalid_request')` (test_generation_transitions.py:307), likewise `int`/`float`/`str`: 4/4 comparison failures for each field | 1 | VERIFIED ×2 |
| Idempotency key is a `str` (AC3-m-action-key-type) | `test_stale_account_action_inputs` [None] | n/a | Drop only `type(idempotency_key) is not str` | escaped `TypeError: object of type 'NoneType' has no len()` in place of 400 `invalid_request`. The list key is still refused by the length bound (neighbor) | 1 | VERIFIED (exception-class only) |
| Idempotency key length 1–256 (AC3-m-action-key-length) | same [empty, 257 chars] | n/a | Drop only `not 1 <= len(idempotency_key) <= 256` | `assert 'conflict' == 'invalid_request'` (test_action_inputs.py:50) ×2 | 1 | VERIFIED |
| Idempotency key has no lone surrogate (AC3-m-action-key-surrogate) | same [`\ud800`] | n/a | Drop only the surrogate scan | `assert 'conflict' == 'invalid_request'` (:50) | 1 | VERIFIED |
| Action within `ACCOUNT_ACTIONS` (AC3-m-action-domain) | same [`""`, `grant_admin`] | n/a | Keep the `str` type check, drop the membership test | `assert 'refused' == 'invalid_request'` (:50) ×2 | 1 | VERIFIED |

AC3-action-intact runs both test functions intact (22/22 pass). The earlier bundled removals AC3-m-action-key (all three key checks at once) and AC3-m-action-gen (both generation checks at once) are listed under `superseded_runs`.

### AC4 / R6-06 — purpose-specific exact proof

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Deciding string fields present before dereference | `test_missing_deciding_proof_field_is_a_safe_refusal` [request_id/purpose/principal_id/mailbox_ref/state × 2] | 10/10 fail (AttributeError) | Drop the presence loop | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| Exact `_Challenge` record type | same [record ×2] | fail | Accept any non-None row | escaped `TypeError: vars()` | 1 | VERIFIED (exception-class) |
| Verifier presence | same [verifier ×2] | fail | `challenge.verifier` | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| Exact nonnegative int generation, restricted | `test_fresh_generation…`[0.0-False], missing [expected_principal_generation-False] | 2/2 fail | Drop `_generation()` in `_redeemable` | `DID NOT RAISE` (:270), and AttributeError | 1 | VERIFIED |
| Same, public | […-True] ×2 | 2/2 fail | Drop `_generation()` in `_wire_challenge` | `assert 400 == 403` (:275), and AttributeError | 1 | VERIFIED |
| Historical copy needs exact committed generation | `test_replay_requires_a_recorded_integer_commit` [True/-1/1.0] | 3/3 fail | Predecessor `is None` test | `DID NOT RAISE` (:237) | 1 | VERIFIED |
| Public reset re-establishes ack facts after hashing, before effect | `test_public_reset_rechecks_ack_identity_after_hash_before_commit` | fail | Drop the commit-lock public `_wire_challenge` | `assert 'consumed' == 'pending'` (:258) | 1 | VERIFIED |
| Public reply needs original public_request_id and generation | that test + `test_acknowledgement_representation.py` (7 of 8; the pure helper test is a neighbor) | 1 fail, 7 n/a | Skip `_public_result_supported` | `DID NOT RAISE` (test_acknowledgement_representation.py:39) | 1 | VERIFIED |
| Historical copy needs the exact proof_ref and proof_kind | new historical [proof_ref/proof_kind × 2] | 4/4 fail | Drop both checks | `DID NOT RAISE` (:124) | 1 | VERIFIED |
| Public wire classifier: authoritative principal ID gives 403 (AC4-m-pid-wire) | new `test_public_entry_refuses_a_rebound_principal_row` [principal_id × verify/reset] | 2/2 fail (reset `(400,…) == (403,…)`; verify: store snapshot changed) | Drop `vars(principal).get("principal_id") != challenge.principal_id` in `_wire_challenge` | `assert (400,'invalid_code') == (403,'proof_required')` (:151) ×2 | 1 | VERIFIED |
| Change-email: the old mailbox's reverse-index entry belongs to this principal (AC4-m-email-owner) | new `test_email_change_never_retires_another_principals_index_entry[other_principal]` | fail | Reduce the check to `if old_mailbox is None:` | `DID NOT RAISE SafeFailure` (:170); without the check the other principal's entry is deleted | 1 | VERIFIED |
| Restricted historical copy needs no public acknowledgement facts (`_prior_account_effect(public=False)`) | new `test_restricted_replay_does_not_need_public_acknowledgement_facts` [verify/reset] | 2/2 fail, at the public-refusal neighbor (`DID NOT RAISE`, :267): the predecessor had no public-fact check | Call `_committed_challenge` with the default `public=True` | `assert (403,'proof_required') == {…restricted result…}` (:274) ×2 | 1 | VERIFIED |

The same `public=True` mutation over the whole non-PG fund03+admin01a1 suite (866 tests, before the focused test existed) was unobserved (AC4-m-prior-restricted, `EXISTING_SUITE_SCAN`).

### AC5 / R6-03 — eight-row matrix and release points

| Row / point | Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | Invalid session gives 401 | continuity [False-401] | pass (pre-existing) | `_current` does not raise 401 | `assert (404 == 401)` | 1 | VERIFIED |
| 2 | Absent provider gives 503 | `test_no_provider_no_control_and_release_recheck` | pass (pre-existing) | Drop `callable(current)` | escaped `TypeError` | 1 | VERIFIED (exception-class) |
| 3 | operations/permissions presence | absent [operations, permissions], incomplete [× 3 points × 2 operands] | 14/14 fail | `scope.operations` direct | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| 3 before 4 | Set shape before binding | mixed [operations/permissions + foreign realm] | 2/2 fail | Set check moved after binding | `assert (404,'absent') == (503,…)` (:822) | 1 | VERIFIED |
| 3 | expires_at presence | absent [expires_at], incomplete ×6 | 7/7 fail | `scope.expires_at` direct | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| 3 before 4 | Expiry shape before binding | mixed [expires_at + foreign realm] | fail | Expiry block moved after binding | `(404,…) == (503,…)` | 1 | VERIFIED |
| 4 | Deleted binding member gives 503, not 404 | absent [5 binding members] | 5/5 fail | Missing member raises 404 | `assert (404,'absent') == (503,…)` (:798) | 1 | VERIFIED |
| 4 | Established mismatch wins over incompleteness | mixed [tenant_id+realm, purpose+expired] | 2/2 fail | 503 at the first missing member | `(503,…) == (404,'absent')` | 1 | VERIFIED |
| 4 | Elapsed wins over incompleteness | mixed [purpose+expired] | fail | Incomplete tested before elapsed | `(503,…) == (404,'absent')` | 1 | VERIFIED |
| 5 | Affirmative policy facts | `test_refusal_precedes_even_metadata_lookup` [policy_permits/lineage_complete/retention_permits-False-503, policy_epoch--503] | 4/4 pass (pre-existing, AC5-pre-policy-typed) | No raise on policy | `assert (200 == 503)` (test_reader.py:106) ×4 | 1 | VERIFIED (re-filed; the earlier missing-member nodes escaped `AttributeError` and are superseded) |
| 6 | Bootstrap `arch_c01_4`, empty grants | `test_refusal_precedes…` [operations/permissions empty] | pass (pre-existing) | Drop `require_operation(arch_c01_4)` | `assert (200 == 403)` | 1 | VERIFIED (narrowed from 12 nodes, 10 pass/2 fail, to the 2 bootstrap nodes; the 10 neighbors pass intact in AC5-bootstrap-neighbors-intact) |
| 7 | Stored actor / selected op+scope / kind presence (3 mutations) | `test_only_required_stored_subject_members_decide` ×1/×2/×2 | 5/5 fail | Direct attribute reads | escaped `AttributeError` | 1 | VERIFIED (exception-class) ×3 |
| 8 | Supplied maturity complete | `test_supplied_incomplete_maturity…` ×9 | 9/9 fail | Drop Evidence presence check | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| 8 | Only 403 filters a row | `test_dependency_failure…` [Timeout/Connection-subject] | 2/2 fail (`assert 500 == 503`, recorded in AC5-pre-rows) | Filter every ReadFailure | `assert 200 == 503` (:956) | 1 | VERIFIED |
| Continuity | Installation check before identity | continuity [True-503] | pass (pre-existing) | `_current` before `installed()` | `assert (401 == 503)` (:883) | 1 | VERIFIED |
| Prepared operand | `_checked_scope(scope)` at release | incomplete [prepared × 12 × 3 points] | 36/36 fail | Drop it | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| Live operand | Re-obtain/validate live grant | incomplete [live × 36] | 24 fail, 12 pass (policy members pre-existing) | `live_scope = prepared` | `assert [b'{"stage"…', …] == []` (:859). The 12 buffer cases are 200-vs-503 released-body comparisons: the test reads `json()["code"]` (:849) from a released 200 registration body | 1 | VERIFIED |
| Initial | Pre-serialization recheck | `…before_protected_serialization[late_visibility]` | pass (pre-existing) | Drop `recheck()` before `json.dumps` | `Failed: malformed proof reached protected serialization` (:713) | 1 | VERIFIED |
| Buffered | `response()` recheck | incomplete [buffer × 24], continuity ×2, epoch [buffered] | 20 fail, 6 pass, 1 n/a | Drop `self._recheck()` | `assert (200 == 503)` (:644). The 26 others are 200-vs-503 released-body comparisons: the test reads `json()["code"]` (:849) or `json()["status"]` (:884) from a released 200 registration body | 1 | VERIFIED |
| Stream construction | `response()` rechecks before a streamed response too (AC5-m-response-buffered-only) | `test_snapshot_error_precedence` [first/later × 3 signals × live/expired], `test_snapshot_loss` [4 signals-response] | n/a | Recheck only on the buffered branch | `assert [b'{"stage"…'] == []` (test_error_precedence.py:54) ×12; `assert 200 == 503` (test_snapshot_and_terms.py:69) ×4 | 1 | VERIFIED |
| 2 | Control witness has a callable `available` (AC5-m-control-callable-direct) | new `test_registration_reader_needs_a_callable_control_witness` [absent, not_callable] | 2/2 fail (escaped `AttributeError`/`TypeError`) | Drop `callable(available)` | escaped `TypeError: 'NoneType'/'bool' object is not callable` in place of the 503 `control` refusal | 1 | VERIFIED (exception-class) |
| 3 | Incomparable expiry gives 503 (AC5-m-expiry-try) | whole non-PG suite | n/a | Drop the try/except around the offset test and `now >= expiry` | 1 of 866 fails: `test_malformed_current_proof…[expiry_zone]` escapes `ValueError: missing timezone` | 1 | VERIFIED (exception-class) |
| 8 | Release-time prepared grant still equals the prepared copy: `scope != prepared` (AC5-m-scope-prepared-direct) | new `test_release_needs_the_prepared_grant_unchanged_even_when_still_valid` [buffer/first/next × operations/permissions/policy_epoch/expires_at] | 12/12 pass (pre-existing: the predecessor's single `live_scope != scope` compares the live answer with the changed original object, so it refuses this state too; AC5-pre-scope-prepared) | Keep only `live_scope != prepared` | `assert (200, 'application/json') == (503, 'application/problem+json')` (test_reader.py:1067) ×4; `assert [b'{"stage"…', …] == []` (:1084) ×8 | 1 | VERIFIED |
| First chunk | `_chunks` before the first yield | incomplete [first × 24], epoch [first_chunk] | 20 fail, 4 pass, 1 n/a | Recheck only when `offset > 0` | `assert [b'{"stage"…'] == []` (:859) | 1 | VERIFIED |
| Later chunk | `_chunks` before every later yield | incomplete [next × 24], epoch [later_chunk], large read | 20 fail, 4 pass, 2 n/a | Recheck only the first chunk | `assert [b'…', …] == []` (:859) | 1 | VERIFIED |

AC5-pre-rows is recorded as `expect: mixed`. Its 17 passing nodes are pre-existing guards (rows 2, 5 and 6, and pre-serialization). Its two FILTER nodes give 500 on the predecessor (`assert 500 == 503`, test_reader.py:956), which is the wanted predecessor evidence for row 8. The whole-suite scan of the `callable(available)` removal, before the focused test existed, was unobserved (AC5-m-control-callable, `EXISTING_SUITE_SCAN`). AC5-response-intact (22/22) and AC5-control-intact (3/3) are the intact neighbors. The whole-suite scan of the `scope != prepared` removal, before the focused test existed, was likewise unobserved (AC5-m-scope-prepared, 866/866 pass, now `EXISTING_SUITE_SCAN`). The third-pass test changes the grant object the read was prepared from, in place, to another individually valid grant (narrower operations dropping the disclosed `arch_c01_1`, narrower permissions, a different epoch, an earlier unexpired expiry) while every live provider answer is a distinct object equal to the prepared copy. It asserts which objects the provider returned, and that a fresh read from the changed grant alone releases 200. AC5-scope-prepared-intact (15/15, including the three equal-value `intact` neighbors) is its intact run.

## Counts

| AC | Single-decision removals | VERIFIED: comparison | VERIFIED: exception-class | VERIFIED: mixed | UNVERIFIED | Joint removals (not counted) | Scans and neighbor checks (informative, not counted) |
|---|---|---|---|---|---|---|---|
| AC1 | 6 | 4 | 0 | 0 | 2 (redundant principal-ID layers) | 1 (AC1-m-pid-both) | 0 |
| AC2 | 14 | 13 | 1 | 0 | 0 | 0 | 1 (AC2-m-replay-clock-event-neighbors) |
| AC3 | 10 | 7 | 2 | 0 | 1 (record/replay order not observable) | 0 | 0 |
| AC4 | 12 | 6 | 3 | 3 | 0 | 0 | 1 (whole-suite scan AC4-m-prior-restricted) |
| AC5 | 27 | 17 | 10 | 0 | 0 | 0 | 2 (whole-suite scans AC5-m-control-callable, AC5-m-scope-prepared) |

Single-decision removals = VERIFIED (all three kinds) + UNVERIFIED. Joint removals, whole-suite scans and neighbor checks are listed separately and never counted as single-decision proof. Fourth pass: AC2 gains AC2-m-replay-clock. AC3's bundled key and generation removals are split into five single-decision removals: type (exception-class), length, surrogate, auth generation and principal generation (comparison).

Second pass: AC5-m-policy moved from exception-class to comparison. AC5-m-live and AC5-m-buffered moved from mixed to comparison after the KeyError relabelling. `receipts.json` records the relabelled nodes with kind `comparison_released_body`.

The machine verdicts are in `receipts.json`. Its "mixed" verdict counts a run with both kinds among its failing nodes. The tables above name the decisive comparison. Five early runs used broader node sets (AC2-m-positive, AC5-m-policy/bootstrap/filter/initial). The missing-member filing of AC5-m-policy is also superseded. Their non-failing nodes were neighbors inside the same mutation: a pure helper test, or parameters decided by the pre-issue edge or a pre-existing guard. They were rerun on the distinguishing nodes and are listed under `superseded_runs`.

## Not established

- **AC1, principal-ID binding at the `_pending_owner` and `_redeemable` layers.** Neither single removal is observable, because each of these two layers covers the other at the restricted entry. They are redundant guards, not missing checks. The public `_wire_challenge` layer is observable on its own: it gives 403 `proof_required`, where the later layers give 400 (AC4-m-pid-wire).
- **AC1, `type(principal) is not _Principal` in `_pending_owner`.** This is also decided earlier by `_redeemable`. It was not separately mutated.
- **AC3, ordering of record/replay before `_mutate`.** The steps cannot fail, and both orders give equal values on every exercised action, so no comparison can separate them.
- **AC5, `scope != prepared`: predecessor leg.** The decision is now VERIFIED by single removal (third pass), but the new test passes on `aaeb1491`. The predecessor compared the live answer with the original grant object itself, so an in-place change to another valid grant already refused there. The state where `scope != prepared` alone decides is one the predecessor also refused. The corrected code's separate prepared copy is what keeps that refusal now that the live operand is compared with the copy.
- **Not separately mutated (proportionality).** These checks are in the corrected code but were not mutated here:
  - the `prior[0] != purpose` effect-row check (unreachable without store corruption, because the effect key includes the purpose);
  - the `_proof_row` index `request_id` type check (redundant with the record lookup).
- **Predecessor outcomes that are not comparisons.** On `aaeb1491` the new change-email clock nodes, the eight same-key replay clock nodes (AC2-pre-replay-clock) and the four +01:00 event nodes escape `ValueError: times are timezone-aware UTC` from the predecessor's `_utc(now)`. The callable-control nodes escape `AttributeError`/`TypeError`. The restricted-replay nodes fail at their public-refusal neighbor, because the predecessor had no public-fact check. Each corrected-code removal of these decisions does give the comparison or exception class listed above.
- **Previously credited, not redone.** AC6, the R11–R13 error-classification controls (identity unavailability and dependency errors) and the AC3 hash-failure controls.

## Full suite and lint (this branch, worktree tree = `5f680797` + the new test, ADR-066 and this report)

- **`make test`, 17:36:24Z–18:02:09Z.** pytest finished with **2500 passed, 1 failed, 0 skipped** in 1543 s. The PG18/PostGIS Docker tests ran; none were skipped. Because pytest exited 2, make stopped before the frontend steps.
  - The one failure was `test_repair01c_second_audit.py::test_a_deep_invalid_ir_chain_completes_quickly[128]` (F034): `TimeoutError: did not terminate within 5 s`.
  - Host load average was 47–65 during the run, from unrelated processes.
  - Standalone rerun at 18:02:27Z (load 11): **2 passed in 0.60 s**. This matches the unexplained timeouts recorded under verification.md item 5.
- **Remaining `make test` steps, run directly afterwards (18:02:35Z–18:04:21Z).**
  - `npm --prefix frontend run test:unit`: 104 pass, 0 fail, 0 skipped.
  - `make test-browser` (bundle build plus pinned headless Chromium): 25 passed.
- **`make lint`.** Exit 0: ruff check, ruff format check, mypy strict, wire `--check`, tsc and eslint.

## Second-pass checks (2026-11-25, worktree tree = `603cb40a` + this pass)

- **New module, twice.** At 19:06:18Z and 19:06:25Z, `pytest tests/engine/foundation/fund03/test_repair01d_decisions.py` gave **68 passed** both times.
- **Non-PG fund03 + admin01a1.** At 19:06:34Z, `pytest -m "not pg" tests/engine/foundation/fund03 tests/engine/admin/admin01a1` gave **871 passed, 10 deselected** (the PG-marked tests) in 86 s.
- **`make lint`.** At 19:08Z it exited 0: ruff check, ruff format check, mypy strict, wire `--check`, tsc and eslint.
- **Not rerun in this pass.** The full PG/Node/Chromium `make test` was not rerun. Product code is unchanged, and the only test change is the 28 added cases in this module.
- **Not rerun after their specs changed.** AC5-m-identity's spec now names `R` directly instead of `I.replace(I, R)`. The edit is the same, so it was not rerun.

## Third-pass checks (2026-11-25, worktree tree = `3de83592` + this report)

- **New test, twice.** At 19:30:51Z and 19:31:18Z, `pytest tests/engine/admin/admin01a1/test_reader.py::test_release_needs_the_prepared_grant_unchanged_even_when_still_valid` gave **15 passed** both times.
- **Non-PG fund03 + admin01a1.** At 19:32:04Z, `pytest -m "not pg" tests/engine/foundation/fund03 tests/engine/admin/admin01a1` gave **886 passed, 10 deselected** (the PG-marked tests) in 130 s. That is the earlier 871 plus the 15 new cases.
- **`make lint`.** Run 19:34:18Z–19:34:45Z, exit 0: ruff check, ruff format check, mypy strict, wire `--check`, tsc and eslint.
- **Not rerun.** The full PG/Node/Chromium `make test` was not rerun. Product code is unchanged, and the only test change is the 15 appended cases.

## Fourth-pass checks (2026-11-25, worktree tree = `452199b4` + this report)

- **New and split-decision tests, twice.** At 20:23:24Z and 20:23:30Z, `pytest test_repair01d_decisions.py::test_same_key_replay_needs_a_utc_event_clock test_action_inputs.py test_generation_transitions.py::test_stale_conflict_requires_well_typed_expected_generations` gave **34 passed** both times.
- **Non-PG fund03 + admin01a1.** At 20:23:37Z, `pytest -m "not pg" tests/engine/foundation/fund03 tests/engine/admin/admin01a1` gave **898 passed, 10 deselected** in 126 s. That is the earlier 886 plus the 12 new cases.
- **`make lint`.** Run 20:25:52Z–20:26:46Z, exit 0.
- **Not rerun.** The full PG/Node/Chromium `make test` was not rerun. Product code is unchanged.
