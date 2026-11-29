# OPS01 — whole current-control, independent witness and same-session recovery (PARTIAL)

Spec: docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md (incl. the 2026-11-17 D-REPAIR01A-1 amendment and the 2026-11-29T21:07:47Z dispatch note)
Base: a7b5f6b6 (local tip of stevenvitali/enargeia-v09-ops01 = REPAIR01A tip + dispatch)
Branch: ops01-work (worktree /Users/stevenvitali/Enargeia-wt/ops01); PR #pending → main (REPAIR01A #61 merged)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (one worker; interrupted once by the usage limit after commit 2a06abc3, resumed in the same context)
Skills: a135161
Started: 2026-11-29T21:13:30Z
Closed: 2026-11-29T23:25:26Z (partial hand-back; LEDGER and BUILD_INDEX not advanced: AC4/AC-UI open as D-OPS01-1)
ci: pending (coordinator records at push)

## Deferrals read

D-REPAIR01A-1 → DONE (ADR-110 §6). D-FUND04-4, D-ADMIN01A1-1, D-ADMIN01B-1, D-FUND03-1,
D-FUND06-1/-2/-7 → OPEN, notes appended (DEFERRALS 2026-11-29T22:26:47Z section). New: D-OPS01-1…6.

## Requirements / acceptance criteria → status

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 T1 deny+intent → pending CAS → T2 denied → ready CAS → T3 fresh finalize; unknown stays denied | engineered+fixture | engineered+fixture | met | `engine/current_control/protocol.py`; tests/engine/current_control/test_mutation_protocol_pg.py (phases, T1-before-write observed from another session, lost/late/dropped CAS, lost T2/T3/mark acks, conflict, lost session) |
| AC2 no durable intended payload, no positive cache, no old-ready authority; fresh nonce, ≤64 KiB, 2 s | engineered+fixture | engineered+fixture | met | `request.py` (live context only), `release.py` (`ReleaseGate`, `release_chunks`), test_release_gate_pg.py, test_values_and_decisions.py |
| AC3 selective recovery only on live original-primary exclusive frontier; lost context → reset-only | engineered+fixture | engineered+fixture (decision only) | met-engineered(D-OPS01-3) | `recovery.py`; test_recovery_pg.py. Candidate cutover not built |
| AC4 UI/API exposes phases/floor/barrier/history/errors/recovery | engineered+fixture | none | missed → D-OPS01-1 | no handler or view |
| AC-UI shared handler + mounted view parity | staging | none | missed → D-OPS01-1 | — |
| AC-LAYERS | per layer | engineered/fixture only | met-engineered(D-OPS01-4) | REQ-OPS-0001 staging/live/human unpassed |
| D-REPAIR01A-1 gate release-context recheck | engineered | engineered+fixture | met | `use_policy/gate.py` `ReleaseAudience`; test_gate.py |
| Deliverable 4: G4 kernel integration | engineered+fixture | engineered+fixture | met | `execution.require_root_capacity` at every step; `test_the_g4_kernel_admits_work_only_through_the_real_gate` |
| Layout (B45) | — | — | met | layer `current_control → execution, control, codec` in test_dependency_rules.py, module-map.json, architecture tests; check_review `live` PASS |

## Self-review

Fresh-context reviewer (subagent) found 9 items; fixed: frontier counted fenced intents as settled
(now reset-only), frontier not bound to the reading session (frontier_id carries the backend pid),
gate waited on the deployment lock (now `pg_try_advisory_xact_lock_shared`, deny), session lock
leak on failed open/lost close, fault tests not echoing the request nonce (fixed + faithful
control), open-intent case masked by pending mirror, FOR SHARE→FOR UPDATE upgrade in
`execution._require_control` (row locked before the witness), T3 now requires a ready unexpired
deployment head and no global deny, T1 lost ack resolved from the durable intent, unreadable head
after 412 stays unknown, `DB_finalize` resolution reruns current checks. Not changed: the gate is
not checked to share the consumer's connection/scope (documented; composed handlers own it).

## Evidence log

- Baseline (a7b5f6b6): execution/use_policy/architecture/authorization subset 951 passed.
- `make lint` PASS at e6c5cd8a (ruff, format, mypy strict, tsc/eslint/prettier, check_review inventory/map/live).
- Full `uv run pytest` (local Docker PostgreSQL) at e6c5cd8a: 4130 passed, 4 failed. The four were
  consumers of the changed `gate` signature and the dumps-allowlist pin; fixed in ed1de676, and
  those three files rerun: 63 passed. The full Python suite was not rerun after ed1de676 (test-only change).
- `pytest docs/engineering/review/test_check_review.py`: 356 passed; frontend unit 186/186; `make
  test-browser` 93 passed.
- Load-sensitive: `test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast`
  failed twice in a loaded subset run, then passed standalone (36 passed with the recovery/gate files)
  and in the full run.
- Fail-before (scratch worktree, import identity `/Users/stevenvitali/Enargeia-wt/ops01-failbefore/engine/__init__.py`):
  base `engine/security/authorization.py` → 5 new authorization tests fail; gate audience check
  removed → 7 new gate tests fail (12 failed, 41 passed).
- Fresh-context review: 9 findings, fixes in e6c5cd8a (see Self-review; ADR-111).
- Host note: a killed first `make test` (exit 143) may have left the harness container
  `cab4fc9fcfe3` (postgis 18-3.6, label enargeia-test, created 2026-11-29T22:30:53Z); not removed
  (ownership unconfirmed).
