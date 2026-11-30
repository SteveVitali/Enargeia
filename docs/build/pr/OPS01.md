# OPS01 — current-control controller, recovery and barrier operations, fail-closed consumers

PR-Identity: OPS01
Spec: docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md
Requirement ids: REQ-OPS-0001 (engineered and fixture layers only; staging, live and human layers unpassed)
Decision records: ADR-110, ADR-111, ADR-112

## Summary

The G5 current-control protocol has one owner, `engine.current_control`, and its ARCH-C15 recovery
and ARCH-C16 barrier operations run on the shared HTTP command protocol with a mounted
`/workbench/operations` view. Nothing is connected in the shipped runtime: no witness service,
controller, operations owner, worker or grant, so every consumer still answers through
`CONTROL_UNAVAILABLE` and every operations route is a typed 503.

- **Mutation protocol** (`Mutation`): T1 commits the durable denial and the intent before any
  external write; then the pending compare-and-set, T2 (applied while denied), the ready
  compare-and-set and T3 (a fresh direct ready head of the live context). Every step rechecks the
  pinned session, the context, current authority and the original root budget. An unknown outcome
  stays denied and resumes only in the same session.
- **Release gate** (`ReleaseGate`): the real `CurrentControl` witness (fresh nonce-bound direct
  reads, ≤ 2 s, no cache, deny instead of waiting); `release_chunks` rechecks before each ≤ 64 KiB
  chunk. It is connection-bound: `engine.control.serves` lets the G4 kernel trust it only for its
  own connection and scope (the first review's residual).
- **Recovery**: abandoned-intent fencing, the recovery fence, the original's intent frontier and
  the selective/reset-only decision; the RB1 cutover decision.
- **Operations** (`engine.workbench.operations`): `arch_c16_5` drives one control mutation through
  the whole protocol (a refusal before T1 is a typed Problem; after it the receipt says `blocked` or
  `outcome_unknown`, never success); `arch_c15_6` appends immutable rehearsal versions;
  `arch_c15_4` records the recovery decision (it never installs the fence); `arch_c15_5` is refused
  before any effect until restore readiness exists. Six reads show phase, generation, floor,
  barrier, history, recovery decision, omissions and the caller's actual scoped permission on every
  action. Barrier impact (`arch_c16_4`) is unsupported and unrouted until RES04A.
- **Workbench view**: `OperationsPanel` reads through the one command client; commands are reviewed
  and sent as the client's pending command (lookup and exact resend only).
- **Consumers fail closed** through `engine.control.is_available` (only exact `True`); the use-policy
  gate binds only the exact evaluated release audience (closes D-REPAIR01A-1);
  `execution.require_root_capacity` is the one restrictive root-budget read.

## Not in this PR (OPEN deferrals)

| Deferral | What is missing |
|---|---|
| D-OPS01-1 | AC-UI staging-verified parity (PROOF04, H101); complete ARCH-C16 parity after RES04A impact |
| D-OPS01-2 | Cross-scope deny/reopen; RB7 readmission flow |
| D-OPS01-3 | Candidate cutover, restore manifest and readiness |
| D-OPS01-4 | The real witness service, custody and transport (staging, live and human layers) |
| D-OPS01-5 | G5 schema validation |
| D-OPS01-6 | Effect-witness and ceiling reservations |
| D-OPS01-7 | Durable recovery-proposal store; the operator flow that prepares live control requests |

## AC → evidence

| AC | Status | Evidence |
|---|---|---|
| AC1 | met (engineered+fixture) | `tests/engine/current_control/test_mutation_protocol_pg.py` |
| AC2 | met (engineered+fixture) | `test_release_gate_pg.py`, `test_values_and_decisions.py` |
| AC3 | met-engineered(D-OPS01-3) | `test_recovery_pg.py`; `tests/engine/workbench/operations/test_recovery_rehearsals_pg.py` |
| AC4 | met (engineered+fixture) | `tests/engine/workbench/operations/` (PostgreSQL, real controller) |
| AC-UI | met-fixture(D-OPS01-1) | `frontend/tests/browser/operations-control.spec.ts` (mounted view and direct HTTP, one receipt) |
| AC-LAYERS | met-engineered(D-OPS01-4) | — |
| G4 integration | met | `test_the_g4_kernel_admits_work_only_through_the_real_gate`, `test_the_kernel_refuses_a_gate_bound_to_another_connection_or_scope` |
| D-REPAIR01A-1 | met | `tests/engine/use_policy/test_gate.py` |

## Verification

The commands and results are in `docs/build/runs/OPS01.md#evidence-log`. CI is recorded by the
coordinator at push.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
