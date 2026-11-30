# OPS01 — current-control controller, recovery and barrier operations, fail-closed consumers

PR-Identity: OPS01
Spec: docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md
Requirement ids: REQ-OPS-0001 (engineered and fixture layers only; staging, live and human layers unpassed)
Decision records: ADR-110, ADR-111, ADR-112, ADR-113 (repair round), ADR-114 (cross-scope and RB7)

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
  never into a previously fenced incarnation. **It readmits in place, so it stays offline**: the
  scopes keep their IDs and old data, so the deployment stays denied, the readmission evidence
  fences the new incarnation, and no scope is released (ADR-115 §5). G5's faithful
  retire-and-readmit (new scope IDs and baseline, explicit history/replay loss) is not in this
  PR (D-OPS01-11; D-OPS01-2 reopened in part). The intent frontier counts generations per incarnation (§7).
- **Operations** (`engine.workbench.operations`): `arch_c16_5` drives one control mutation through
  the whole protocol (a refusal before T1 is a typed Problem; after it the receipt says `blocked` or
  `outcome_unknown`, never success); `arch_c15_6` appends immutable rehearsal versions;
  `arch_c15_4` records the recovery decision and the fence it read (it never installs the
  fence); `arch_c15_5` under a reviewed `reset_only` decision of the current plan version is RB7
  (the review cites exactly that validation; only from that fence; recorded on the rehearsal;
  once only; offline as above), and otherwise is refused before any effect until restore
  readiness exists. `arch_c16_5` naming a live cross-scope request runs it over
  the whole inventory (every scope visible; readmission requests refused there). Six reads show phase, generation, floor,
  barrier, history, recovery decision, omissions and the caller's actual scoped permission on every
  action. Barrier impact (`arch_c16_4`) is unsupported and unrouted until RES04A.
- **Workbench view**: `OperationsPanel` reads through the one command client; commands are reviewed
  and sent as the client's pending command (lookup and exact resend only). The rehearsal view
  offers "Reset and readmit every scope (RB7)" only while the server offers it, and says that
  the deployment stays denied afterwards.
- **Consumers fail closed** through `engine.control.is_available` (only exact `True`), now including
  `evaluate_use`; the use-policy gate compares the exact evaluated release audience, but its
  derivation from the minted security context is still owed (D-REPAIR01A-1 reopened).

## Not in this PR (OPEN deferrals)

| Deferral | What is missing |
|---|---|
| D-OPS01-1 | AC-UI staging-verified parity (PROOF04, H101); complete ARCH-C16 parity after RES04A impact; mounted-view (browser) coverage of revoke and reopen (ADR-115 §9: only RB7, in memory) |
| D-OPS01-11 | G5's faithful RB7 (D-OPS01-2 reopened in part), which retires the old scopes and readmits new scope IDs and a new baseline with explicit history/replay loss (sizes in the run ledger, repair round 2). RB7 today is in place and offline |
| D-OPS01-10 | Staged rehearsal of the cross-scope deny and RB7 against the real witness service; the founder recovery owner's actual decisions |
| D-OPS01-3 | Candidate cutover, restore manifest and readiness |
| D-OPS01-4 | The real witness service, custody and transport (staging, live and human layers) |
| D-OPS01-5 | G5 schema validation |
| D-OPS01-6 | Effect-witness and ceiling reservations |
| D-OPS01-7 | Durable recovery-proposal store; the operator flow that prepares live control requests |
| D-OPS01-8 | Same-session resume across HTTP requests (the controller service) |
| D-OPS01-9 | Durable barrier installation time; required obligations (RES04A) |
| D-REPAIR01A-1 | Release audience built from the minted security context by the first composed handler |

## AC → evidence

| AC | Status | Evidence |
|---|---|---|
| AC1 | met (engineered+fixture) | `tests/engine/current_control/test_mutation_protocol_pg.py` |
| AC2 | met (engineered+fixture) | `test_release_gate_pg.py`, `test_values_and_decisions.py` |
| AC3 | met-engineered(D-OPS01-3) | `test_recovery_pg.py`; `tests/engine/workbench/operations/test_recovery_rehearsals_pg.py` |
| D-OPS01-2 (cross-scope deny, reopen, RB7) | partial (engineered+fixture): deny, reopen, recovery fence, RB7 in place and offline; faithful RB7 owed | `tests/engine/current_control/test_recovery_fence_pg.py` (repair round 2, ADR-115); `tests/engine/current_control/test_cross_scope_pg.py` (tenant revoke over all scopes, reopen after one manifest, 13 injected faults, RB7 and its refusals); `tests/engine/workbench/operations/test_cross_scope_operations_pg.py`; `operations-control.spec.ts` (RB7 in the mounted view) |
| AC4 | met (engineered+fixture) | `tests/engine/workbench/operations/` (PostgreSQL, real controller) |
| AC-UI | met-fixture(D-OPS01-1) | `frontend/tests/browser/operations-control.spec.ts` (mounted view and direct HTTP, one receipt) |
| AC-LAYERS | met-engineered(D-OPS01-4) | — |
| Deliverable 4 / G4 integration | met (engineered+fixture) | `tests/engine/current_control/test_protocol_rechecks_pg.py` (epoch, fence, lease, cancellation, reservation, budget and snapshot injected before T1/pending/T2/ready/T3), `test_the_g4_kernel_admits_work_only_through_the_real_gate` |
| D-REPAIR01A-1 | reopened | gate comparison tested (`tests/engine/use_policy/test_gate.py`); production derivation owed |

## Verification

The commands and results are in `docs/build/runs/OPS01.md#evidence-log`. CI is recorded by the
coordinator at push.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
