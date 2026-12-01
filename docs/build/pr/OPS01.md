# OPS01 — current-control controller, recovery and barrier operations, fail-closed consumers

PR-Identity: OPS01
Spec: docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md
Requirement ids: REQ-OPS-0001 (engineered and fixture layers only; staging, live and human layers unpassed)
Decision records: ADR-110, ADR-111, ADR-112, ADR-113 (repair round), ADR-114 (cross-scope and RB7), ADR-115 (repair round 2), ADR-116 (faithful RB7), ADR-117 (repair round 3), ADR-118 (repair round 4), ADR-119 (repair round 5), ADR-120 (repair round 6), ADR-121 (repair round 7)

## Summary

The G5 current-control protocol has one owner, `engine.current_control`, and its ARCH-C15 recovery
and ARCH-C16 barrier operations run on the shared HTTP command protocol with a mounted
`/workbench/operations` view. Nothing is connected in the shipped runtime: no witness service,
controller, operations owner, worker or grant, so every consumer still answers through
`CONTROL_UNAVAILABLE` and every operations route is a typed 503.

- **Mutation protocol** (`Mutation`): T1 commits the durable denial and the intent before any
  external write; then the pending compare-and-set, T2 (applied while denied), the ready
  compare-and-set and T3 (a fresh direct ready head of the live context). Every step rechecks the
  pinned session, the context (a restriction never intends availability), current authority, the
  scope's policy epoch (T1's baseline), the mirror it expects and the controller's own G4 claim of
  the original root job: fence, lease, cancellation generation, attempt reservation and remaining
  root capacity (`engine.execution.require_root_claim`, ADR-113). The heads carry the intended
  envelope's fingerprinted nonce. An unknown outcome stays denied and resumes only in the same
  session; through the API a later request naming the open intent with no live context fences it.
- **Release gate** (`ReleaseGate`): the real `CurrentControl` witness (fresh nonce-bound direct
  reads, ≤ 2 s, no cache, deny instead of waiting; the deployment head must be the recorded
  revision and ETag; response nonces single-use per connection); `release_chunks` rechecks before
  each ≤ 64 KiB chunk and `chunk_gate` releases each decision's locks so a revocation lands
  mid-stream. It is connection-bound: `engine.control.serves` trusts only a bound witness for its
  own connection and scope (or the unavailable sentinel itself).
- **Recovery**: abandoned-intent fencing, the recovery fence, the original's intent frontier and
  the selective/reset-only decision; the RB1 cutover decision.
- **Cross-scope mutation** (`DeploymentMutation`, ADR-114): on the deployment-exclusive session
  the global deny (evidence and `blocked`) commits first. Then come the deployment pending head
  and every scope in sorted order through the per-scope protocol on the already-held-exclusive
  path (each step rechecks the hold; the direct deployment head is rechecked before each scope).
  Then a coverage check and the deployment ready head. The finalize reopens the deployment only
  when every scope matches one coverage manifest, and only to the intended state (a tenant revoke
  keeps it denied). A refusal or unknown outcome at any step writes nothing further and leaves
  the deployment denied; a lost deployment write is resumed in the same session (ADR-115 §8).
  The deny first checks every scope's expected revision, nonce reuse and a fresh direct
  deployment head; scope IDs use one code-point order (`COLLATE "C"`).
- **The recovery fence** (ADR-115 §1): `global_deny` records the fence evidence (the blocked
  deployment head, an immutable `G5.WitnessEnvelope`) with the durable denial before writing the
  head. A fenced incarnation refuses every cross-scope mutation but RB7 (`recovery_fenced`), and
  the release gate denies it whatever `blocked` says. The barrier reads label it apart from an
  ordinary denial.
- **RB7** is the `recover_incarnation` form. It runs only from exactly the fence its reviewed
  decision read and only on the validated plan version, with abandoned intents fenced first and
  never into a previously fenced incarnation. **It retires every old scope and readmits new
  scopes** (ADR-116, D-OPS01-11; replaces ADR-115 §5's offline in-place interim): each old
  scope's retirement evidence commits before its head is fenced to blocked, and it is never
  released, mutated or counted again; each new scope ID (never an old or existing one) is
  admitted from an operator-supplied definition (policy epoch, control basis, review time,
  semantic barrier, cited F1/F6/G3 decisions checked against the installed registries) through
  T1 → create-if-absent pending write → T2 → ready write → T3 on the new incarnation. The
  readmission manifest names the retired scopes, the definitions and the lost history and replay;
  the deployment reopens only when every new scope matches it, and the release gate then serves
  only the new scopes. The intent frontier counts generations per incarnation (ADR-115 §7) and
  excludes retired scopes.
- **Operations** (`engine.workbench.operations`): `arch_c16_5` drives one control mutation through
  the whole protocol (a refusal before T1 is a typed Problem; after it the receipt says `blocked` or
  `outcome_unknown`, never success); `arch_c15_6` appends immutable rehearsal versions;
  `arch_c15_4` records the recovery decision and the fence it read (it never installs the
  fence); `arch_c15_5` under a reviewed `reset_only` decision of the current plan version is RB7
  (the review cites exactly that validation; only from that fence; recorded on the rehearsal;
  once only; it must retire exactly the plan's scopes and every new scope must be visible; the
  receipt and history name what was retired and readmitted and the lost history and replay), and
  otherwise is refused before any effect until restore
  readiness exists. `arch_c16_5` naming a live cross-scope request runs it over
  the whole inventory (every scope visible; readmission requests refused there). Six reads show phase, generation, floor,
  barrier, history, recovery decision, omissions and the caller's actual scoped permission on every
  action. Barrier impact (`arch_c16_4`) is unsupported and unrouted until RES04A.
- **Workbench view**: `OperationsPanel` reads through the one command client; commands are reviewed
  and sent as the client's pending command (lookup and exact resend only). The rehearsal view
  offers "Retire every scope and readmit new scopes (RB7)" only while the server offers it, names
  the scopes it retires and states that their data is never served again and the old history and
  replay are lost. A retired scope reads as `retired` and leaves the barrier list.
- **Repair round 3 (ADR-117)**: a later RB7 finishes from any partial state (its retired list
  covers the inventory and may re-fence scopes an aborted RB7 already retired; the controller's
  own budget scope is never retired); `fence_abandoned` fences a headless admitted scope by a
  create-if-absent blocked head, so a late first create never lands; `global_deny` with an
  unreadable head records a lost-context marker that fences the incarnation and that RB7 (and
  `arch_c15_4`'s decision) can cite exactly; RB7 citations must be current F1/F6 decision records
  (semantic head, not superseded/corrected/closed, permitting now) or current G3 principal or
  membership documents; only the RB7 `DeploymentMutation` itself is a hold, running its own
  contexts and definitions; admission T1 authenticates first; the readmission record and the
  receipt name exactly what that RB7 retired; a retired scope's history is a labelled audit read.
  The RB7 manifest bytes are not stored (ADR-117 §6 corrects ADR-116 §5).
- **Repair round 4 (ADR-118)**: RB7 refuses while any scope it retires or keeps has an open
  intent, and **keeps and rebaselines the controller's own budget scope in the same run** (its
  request names it in `kept`; T1 resets its control row from a definition with an advanced
  policy epoch and current citations, then the ordinary writes into a ready head on the new
  incarnation), so no scope of a readmitted incarnation is served from pre-loss control state; a
  request naming the old incarnation is then a conflict. An RB7 that stopped after admitting a
  scope is finished over HTTP: a plan may name scopes an unfinished RB7 of this deployment
  admitted (its durable admission evidence), nothing else. Citations are rechecked at the ready
  write and the finalize. `controller_scope` and `policy_epoch_not_advanced` are typed 409s. The
  readmission record reads the ready heads its finalize recorded (`readmitted-scope:` /
  `rebaselined-scope:`), so it never drifts; receipts and history name the rebaselined scope.
  The recovery fence is read-only after construction and its static guard is hardened. CI's job
  limit is 35 minutes.
- **Repair round 5 (ADR-119)**: the kept scope's rebaseline raises but **never lowers** its
  semantic barrier. A kept (controller) scope must be **control-only**: RB7 refuses
  (`kept_scope_holds_data`, typed 409; `kept_scope_unverifiable`, typed 503 when a column cannot be
  read) while it holds a row of any installed scope-keyed column (read from the catalog; only the
  control-plane columns are skipped) or a non-initial high-water mark, at the deny, under the kept
  T1's row lock and under the finalize's row locks; the deployment then stays offline. Policy
  epochs keep headroom (`policy_epoch_no_headroom`: at most `2**62`, a baseline advances at most
  `2**32`). RB7 cites only decisions recorded after its recovery fence (F1/F6 `validated_at`, G3
  `created_at`, plus the clock uncertainty). A column whose table's row security applies to the
  controller (enabled, not bypassed, not an unforced table it owns) proves nothing and is
  unverifiable; the controller role owes BYPASSRLS or equivalent visibility (D-OPS01-7).
- **Repair round 6 (ADR-120)**: only the G4 rows of the **controller's own root budget ledger**
  (the ledger `require_root_claim` binds to the controller's claim) are control-plane in the kept
  scope; any other ledger's job, worker lease, lease scope or effect-witness binding there is
  pre-loss work, so RB7 refuses (`kept_scope_holds_data`) and such a job cannot be claimed.
  Every protocol transaction runs at **READ COMMITTED** (set as its first statement; a savepoint in
  a transaction at another level is refused), so the kept T1's and the finalize's in-lock
  rechecks see rows committed during their lock waits. G5 evidence reads pin `tenant_id IS NULL`;
  a scope-keyed column of a non-text type is `kept_scope_unverifiable`. ADR-119 §3's headroom
  claim is corrected (a wedge needs more than `2**30` maximal RB7s, and is typed).
- **Repair round 7 (ADR-121)**: in the kept scope only the controller's **root job** (its
  ledger's `root_budget.root_job_id`, the job `require_root_claim` proves is the controller's
  claim) and that root job's own worker lease, lease scope and effect-witness bindings are
  control-plane; a child the kernel admits under the controller's ledger is pre-loss work, so RB7
  refuses and the child cannot be claimed. A previous controller root left in the scope keeps RB7
  refused (no durable record names it; rotation is owed by D-OPS01-7/D-FUND06-1). Every column
  and table the predicates read is part of readability (`kept_scope_unverifiable`). G5 evidence
  read by exact ID (fence, deployment evidence, retirement lookup, workbench intent joins) pins
  `tenant_id IS NULL`.
- **Consumers fail closed** through `engine.control.is_available` (only exact `True`), now including
  `evaluate_use`; the use-policy gate compares the exact evaluated release audience, but its
  derivation from the minted security context is still owed (D-REPAIR01A-1 reopened).

## Not in this PR (OPEN deferrals)

| Deferral | What is missing |
|---|---|
| D-OPS01-1 | AC-UI staging-verified parity (PROOF04, H101); complete ARCH-C16 parity after RES04A impact; mounted-view (browser) coverage of revoke and reopen (ADR-115 §9: only RB7, in memory) |
| D-OPS01-10 | Staged rehearsal of the cross-scope deny and RB7 against the real witness service; the founder recovery owner's actual decisions (including which decisions concern each readmitted scope: RB7 checks currency only, ADR-118 §4) |
| D-OPS01-3 | Candidate cutover, restore manifest and readiness |
| D-OPS01-4 | The real witness service, custody and transport (staging, live and human layers) |
| D-OPS01-5 | G5 schema validation |
| D-OPS01-6 | Effect-witness and ceiling reservations |
| D-OPS01-7 | Durable recovery-proposal store; the operator flow that prepares live control requests (including RB7's new scope definitions); designating a control-only controller scope up front and the controller role's grants: `SELECT` on every scope-keyed column and BYPASSRLS-level visibility (ADR-119 §§2, 7); binding RB7 citations to the operator grant's tenant (ADR-120 §4); scope-keyed storage outside the catalog rule (ADR-120 §7); controller-root rotation that keeps RB7 possible (ADR-121 §2) |
| D-OPS01-8 | Same-session resume across HTTP requests (the controller service) |
| D-OPS01-9 | Durable barrier installation time; required obligations (RES04A) |
| D-REPAIR01A-1 | Release audience built from the minted security context by the first composed handler |

## AC → evidence

| AC | Status | Evidence |
|---|---|---|
| AC1 | met (engineered+fixture) | `tests/engine/current_control/test_mutation_protocol_pg.py` |
| AC2 | met (engineered+fixture) | `test_release_gate_pg.py`, `test_values_and_decisions.py` |
| AC3 | met-engineered(D-OPS01-3) | `test_recovery_pg.py`; `tests/engine/workbench/operations/test_recovery_rehearsals_pg.py` |
| D-OPS01-2 (cross-scope deny, reopen, RB7) | met (engineered+fixture): deny, reopen, recovery fence; faithful RB7 below (D-OPS01-11) | `tests/engine/current_control/test_recovery_fence_pg.py` (repair round 2, ADR-115); `tests/engine/current_control/test_cross_scope_pg.py` (tenant revoke over all scopes, reopen after one manifest, 13 injected faults, RB7 and its refusals); `tests/engine/workbench/operations/test_cross_scope_operations_pg.py`; `operations-control.spec.ts` (RB7 in the mounted view) |
| D-OPS01-11 (faithful RB7) | met (engineered+fixture; staged/human at D-OPS01-10) | `tests/engine/current_control/test_rb7_readmission_pg.py` (retire, admit, reopen; no release before the finalize; 14 injected faults between retirements, between retire and admit, between new scopes and before the finalize; lost/dropped/delayed retirement and create answers; replay; old-ID reuse, citation and request-shape refusals); `test_cross_scope_operations_pg.py` (HTTP success, refusals, a stopped RB7); `operations-control.spec.ts` (mounted view, in memory); receipts `docs/build/reports/OPS01-proof/rb7-mutants.json` |
| Round-7 review (ADR-121) | met (engineered+fixture) | `tests/engine/current_control/test_rb7_kept_scope_jobs_pg.py` (a pre-loss child of the controller's root stops RB7 and its claim is refused by the real gate; a child sharing the root's lease key and a child-executed effect binding are data; the root's rows are exempt only in its own scope; a previous controller root keeps RB7 refused; every ledger column and table), `test_g5_evidence_ids_pg.py` (tenant squats at the fence, deployment-evidence and retirement IDs), the SERIALIZABLE savepoint case in `test_rb7_kept_scope_concurrency_pg.py`, the `character(n)` case in `test_rb7_kept_scope_baseline_pg.py`; receipts `docs/build/reports/OPS01-proof/repair-round-7-mutants.json` (31 mutants: 27 killed, 4 argued equivalent), `repair-round-7-ported-mutants.json` (9: 8 killed, 1 equivalent), round-6 re-run `repair-round-7-round-6-rerun.json` (no regression) |
| Round-6 review/audit (ADR-120) | met (engineered+fixture) | `tests/engine/current_control/test_rb7_kept_scope_jobs_pg.py` (another ledger's pre-loss job in the kept scope stops RB7 for t1 and t2 and cannot be claimed; the controller's own ledger does not; effect bindings; ledger-column visibility), `test_rb7_kept_scope_concurrency_pg.py` (finalize and kept-T1 races at READ COMMITTED and REPEATABLE READ; the level pin), `test_g5_evidence_tenantless_pg.py`, new cases in `test_rb7_kept_scope_baseline_pg.py` (platform/engine data kinds, schema USAGE, non-text columns, no tenant context, at-fence G3, an earlier fence); receipts `docs/build/reports/OPS01-proof/repair-round-6-mutants.json` |
| Round-5 review/audit (ADR-119) | met (engineered+fixture) | `tests/engine/current_control/test_rb7_kept_scope_baseline_pg.py` (barrier kept and raised; RB7 refused for 9 data kinds and for a row landing before the kept T1 or the finalize; catalog-driven columns incl. a later table; epoch headroom at construction, deny and T1; citations recorded after the fence; row security that hides rows is unverifiable, the bypass role sees the row; the ported P2/P3/P5/P6 regressions), HTTP H1, the typed 409 and the stopped-RB7 history in `test_cross_scope_operations_pg.py`; receipts `docs/build/reports/OPS01-proof/repair-round-5-mutants.json` |
| Round-4 review/audit (ADR-118) | met (engineered+fixture) | `tests/engine/current_control/test_rb7_controller_scope_pg.py` (open controller intent refuses RB7; the kept scope's fresh baseline, epoch and citation rechecks; only the RB7 hold rebaselines), `test_rb7_currency_and_binding_pg.py` (citations superseded before the ready write/finalize, the separated citation cases, the exact record, a later RB7 after a lost ready write, foreign extras, marker binding, headless fence incarnation), `test_rb7_decision_binding.py`, HTTP A01/A02/A06 in `test_cross_scope_operations_pg.py`; receipts `docs/build/reports/OPS01-proof/repair-round-4-mutants.json`. D-OPS01-11 DONE 2026-12-01 |
| Round-3 review/audit (ADR-117) | met (engineered+fixture) | `tests/engine/current_control/test_rb7_resumption_pg.py` (a later RB7 from six partial states, headless fencing, the lost-context marker, retirement rechecks, lock order), `test_rb7_citations_and_admission_pg.py` (25 citation cases, the sealed hold, the installed definition, authentication order), `test_rb7_decision_binding.py`, HTTP HR1/HR2/marker in `test_cross_scope_operations_pg.py`; receipts `docs/build/reports/OPS01-proof/repair-round-3-mutants.json` |
| AC4 | met (engineered+fixture) | `tests/engine/workbench/operations/` (PostgreSQL, real controller) |
| AC-UI | met-fixture(D-OPS01-1) | `frontend/tests/browser/operations-control.spec.ts` (mounted view and direct HTTP, one receipt) |
| AC-LAYERS | met-engineered(D-OPS01-4) | — |
| Deliverable 4 / G4 integration | met (engineered+fixture) | `tests/engine/current_control/test_protocol_rechecks_pg.py` (epoch, fence, lease, cancellation, reservation, budget and snapshot injected before T1/pending/T2/ready/T3), `test_the_g4_kernel_admits_work_only_through_the_real_gate` |
| D-REPAIR01A-1 | reopened | gate comparison tested (`tests/engine/use_policy/test_gate.py`); production derivation owed |

## Verification

The commands and results are in `docs/build/runs/OPS01.md#evidence-log`. CI is recorded by the
coordinator at push. Repair round 7 (local, after Docker returned): `tests/engine/current_control`
+ `tests/engine/workbench/operations` 421 passed; full `pytest` 4494 passed; review checker 356
passed; frontend unit 186 passed; Chromium 99 passed; `make lint` PASS; build-memory validator
PASS in tree and range modes. CI run 46722638040 green on 60d14e74 (Python 4494, review checker
356, Chromium 99). The independent review of repair round 7 found no blocker or major (421 control
and operations tests passed in a source copy; 7 of 10 mutants killed, the 3 survivors NIT-level and
verdict-neutral on shipped paths); its one minor needing an owner is a dated note on D-FUND06-1.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
