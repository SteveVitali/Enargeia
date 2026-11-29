# OPS01 — current-control controller, fail-closed consumers, gate release-context recheck (partial)

PR-Identity: OPS01
Spec: docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md
Requirement ids: REQ-OPS-0001 (engineered and fixture layers only; staging, live and human layers unpassed)
Decision records: ADR-110, ADR-111

## Summary

The G5 current-control protocol now has one owner, `engine.current_control`. It is a disabled
library: no witness service, route, view, worker or grant is connected, so the shipped runtime still
answers through `CONTROL_UNAVAILABLE`.

- **Mutation protocol** (`Mutation`): T1 commits the durable denial and the intent before any
  external write. Then the pending compare-and-set runs, T2 applies the change while the scope stays
  denied, then the ready compare-and-set, then T3. T3 needs a fresh direct ready head of the live
  context and sets the intended availability. Every step checks the pinned session, the context, the
  current authority and the original root budget again. An unknown outcome stays denied and resumes
  only in the same session.
- **Release gate** (`ReleaseGate`): the real `CurrentControl` witness. Every call takes a fresh
  nonce-bound direct read, valid for at most 2 s, and nothing is cached. It runs under the caller's
  locks and denies rather than waiting. `release_chunks` rechecks the gate before every chunk of at
  most 64 KiB.
- **Recovery**: abandoned intents are fenced to a blocked head. The recovery fence is followed by
  the intent frontier read from the held original. Selective recovery is chosen only when that
  frontier is complete, settled and fresh; otherwise recovery is reset-only. An RB1 cutover decision
  is also included.
- **Consumers fail closed** through `engine.control.is_available`: only an exact `True` passes.
  This covers security ReleaseCheck/NoticeReleaseCheck, `use_policy.gate` and
  `execution.CurrentContext`.
- **`use_policy.gate(..., release=ReleaseAudience)`** binds only for the exact evaluated tenant,
  recipients and channels. This closes D-REPAIR01A-1.
- **`execution.require_root_capacity`**: a restrictive read of the one root ledger. Every protocol
  step uses it.

## Not in this PR (OPEN deferrals)

| Deferral | What is missing |
|---|---|
| D-OPS01-1 | ARCH-C15/C16 HTTP handlers and the mounted operations views (AC4, AC-UI) |
| D-OPS01-2 | Cross-scope mutation and reopen; RB7 readmission flow |
| D-OPS01-3 | Candidate cutover |
| D-OPS01-4 | The real witness service, custody and transport (staging, live and human layers) |
| D-OPS01-5 | G5 schema validation |
| D-OPS01-6 | Effect-witness and ceiling reservations |

## AC → evidence

| AC | Status | Evidence |
|---|---|---|
| AC1 | met (engineered+fixture) | `tests/engine/current_control/test_mutation_protocol_pg.py` |
| AC2 | met (engineered+fixture) | `test_release_gate_pg.py`, `test_values_and_decisions.py` |
| AC3 | met-engineered(D-OPS01-3) | `test_recovery_pg.py` |
| AC4, AC-UI | missed, see D-OPS01-1 | — |
| AC-LAYERS | met-engineered(D-OPS01-4) | — |
| G4 integration | met | `test_the_g4_kernel_admits_work_only_through_the_real_gate` |
| D-REPAIR01A-1 | met | `tests/engine/use_policy/test_gate.py` |

## Verification

The commands and results are in `docs/build/runs/OPS01.md#evidence-log`. CI is recorded by the
coordinator at push.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
