# REPAIR01D AC1–5 single-decision comparisons

- **When:** 2026-11-25T16:53:39Z – 17:35Z (each run's `date -u` stamps are in `receipts.json`)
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

`tests/engine/foundation/fund03/test_repair01d_decisions.py` contains 40 cases. They separate three decisions that existing tests mask behind a neighboring guard:

- the restricted owner precheck before hashing;
- the fresh interval at each entry form, including the public 403/410 and restricted 400 classifications;
- the exact recorded proof behind a historical reset copy.

## Per-AC summary

Notation: "pre" = predecessor outcome on the same nodes (n/a = not run there). Exit = pytest exit on the mutated copy. Intact neighbors are the `ACn-intact` runs on the worktree, all exit 0: AC1 16/16, AC2 102/102, AC3 24/24, AC4 72/72, AC5 234/234 (whole `test_reader.py`).

### AC1 / R6-01 — pending activation ownership (both entries)

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Reverse mailbox owner index | `test_activation_requires_pending_owner_at_commit` [index_missing/index_other × public/restricted], `…rechecks_the_index_after_hashing`, new precheck ×2 | 7/7 fail | `_pending_owner`: drop the `_by_mailbox` comparison | `Failed: DID NOT RAISE SafeFailure` (test_challenge_transitions.py:60), `assert hashed == []` | 1 | VERIFIED |
| Pending mailbox = proof mailbox | activation [pending_mailbox ×2], new precheck | 1 fail, 2 pass (commit guard pre-existing) | `_pending_owner`: drop the pending_mailbox_ref type and equality lines | `DID NOT RAISE` ×2, `assert ['…password'] == []` | 1 | VERIFIED |
| Recheck under the commit lock after hashing | `test_restricted_verify_rechecks_the_index_after_hashing` | fail | Commit lock uses the raw `_principals[...]` | `DID NOT RAISE SafeFailure` (:83) | 1 | VERIFIED |
| Precheck before out-of-lock hashing | new `…refuses_inconsistent_owner_before_hashing` ×3 | 3/3 fail | First lock calls `_redeemable` without `_pending_owner` | `assert ['a synthetic…password'] == []` (test_repair01d_decisions.py:60) | 1 | VERIFIED |
| Principal ID (`_pending_owner` layer) | activation [principal_id ×2] | 2/2 fail | Drop the equality in `_pending_owner` only | none: `_redeemable` decides the same fact | 0 | **UNVERIFIED** (redundant guard) |
| Principal ID (`_redeemable` layer) | same | 2/2 fail | Drop the equality in `_redeemable` only | none: `_pending_owner` (and the public `_wire_challenge`) decide it | 0 | **UNVERIFIED** (redundant guard) |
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

Valid lower/upper neighbors (`issued`, `last_instant`), the genuine replay after two days and the surviving change proof are in AC2-intact.

### AC3 / R6-05 — restricted password replacement ordering

| Decision | Test(s) | Pre | Mutation | Failing comparison | Exit | Verdict |
|---|---|---|---|---|---|---|
| Replacement session prepared before the first shared write | `test_password_change_prepares_replacement_before_any_account_effect` [_prepare_credential, _metadata] | 2/2 fail (`assert unchanged`) | Move the `password_hash` write before `_prepare_session` | `assert False` (unchanged store, :254) | 1 | VERIFIED |
| Late return metadata before the first write | same [_metadata] | fail | Build `Grant(…_metadata…)` after the index write | `assert False` (:254) | 1 | VERIFIED |
| Replacement bound to committed generations | same ×2 | fail | Drop `replacement.*_generation` bindings | escaped `SafeFailure: unauthenticated` when authenticating the replacement | 1 | VERIFIED (exception-class) |
| Action record/replay prepared before `_mutate` | same + 11 neighbors | n/a | Predecessor order (mutate, then record live generations) | none: all 13 pass | 0 | **UNVERIFIED** (not distinguishable: the record/replay steps are non-fallible and give equal values) |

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
| 5 | Affirmative policy facts | `test_missing_policy_fact…` [4 points × 3], epoch | 13/13 pass (pre-existing) | No raise on policy | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| 6 | Bootstrap `arch_c01_4`, empty grants | `test_refusal_precedes…` [operations/permissions empty] | pass (pre-existing) | Drop `require_operation(arch_c01_4)` | `assert (200 == 403)` | 1 | VERIFIED |
| 7 | Stored actor / selected op+scope / kind presence (3 mutations) | `test_only_required_stored_subject_members_decide` ×1/×2/×2 | 5/5 fail | Direct attribute reads | escaped `AttributeError` | 1 | VERIFIED (exception-class) ×3 |
| 8 | Supplied maturity complete | `test_supplied_incomplete_maturity…` ×9 | 9/9 fail | Drop Evidence presence check | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| 8 | Only 403 filters a row | `test_dependency_failure…` [Timeout/Connection-subject] | 2/2 fail (500) | Filter every ReadFailure | `assert 200 == 503` (:956) | 1 | VERIFIED |
| Continuity | Installation check before identity | continuity [True-503] | pass (pre-existing) | `_current` before `installed()` | `assert (401 == 503)` (:883) | 1 | VERIFIED |
| Prepared operand | `_checked_scope(scope)` at release | incomplete [prepared × 12 × 3 points] | 36/36 fail | Drop it | escaped `AttributeError` | 1 | VERIFIED (exception-class) |
| Live operand | Re-obtain/validate live grant | incomplete [live × 36] | 24 fail, 12 pass (policy members pre-existing) | `live_scope = prepared` | `assert [b'{"stage"…', …] == []` (:859). 12 buffer cases escape `KeyError` on the 200 body | 1 | VERIFIED (mixed) |
| Initial | Pre-serialization recheck | `…before_protected_serialization[late_visibility]` | pass (pre-existing) | Drop `recheck()` before `json.dumps` | `Failed: malformed proof reached protected serialization` (:713) | 1 | VERIFIED |
| Buffered | `response()` recheck | incomplete [buffer × 24], continuity ×2, epoch [buffered] | 20 fail, 6 pass, 1 n/a | Drop `self._recheck()` | `assert (200 == 503)` (:644). The 26 others escape `KeyError` on the released 200 body | 1 | VERIFIED (mixed) |
| First chunk | `_chunks` before the first yield | incomplete [first × 24], epoch [first_chunk] | 20 fail, 4 pass, 1 n/a | Recheck only when `offset > 0` | `assert [b'{"stage"…'] == []` (:859) | 1 | VERIFIED |
| Later chunk | `_chunks` before every later yield | incomplete [next × 24], epoch [later_chunk], large read | 20 fail, 4 pass, 2 n/a | Recheck only the first chunk | `assert [b'…', …] == []` (:859) | 1 | VERIFIED |

## Counts

| AC | Mutations | VERIFIED: comparison | VERIFIED: exception-class | VERIFIED: mixed | UNVERIFIED | Joint/informative |
|---|---|---|---|---|---|---|
| AC1 | 7 | 4 | 0 | 0 | 2 (redundant principal-ID layers) | 1 |
| AC2 | 10 | 9 | 1 | 0 | 0 | 0 |
| AC3 | 4 | 2 | 1 | 0 | 1 (record/replay order not observable) | 0 |
| AC4 | 9 | 3 | 3 | 3 | 0 | 0 |
| AC5 | 23 | 12 | 9 | 2 | 0 | 0 |

The machine verdicts are in `receipts.json`. Its "mixed" verdict counts a run with both kinds among its failing nodes. The tables above name the decisive comparison. Five early runs used broader node sets (AC2-m-positive, AC5-m-policy/bootstrap/filter/initial). Their non-failing nodes were neighbors inside the same mutation: a pure helper test, or parameters decided by the pre-issue edge or a pre-existing guard. They were rerun on the distinguishing nodes and are listed under `superseded_runs`.

## Not established

- **AC1, principal ID binding.** The ID is checked in `_pending_owner`, in `_redeemable` and, for the public entry, in `_wire_challenge`. No single removal is observable, because each layer covers the others. This is a redundant guard, not a missing check.
- **AC1, `type(principal) is not _Principal` in `_pending_owner`.** This is also decided earlier by `_redeemable`. It was not separately mutated.
- **AC3, ordering of record/replay before `_mutate`.** The steps cannot fail, and both orders give equal values on every exercised action, so no comparison can separate them.
- **Not separately mutated (proportionality).** These checks are in the corrected code but were not mutated here:
  - `_utc_clock(now)` event-clock pre-guards at `_wire_challenge` and `complete_email_change`;
  - the `prior[0] != purpose` effect-row check (unreachable without store corruption, because the effect key includes the purpose);
  - `complete_email_change`'s old-mailbox ownership precondition;
  - the `_proof_row` index `request_id` type check (redundant with the record lookup).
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
