# ADMIN01B — Shared HTTP command, admission, recovery and closed-kind dispatcher

PR-Identity: ADMIN01B · PR #pending → stevenvitali/enargeia-v09-admin01a2 (PR #58) while #58 is open, else main

## Summary

ADMIN01B (116): one shared command path for every mutating engine operation and its two
read-only companions, used identically by the browser workbench and API clients, failing closed
until the current-control, budget-root and job/effect owners connect. Spec:
`docs/tickets/116_ADMIN01B__shared-http-command-admission-recovery-and-closed-kind-dispatcher.md`
(2026-11-17 root notes, B42/B43, the 2026-11-27 dispatch note). Requirement IDs:
**REQ-P2-ADMIN-0003, REQ-P2-ADMIN-0005, REQ-P2-ADMIN-0016, REQ-P2-ADMIN-0017**. Sole handlers:
e201_ops_1, e201_ops_2, e201_authoring_create, e201_authoring_read, e201_precondition_read.
Decision record: ADR-104. Closes D-REPAIR01D-F039.

## What changed

- `engine/workbench/commands/` (new, Django-free): closed request decoders over the sole codec
  and `CommandRefusal` → closed Problem (`wire`); `http-command/1` (`fingerprint`, reproduces the
  pinned E201 vector); admission ETag book, ≤ 300 s, bound to principal/realm/tenant/purpose/
  operation/path/schema digest/policy epoch/control generation/target head, `*` refused
  (`admission`); namespace ledger (identity before effect, replay/409/410, unknown on owner
  failure, never forgets unresolved, read-only lookup) (`ledger`); `Operation` receipt with the
  G4 presentation mapping (`status`); closed operation/kind registry with BR-PROOF phase
  selection (`dispatcher`); `CommandProvider` interface (`provider`); shared handlers
  (`service`, `submission`).
- `engine/workbench/views/commands.py`, `routes.COMMAND_ROUTES`, `urls.py`, `views/dispatch.py`:
  the five routes on the existing route table and browser transport classes.
- `engine/workbench/registration.py`: `current_scope` — the one current-check path for reads and
  commands (registration behaviour unchanged).
- `engine/workbench/capability_catalog.py`: `command_bootstrap()` (effective E201 command
  definitions and the five bindings); `tools/generate_workbench_wire.py` emits their guards and
  `commandWire`.
- Frontend: `src/api/commands.ts` (`WorkbenchClient.commands()`), `src/api/fingerprint.ts`,
  `src/commands/` (receipt, lookup, refusal, authoring and recovery panels with preview and
  admission-binding diff), `src/workbench-commands.ts`; mounted on the meaning and operations
  modules.
- Tests: `tests/engine/workbench/commands/` (9 files), `frontend/tests/unit/api/{commands,fingerprint}.test.ts`,
  `frontend/tests/unit/commands/rendering.test.ts`, the F039 case in `client-authority.test.ts`,
  `frontend/tests/browser/command-recovery.spec.ts`; test-server op `connect_commands`.
- Docs: ADR-104, architecture.md, AGENTS.md dated note, DEFERRALS (F039 DONE; D-ADMIN01B-1…5;
  notes on D-ADMIN01A1-1/-2, D-FUND02-2, D-AMEND01-2).

## Design decisions

See ADR-104: in-process ledger and admission book (no database writer, no grant; durable
successor D-ADMIN01B-2); closed dispatch with no completed-command shortcut past an uninstalled
owner; F039 reload outcome kept by ADR; browser fingerprint restricted to the workbench JSON
domain with refusal outside it.

## Verification

`make lint` 0; offline pytest 3077 passed / 533 deselected; frontend unit 179/179; Playwright
90/90 (new spec 12/12 over three repeats); review checker 356. Removal controls: 20/20 Python and
3/3 TypeScript single-guard removals fail their tests on isolated copies. A fresh-context review
found 3 major and 8 minor issues, all repaired with tests (ADR-104 §10). PostgreSQL tests were not
run locally (F-045; none added or changed); hosted CI runs them. Details:
`docs/build/runs/ADMIN01B.md` (Evidence log).

## Acceptance criteria

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 typed interface, sole writer, invariants, UI, disabled states | engineered | engineered | met | `engine/workbench/commands/`, panels; shipped runtime 503 on every route |
| AC2 positive/adverse oracles through entry points; removal-sensitive | fixture-verified | fixture-verified | met | 132 command tests; 20/20 Python + 3/3 TS seeded removals killed (run ledger) |
| AC3 mounted API/browser parity, real transactions, current control | staging-verified | fixture-verified | met-engineered(D-ADMIN01B-1) | command-recovery.spec.ts |
| AC4 human/AT/source/readiness legs | engineered | engineered | met-engineered(D-ADMIN01A1-2, D-ADMIN01B-4) | DEFERRALS |
| AC5 universal gate | agentic | — | see run ledger | — |

🤖 Generated with [Claude Code](https://claude.com/claude-code)
